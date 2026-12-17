# Sets in Relational Theory and Duplicate Data in SQL Results

An application has three orders, two of which belong to the same customer. When querying the list of customers who have placed orders, that customer's name may appear **twice**. Does this contradict the definition that **a relation is a set of tuples with no duplicate elements**?

The answer is **no**. Relational theory uses **set semantics**, whereas most SQL queries use **bag/multiset semantics** by default: the same result row can appear multiple times. This subtle formal distinction directly affects `SELECT`, `JOIN`, `DISTINCT`, `GROUP BY`, `COUNT`, `UNION`, and reporting accuracy.

This lesson belongs to the **Relational Model** chapter of **DATABASE_FUNDAMENTALS**. Understanding duplicate data helps learners design proper keys and constraints, write reliable SQL, spot row-multiplication bugs during table joins, and aggregate metrics accurately in both transactional systems and analytical data warehouses.

After this lesson, learners can:

- Distinguish a **set** from a **bag (multiset)** and explain why projection in relational algebra differs from SQL's default `SELECT`.
- Distinguish **true duplicate records**, **valid repeated attribute values**, and **query-induced duplicate result rows**.
- Choose correctly among `SELECT DISTINCT`, `GROUP BY`, `EXISTS`, `UNION`, and `UNION ALL`.
- Avoid double-counting or double-summing monetary amounts when joining across one-to-many or many-to-many relationships.
- Enforce uniqueness via keys and constraints while reading SQL outputs intentionally.

## 1. What Is a Set in the Relational Model?

In mathematics, a **set** is a collection of elements where each element is counted only **once**, even if written repeatedly:

```text
{1, 2, 2, 3} = {1, 2, 3}
```

A **relation** in relational theory is a set of **tuples** consisting of values belonging to specified attributes. For instance, the relation `Orders(order_id, customer_id)` might contain:

| order_id | customer_id |
| ---: | ---: |
| 101 | 1 |
| 102 | 1 |
| 103 | 2 |

The three tuples `(101, 1)`, `(102, 1)`, and `(103, 2)` are **distinct** because at least one attribute differs. The fact that `customer_id = 1` appears twice **does not make the two tuples duplicates**. Two orders can belong to the same customer; that is a valid one-to-many relationship.

In the pure relational model:

- **No completely identical tuples:** the exact same tuple cannot be two distinct elements of a relation.
- **No fixed tuple positions:** a relation defines no "first row" or "last row."
- **Key:** a set of attributes sufficient to identify a tuple; for instance, `order_id` is a key if every order has its own ID.
- A **projection** selects certain attributes of a relation and returns a new **set** of tuples, thus keeping no duplicate tuples after projection.

For example, projecting `customer_id` from `Orders` in relational theory gives:

```text
Orders = {(101, 1), (102, 1), (103, 2)}

π_customer_id(Orders) = {(1), (2)}
```

Even though customer 1 has two orders, the projection result contains customer 1 only **once** because the result is still a set.

> **Distinguish two ideas:** Two rows sharing the **same value in one column** are not necessarily duplicate tuples; only when **all attributes in the tuple under consideration** match are they the same element under set semantics.

## 2. SQL Usually Operates on Bags (*Multisets*) Rather Than Pure Sets

A **bag (multiset)** is like a set, except it tracks the **multiplicity** (occurrence count) of each element.

```text
Set:        {1, 2}
Bag:        {1, 1, 2}
Multiplicity of 1 in the bag: 2
```

A typical SQL query preserves identical result rows if they arise from multiple input rows. This is why a result can contain equal rows even when the original records have distinct primary keys.

Example:

```sql
SELECT customer_id
FROM orders;
```

The result includes three rows (display order is not guaranteed without `ORDER BY`):

| customer_id |
| ---: |
| 1 |
| 1 |
| 2 |

In SQL, `SELECT` defaults conceptually to `SELECT ALL` — **retaining duplicate rows in the result**. To request removing identical rows across the selected columns, use `DISTINCT`:

