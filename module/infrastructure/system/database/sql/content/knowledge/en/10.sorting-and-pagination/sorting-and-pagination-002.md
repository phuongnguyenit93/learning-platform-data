# ASC, DESC, and Sorting by Expressions

An order list usually needs to be presented in an intuitive order: **newest first**, **highest value first**, **customer name alphabetically**, or **orders needing action first**. When a list spans multiple pages, the order also determines which records appear on each page. In SQL, the primary tool for handling these requirements is the **`ORDER BY`** clause, combined with the two sort directions **`ASC`** and **`DESC`**.

`ORDER BY` does more than sort by a raw column. You can also sort by **multiple columns**, **computed expressions**, **column aliases**, **`CASE` expressions**, **string-processing functions**, and **aggregate values**. Choosing the right sort keys is especially important when rows tie, columns contain `NULL`, or the application paginates results.

This lesson uses SQL with examples on **PostgreSQL**, while clearly noting points that may differ across database management systems. You will learn how to choose an order aligned with business requirements, predict results, and produce lists with a deterministic order.

## 1. What Does ORDER BY Do in a Query?

In a `SELECT` statement, `WHERE` decides **which rows are kept**, while `ORDER BY` decides **the order of rows in the result**.

```sql
SELECT cot_1, cot_2
FROM ten_bang
WHERE dieu_kien
ORDER BY cot_1 ASC, cot_2 DESC;
```

Meaning:

- `ORDER BY` begins the list of sorting criteria.
- `ASC` (*ascending*) means **ascending order**; if no direction is specified, SQL defaults to `ASC`.
- `DESC` (*descending*) means **descending order**.
- Multiple criteria are separated by commas; a subsequent criterion breaks ties when preceding criteria are **equal**.

General example:

```sql
ORDER BY created_on DESC, order_id ASC
```

How to read it: “newest creation date first; if two orders share the same date, smaller order ID first”.

**Without `ORDER BY`, SQL does not guarantee the order in which rows are returned.** Data might happen to appear in primary key or insertion order, but that result can change when the DBMS switches query plans, adds indexes, or receives new data. To display a list in a specific order, request `ORDER BY` explicitly.

## 2. Creating the Sample Data Table

Practice with the `sales_orders` table in **your own learning database**. The table has order dates, statuses, customer details, quantities, unit prices, discounts, and ratings. The data is fixed so you can verify results by hand.

```sql
CREATE TABLE sales_orders (
    order_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    discount_amount NUMERIC(12, 2) NOT NULL DEFAULT 0
        CHECK (discount_amount >= 0),
    created_on DATE NOT NULL,
    rating NUMERIC(2, 1) CHECK (rating BETWEEN 0 AND 5)
);

INSERT INTO sales_orders
    (order_id, customer_name, status, unit_price, quantity,
     discount_amount, created_on, rating)
VALUES
    (101, 'An',   'PAID',      150000, 2, 20000, DATE '2025-02-01', 5.0),
    (102, 'Binh', 'NEW',       300000, 1,     0, DATE '2025-02-02', NULL),
    (103, 'Chi',  'PAID',      100000, 3,     0, DATE '2025-02-02', 4.0),
    (104, 'An',   'PAID',      200000, 1,     0, DATE '2025-02-04', NULL),
    (105, 'Dung', 'CANCELLED', 150000, 2,     0, DATE '2025-02-04', 3.0),
    (106, 'Binh', 'PAID',      250000, 1, 50000, DATE '2025-02-05', 5.0),
    (107, 'Chi',  'NEW',       200000, 1,     0, DATE '2025-02-06', NULL),
    (108, 'Em',   'PAID',       50000, 2,     0, DATE '2025-02-06', 4.0);
```

View the data ordered by order ID for easy reference:

```sql
SELECT order_id, customer_name, status,
       unit_price, quantity, discount_amount, created_on, rating
FROM sales_orders
ORDER BY order_id;
```

