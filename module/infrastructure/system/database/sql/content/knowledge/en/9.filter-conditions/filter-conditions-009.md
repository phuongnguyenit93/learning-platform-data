# Multi-Column Conditions and Row Comparisons Across Dialects

When filtering data in SQL, you do not always compare a single column against a single value. Questions like **"orders for customer 10 on April 1"**, **"pairs of customer ID and order date in an allowed list"**, or **"retrieve orders appearing after a specific position sorted by date and order ID"** all involve **multiple columns simultaneously**.

SQL lets you combine conditions using **AND**, **OR**, and **NOT**. Some database management systems also support **row comparisons** (*row-value comparisons*) to compare a tuple of values such as **(order_date, order_id)** directly against another tuple. These comparisons follow **left-to-right lexicographic ordering** when using greater-than or less-than operators; they do **not** mean every column must be greater than or less than its counterpart independently.

This lesson belongs to the **Filter Conditions** chapter of the **Database SQL** module. Examples run directly on **PostgreSQL 15 and above**, then are compared with **MySQL 8.0**, **SQLite 3.15 and above**, and **SQL Server** to highlight each dialect's limits. SQL across engines shares many concepts, yet you should never assume row-comparison syntax runs identically everywhere.

## 1. Lesson objectives

After this lesson, you can:

1. Write combined **AND/OR/NOT** conditions across multiple columns with proper parentheses.
2. Understand the difference between **individual per-column conditions** and **a pair/combination of values compared as a single row**.
3. Use equality, inequality, less-than, and greater-than operators between two row values in engines that support them.
4. Distinguish **lexicographic row comparison** from comparing each component with AND.
5. Use multi-column **IN** to test **corresponding value pairs**, avoiding unintended cross-combinations.
6. Handle **NULL** in row comparisons, especially with **NOT IN**.
7. Apply row comparisons to **keyset pagination** and composite-key filters.
8. Write equivalent expressions with **AND/OR/EXISTS** when a dialect lacks the desired row-value syntax.

## 2. Creating an independent sample dataset

The PostgreSQL hands-on sections use a **temporary table**. The mock dataset contains 12 orders, some customers with multiple orders on the same day, and some missing shipping cities. The temporary table lasts only for the current connection session.

~~~sql
CREATE TEMP TABLE multi_filter_orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL,
    order_date    DATE NOT NULL,
    status        TEXT NOT NULL,
    total_vnd     NUMERIC(12, 2) NOT NULL,
    shipping_city TEXT,
    sales_channel TEXT NOT NULL
);

INSERT INTO multi_filter_orders
    (order_id, customer_id, order_date, status,
     total_vnd, shipping_city, sales_channel)
VALUES
    (1001, 10, '2026-04-01', 'paid',      350000, 'Ha Noi',  'web'),
    (1002, 10, '2026-04-01', 'pending',   180000, 'Ha Noi',  'app'),
    (1003, 11, '2026-04-02', 'paid',      700000, 'Da Nang', 'web'),
    (1004, 12, '2026-04-02', 'cancelled', 500000, NULL,      'app'),
    (1005, 10, '2026-04-03', 'paid',      900000, 'Ha Noi',  'web'),
    (1006, 13, '2026-04-03', 'paid',      250000, 'HCM',     'app'),
    (1007, 11, '2026-04-03', 'pending',   125000, 'Da Nang', 'web'),
    (1008, 14, '2026-04-04', 'paid',      610000, NULL,      'web'),
    (1009, 13, '2026-04-04', 'paid',      740000, 'HCM',     'app'),
    (1010, 15, '2026-04-05', 'pending',   300000, 'Hue',     'app'),
    (1011, 10, '2026-04-05', 'paid',      415000, 'Ha Noi',  'app'),
    (1012, 14, '2026-04-05', 'cancelled', 100000, 'HCM',     'web');
~~~

You can view the data ordered by date and order ID:

~~~sql
SELECT order_id, customer_id, order_date, status,
       total_vnd, shipping_city, sales_channel
FROM multi_filter_orders
ORDER BY order_date, order_id;
~~~

The examples below use **ISO YYYY-MM-DD dates** and **amounts in VND**. This is learning data, not real orders.

> If you re-run the table-creation statement in the same PostgreSQL session, the table already exists. Open a new session or drop the temporary table **multi_filter_orders** explicitly before recreating it. There is no need to touch data from other lessons.

## 3. Multi-column conditions with AND, OR, and NOT

The most common way to filter across multiple columns is combining independent conditions.

### 3.1. AND: all conditions must hold

Example: find orders **for customer 10**, **paid**, **amount 300,000 VND or higher**:

~~~sql
SELECT order_id, customer_id, status, total_vnd
FROM multi_filter_orders
WHERE customer_id = 10
  AND status = 'paid'
  AND total_vnd >= 300000
ORDER BY order_id;
~~~

Matching orders are **1001, 1005, 1011**. A row is selected only when **all three** condition expressions evaluate to TRUE.

### 3.2. OR: at least one condition holds

Example: find orders shipped to **Ha Noi or HCM**:

~~~sql
SELECT order_id, shipping_city
FROM multi_filter_orders
WHERE shipping_city = 'Ha Noi'
   OR shipping_city = 'HCM'
ORDER BY order_id;
~~~

The query keeps orders whose destination is either value. It can be written more concisely as:

~~~sql
SELECT order_id, shipping_city
FROM multi_filter_orders
WHERE shipping_city IN ('Ha Noi', 'HCM')
ORDER BY order_id;
~~~

**Single-column IN** is convenient for testing multiple values of **the same column**. Later sections apply IN to **a multi-column tuple**.

### 3.3. Parentheses determine meaning

To retrieve **paid orders shipped to Ha Noi or HCM**, write:

~~~sql
SELECT order_id, status, shipping_city
FROM multi_filter_orders
WHERE status = 'paid'
  AND (shipping_city = 'Ha Noi' OR shipping_city = 'HCM')
ORDER BY order_id;
~~~

The result includes **1001, 1005, 1006, 1009, 1011**.

If you omit parentheses:

~~~sql
WHERE status = 'paid'
  AND shipping_city = 'Ha Noi'
   OR shipping_city = 'HCM'
~~~

SQL parses this using **AND before OR** precedence. Consequently, the condition also selects **1012**, a **cancelled** order with `shipping_city = 'HCM'`. This is a logic bug even though the SQL syntax is valid.

A clear reading of the requirement is:

~~~text
status = paid
      AND
(city = Ha Noi OR city = HCM)
~~~

**NOT** evaluates before AND, and OR after AND under standard precedence rules. In complex queries, use parentheses to clarify intent rather than forcing readers to memorize precedence.

### 3.4. NULL turns many expressions into UNKNOWN

Orders **1004 and 1008** have `shipping_city = NULL`. The condition:

~~~sql
WHERE shipping_city <> 'Ha Noi'
~~~

does not select those two orders because comparing with NULL produces **UNKNOWN**, while WHERE keeps only TRUE.

If the requirement is "shipped elsewhere than Ha Noi **or destination unknown**", write:

~~~sql
SELECT order_id, shipping_city
FROM multi_filter_orders
WHERE shipping_city <> 'Ha Noi'
   OR shipping_city IS NULL
ORDER BY order_id;
~~~

Multi-column conditions demand even closer attention to UNKNOWN, particularly when using **NOT**, **IN**, and row comparisons.

## 4. When should you compare a multi-value row?

Suppose customer **10** placed orders across several days. The requirement is finding the **combination (customer_id, order_date)** equal to **(10, 2026-04-01)**. We can write:

~~~sql
SELECT order_id, customer_id, order_date
FROM multi_filter_orders
WHERE customer_id = 10
  AND order_date = DATE '2026-04-01'
ORDER BY order_id;
~~~

PostgreSQL also lets you compare **two row values** directly:

~~~sql
SELECT order_id, customer_id, order_date
FROM multi_filter_orders
WHERE (customer_id, order_date) =
      (10, DATE '2026-04-01')
ORDER BY order_id;
~~~

Both queries return **1001, 1002**.

The expression **(customer_id, order_date)** is not an arithmetic expression. It is a **row value** containing two components in fixed positions. The right-hand side must also have two components of compatible data types at each position.

In PostgreSQL, you can write it explicitly with **ROW(...)**:

~~~sql
WHERE ROW(customer_id, order_date) =
      ROW(10, DATE '2026-04-01')
~~~

With **two or more components**, PostgreSQL normally allows omitting the ROW keyword. Note, however, that `(customer_id)` is merely a parenthesized scalar expression, not a two-component value; both sides of a comparison must have matching component counts.

### Row comparison and composite keys

A natural key can consist of two fields, such as **(order_id, product_id)** in an order-items table. To fetch one record by its full key:

~~~sql
-- Given table order_items(order_id, product_id, quantity):
SELECT order_id, product_id, quantity
FROM order_items
WHERE (order_id, product_id) = (1001, 102);
~~~

This illustrates reading a composite key; **order_items** was not created in the temporary dataset of section 2. On engines without row-comparison support, the equivalent condition is:

~~~sql
WHERE order_id = 1001 AND product_id = 102
~~~

**Row equality comparison** is a concise way to show that values belong together as **one combination**.

## 5. Row comparison operators: equality, inequality, and ordering

In PostgreSQL, standard row comparisons support:

| Operator | Meaning for two row values |
| --- | --- |
| **=** | Every corresponding component must be equal (with three-valued rules when NULL is present) |
| **<>** or **!=** | Two rows differ if at least one known component pair differs |
| **<**, **<=** | Compares left-to-right lexicographically |
| **>**, **>=** | Compares left-to-right lexicographically |
| **IS DISTINCT FROM** | Inequality comparison with PostgreSQL's defined NULL rules |
| **IS NOT DISTINCT FROM** | Equality comparison with PostgreSQL's defined NULL rules |

Ordering operators require each corresponding component pair to support compatible comparison. For example, compare **DATE** with **DATE** and **INTEGER** with **INTEGER**; do not casually compare a DATE column against an ambiguously formatted string.

### 5.1. Equality and inequality of whole rows

~~~sql
SELECT
    (1, 2) = (1, 2)   AS equal_rows,
    (1, 2) = (1, 3)   AS unequal_rows,
    (1, 2) <> (1, 3)  AS distinct_rows;
~~~

The results are **TRUE, FALSE, TRUE**.

Think of it as:

~~~text
(a, b) = (x, y)

  is equivalent, when all values are non-NULL, to:

(a = x) AND (b = y)
~~~

Similarly, when all values are non-NULL:

~~~text
(a, b) <> (x, y)

(a <> x) OR (b <> y)
~~~

This differs sharply from "every column must differ":

~~~sql
-- Not the same meaning as (a, b) <> (x, y):
WHERE a <> x AND b <> y
~~~

If `a` differs from `x` while `b` equals `y`, **the two rows already differ**, yet the AND condition above evaluates to FALSE.

### 5.2. Ordering comparisons evaluate left-to-right

Given two tuples **(a, b)** and **(x, y)**, SQL compares the first component first:

1. If **a < x** evaluates to TRUE, then **(a, b) < (x, y)** is TRUE, regardless of `b` and `y`.
2. If **a > x** evaluates to TRUE, the less-than result is FALSE.
3. Only if **a = x** does SQL compare **b** with **y**.
4. If deciding requires an undetermined comparison involving NULL, the result can be UNKNOWN.

Example:

~~~sql
SELECT
    (2, 1) > (1, 9999) AS first_column_decides,
    (2, 1) > (2, 0)    AS second_column_decides,
    (2, 1) > (2, 9)    AS second_column_rejects;
~~~

Results in order: **TRUE, TRUE, FALSE**.

Notably, **(2, 1) > (1, 9999) is TRUE** even though **1 > 9999 is FALSE**, because the first column **2 > 1** already decided it. Row comparison is **not** an AND of two greater-than checks.

For non-NULL value pairs:

\[
(a,b)>(x,y)\quad\Longleftrightarrow\quad
(a>x)\ \mathrm{OR}\ (a=x\ \mathrm{AND}\ b>y).
\]

Similarly:

\[
(a,b)<(x,y)\quad\Longleftrightarrow\quad
(a<x)\ \mathrm{OR}\ (a=x\ \mathrm{AND}\ b<y).
\]

This is also how you implement the equivalent in dialects without row-comparison support.

### 5.3. Comparing three or more columns

When comparing a tuple **(a, b, c)**, values are checked in order **a → b → c**, moving to the next column only when preceding columns are equal.

Example:

~~~sql
SELECT
    (1, 4, 9) < (1, 5, 0) AS result_one,
    (1, 4, 9) < (1, 4, 8) AS result_two;
~~~

Results: **TRUE** because `4 < 5` in the first pair; **FALSE** because `9 < 8` is FALSE in the second pair. There is no summing or averaging of the three components.

## 6. NULL in row comparisons

When rows contain NULL, distinguish **equality/inequality operators**, **ordering operators**, and **intentional NULL handling**.

### 6.1. Equality when NULL is present

~~~sql
SELECT
    ROW(1, NULL::INTEGER) = ROW(1, NULL::INTEGER)
        AS same_known_part,
    ROW(1, NULL::INTEGER) = ROW(2, NULL::INTEGER)
        AS different_first_part,
    ROW(1, NULL::INTEGER) <> ROW(1, 7)
        AS not_equal_unknown_part;
~~~

Results respectively:

| Expression | Result |
| --- | --- |
| (1, NULL) = (1, NULL) | **UNKNOWN** |
| (1, NULL) = (2, NULL) | **FALSE** |
| (1, NULL) <> (1, 7) | **UNKNOWN** |

Explanation:

- The first components match, while the second cannot be decided by standard equality, yielding **UNKNOWN**.
- In the second case, **1 = 2** is definitely FALSE, enough to conclude the two rows are unequal.
- In the third case, we do not know whether NULL equals 7; since the first component matches, **<>** is undetermined.

**NULL = NULL is not TRUE**; in multi-column comparisons, do not assume two rows missing the same field count as equal under **`=`**.

### 6.2. Ordering with NULL: an earlier component can decide early

~~~sql
SELECT
    ROW(1, NULL::INTEGER) < ROW(2, 0) AS decided_early,
    ROW(1, NULL::INTEGER) < ROW(1, 0) AS undecidable_later;
~~~

Results are **TRUE**, **UNKNOWN**.

In the first expression, **1 < 2** is already true, so the NULL in the second column is never needed. The second expression ties on the first component, forcing a comparison of NULL against 0, yielding UNKNOWN.

If a row comparison in **WHERE** returns UNKNOWN, that row will **not be selected**, because WHERE keeps only TRUE.

### 6.3. Null-safe row comparison when required by business logic

PostgreSQL supports **IS [NOT] DISTINCT FROM** to return TRUE/FALSE even with NULL:

~~~sql
SELECT
    ROW(NULL::TEXT, 'paid')
        IS NOT DISTINCT FROM ROW(NULL::TEXT, 'paid')
        AS same_missing_value,
    ROW(NULL::TEXT, 'paid')
        IS DISTINCT FROM ROW('Ha Noi', 'paid')
        AS different_city;
~~~

Both expressions return **TRUE**. Under this rule, two NULLs in the same position are treated as **not distinct**.

Applied to the sample table:

~~~sql
SELECT order_id, shipping_city, status
FROM multi_filter_orders
WHERE ROW(shipping_city, status)
      IS NOT DISTINCT FROM ROW(NULL::TEXT, 'paid')
ORDER BY order_id;
~~~

The result is **1008**: missing `shipping_city` and `status = 'paid'`. A more explicit and portable way to write this is:

~~~sql
WHERE shipping_city IS NULL AND status = 'paid'
~~~

Treating two NULLs as matching must come from **business meaning**. Two customers both missing an address does not prove they live in the same city.