```sql
SELECT DISTINCT customer_id
FROM orders;
```

| customer_id |
| ---: |
| 1 |
| 2 |

Comparison table:

| Aspect | Set-based relational model | Common SQL |
| --- | --- | --- |
| Data unit | Tuple in a relation. | Row in a table or query result. |
| Fully identical tuple | Cannot appear twice in a mathematical relation. | Query results can hold identical rows; SQL tables without unique constraints can also store duplicate rows. |
| Attribute selection | Projection `π` removes duplicates by set definition. | `SELECT` keeps duplicate rows by default. |
| Deduplication | Inherent to set semantics. | `SELECT DISTINCT`, `UNION`, or appropriate operations. |
| Ordering | No intrinsic order. | Also no guaranteed order without `ORDER BY`. |
| Missing values | Pure mathematical relations lack SQL's `NULL` mechanism. | SQL has `NULL` and three-valued logic, with specific rules during deduplication. |

In everyday discussions, people often call an SQL table a "relation"; that phrasing is helpful, yet **SQL does not implement the mathematical relational model identically**. Both bag semantics and `NULL` must be kept in mind.

## 3. Sample Dataset Used Throughout the Lesson

Let us use a simple sales system with **customers**, **orders**, and **order product lines**. The statements below use common relational SQL syntax; concrete execution may need minor DBMS-specific adjustments.

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    amount      DECIMAL(12, 2) NOT NULL CHECK (amount >= 0)
);

CREATE TABLE order_items (
    order_id   INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);

INSERT INTO customers (customer_id, full_name)
VALUES (1, 'An'), (2, 'Bình'), (3, 'Chi');

INSERT INTO orders (order_id, customer_id, amount)
VALUES (101, 1, 300.00),
       (102, 1, 150.00),
       (103, 2, 90.00);

INSERT INTO order_items (order_id, product_id, quantity)
VALUES (101, 501, 2),
       (101, 502, 1),
       (102, 503, 1),
       (103, 501, 1);
```

Meaning of the data:

- Customer **An** (`customer_id = 1`) has two orders: **101** and **102**.
- Customer **Bình** (`customer_id = 2`) has one order: **103**.
- Customer **Chi** (`customer_id = 3`) has no orders yet.
- Order **101** has two product lines; orders **102** and **103** have one line each.
- The `amount` values are **order-level totals** in this example. They are not line-level amounts on `order_items`.

The `PRIMARY KEY` constraints ensure distinct `order_id` values and ensure each `(order_id, product_id)` pair appears only once in `order_items`. This does not stop `customer_id` from repeating in `orders`, because **one customer is allowed to place multiple orders**.

## 4. How Does Relational Algebra Projection Differ from Default `SELECT`?

In relational algebra, **selection** (`σ`) filters tuples by a condition, while **projection** (`π`) chooses attributes.

With the orders relation:

```text
Orders(order_id, customer_id, amount)
(101, 1, 300)
(102, 1, 150)
(103, 2,  90)

π_customer_id(Orders) = {(1), (2)}
```

By contrast, SQL:

```sql
SELECT customer_id
FROM orders
ORDER BY customer_id;
```

returns **three rows** with `customer_id` values `1, 1, 2`. This is **bag projection**: each input record produces one output row, even when they share the same value in the selected column.

To approximate set-projection semantics, use:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

The result is `1, 2`, each once.

### `DISTINCT` Compares All Selected Columns

Examine two queries:

```sql
-- Considers only customer_id when deduplicating.
SELECT DISTINCT customer_id
FROM orders;