| Order ID | Customer | Status | Unit Price | Quantity | Discount | Created Date | Rating |
|---:|---|---|---:|---:|---:|---|---:|
| 101 | An | PAID | 150,000 | 2 | 20,000 | 2025-02-01 | 5.0 |
| 102 | Binh | NEW | 300,000 | 1 | 0 | 2025-02-02 | `NULL` |
| 103 | Chi | PAID | 100,000 | 3 | 0 | 2025-02-02 | 4.0 |
| 104 | An | PAID | 200,000 | 1 | 0 | 2025-02-04 | `NULL` |
| 105 | Dung | CANCELLED | 150,000 | 2 | 0 | 2025-02-04 | 3.0 |
| 106 | Binh | PAID | 250,000 | 1 | 50,000 | 2025-02-05 | 5.0 |
| 107 | Chi | NEW | 200,000 | 1 | 0 | 2025-02-06 | `NULL` |
| 108 | Em | PAID | 50,000 | 2 | 0 | 2025-02-06 | 4.0 |

In the examples below, “order amount” is calculated as:

```text
order_amount = unit_price * quantity - discount_amount
```

The values for orders 101 through 108 are **280,000; 300,000; 300,000; 200,000; 300,000; 200,000; 200,000; 100,000**. This is sample data for demonstrating sorting, not a complete billing model; cancelled orders can still have a recorded amount without counting as recognized revenue.

## 3. Ascending Sort with ASC

**`ASC`** places smaller values first according to the data type's ordering. For numbers, that is smallest to largest; for dates, oldest to newest; for strings, according to the DBMS character collation.

For example, view orders by creation date **oldest first**:

```sql
SELECT order_id, created_on
FROM sales_orders
ORDER BY created_on ASC, order_id ASC;
```

| order_id | created_on |
|---:|---|
| 101 | 2025-02-01 |
| 102 | 2025-02-02 |
| 103 | 2025-02-02 |
| 104 | 2025-02-04 |
| 105 | 2025-02-04 |
| 106 | 2025-02-05 |
| 107 | 2025-02-06 |
| 108 | 2025-02-06 |

If you use `ORDER BY created_on ASC` without a secondary key, **two orders on the same date have no guaranteed order**. In this example, `order_id ASC` clarifies how tied dates are ordered.

By default, you can omit `ASC`:

```sql
-- Both approaches below use the same sort direction:
ORDER BY created_on ASC, order_id ASC

-- Or:
ORDER BY created_on, order_id
```

The two `ORDER BY` lines above are **two separate illustrative options**, not written consecutively in the same `SELECT` statement.

### Sorting Numbers with ASC

```sql
SELECT order_id, quantity
FROM sales_orders
ORDER BY quantity ASC, order_id ASC;
```

Orders with quantity **1** appear first, followed by quantity **2**, and finally quantity **3**. Within each group sharing the same quantity, `order_id ASC` determines the order.

## 4. Descending Sort with DESC

**`DESC`** puts larger values first: highest price, newest date, largest quantity, or reverse alphabetical order.

A common example requirement: **newest orders first**.

```sql
SELECT order_id, created_on
FROM sales_orders
ORDER BY created_on DESC, order_id DESC;
```

Result by ID: **108, 107, 106, 105, 104, 103, 102, 101**.

Because orders 107 and 108 share Feb 6, the secondary key `order_id DESC` places **108** before **107**. If the requirement were “smaller ID first within the same date”, change just the secondary key to `order_id ASC`.

Both directions can appear in the same query:

```sql
SELECT order_id, customer_name, created_on
FROM sales_orders
ORDER BY customer_name ASC, created_on DESC, order_id DESC;
```

How to read it: by **customer name A → Z**, within each customer show **newest orders first**, and if still tied, **larger ID first**.

On the names stored in the sample dataset, the grouped order is: **An** (104, 101), **Binh** (106, 102), **Chi** (107, 103), **Dung** (105), **Em** (108).

## 5. Multiple Sort Keys and Deterministic Order

`ORDER BY` evaluates keys from left to right:

1. The first key defines the primary ordering groups.
2. When two rows are equal on the first key, the second key is evaluated.
3. If they are still equal, the third key, fourth key, and so on are evaluated.

Example:

```sql
SELECT order_id, status, created_on
FROM sales_orders
ORDER BY status ASC, created_on DESC, order_id ASC;
```