## 7. Multi-column IN: preserving exact corresponding pairs

This is one of the most important uses of row-value comparison. Suppose you need orders matching **either of two pairs**:

- **(customer_id = 10, order_date = 2026-04-01)**.
- **(customer_id = 13, order_date = 2026-04-03)**.

Written as paired conditions:

~~~sql
SELECT order_id, customer_id, order_date
FROM multi_filter_orders
WHERE (customer_id = 10 AND order_date = DATE '2026-04-01')
   OR (customer_id = 13 AND order_date = DATE '2026-04-03')
ORDER BY order_id;
~~~

Result: **1001, 1002, 1006**.

In PostgreSQL, you can express this directly with **IN on value pairs**:

~~~sql
SELECT order_id, customer_id, order_date
FROM multi_filter_orders
WHERE (customer_id, order_date) IN (
    (10, DATE '2026-04-01'),
    (13, DATE '2026-04-03')
)
ORDER BY order_id;
~~~

The result is identical: **1001, 1002, 1006**. Each row on the right is an **allowed combination**; SQL does not mix components across pairs.

### Mistake: using two independent IN clauses

~~~sql
SELECT order_id, customer_id, order_date
FROM multi_filter_orders
WHERE customer_id IN (10, 13)
  AND order_date IN (DATE '2026-04-01', DATE '2026-04-03')
ORDER BY order_id;
~~~

This query returns **1001, 1002, 1005, 1006**. Order **1005** slips in because `customer_id = 10` and `order_date = 2026-04-03`, even though **the pair (10, 2026-04-03)** was not requested.

| Syntax | Allowed combinations |
| --- | --- |
| **(a, b) IN ((x1, y1), (x2, y2))** | Only the two pairs **(x1, y1)** and **(x2, y2)** |
| **a IN (x1, x2) AND b IN (y1, y2)** | Can allow all four combinations **(x1,y1), (x1,y2), (x2,y1), (x2,y2)** |

When a multi-column list represents **paired relationships**, two separate IN clauses are usually semantically wrong.

### IN with a subquery

The pair list does not have to be hardcoded in the SQL statement. It can come from a table or subquery:

~~~sql
WITH allowed_pairs(customer_id, order_date) AS (
    VALUES
        (10, DATE '2026-04-01'),
        (13, DATE '2026-04-03')
)
SELECT o.order_id, o.customer_id, o.order_date
FROM multi_filter_orders AS o
WHERE (o.customer_id, o.order_date) IN (
    SELECT p.customer_id, p.order_date
    FROM allowed_pairs AS p
)
ORDER BY o.order_id;
~~~

This is a clean way to filter by **composite keys** or **paired conditions** stored in another source, provided column types and order match on both sides.

## 8. Multi-column NOT IN and the NULL trap

**NOT IN** negates the membership check. Yet if a compared tuple contains NULL, the result can be UNKNOWN, causing WHERE to drop the row.

~~~sql
SELECT
    ROW(10, 'Ha Noi') NOT IN (
        ROW(10, NULL::TEXT)
    ) AS not_in_unknown,
    ROW(11, 'Da Nang') NOT IN (
        ROW(10, NULL::TEXT)
    ) AS not_in_decided;
~~~

In PostgreSQL, the first expression is **UNKNOWN**, because `customer_id` matches while `'Ha Noi' = NULL` is undetermined. The second expression is **TRUE**, because **11 differs from 10**, proving it does not match the right-hand row.

This means **a NULL inside a tuple does not automatically make every NOT IN result UNKNOWN**; the outcome depends on each row pair. Nevertheless, it makes NOT IN harder to predict when data can be missing.

To check **no matching pair exists** in another dataset, **NOT EXISTS** usually expresses the intent clearly:

~~~sql
WITH blocked_pairs(customer_id, shipping_city) AS (
    VALUES
        (10, 'Ha Noi'::TEXT),
        (14, NULL::TEXT)
)
SELECT o.order_id, o.customer_id, o.shipping_city
FROM multi_filter_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_pairs AS b
    WHERE o.customer_id = b.customer_id
      AND o.shipping_city = b.shipping_city
)
ORDER BY o.order_id;
~~~

Note: ordinary equality **does not treat NULL = NULL as TRUE**. Therefore, the query above **does not exclude** order 1008 with `(14, NULL)`, even though `(14, NULL)` is in the blocklist. If the business wants two NULLs to match, change the condition inside NOT EXISTS to:

~~~sql
WHERE o.customer_id IS NOT DISTINCT FROM b.customer_id
  AND o.shipping_city IS NOT DISTINCT FROM b.shipping_city
~~~

Then orders with **(10, 'Ha Noi')** and **(14, NULL)** are both excluded.

**Takeaway:** agree upfront on **whether NULL counts as part of a composite key value**, then choose **=**, **IS NOT DISTINCT FROM**, or an explicit IS NULL condition.

## 9. Row comparisons with `<`, `<=`, `>`, `>=` in filters

Suppose orders are sorted by:

~~~sql
ORDER BY order_date ASC, order_id ASC
~~~

The requirement is to retrieve orders **appearing after** the pair **(2026-04-03, 1006)** in this sort order.

### 9.1. Writing with AND/OR

~~~sql
SELECT order_id, order_date
FROM multi_filter_orders
WHERE order_date > DATE '2026-04-03'
   OR (
       order_date = DATE '2026-04-03'
       AND order_id > 1006
   )