-- Considers the entire pair (order_id, customer_id) when deduplicating.
SELECT DISTINCT order_id, customer_id
FROM orders;
```

The first query returns **two** rows. The second returns **three** rows, because `order_id` is already distinct by primary key. `DISTINCT` **does not mean "pick an arbitrary row per `customer_id`"** when extra columns are selected; it deduplicates across the **entire output tuple of values**.

If you need "one latest order per customer," that requirement must be expressed with a time criterion and a row-selection rule (such as `ROW_NUMBER()` or an appropriate query), **not by arbitrarily adding `DISTINCT`**.

## 5. Distinguishing Four Forms of "Duplicate Data"

In practice, "there is duplicate data" can refer to very different situations.

| Situation | Example | Necessarily a bug? | How to handle |
| --- | --- | --- | --- |
| **Repeated value in a non-key attribute** | Both orders `101` and `102` have `customer_id = 1`. | **No.** This is a valid one-to-many association. | Keep as is; understand relationship multiplicity. |
| **Two SQL rows matching across all stored values** | A raw import table with no key holds two `('A', 10)` rows. | Depends on meaning; usually worth checking. | Identify the entity/event key and apply constraints or proper ingestion procedures. |
| **Two records with different IDs representing the same business entity** | Two accounts with different `customer_id` values that are actually one customer. | Often a data quality issue. | Reconcile business keys, identity rules, and merge workflows; `DISTINCT` on ID cannot fix this. |
| **Two identical result rows after `SELECT`/`JOIN`** | `SELECT customer_id FROM orders` returns `1` twice. | Usually a valid query consequence. | Decide whether the task needs orders, unique customers, counts, or another aggregation. |

An SQL table **without a declared key** can store two completely identical rows. Conversely, a table with a `PRIMARY KEY` can still yield duplicates after **omitting the key column from selection**.

Example illustrating an unconstrained staging table:

```sql
CREATE TABLE import_codes (
    code VARCHAR(20)
);

INSERT INTO import_codes (code)
VALUES ('X01'), ('X01'), ('X02');

SELECT code FROM import_codes;
-- Can return: X01, X01, X02.
```

That **does not contradict relational theory**: SQL permits cases that pure set-based relational modeling does not. If business rules require each code to appear once, define an appropriate key or `UNIQUE` constraint on the target table.

## 6. How Does `JOIN` Create Row Multiplicity?

`JOIN` results can have multiple rows with the same value because relationships between tables are **one-to-many** or **many-to-many**. Consider:

```sql
SELECT c.customer_id,
       c.full_name,
       o.order_id,
       i.product_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS i
  ON i.order_id = o.order_id
ORDER BY c.customer_id, o.order_id, i.product_id;
```

Illustrative result:

| customer_id | full_name | order_id | product_id |
| ---: | --- | ---: | ---: |
| 1 | An | 101 | 501 |
| 1 | An | 101 | 502 |
| 1 | An | 102 | 503 |
| 2 | Bình | 103 | 501 |

**Order 101 appears twice** because that order has two product lines. This is the exact right answer to **"Which product lines belong to the orders?"**.

However, if you select only the customer's name:

```sql
SELECT c.full_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS i
  ON i.order_id = o.order_id
ORDER BY c.full_name;
```

then the result is **An, An, An, Bình**. The number of times An's name appears here reflects **three related product lines via `JOIN`**, not three distinct customers and not three orders.

You can picture order 101 matching **one** `orders` row with **two** `order_items` rows, so after `JOIN` it generates **two result rows**. With additional joins, multiplicity can grow further depending on matching record counts.

> If you suddenly see row counts jump after a `JOIN`, first ask: **how many rows on the right does each row on the left match?** Do not rush to slap on `DISTINCT` before knowing whether that multiplicity matches business logic.

### Wrong `JOIN` Conditions Can Multiply Data Far Worse

Accidentally omitting a join condition and creating a **Cartesian product** pairs every row on the left with every row on the right. For example, if `customers` has 3 rows and `orders` has 3 rows, an unconditioned join can produce **9 rows**, instead of 3 valid rows under the customer–order relationship.

Some valid joins still produce many rows due to N–N relationships; thus **an increasing row count does not by itself prove a query is wrong**. Compare against what one output row is supposed to represent.

## 7. How Does Multiplicity Affect `COUNT` and `SUM`?

This is a very common source of metric bugs.

### 7.1. Counting Orders After Joining with Product Lines

Suppose we need to count **the number of orders per customer**. Joining `order_items` too and counting `order_id`:

```sql
SELECT c.customer_id,
       COUNT(o.order_id) AS counted_rows
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