`ASC` and `DESC` apply only **to the key immediately before them**. When no final tie-breaker is specified for rows matching on all sort keys, the DBMS is not required to keep them in insertion order or primary key order.

### Unique Tie-Breaking Key

In production systems, many rows can share the same `created_on`, `status`, amount, or rating. If the UI paginates, add a **unique and stable** key, typically the primary key:

```sql
ORDER BY created_on DESC, order_id DESC
```

Because `order_id` is a `PRIMARY KEY`, two distinct rows cannot be equal on **both keys**. Therefore, for the **same dataset and same comparison rules**, the order is uniquely determined. This is essential to prevent a row from drifting arbitrarily across pages simply because many orders share the same date.

Note: **deterministic order does not mean the dataset is immutable**. If someone inserts, deletes, or updates an order between two page loads, pagination results can still shift; a later section explains how to handle this.

## 6. Sorting by Arithmetic Expressions

The value you need to sort by is not always stored directly in a column. In the sample table, the order amount must be **computed**:

```sql
SELECT
    order_id,
    unit_price,
    quantity,
    discount_amount,
    unit_price * quantity - discount_amount AS order_amount
FROM sales_orders
ORDER BY unit_price * quantity - discount_amount DESC,
         order_id ASC;
```

Result:

| order_id | order_amount |
|---:|---:|
| 102 | 300000.00 |
| 103 | 300000.00 |
| 105 | 300000.00 |
| 101 | 280000.00 |
| 104 | 200000.00 |
| 106 | 200000.00 |
| 107 | 200000.00 |
| 108 | 100000.00 |

The DBMS evaluates `unit_price * quantity - discount_amount` for each relevant row in the result set, then sorts by that value. For the three orders with amount 300,000, the secondary key `order_id ASC` places 102, 103, 105 in deterministic order.

### 6.1. Using Aliases in ORDER BY

You can name an expression with `AS` to make the SQL query easier to read:

```sql
SELECT
    order_id,
    unit_price * quantity - discount_amount AS order_amount
FROM sales_orders
ORDER BY order_amount DESC, order_id ASC;
```

The result is identical to the query just above. Within `ORDER BY` of the same `SELECT`, the output name `order_amount` can be used as a sort **alias**. This avoids repeating long expressions.

However, a `SELECT` alias **cannot usually be used directly in `WHERE` at the same level**:

```sql
-- Do not write it like this in PostgreSQL:
-- SELECT unit_price * quantity - discount_amount AS order_amount
-- FROM sales_orders
-- WHERE order_amount >= 200000;
```

To filter on a computed value, there are two clean approaches.

**Repeat the expression in WHERE:**

```sql
SELECT order_id,
       unit_price * quantity - discount_amount AS order_amount
FROM sales_orders
WHERE unit_price * quantity - discount_amount >= 200000
ORDER BY order_amount DESC, order_id ASC;
```

**Or precompute it using a CTE (`WITH`):**

```sql
WITH order_values AS (
    SELECT
        order_id,
        unit_price * quantity - discount_amount AS order_amount
    FROM sales_orders
)
SELECT order_id, order_amount
FROM order_values
WHERE order_amount >= 200000
ORDER BY order_amount DESC, order_id ASC;
```

Both approaches return **102, 103, 105, 101, 104, 106, 107**. Order 108 has an amount of 100,000 and is filtered out.

### 6.2. Changing the Expression Can Change the Order

`ORDER BY unit_price DESC` sorts by **unit price**, not total order amount. Order 102 (unit price 300,000) will appear high up, whereas order 103 (unit price 100,000 but quantity 3) will not necessarily sort near it even though both have the same total amount of 300,000.

Similarly:

- `ORDER BY quantity DESC` sorts by item quantity, not money.
- `ORDER BY unit_price * quantity DESC` sorts by pre-discount subtotal.
- `ORDER BY unit_price * quantity - discount_amount DESC` sorts by post-discount total.

The sort expression must match **the exact metric the user wants to rank by**. If a calculation can return `NULL` (because an operand is `NULL`), you must define how `NULL` is handled instead of assuming the expression always produces a number.