ORDER BY order_date, order_id;
~~~

The condition covers two cases: a later date, or the same date with a higher order ID.

### 9.2. Writing with row comparison

~~~sql
SELECT order_id, order_date
FROM multi_filter_orders
WHERE (order_date, order_id) >
      (DATE '2026-04-03', 1006)
ORDER BY order_date, order_id;
~~~

Both queries return **1007, 1008, 1009, 1010, 1011, 1012**. Left-to-right comparison matches **ORDER BY order_date ASC, order_id ASC**.

Do not write:

~~~sql
-- Wrong meaning: requires both columns to be strictly greater.
WHERE order_date > DATE '2026-04-03'
  AND order_id > 1006
~~~

This AND condition is **too strict**. In other datasets, an order on a later date with a smaller `order_id` would be dropped even though it belongs later in date order.

Likewise, this condition:

~~~sql
-- Wrong meaning: two independent conditions can include rows before the cursor.
WHERE order_date > DATE '2026-04-03'
   OR order_id > 1006
~~~

is **too broad**: it can return an order from an earlier date if its `order_id` happens to be larger, because it forgot to restrict the second branch to **the same date**.

### 9.3. Row-value ranges

PostgreSQL can express a range in row order using **>=** and **<=**:

~~~sql
SELECT order_id, order_date
FROM multi_filter_orders
WHERE (order_date, order_id) >=
      (DATE '2026-04-02', 1003)
  AND (order_date, order_id) <=
      (DATE '2026-04-04', 1009)
ORDER BY order_date, order_id;
~~~

This selects a **contiguous slice in tuple order**, inclusive of both ends: **1003 through 1009** in the sample data.

In supporting engines and versions, a row-value range can also use **BETWEEN**:

~~~sql
WHERE (order_date, order_id) BETWEEN
      (DATE '2026-04-02', 1003)
  AND (DATE '2026-04-04', 1009)
~~~

This does **not** mean each column independently sits within two separate column ranges; it is still a **lexicographic interval** over the pair. When high portability is required, writing `>=` and `<=` with two row comparisons, or expanding to AND/OR, makes engine support easier to verify.

## 10. Keyset pagination using `(date, order_id)`

When results span multiple pages, applications typically use **OFFSET/LIMIT** or **keyset pagination**. Keyset pagination relies on the last fetched position, identified by one or more sort columns.

### 10.1. Why can filtering by date alone miss records?

Multiple orders share the same **order_date**. If the previous page ended at:

~~~text
order_date = 2026-04-03
order_id   = 1006
~~~

and the next page uses:

~~~sql
WHERE order_date > DATE '2026-04-03'
~~~

then order **1007**, still on April 3 yet after 1006, will **be skipped**.

### 10.2. Define a deterministic sort order, then use row comparison

~~~sql
-- Next page after the pair (2026-04-03, 1006).
SELECT order_id, order_date, customer_id, total_vnd
FROM multi_filter_orders
WHERE (order_date, order_id) >
      (DATE '2026-04-03', 1006)
ORDER BY order_date ASC, order_id ASC
LIMIT 4;
~~~

The result is **1007, 1008, 1009, 1010**. The pair **(order_date, order_id)** defines a total order because `order_id` is unique; when multiple orders share a date, the second column breaks ties.

On the next request, use **(2026-04-05, 1010)** as the cursor:

~~~sql
SELECT order_id, order_date
FROM multi_filter_orders
WHERE (order_date, order_id) >
      (DATE '2026-04-05', 1010)
ORDER BY order_date ASC, order_id ASC
LIMIT 4;
~~~

Now the result is **1011, 1012**.

### 10.3. When sorting descending

When ORDER BY sorts both columns **DESC**:

~~~sql
ORDER BY order_date DESC, order_id DESC
~~~

the next page in descending order uses **`<`** relative to the last pair:

~~~sql
WHERE (order_date, order_id) <
      (DATE '2026-04-03', 1006)
~~~

This corresponds to stepping **further down** the descending list.

### 10.4. When ORDER BY mixes ASC and DESC

With:

~~~sql
ORDER BY order_date DESC, order_id ASC
~~~

you cannot simply substitute a single **`<`** or **`>`** on `(order_date, order_id)`, because the two columns sort in **opposite directions**.

If the last position is `(2026-04-03, 1006)`, the next-page condition must be:

~~~sql
WHERE order_date < DATE '2026-04-03'
   OR (
       order_date = DATE '2026-04-03'
       AND order_id > 1006
   )
~~~

The date descends so **earlier dates** follow; within the same date, order ID ascends so **larger IDs** follow.

### 10.5. When sort columns can be NULL

Row comparisons with NULL can yield UNKNOWN. Meanwhile, **ORDER BY** places NULL first or last according to DBMS rules (PostgreSQL provides **NULLS FIRST/NULLS LAST**).

If you use a nullable column as part of a pagination key, define **where NULL sits in the sort order** and write a filter matching that rule; ordinary row comparison does not automatically cover positions containing NULL.

Keyset pagination is also affected by inserts, deletes, or updates between page requests. It avoids the common bugs and cost of large OFFSETs, yet does not create an **immutable snapshot** across separate queries. If the application requires a fixed result set, use an appropriate transaction/snapshot mechanism.