The result is:

| customer_id | counted_rows |
| ---: | ---: |
| 1 | 3 |
| 2 | 1 |
| 3 | 0 |

**An only has two orders**, yet the result is **3** because order 101 was counted twice due to its two product lines.

If you only want to count orders, the cleanest and clearest approach is **not joining `order_items` when unnecessary**:

```sql
SELECT c.customer_id,
       COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

The correct result is `(1, 2)`, `(2, 1)`, `(3, 0)`.

If multiple tables still must be joined and there is a reason to count distinct orders, you can use:

```sql
SELECT c.customer_id,
       COUNT(DISTINCT o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Because `order_id` identifies one order, `COUNT(DISTINCT o.order_id)` counts **distinct** order IDs. Be consciously aware of what you are counting: **number of orders**, **number of product lines**, **number of customers**, or **number of item units** are different metrics.

### 7.2. `COUNT(*)` Differs from `COUNT(column)`

With `LEFT JOIN`, customer Chi who has no orders still produces **one result row** with `NULL` in the `orders` columns.

```sql
SELECT c.customer_id,
       COUNT(*) AS rows_after_join,
       COUNT(o.order_id) AS orders_found
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

| customer_id | rows_after_join | orders_found |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 2 | 1 | 1 |
| 3 | 1 | 0 |

- `COUNT(*)` counts **rows in the group**, including rows with `NULL`.
- `COUNT(o.order_id)` counts only rows where `o.order_id` is **not `NULL`**.
- `COUNT(DISTINCT o.order_id)` counts **distinct, non-`NULL` ID values**.

Using `COUNT(*)` to count orders across a `LEFT JOIN` can mistakenly count a customer who has bought nothing as having one order.

### 7.3. `SUM` Can Multiply Monetary Amounts

With the sample data, the total value of the three orders is:

```text
300 + 150 + 90 = 540
```

The following query is **wrong for the goal of summing order-level totals**:

```sql
SELECT SUM(o.amount) AS wrong_total
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id;
```

The result is **840**, because `amount = 300` of order 101 is counted twice: `300 + 300 + 150 + 90`.

To sum **order-level** values, the right query is:

```sql
SELECT SUM(amount) AS correct_total
FROM orders;
-- 540.00
```

Do not fix the example above using `SUM(DISTINCT o.amount)`. That removes **duplicate monetary amounts**, not **duplicate orders**. If two distinct orders both happen to have a value of 300, `SUM(DISTINCT amount)` adds 300 only once and undercounts revenue.

**Principle:** Before summing, identify the **grain** — whether each row represents **one order**, **one product line**, **one payment transaction**, or another event. Aggregate at the proper grain, or aggregate before joining to a table that can multiply rows.

## 8. When to Use `DISTINCT`, `GROUP BY`, and `EXISTS`?

These three constructs can produce seemingly similar outputs in simple problems, yet they **express different intents**.

### 8.1. `DISTINCT`: When Distinct Value Tuples Are Needed

Question: **"Which customer IDs have ever placed an order?"**

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

Result: **1, 2**. This directly fits the goal of removing repeated `customer_id` values in the output.

### 8.2. `GROUP BY`: When Aggregating Statistics by Group

Question: **"How many orders and what total amount does each customer have?"**

```sql
SELECT c.customer_id,
       c.full_name,
       COUNT(o.order_id) AS order_count,
       COALESCE(SUM(o.amount), 0) AS total_amount
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

| customer_id | full_name | order_count | total_amount |
| ---: | --- | ---: | ---: |
| 1 | An | 2 | 450.00 |
| 2 | Bình | 1 | 90.00 |
| 3 | Chi | 0 | 0.00 |

`GROUP BY` creates **one group per distinct tuple of grouping values**; aggregate functions compute metrics within each group. `COALESCE` turns a `NULL` `SUM` result for customers with no orders into 0 for display purposes.

If you group by `full_name` alone, two customers sharing a name could be merged into one group. Therefore, group by the **entity identifier**, and include the name for display.

### 8.3. `EXISTS`: When You Only Need to Know Whether Related Records Exist

Question: **"Which customers have placed at least one order?"**

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **An** and **Bình**, one row per customer, because the outer query scans the `customers` table with its unique key and `EXISTS` only checks whether **at least one matching record exists**.

An alternative is `JOIN` followed by `DISTINCT`, yet `EXISTS` usually expresses "whether any exists" more directly and avoids generating intermediate row multiplicity like a normal `JOIN`. Actual performance depends on the DBMS and execution plan.

| Goal | Suitable tool | Reason |
| --- | --- | --- |
| List **distinct** value tuples | `SELECT DISTINCT` | Eliminates identical rows across selected expressions. |
| Compute counts, sums, averages **per group** | `GROUP BY` with aggregate functions | Expresses statistical aggregation, not merely deduplication. |
| Filter entities **having or lacking** related records | `EXISTS` / `NOT EXISTS` | Expresses existence conditions, avoiding row multiplication from `JOIN`. |
| Count distinct entities after a multiplying `JOIN` | `COUNT(DISTINCT key)` when appropriate | Counts by the right key of the entity being measured. |
| Display all events | Do not use `DISTINCT` indiscriminately | Repeated rows may represent genuinely distinct events. |

## 9. `UNION` and `UNION ALL`: Sets vs. Multisets in Union Operations

When combining results of two queries, operator choice determines whether duplicate records are kept.

```sql
-- List of customers from two order groups, retaining every occurrence.
SELECT customer_id
FROM orders
WHERE order_id IN (101, 102)

UNION ALL

SELECT customer_id
FROM orders
WHERE order_id = 103;
```

From the sample dataset, the multiset result is **1, 1, 2**.

Changing `UNION ALL` to `UNION`:

```sql
SELECT customer_id
FROM orders
WHERE order_id IN (101, 102)

UNION

SELECT customer_id
FROM orders
WHERE order_id = 103;
```

The result becomes only **1, 2**. By default, `UNION` removes duplicate rows in the union result; `UNION ALL` keeps every occurrence.

| Operation | Common semantics | Example meaning |
| --- | --- | --- |
| `UNION` | Union with duplicate removal; close to set union. | Unique customer list from two sources with normalized keys. |
| `UNION ALL` | Union keeping all rows; multiplicities are summed across branches. | Combining transactions/events from multiple sources when every row matters. |
| `INTERSECT` | Rows appearing in both results; usually deduplicates by default. | IDs present in both result sets. |
| `EXCEPT` | Rows in the left query absent from the right query; usually deduplicates by default. | IDs present in list A but missing from B. |

DBMSs vary in support and syntax for `INTERSECT`, `EXCEPT`, `ALL` variants, and corresponding operations. During implementation, check the **specific DBMS and version**.

**Attention:** `UNION ALL` fits when you want to keep all events, yet if the same event is ingested twice by a pipeline, duplicates must be handled using the **event ID/business key**, rather than assuming any identical-looking rows can safely be dropped.

## 10. What Is Special About `NULL`, Comparisons, and Deduplication?

In SQL, `NULL` usually represents an unknown or absent value. The expression `NULL = NULL` **does not evaluate to `TRUE`** in SQL's three-valued logic; hence `IS NULL` is used to check for missing values.

However, when `DISTINCT` or set operations deduplicate, `NULL` values in corresponding positions are **treated as not distinct** for the purpose of identifying duplicate rows. For example, if a column holds:

```text
NULL
NULL
'A'
'A'
'B'
```

then:

```sql
SELECT DISTINCT value_column
FROM example_values;
```

in a compliant SQL system can return **three rows**: one `NULL`, `'A'`, and `'B'`. This describes behavior assuming an `example_values` table as above; that table is not part of the sales schema created earlier.

Related rules:

- `GROUP BY value_column` also typically groups all `NULL` values into **the same group**.
- `COUNT(*)` counts all rows, including rows with `NULL`.
- `COUNT(value_column)` skips `NULL`.
- `COUNT(DISTINCT value_column)` counts **distinct, non-`NULL`** values.
- `UNIQUE` on a table column may handle multiple `NULL` values **differently depending on DBMS, version, and configuration**. Do not extrapolate `DISTINCT` rules to `UNIQUE` rules across all systems.

Beyond `NULL`, the criterion for "two strings are equal" can also be affected by **collation**, case sensitivity, accents/diacritics, and Unicode normalization. When counting customers by email or code, clearly define **duplicate in business terms**, rather than relying blindly on default deduplication.

## 11. Why Don't Primary Keys and `UNIQUE` Replace `DISTINCT`?

Keys and constraints protect data **on write**; `DISTINCT` governs rows **when reading results**.

`PRIMARY KEY (order_id)` in `orders` ensures no two records share the same `order_id`. Yet the query:

```sql
SELECT customer_id
FROM orders;
```

is still allowed to return two rows of `1`, because two **different orders** belong to the same customer.

Conversely, if an input table fails to enforce uniqueness on a business key, the query:

```sql
SELECT DISTINCT customer_id, full_name
FROM customers;
```

cannot reliably detect whether two different `customer_id` values belong to **the same real-world person**. `DISTINCT` examines only the selected value tuples; it knows nothing about real identity or verification rules.

Assign responsibilities as follows:

1. **`PRIMARY KEY`:** prevents duplicate **row identifiers** and disallows `NULL` in the primary key.
2. **`UNIQUE`:** restricts duplicates across **one or more attributes per DBMS rules**, suitable for business keys when properly designed.
3. **`FOREIGN KEY`:** ensures valid referential relationships; does **not** by itself limit how many child records reference one parent record.
4. **`DISTINCT`:** removes **duplicate result rows across selected expressions**.
5. **Data quality checks:** determine whether multiple records with different IDs represent the same business entity/event.

For example, if a system imports customers from multiple sources and wants to prevent the same **normalized customer code** from being stored twice, a unique constraint on the **chosen code** fits better than adding `DISTINCT` to every report. Concurrent writes must also be handled using DBMS constraints and mechanisms, because standalone "check first, then insert" logic is vulnerable to race conditions.

## 12. Does Row Order Relate to Duplicates?

**No.** Neither mathematical relations nor standard SQL results carry any guaranteed order unless explicitly specified.

Two runs of:

```sql
SELECT customer_id FROM orders;
```

may display `1, 1, 2` or another order depending on execution plan, indexes, data state, and DBMS. `DISTINCT` also does not mean the result will be **sorted**.

When ordering is needed, use:

```sql
SELECT customer_id
FROM orders
ORDER BY customer_id, order_id;
```

The order is deterministic because the `order_id` key distinguishes customer 1's two orders. When deduplicating on `customer_id` alone, you can write:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

If paginating, `ORDER BY` needs criteria that are **stable and sufficient to distinguish** rows. Sorting by a non-unique column can shift the relative positions of tied rows; in environments where data changes continuously, keyset pagination and read consistency must also be considered.

## 13. `DISTINCT` Has a Cost — And Isn't a Fix for Every Buggy Query

To deduplicate, the DBMS may need to **sort**, **hash/group**, or rely on **known indexes/uniqueness**. Therefore:

- On large tables, `DISTINCT` can consume extra CPU, memory, or temporary disk space.
- If the selected columns are already known by the DBMS to be unique, the optimizer may eliminate unnecessary deduplication.
- If a `JOIN` multiplies data millions of times due to a wrong join key, wrapping an outer `DISTINCT` may hide duplicate output yet still make the query resource-intensive.
- If `SUM`/`COUNT` already computed wrong totals due to row multiplication, putting `DISTINCT` on the final result **does not fix the sums already performed**.
- If the same event was ingested twice with different technical IDs, `DISTINCT` over full rows may fail to eliminate it.

When seeing unexpected duplicates, check in order:

1. **What does one output row represent?** A customer, order, product line, or event?
2. **What is the key of that unit?** `customer_id`, `order_id`, or `(order_id, product_id)`?
3. **Does the input table have duplicated business data?** Are appropriate unique constraints present?
4. **How much multiplicity does each `JOIN` introduce?** Are join keys complete, or is it an N–N join?
5. **Are you counting/summing at the right grain?** Are you summing order-level amounts after joining down to product-line level?
6. **Does the user want "one row per entity" or "one row per event"?** Choose `EXISTS`, `GROUP BY`, `DISTINCT`, or keep all rows accordingly.

Simple count queries can help isolate the issue:

```sql
-- How many orders are there?
SELECT COUNT(*) AS all_orders
FROM orders;

-- How many distinct customers have placed an order?
SELECT COUNT(DISTINCT customer_id) AS ordering_customers
FROM orders;

-- How many orders does each customer have?
SELECT customer_id, COUNT(*) AS orders_per_customer
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
```

Dataset results: **3 orders**, **2 ordering customers**, and order counts for customers 1 and 2 are **2** and **1**. These different numbers are all correct because they answer **three different questions**.

## 14. Practice Exercises: Predict Results Before Running

Use the exact dataset from Section 3.

### Question 1: How many rows?

```sql
SELECT customer_id
FROM orders;
```

**Answer:** 3 rows, with values `1, 1, 2` (order not guaranteed without `ORDER BY`). `SELECT` retains multiplicity by default.

### Question 2: What does adding `DISTINCT` change?

```sql
SELECT DISTINCT customer_id
FROM orders;
```

**Answer:** 2 rows remain: `1` and `2`. An's two distinct orders produce the same value under the `customer_id` projection, so they collapse into one value.

### Question 3: Why does `DISTINCT` still return three rows?

```sql
SELECT DISTINCT order_id, customer_id
FROM orders;
```

**Answer:** `order_id` is unique by PK. All three `(order_id, customer_id)` pairs differ.

### Question 4: How many orders does An have after joining product details?

```sql
SELECT COUNT(*) AS joined_rows
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.customer_id = 1;
```

**Answer:** 3 **joined result rows**, comprising two lines from order 101 and one line from order 102. An has **2 orders**, so if you need to count orders, query at the right grain or use `COUNT(DISTINCT o.order_id)`.

### Question 5: Can `SUM(DISTINCT amount)` fix order multiplication?

**Answer:** **No.** Two genuinely different orders can still share the same monetary amount. `SUM(DISTINCT amount)` removes **equal monetary amounts**, not identify orders. Compute from order-level data or aggregate to the proper level before joining.

### Question 6: Why is customer Chi counted as one row yet has zero orders?

```sql
SELECT c.customer_id,
       COUNT(*) AS matched_rows,
       COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.customer_id = 3
GROUP BY c.customer_id;
```

**Answer:** `LEFT JOIN` retains one row for Chi, with `o.order_id` set to `NULL`. Therefore `COUNT(*) = 1`, while `COUNT(o.order_id) = 0`.

### Question 7: When should `UNION ALL` be used?

**Answer:** When you want to **keep all rows** from the query branches, such as transaction events that must all be accounted for. If you want a union of **unique** value tuples, `UNION` fits better. In data pipelines, **duplicate event deliveries** must still be handled using identifiers and business rules.

---

**Key takeaway:** In relational theory, a relation is a **set of tuples**, with no identical tuples. In SQL, default `SELECT` results are typically **bags (multisets)**, keeping identical rows after projection or `JOIN`. Repetition in non-key columns can be completely valid; duplicate result rows can stem from selecting fewer columns or from relationship multiplicity. For accurate results, start from **the meaning of each row and its identifying key**, then choose `DISTINCT`, `GROUP BY`, `EXISTS`, or the appropriate aggregation method.