## 7. Sorting by CASE Expressions: Business Priority

Alphabetical text sorting may not correspond to business processing order. For instance, operations might want:

1. Paid orders (`PAID`) first.
2. New orders (`NEW`) next.
3. Cancelled orders (`CANCELLED`) last.

If you only use `ORDER BY status ASC`, the DBMS uses the alphabetical text order of the statuses and has no knowledge of the “priority level” you intend. To sort in a custom order, use **`CASE`**:

```sql
SELECT order_id, status, created_on
FROM sales_orders
ORDER BY
    CASE status
        WHEN 'PAID' THEN 1
        WHEN 'NEW' THEN 2
        WHEN 'CANCELLED' THEN 3
        ELSE 4
    END ASC,
    created_on DESC,
    order_id ASC;
```

Result by ID: **108, 106, 104, 103, 101, 107, 102, 105**.

Explanation:

- `CASE` converts each status into a **numeric sort key**.
- `PAID` receives 1, so it comes before `NEW` (2) and `CANCELLED` (3).
- Within the same priority level, `created_on DESC` puts newer dates first.
- If dates tie, `order_id ASC` determines the final order.
- `ELSE 4` provides a fallback order if the system later allows other statuses; on the sample table, the `CHECK` constraint limits statuses to three values.

**`CASE` inside `ORDER BY` only determines display order; it does not modify the `status` values in the table.** If priority policies change, you adjust the expression or use a priority configuration table in a larger design.

In reporting queries, `CASE` can push “Action Required” rows to the top, order statuses by workflow lifecycle, or prioritize a specific result category per user requirements.

## 8. Sorting by String, Date, and Other Functions

`ORDER BY` allows many functions supported by the DBMS.

### 8.1. Sorting by LOWER(customer_name)

```sql
SELECT order_id, customer_name
FROM sales_orders
ORDER BY LOWER(customer_name) ASC, order_id ASC;
```

The `LOWER` function converts strings to lowercase when computing the sort key. It can be useful when you want to reduce case sensitivity, but **it does not guarantee identical ordering across every DBMS or every collation**. Diacritic comparison, letter ordering, and Unicode normalization still depend on the DBMS and collation.

On the sample names, the groups sort as **An, Binh, Chi, Dung, Em**; within each name, IDs ascend. The `customer_name` values stored in the table **are not altered** because `LOWER` only appears in the query expression.

### 8.2. Sorting by String Length

Example:

```sql
SELECT order_id, customer_name
FROM sales_orders
ORDER BY LENGTH(customer_name) DESC,
         LOWER(customer_name) ASC,
         order_id ASC;
```

The query prioritizes longer names; if lengths tie, it uses lowercase name; if still tied, it uses ID. Syntax and character-counting behavior can differ across DBMSs, especially with Unicode characters and specialized data types.

### 8.3. Sorting by Date Components

PostgreSQL example prioritizing orders by **month of the year**, then by date:

```sql
SELECT order_id, created_on
FROM sales_orders
ORDER BY EXTRACT(MONTH FROM created_on) ASC,
         created_on ASC,
         order_id ASC;
```

`EXTRACT(MONTH FROM created_on)` extracts the month number. This is **not** full chronological order if the data spans multiple years: an order from Jan 2026 would appear before an order from Dec 2025 when sorting solely by month number. If the goal is oldest to newest, direct `ORDER BY created_on ASC` is what you need.

### 8.4. Sorting by Columns Not Included in SELECT

In a standard `SELECT` query, you can select fewer columns while sorting by another column:

```sql
SELECT order_id, customer_name
FROM sales_orders
ORDER BY created_on DESC, order_id DESC;
```

`created_on` is used for ordering even though it is not displayed. However, queries using `DISTINCT`, `UNION`, or set constructs may impose specific restrictions on `ORDER BY` expressions; for those, check your DBMS syntax and allowed sort positions.

## 9. Where Does NULL Appear in the Order?

`NULL` represents a missing or unknown value. In the sample table, orders 102, 104, and 107 have `rating = NULL`. When running `ORDER BY rating`, you need to decide **whether unrated orders appear first or last**.