## 11. Combining row comparisons with multi-column JOINs

Beyond WHERE, a JOIN condition may also require **multiple columns to define a match**. Suppose a configuration table holds pairs **(shipping_city, sales_channel)**.

~~~sql
WITH channel_rules(shipping_city, sales_channel, service_level) AS (
    VALUES
        ('Ha Noi'::TEXT, 'web'::TEXT, 'priority'::TEXT),
        ('HCM'::TEXT, 'app'::TEXT, 'standard'::TEXT),
        ('Da Nang'::TEXT, 'web'::TEXT, 'economy'::TEXT)
)
SELECT
    o.order_id,
    o.shipping_city,
    o.sales_channel,
    r.service_level
FROM multi_filter_orders AS o
JOIN channel_rules AS r
    ON o.shipping_city = r.shipping_city
   AND o.sales_channel = r.sales_channel
ORDER BY o.order_id;
~~~

Here the JOIN condition has **two equality checks combined with AND**. In PostgreSQL, this can be written concisely as:

~~~sql
ON (o.shipping_city, o.sales_channel) =
   (r.shipping_city, r.sales_channel)
~~~

For non-NULL columns, both express the same matching rule. **Joining solely on `shipping_city`** could match a city with multiple channels to the wrong channel's config, producing incorrect or duplicated rows.

If a composite join key column can be NULL, ordinary equality does not treat `NULL = NULL` as TRUE. When business rules state "two NULL values count as matching the same key" in PostgreSQL, consider **IS NOT DISTINCT FROM** per column:

~~~sql
ON o.shipping_city IS NOT DISTINCT FROM r.shipping_city
AND o.sales_channel IS NOT DISTINCT FROM r.sales_channel
~~~

Treating two NULLs as matching must be an explicit specification; never do it merely to increase JOIN row counts.

## 12. Composite indexes and multi-column filter performance

When frequently filtering or sorting by **(order_date, order_id)**, a composite B-tree index can help:

~~~sql
CREATE INDEX idx_multi_filter_orders_date_id
    ON multi_filter_orders (order_date, order_id);
~~~

The query:

~~~sql
SELECT order_id, order_date
FROM multi_filter_orders
WHERE (order_date, order_id) >
      (DATE '2026-04-03', 1006)
ORDER BY order_date, order_id
LIMIT 4;
~~~

aligns with the **key order** of the index. On large tables, the engine can use the index to scan the range in order; on a 12-row table, a simple table scan can be cheaper.

### 12.1. Column order inside an index matters

The index:

~~~sql
CREATE INDEX idx_multi_filter_orders_customer_date
    ON multi_filter_orders (customer_id, order_date);
~~~

differs from:

~~~sql
CREATE INDEX idx_multi_filter_orders_date_customer
    ON multi_filter_orders (order_date, customer_id);
~~~

Lookups filtering by **customer_id and then a date range** can benefit from an index starting with `customer_id`. Queries filtering mainly by a date range across all customers fit an index starting with `order_date`. This is the **leading-column rule of composite indexes**.

Never conclude "writing a row comparison is always faster than AND/OR." Each engine's optimizer differs; actual efficiency depends on **index type, selectivity, statistics, operators, data types, and query structure**.

### 12.2. Avoid unnecessary column transformations

If an index stores `order_date` directly, the condition:

~~~sql
WHERE order_date >= DATE '2026-04-03'
~~~

is generally easier for the index to optimize than a computed expression over the column:

~~~sql
WHERE TO_CHAR(order_date, 'YYYY-MM-DD') >= '2026-04-03'
~~~

The second condition converts DATE to text and can prevent the engine from using a standard index on `order_date` effectively. When a fixed transformation is genuinely needed, consider an **expression index** where supported, though prefer comparing against the **native data type** whenever appropriate.

For critical queries, inspect **EXPLAIN** or the DBMS's execution plan tool to observe index choices. Valid syntax alone never proves one form runs faster than another.

## 13. Differences across SQL dialects

The concept of "multi-column conditions" is universally supported via AND/OR. However, writing **(a, b) = (x, y)** or **(a, b) > (x, y)** depends on the DBMS.

| DBMS | Row-value equality & ordering | Multi-column IN | Usage notes |
| --- | --- | --- | --- |
| **PostgreSQL 15+** | Yes, with compatible operators and types | Yes, including tuple lists and subqueries | Supports `ROW(...)`, `IS [NOT] DISTINCT FROM`; B-tree row comparison |
| **MySQL 8.0** | Yes, with row constructors and compatible operators | Yes | Has expression limits and index-optimization differences; inspect execution plan |
| **SQLite 3.15+** | Yes, row values with supported comparisons | Yes, but right-hand side of row-value IN must be a subquery | Can use `SELECT` from `VALUES`/CTE to supply pair lists |
| **SQL Server** | Does not support general tuple comparison syntax in WHERE like PostgreSQL | Does not support corresponding tuple IN syntax | Use `AND/OR`, `JOIN`, or `EXISTS` on individual columns |

Engines can also differ on **collation** rules, implicit casting, and NULL handling in edge cases. When porting code across engines, check the **exact version**, not just the product name.

### 13.1. PostgreSQL: direct tuple syntax

~~~sql
SELECT order_id
FROM multi_filter_orders
WHERE (customer_id, order_date) IN (
    (10, DATE '2026-04-01'),
    (13, DATE '2026-04-03')
)
ORDER BY order_id;
~~~