PostgreSQL supports:

```sql
SELECT order_id, rating
FROM sales_orders
ORDER BY rating DESC NULLS LAST, order_id ASC;
```

Result:

| order_id | rating |
|---:|---:|
| 101 | 5.0 |
| 106 | 5.0 |
| 103 | 4.0 |
| 108 | 4.0 |
| 105 | 3.0 |
| 102 | `NULL` |
| 104 | `NULL` |
| 107 | `NULL` |

- `DESC` places higher ratings first.
- `NULLS LAST` pushes missing ratings to the end.
- `order_id ASC` fixes the order among rows with the same rating or among `NULL` rows.

In **PostgreSQL**, when unspecified, `ASC` defaults to placing `NULL` **last**, whereas `DESC` defaults to placing `NULL` **first**. Other DBMSs may follow different defaults; **do not rely on defaults** if `NULL` placement affects business logic or UI presentation.

### 9.1. Using CASE to Control NULL Portably

When a DBMS does not directly support `NULLS LAST` syntax or you want to express intent explicitly:

```sql
SELECT order_id, rating
FROM sales_orders
ORDER BY
    CASE WHEN rating IS NULL THEN 1 ELSE 0 END ASC,
    rating DESC,
    order_id ASC;
```

The first key is 0 for rows with a rating and 1 for rows without a rating, pushing every `NULL` to the end. The second key sorts known ratings from high to low. The ID key guarantees deterministic order. The query produces the same order as the `DESC NULLS LAST` example above.

### 9.2. COALESCE Replaces NULL According to a Custom Rule

You can write:

```sql
SELECT order_id, rating
FROM sales_orders
ORDER BY COALESCE(rating, 0) DESC, order_id ASC;
```

`COALESCE(rating, 0)` produces a sort key of 0 when `rating` is missing. For the sample data, since all known ratings are greater than 0, the order looks nearly identical to the example above. **Semantically**, however, “not yet rated” differs from “rated 0 points”. If a row with `rating = 0` appears, `COALESCE` sorts it at the same level as missing ratings. Use `CASE` or `NULLS FIRST/LAST` when you need to keep those two cases distinct.

## 10. Sorting GROUP BY Results by Aggregate Values

`ORDER BY` is not limited to individual detail rows. After `GROUP BY`, you can sort **groups** by `COUNT`, `SUM`, or `AVG`.

Example of total order value per customer:

```sql
SELECT
    customer_name,
    COUNT(*) AS order_count,
    SUM(unit_price * quantity - discount_amount) AS total_value
FROM sales_orders
GROUP BY customer_name
ORDER BY total_value DESC, customer_name ASC;
```

| customer_name | order_count | total_value |
|---|---:|---:|
| Binh | 2 | 500000.00 |
| Chi | 2 | 500000.00 |
| An | 2 | 480000.00 |
| Dung | 1 | 300000.00 |
| Em | 1 | 100000.00 |

The two customers totaling 500,000 are ordered by ascending name. `total_value` is an **alias for `SUM(...)`** and can be used in `ORDER BY`. This query includes **every order in the table**, even cancelled ones. If the requirement is “rank by paid revenue”, filter by status before grouping:

```sql
SELECT
    customer_name,
    SUM(unit_price * quantity - discount_amount) AS paid_value
FROM sales_orders
WHERE status = 'PAID'
GROUP BY customer_name
ORDER BY paid_value DESC, customer_name ASC;
```

The result will be **An: 480,000**, **Chi: 300,000**, **Binh: 200,000**, **Em: 100,000**. Dung has no `PAID` orders and does not appear.

Distinguish the roles:

- `WHERE` filters **rows** before groups are formed.
- `GROUP BY` groups rows and computes aggregates.
- `HAVING` (if present) filters **groups** based on conditions.
- `ORDER BY` sorts the final groups.

Example finding customers with at least two orders and sorting by count descending:

```sql
SELECT customer_name, COUNT(*) AS order_count
FROM sales_orders
GROUP BY customer_name
HAVING COUNT(*) >= 2
ORDER BY order_count DESC, customer_name ASC;
```

The result includes **An, Binh, Chi**, each with 2 orders. Name order breaks the tie among groups with count 2.

## 11. ORDER BY Is the Foundation of Pagination

When a table is large, interfaces typically display only 10 or 20 rows at a time. Without a deterministic order, a row could appear on multiple pages or be skipped even when the data has not changed, because the DBMS is free to return rows in different orders.

### 11.1. LIMIT and OFFSET

In PostgreSQL, MySQL, and SQLite, the common pagination syntax is:

```sql
SELECT order_id, customer_name, created_on
FROM sales_orders
ORDER BY created_on DESC, order_id DESC
LIMIT 3 OFFSET 0;
```

This is **page 1**, the three newest orders in the defined order: **108, 107, 106**.

Page 2:

```sql
SELECT order_id, customer_name, created_on
FROM sales_orders
ORDER BY created_on DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

Result: **105, 104, 103**.

Page 3:

```sql
SELECT order_id, customer_name, created_on
FROM sales_orders
ORDER BY created_on DESC, order_id DESC
LIMIT 3 OFFSET 6;
```

Result: **102, 101**.

Syntax meaning:

- `LIMIT 3`: return at most three rows from the sorted result.
- `OFFSET 3`: skip the first three rows, then start returning rows.
- If the page size is `page_size` and page numbering starts at 1, `OFFSET = (page_number - 1) * page_size`.

For instance, page 2 with page size 3 has `OFFSET = (2 - 1) * 3 = 3`.

**Different DBMSs use different pagination syntax.** For example, standard SQL and SQL Server support `OFFSET ... ROWS FETCH NEXT ... ROWS ONLY` in appropriate versions:

```sql
SELECT order_id, created_on
FROM sales_orders
ORDER BY created_on DESC, order_id DESC
OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;
```

The conceptual evaluation order is **filter → build result → sort → take page** (broadly speaking). Which physical step SQL uses to perform the sort is decided by the optimizer; the application only needs to rely on **the result order guaranteed by `ORDER BY`**.

### 11.2. Why Is a Secondary Key Important in Pagination?

Suppose you write:

```sql
ORDER BY created_on DESC
LIMIT 3 OFFSET 0
```

Feb 6 has two orders (107, 108), Feb 4 also has two orders (104, 105), and Feb 2 also has two orders (102, 103). If you sort only by date, the order **within the same day** is undefined. Different query runs could place same-day rows in different orders.

Add:

```sql
ORDER BY created_on DESC, order_id DESC
```

`order_id` is unique, giving a deterministic overall order for **the same data state**, which makes pagination far more stable.

### 11.3. Data Changes Between Two Page Loads

Even with a unique tie-breaking key, `OFFSET` still has an issue: if a new order appears at the top of the list between loading page 1 and page 2, older rows shift downward in position. Page 2 may then **repeat a row from page 1**. If a row near the top is deleted, a row can be **skipped**.

For example, in the initial state, page 1 is **108, 107, 106**. Suppose a new order is then inserted with a later date than all sample orders. The list shifts and `OFFSET 3` may start at **106**, causing it to reappear on page 2.

This is a consequence of **data changing between queries**, not a bug in `ASC` or `DESC`.

### 11.4. Keyset (Cursor) Pagination

Instead of saying “skip three rows”, you can say “fetch orders **that come after the last key of the previous page**”.

With the ordering:

```sql
ORDER BY created_on DESC, order_id DESC
```

Page 1 ends at order **106**, which has `created_on = DATE '2025-02-05'`. The next page can use the condition:

```sql
SELECT order_id, customer_name, created_on
FROM sales_orders
WHERE created_on < DATE '2025-02-05'
   OR (created_on = DATE '2025-02-05' AND order_id < 106)