With ordering operators:

~~~sql
SELECT order_id, order_date
FROM multi_filter_orders
WHERE (order_date, order_id) >
      (DATE '2026-04-03', 1006)
ORDER BY order_date, order_id;
~~~

These are the core patterns used throughout the lesson. PostgreSQL also supports **ROW(...)** when you want an explicit row constructor.

### 13.2. MySQL 8.0: row constructors and optimization notes

The examples below target an equivalent MySQL table (not the PostgreSQL temporary table):

~~~sql
SELECT order_id, customer_id, order_date
FROM orders
WHERE (customer_id, order_date) IN (
    (10, '2026-04-01'),
    (13, '2026-04-03')
)
ORDER BY order_id;
~~~

Ordering comparisons can also use row constructors:

~~~sql
SELECT order_id, order_date
FROM orders
WHERE (order_date, order_id) > ('2026-04-03', 1006)
ORDER BY order_date, order_id
LIMIT 4;
~~~

MySQL supports row-comparison syntax, yet how the optimizer uses **composite indexes** can differ from conditions expanded into OR/AND. If a production query runs slowly, check **EXPLAIN** and test the expanded equivalent before deciding which form to keep.

### 13.3. SQLite 3.15+: row-value comparisons, IN requires a subquery

SQLite added row-value comparisons in version **3.15.0**. However, **row-value IN** requires the right-hand side to be a **subquery**. You can use a CTE with VALUES:

~~~sql
WITH allowed(customer_id, order_date) AS (
    VALUES
        (10, '2026-04-01'),
        (13, '2026-04-03')
)
SELECT order_id
FROM orders
WHERE (customer_id, order_date) IN (
    SELECT customer_id, order_date
    FROM allowed
)
ORDER BY order_id;
~~~

This SQLite example assumes `order_date` is stored in a consistent ISO date format. SQLite has no dedicated `DATE` storage class like PostgreSQL; if storing integers or another temporal representation, keep storage and comparison consistent.

A similar ordering comparison example:

~~~sql
SELECT order_id, order_date
FROM orders
WHERE (order_date, order_id) > ('2026-04-03', 1006)
ORDER BY order_date, order_id
LIMIT 4;
~~~

String-based date filtering here relies on **all values following ISO YYYY-MM-DD**. Mixing `'03/04/2026'` with `'2026-04-03'` causes lexicographical order to diverge from chronological order.

### 13.4. SQL Server: use AND/OR or EXISTS

SQL Server does not directly support syntax like:

~~~sql
-- Illustrative syntax INVALID in SQL Server:
WHERE (order_date, order_id) > ('2026-04-03', 1006)
~~~

Replace it with explicit logic:

~~~sql
SELECT TOP (4) order_id, order_date
FROM dbo.orders
WHERE order_date > CONVERT(date, '2026-04-03')
   OR (
       order_date = CONVERT(date, '2026-04-03')
       AND order_id > 1006
   )
ORDER BY order_date ASC, order_id ASC;
~~~

To check a list of pairs:

~~~sql
SELECT o.order_id, o.customer_id, o.order_date
FROM dbo.orders AS o
WHERE EXISTS (
    SELECT 1
    FROM (
        VALUES
            (10, CONVERT(date, '2026-04-01')),
            (13, CONVERT(date, '2026-04-03'))
    ) AS p(customer_id, order_date)
    WHERE p.customer_id = o.customer_id
      AND p.order_date = o.order_date
)
ORDER BY o.order_id;
~~~

**VALUES** builds an inline table in FROM; **EXISTS** checks whether a pair matches the entire composite key. This is readable and preserves the exact pairing of **customer_id with order_date**.

### 13.5. More portable SQL forms

If an application must run across multiple dialects, equality filters can be written:

~~~sql
WHERE a = x AND b = y
~~~

A list of pairs can be written:

~~~sql
WHERE (a = x1 AND b = y1)
   OR (a = x2 AND b = y2)
~~~

Ascending lexicographical comparison can be written:

~~~sql
WHERE a > x OR (a = x AND b > y)
~~~

These are widely supported logical expressions, though you must still check **NULL**, **data types**, **collation**, and **date functions** per engine. When the pair list is long, use a temporary table, reference table, or **EXISTS/JOIN** rather than chaining huge numbers of OR clauses in SQL text.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using two independent **IN** clauses to match pairs | Accidentally accepts cross-combinations | Use tuple IN or OR between paired AND clauses |
| Reading **(a,b) > (x,y)** as **a>x AND b>y** | Row comparison evaluates left-to-right | Use **a>x OR (a=x AND b>y)** |
| Joining on only one column of a composite key | Matches wrong rows or multiplies rows | Join on all relevant key columns |
| Using **= NULL** to find empty columns | Comparison yields UNKNOWN | Use **IS NULL** |
| Using **NOT IN** on pairs containing NULL without clear rules | Can produce UNKNOWN and drop rows unexpectedly | Consider NOT EXISTS and proper NULL comparison |
| Using row comparison for pagination with a different ORDER BY column order | Filter no longer matches display order | Match column order and direction, or expand explicitly |
| Using **`>`** for mixed ASC/DESC ORDER BY | Comparison direction differs per column | Write explicit per-column OR/AND |
| Paginating on a non-unique sort column | Rows tying on the sort key can be skipped | Add a unique identifier column as a tie-breaker |
| Assuming **NULLS FIRST/LAST** is handled automatically in row comparison | Comparisons with NULL can yield UNKNOWN | Design explicit filtering for NULL |
| Copying PostgreSQL tuple syntax straight to SQL Server | Syntax is not supported there | Use AND/OR or EXISTS |
| Assuming tuple predicates always pick the most optimal index | Optimization varies by engine, version, and data | Check EXPLAIN and design indexes for actual predicates |
| Comparing dates stored in mixed string formats | String order does not reflect chronological order | Use DATE type or uniform ISO format |