ORDER BY created_on DESC, order_id DESC
LIMIT 3;
```

Result: **105, 104, 103**, the exact next rows in the chosen order.

Why are two branches needed?

- `created_on < DATE '2025-02-05'` fetches all orders **older than** the date of the previous page's last key.
- `created_on = DATE '2025-02-05' AND order_id < 106` fetches orders **on the same date with a smaller ID** than 106, if any exist.

This is an example of **keyset pagination**, often helpful for very long lists where new data is continuously inserted at the top. Keyset pagination prevents older records from shifting positions when new records are inserted **ahead of the cursor**. Still, if a row's sort key is modified or deleted, or updates occur between calls, results can still change; when an **exact point-in-time snapshot** is required, you must also consider snapshots/transactions and application consistency requirements.

**When paginating on multiple keys, the cursor must include every key used in `ORDER BY`.** Omitting `order_id` from the continuation predicate can skip orders that share the same date as the previous page's last row. When sorting by an expression, the cursor must reflect **the expression's value and `NULL` rules** used by the query.

## 12. Execution Cost and Indexes

Sorting can consume CPU, memory, and sometimes temporary disk storage when row counts are large. The DBMS optimizer selects an appropriate plan; do not assume every `ORDER BY` must scan and sort the entire table, nor that every index will be used.

### 12.1. Indexes Can Support Ordering

On PostgreSQL, an index matching a frequent sort requirement can be helpful:

```sql
CREATE INDEX idx_sales_orders_created_id
ON sales_orders (created_on DESC, order_id DESC);
```

This index matches the key order of:

```sql
SELECT order_id, created_on
FROM sales_orders
ORDER BY created_on DESC, order_id DESC
LIMIT 20;
```

However, the DBMS may choose a different plan based on record counts, `WHERE` predicates, statistics, and access costs. Indexes also add write overhead and occupy storage; there is no reason to create an index just to optimize an eight-row sample table.

### 12.2. Sort Expressions May Need Dedicated Support

An index on `customer_name` does not necessarily support a query sorting by `LOWER(customer_name)` directly. PostgreSQL supports expression indexes:

```sql
CREATE INDEX idx_sales_orders_lower_customer
ON sales_orders (LOWER(customer_name), order_id);
```

This is an option when queries sorting by `LOWER(customer_name)` are frequent and the optimizer can benefit. Filter predicates, collation, and key order all affect index usability.

### 12.3. Inspecting Plans Before Optimizing

PostgreSQL provides `EXPLAIN` to view the execution plan:

```sql
EXPLAIN
SELECT order_id, created_on
FROM sales_orders
ORDER BY created_on DESC, order_id DESC
LIMIT 20;
```

Viewing `EXPLAIN` alone does not prove whether a query will be fast or slow in production. Real tuning requires representative data, execution timings, and resource metrics. `EXPLAIN ANALYZE` executes the query to measure it, so use it carefully with data-modifying statements and production environments.

### 12.4. Large OFFSET Values Can Be Expensive

With `LIMIT 20 OFFSET 100000`, the DBMS may still have to locate or traverse many rows before returning the requested page, even with an index. If the UI primarily offers a “next page” flow on a timeline or feed, keyset pagination is often worth considering. If users need to jump to arbitrary page numbers, `LIMIT/OFFSET` may still fit; choose based on real requirements.

## 13. Common Sorting Mistakes

**“No ORDER BY is needed because data already appears in the right order.”** Accidental order or order produced by a current execution plan carries no guarantee. Only `ORDER BY` specifies the desired output order.

**“ASC/DESC applies to every following column.”** Each direction keyword attaches to **the expression immediately before it**. `ORDER BY a DESC, b ASC` is not the same as `ORDER BY a DESC, b DESC`.

**“Sorting by date is enough for stable pagination.”** Many rows share the same date; add a unique key such as `order_id` to break ties.

**“ORDER BY price DESC and ORDER BY price * quantity DESC are the same.”** One is unit price, the other is pre-discount order subtotal; use the business metric actually intended.

**“SELECT aliases work everywhere.”** Output aliases usually work in `ORDER BY`, but not directly in `WHERE` at the same level in PostgreSQL. Repeat the expression or use a CTE/derived table when needed.

**“NULL sorts last in every DBMS.”** Default rules differ; state it explicitly with `NULLS LAST` where supported, or use `CASE` to control placement.

**“LOWER solves every difference when sorting Vietnamese names.”** `LOWER` normalizes letter case according to DBMS rules, but collation still governs character and diacritic comparisons. Applications needing language-specific ordering must configure and test appropriately.

**“LIMIT/OFFSET never skips rows.”** When the table changes between page loads, row positions shift. Unique tie-breakers and keyset pagination mitigate different issues, but do not completely replace consistency controls.

**“Having an index guarantees ORDER BY is fast.”** Performance depends on filters, key order, cardinality, query plan, and data volume; measure realistically before concluding.

## 14. Practice Exercises

Use the `sales_orders` table from Section 2. Predict the **`order_id` sequence** before running each query.

### Exercise 1 — ASC and DESC

```sql
SELECT order_id, created_on
FROM sales_orders
ORDER BY created_on DESC, order_id ASC;
```

**Answer:** **107, 108, 106, 104, 105, 102, 103, 101**. Feb 6 comes before Feb 5; within Feb 6, ID 107 is smaller than 108 so it comes first.

### Exercise 2 — Secondary Key and Tied Values

```sql
SELECT order_id,
       unit_price * quantity - discount_amount AS order_amount
FROM sales_orders
ORDER BY order_amount DESC, order_id DESC;
```

**Answer:** **105, 103, 102, 101, 107, 106, 104, 108**. In the 300,000 group, descending IDs are 105, 103, 102; in the 200,000 group, descending IDs are 107, 106, 104.

### Exercise 3 — Status Priority

Write a query displaying **NEW first, PAID second, CANCELLED last**; within the same status, newer orders first, and if on the same date, larger ID first.

Hint:

```sql
SELECT order_id, status, created_on
FROM sales_orders
ORDER BY
    CASE status
        WHEN 'NEW' THEN 1
        WHEN 'PAID' THEN 2
        WHEN 'CANCELLED' THEN 3
        ELSE 4
    END,
    created_on DESC,
    order_id DESC;
```

**Answer by ID:** **107, 102, 108, 106, 104, 103, 101, 105**.

### Exercise 4 — Putting Unknown Ratings Last

Requirement: sort ratings from highest to lowest; unrated orders last; if ratings tie, smaller ID first.

```sql
SELECT order_id, rating
FROM sales_orders
ORDER BY rating DESC NULLS LAST, order_id ASC;
```

**Answer by ID:** **101, 106, 103, 108, 105, 102, 104, 107**. Rewrite it yourself using `CASE WHEN rating IS NULL THEN 1 ELSE 0 END` to get the same result.

### Exercise 5 — Creating Stable Result Pages

With `ORDER BY created_on DESC, order_id DESC` and **3 orders** per page, write the SQL for **page 2** in two ways:

1. `LIMIT 3 OFFSET 3`.
2. Keyset pagination, using page 1's last key `(created_on = DATE '2025-02-05', order_id = 106)`.

**Answer:** both return **105, 104, 103** if data has not changed. Explain why keyset pagination can reduce duplicate-page issues when a new order is inserted ahead of the cursor position.

### Exercise 6 — Sorting Groups After Filtering

Write a query counting the number of **paid orders per customer**, sorted by count descending and customer name ascending.

```sql
SELECT customer_name, COUNT(*) AS paid_order_count
FROM sales_orders
WHERE status = 'PAID'
GROUP BY customer_name
ORDER BY paid_order_count DESC, customer_name ASC;
```

**Answer:** **An: 2; Binh: 1; Chi: 1; Em: 1**. Dung has no paid orders. `customer_name ASC` breaks the tie among the three customers with count 1.

## Conclusion

**`ORDER BY`** governs the order of query results. **`ASC`** sorts ascending, **`DESC`** sorts descending, and each key in the list can choose its direction independently. By using **multiple keys**, especially a unique key at the end, you establish a deterministic order when rows share the same date, value, or status.

SQL also lets you sort by **computed expressions**, **aliases**, **`CASE`**, **string/date functions**, and **aggregate values**. Handle `NULL` explicitly and pick keys that reflect the true business meaning. When paginating, establish a deterministic order before `LIMIT/OFFSET`, and consider **keyset pagination** for long or frequently updated lists. These principles keep SQL results predictable, verifiable, and ready for real-world user interfaces.