## 15. Practice exercises

Using **multi_filter_orders** in PostgreSQL from section 2, write and explain the results for each task:

1. Retrieve all **paid** orders with **total_vnd >= 500000**, sorted by `total_vnd` descending.
2. Retrieve orders with `shipping_city` in **Ha Noi or HCM** and `status = 'paid'`. Try removing parentheses around OR and observe the difference.
3. Use **(customer_id, order_date) = (...)** to retrieve orders for customer 10 on 2026-04-01. Rewrite using two AND conditions.
4. Use tuple IN to select exactly the two pairs **(10, 2026-04-01)** and **(13, 2026-04-03)**. Which `order_id` values appear?
5. Replace tuple IN in exercise 4 with two independent IN clauses. Why does order **1005** appear?
6. Predict the results of **(2,1)>(1,9999)** and **(2,1)>(2,9)**, then run SELECT to verify.
7. Write a filter selecting orders appearing **after (2026-04-03, 1006)** under **order_date ASC, order_id ASC** in two ways: row comparison and AND/OR.
8. Use `LIMIT 4` to fetch the page after **(2026-04-03, 1006)**. Continue using the last pair of that page and explain why 1007 is not skipped.
9. Write the next-page condition for **order_date DESC, order_id ASC** and explain why a single `>` or `<` on the pair cannot be used directly.
10. Find orders where **shipping_city is missing** and `status = 'paid'`. Compare the results of `IS NULL` + AND versus `IS NOT DISTINCT FROM` on a tuple.
11. Create a CTE holding allowed **(shipping_city, sales_channel)** pairs; use EXISTS or JOIN to filter orders matching both columns.
12. Test **ROW(1,NULL) = ROW(1,NULL)**, **ROW(1,NULL) = ROW(2,NULL)**, and **ROW(1,NULL) < ROW(2,0)**. Explain each TRUE/FALSE/UNKNOWN result.
13. Write a query selecting orders **not in a pair list** containing a NULL value. Use NOT EXISTS and state clearly whether NULL should match NULL.
14. Create the composite index **(order_date, order_id)** and write a matching keyset query. Explain why the index helps on large tables even though it may not be used on the tiny temporary table.
15. Port one tuple IN query and one tuple `>` query from PostgreSQL to **SQL Server** using EXISTS and AND/OR.
16. For SQLite 3.15+, write a paired **IN** check via a subquery reading from a **VALUES** CTE.

### Self-check questions

**Question 1:** Are these two expressions equivalent?

~~~sql
(a, b) > (x, y)
a > x AND b > y
~~~

**Answer:** **No.** The first compares left-to-right. For non-NULL values, the equivalent is **a > x OR (a = x AND b > y)**.

**Question 2:** If you want exactly the two pairs `(10, date A)` and `(13, date B)`, can you write `customer_id IN (10,13) AND order_date IN (A,B)`?

**Answer:** **No**, because it can also select `(10, date B)` and `(13, date A)`. You must match **full pairs**.

**Question 3:** For **ROW(1,NULL) = ROW(2,NULL)**, is the result UNKNOWN?

**Answer:** **No.** The first components differ for certain, so row equality evaluates to **FALSE**.

**Question 4:** Why can paginating with `order_date > last_date` drop orders?

**Answer:** Multiple orders can share the same date; orders on the last date with larger order IDs belong on the next page. Include **order_id** as a tie-breaker column.

**Question 5:** Can **WHERE (a,b) = (x,y)** be used verbatim on SQL Server?

**Answer:** **No** for general tuple comparisons in SQL Server. Use **a=x AND b=y** or EXISTS/JOIN on the corresponding columns.

**Question 6:** Does a pair containing NULL in NOT IN always drop every row?

**Answer:** **Not every row**, yet it can make the condition UNKNOWN whenever the non-NULL components are not enough to prove inequality. Always inspect NULL semantics for each comparison.

## 16. Core takeaways

**Multi-column conditions** can be written with **AND/OR** or with **row comparisons** where the dialect supports them. Row equality checks corresponding components; **ordering comparisons evaluate left-to-right**, matching multi-column sorting. With **IN**, tuples preserve exact **related value pairs** and avoid cross-combinations that two independent IN clauses can introduce.

**NULL** can turn equality, inequality, or ordering results into UNKNOWN. For pairs containing NULL, define matching policy explicitly and consider **IS [NOT] DISTINCT FROM** or **EXISTS/NOT EXISTS**. In pagination, row-comparison filters must align exactly with **ORDER BY order** and include a deterministic tie-breaker column.

Finally, **PostgreSQL, MySQL, SQLite, and SQL Server do not share identical tuple syntax**. Even when an expression works cleanly on one engine, always verify syntax support, data types, and execution plans before deploying it on another.
