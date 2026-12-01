# Equality, Inequality, and Ordering Comparison Operators

In SQL, most data questions start with a condition: "which orders have been paid?", "which products have a price of **at least** 150,000 VND?", "which employees joined **before** February 1?", or "which records have a status **different from** `CANCELLED`?". Those conditions are expressed using **comparison operators**.

The basic group of operators includes **equal (`=`), not equal (`<>`), less than (`<`), less than or equal (`<=`), greater than (`>`), and greater than or equal (`>=`)**. They commonly appear in `WHERE` to filter rows, in `JOIN ... ON` to match data, in `HAVING` to filter groups, and in other conditional expressions. To use them correctly, you must pay attention to **data types**, **boundary values**, **`NULL`**, and how multiple conditions are combined.

This lesson uses a simple sample data table, SQL queries that can run on PostgreSQL, and explanations of differences to keep in mind on other database management systems.

## 1. Concept: comparison conditions and logical results

A comparison expression typically has the form:

```sql
value_or_column OPERATOR other_value_or_column
```

For example:

```sql
price = 180000
stock_qty > 0
listed_on < DATE '2025-02-01'
category <> 'BOOK'
```

Each expression returns a logical result. With two known values, the usual result is **`TRUE`** or **`FALSE`**. If either side is **`NULL`**, a standard comparison can return **`UNKNOWN`**. `WHERE` keeps only rows where the entire condition evaluates to `TRUE`.

### Basic operators

| SQL Operator | Meaning | Example | Result with known values |
|---|---|---|---|
| `=` | Equal | `10 = 10` | `TRUE` |
| `<>` | Not equal | `10 <> 12` | `TRUE` |
| `<` | Less than | `10 < 12` | `TRUE` |
| `<=` | Less than or equal | `10 <= 10` | `TRUE` |
| `>` | Greater than | `12 > 10` | `TRUE` |
| `>=` | Greater than or equal | `10 >= 10` | `TRUE` |

**`=` is the equality comparison operator in SQL**, not an assignment operator in regular `SELECT` queries. Java developers should distinguish: Java uses `==` to compare primitive values, whereas SQL uses **`=`**. The standard SQL inequality operator is **`<>`**; PostgreSQL, MySQL, and several other systems also support **`!=`** as an extension, but `<>` is more portable across DBMSs.

**Ordering operators (`<`, `<=`, `>`, `>=`)** compare the greater/lesser relationship between values. For numbers, the meaning is quite intuitive; for dates and times, it means before/after; for strings, ordering can depend on character collation rules (*collation*).

## 2. Creating a sample dataset for practice

To keep all example results consistent, let's create a small products table in a **dedicated learning database**. Run once:

```sql
CREATE TABLE shop_items (
    item_id INTEGER PRIMARY KEY,
    sku VARCHAR(30) NOT NULL UNIQUE,
    item_name VARCHAR(100) NOT NULL,
    category VARCHAR(20) NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    stock_qty INTEGER NOT NULL,
    listed_on DATE NOT NULL,
    rating NUMERIC(3, 1)
);

INSERT INTO shop_items
    (item_id, sku, item_name, category, price, stock_qty, listed_on, rating)
VALUES
    (1, 'BOOK-SQL',  'SQL Basics',        'BOOK',       120000.00, 12, DATE '2025-01-10', 4.5),
    (2, 'BOOK-JAVA', 'Java Fundamentals', 'BOOK',       180000.00,  0, DATE '2025-01-15', 4.8),
    (3, 'MOUSE-01',  'Optical Mouse',     'DEVICE',     150000.00,  7, DATE '2025-02-01', 4.0),
    (4, 'KEY-01',    'Keyboard',          'DEVICE',     350000.00,  3, DATE '2025-02-10', NULL),
    (5, 'NOTE-01',   'Notebook',          'STATIONERY',  25000.00, 50, DATE '2025-02-12', 4.2),
    (6, 'PEN-01',    'Pen',               'STATIONERY',  10000.00,  0, DATE '2025-03-01', NULL),
    (7, 'BOOK-DB',   'DB Design',         'BOOK',       180000.00,  5, DATE '2025-03-04', 4.6);
```

Query the data:

```sql
SELECT item_id, category, price, stock_qty, listed_on, rating
FROM shop_items
ORDER BY item_id;
```

| item_id | category | price | stock_qty | listed_on | rating |
|---:|---|---:|---:|---|---:|
| 1 | BOOK | 120000.00 | 12 | 2025-01-10 | 4.5 |
| 2 | BOOK | 180000.00 | 0 | 2025-01-15 | 4.8 |
| 3 | DEVICE | 150000.00 | 7 | 2025-02-01 | 4.0 |
| 4 | DEVICE | 350000.00 | 3 | 2025-02-10 | `NULL` |
| 5 | STATIONERY | 25000.00 | 50 | 2025-02-12 | 4.2 |
| 6 | STATIONERY | 10000.00 | 0 | 2025-03-01 | `NULL` |
| 7 | BOOK | 180000.00 | 5 | 2025-03-04 | 4.6 |

From here on, the example results assume the table keeps the **original 7 rows**. Conditions using strings will rely on the fixed uppercase category codes (`BOOK`, `DEVICE`, `STATIONERY`), avoiding dependence on accent and case collation differences in product names.

## 3. Equality comparison: `=`

The `=` operator selects values **equal to** another value. For example, finding products whose price is exactly 180,000 VND:

```sql
SELECT item_id, item_name, price
FROM shop_items
WHERE price = 180000
ORDER BY item_id;
```

| item_id | item_name | price |
|---:|---|---:|
| 2 | Java Fundamentals | 180000.00 |
| 7 | DB Design | 180000.00 |

Both products with the same price are returned. `WHERE price = 180000` does not mean "only take the first product". A relational query returns **all** rows that satisfy the condition, unless another limit is applied.

Comparing text values:

```sql
SELECT item_id, item_name, category
FROM shop_items
WHERE category = 'BOOK'
ORDER BY item_id;
```

The result includes **1, 2, 7**. The value `'BOOK'` must be enclosed in single quotes because it is a **character string**. If you write `WHERE category = BOOK` without quotes, the DBMS may interpret `BOOK` as a column name/identifier and report an error.

### 3.1. Comparing two columns

The two sides of `=` do not have to be a "column name" and a "constant"; they can be two columns:

```sql
-- Example condition structure when two numeric columns already exist:
WHERE paid_amount = expected_amount
```

In a `JOIN`, an equality condition typically links a foreign key with a primary key:

```sql
-- Illustrated on two hypothetical tables orders and customers:
SELECT o.order_id, c.full_name
FROM orders AS o
JOIN customers AS c
    ON o.customer_id = c.customer_id;
```

The join example is for identifying where the operator is used, **not to run directly on the `shop_items` table**, because the current practice dataset only creates that table.

### 3.2. String comparison and case sensitivity

Comparing `category = 'BOOK'` is different from "the product name contains the word `book`". **Equality comparison** evaluates the full value according to the type's comparison rules and collation; **string pattern matching** is a different task, typically using `LIKE` or specialized text search features.

For strings, uppercase/lowercase, Vietnamese diacritics, whitespace, and sorting rules **can** affect the result depending on the DBMS, collation, and column type. Never assume all databases treat `'book'` and `'BOOK'` identically. For business identifier codes such as `category`, you should standardize stored values from the start.

## 4. Inequality comparison: `<>`

The `<>` operator represents "not equal to". For example, finding products **not in the BOOK category**:

```sql
SELECT item_id, category
FROM shop_items
WHERE category <> 'BOOK'
ORDER BY item_id;
```

The result is **3, 4, 5, 6**. Every row's category has an explicit value (the `category` column is `NOT NULL`), so the comparison returns `TRUE` or `FALSE`.

Find products whose price is **not** 180,000:

```sql
SELECT item_id, price
FROM shop_items
WHERE price <> 180000
ORDER BY item_id;
```

The result includes **1, 3, 4, 5, 6**. Products 2 and 7 are excluded because their price equals 180,000.

Writing `price != 180000` is also accepted by PostgreSQL, but in SQL learning materials you should prefer **`<>`** per standard notation. Do not confuse `<>` with `NOT IN` or `NOT LIKE`: those latter operators are for checking value sets or string patterns.

### 4.1. `<>` does not mean "including NULL"

This is one of the most common mistakes. The `rating` column for products 4 and 6 is `NULL` (not yet rated). Consider:

```sql
SELECT item_id, rating
FROM shop_items
WHERE rating <> 4.5
ORDER BY item_id;
```

Result: **2, 3, 5, 7**. Product 1 is excluded because its rating equals 4.5. Products **4 and 6 also do not appear**, because `NULL <> 4.5` evaluates to **`UNKNOWN`**, not `TRUE`.

If the intent is "does not have a rating of 4.5, including unrated items", you must state it explicitly:

```sql
SELECT item_id, rating
FROM shop_items
WHERE rating <> 4.5
   OR rating IS NULL
ORDER BY item_id;
-- 2, 3, 4, 5, 6, 7
```

Conversely, if the user only wants products **that have been rated** with a score different from 4.5, the original `rating <> 4.5` condition is appropriate. The two forms serve **two different business meanings**.

## 5. Ordering comparisons: `<`, `<=`, `>`, and `>=`

These four operators form the foundation for value-range conditions, time boundaries, and business thresholds:

| Condition | Meaning for `price` | Matching IDs in sample data |
|---|---|---|
| `price < 150000` | Cheaper than 150,000, **excluding equality** | 1, 5, 6 |
| `price <= 150000` | No more expensive than 150,000, **including equality** | 1, 3, 5, 6 |
| `price > 150000` | More expensive than 150,000, **excluding equality** | 2, 4, 7 |
| `price >= 150000` | At least 150,000, **including equality** | 2, 3, 4, 7 |

The row priced at **exactly 150,000** (product 3) is the easiest way to distinguish `<` from `<=` and `>` from `>=`. The attached **`=`** sign causes the **boundary value** to be included in the result.

Example: "products priced from 150,000 VND and up":

```sql
SELECT item_id, item_name, price
FROM shop_items
WHERE price >= 150000
ORDER BY price, item_id;
```

The result has IDs **3, 2, 7, 4** ordered by ascending price then ID. Here `WHERE` decides which rows are kept; `ORDER BY` decides the display order.

### 5.1. Combining two conditions to form a price range

"Price from 150,000 to 180,000, inclusive of both ends" can be written as:

```sql
SELECT item_id, price
FROM shop_items
WHERE price >= 150000
  AND price <= 180000
ORDER BY price, item_id;
```

Result:

| item_id | price |
|---:|---:|
| 3 | 150000.00 |
| 2 | 180000.00 |
| 7 | 180000.00 |

An equivalent way to write this for known values is:

```sql
WHERE price BETWEEN 150000 AND 180000
```

**`BETWEEN` includes both boundaries** in normal conditions: it is equivalent to `price >= 150000 AND price <= 180000`. If you want **greater than 150,000 and less than 180,000**, you must use `>` and `<`; with the current dataset, that open interval contains no products.

When working with timestamps containing hours, minutes, and seconds, many systems prefer **half-open** intervals (including the start boundary, excluding the end boundary), for example `timestamp >= start_time AND timestamp < next_day`. This avoids missing moments within the day when "the exact last second" cannot be represented precisely.

### 5.2. Comparing stock quantities

Find products **in stock**:

```sql
SELECT item_id, stock_qty
FROM shop_items
WHERE stock_qty > 0
ORDER BY item_id;
-- 1, 3, 4, 5, 7
```

Find products **out of stock**:

```sql
SELECT item_id, stock_qty
FROM shop_items
WHERE stock_qty = 0
ORDER BY item_id;
-- 2, 6
```

If you only want to view products with stock **fewer than 5**, `stock_qty < 5` returns **2, 4, 6** because 0 stock is also less than 5. If you want "low stock but still at least one unit left", you must write `stock_qty > 0 AND stock_qty < 5`; only **4** remains.

The phrases "under 5", "at most 5", "at least 5", and "over 5" correspond to four different conditions. Before writing a query, clarify **whether a value equal to the threshold should be accepted**.

## 6. Data types determine how comparisons work

### 6.1. Integers, decimals, and precision

In the example, `stock_qty` is `INTEGER` and `price` is `NUMERIC(12,2)`. Comparing `price = 180000` compares **numeric** values, not character by character.

Several situations to keep in mind:

- `'100'` and `'20'` are **strings**. String ordering is not necessarily the same as numeric ordering for 100 and 20. Store quantities and prices using an appropriate numeric type.
- Floating-point types (`REAL`, `DOUBLE PRECISION`) can contain binary representation inaccuracies. When comparing **results of floating-point calculations** for equality, do not assume every result will exactly equal a decimal constant.
- Currency and values requiring decimal precision are usually well suited for `NUMERIC`/`DECIMAL` with clear rounding rules.
- Implicit casting from string to number may behave differently across DBMSs or be rejected. Avoid relying on `WHERE price = '180000'` working the same everywhere; pass parameters with the proper numeric type.

Example of comparing an integer to an integer:

```sql
SELECT item_id
FROM shop_items
WHERE stock_qty >= 10
ORDER BY item_id;
-- 1, 5
```

### 6.2. Dates and timestamps

Because `listed_on` is `DATE`, it can be compared directly against a date literal of the same type:

```sql
SELECT item_id, listed_on
FROM shop_items
WHERE listed_on < DATE '2025-02-01'
ORDER BY listed_on, item_id;
-- 1 (2025-01-10), 2 (2025-01-15)
```

**"Before February 1"** uses `< DATE '2025-02-01'`, so the record on exactly February 1 (product 3) is not selected. **"From February 1 onward"** uses `>= DATE '2025-02-01'`, so it includes product 3 and subsequent records.

For timestamp columns containing hours, minutes, and seconds, you must understand `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, and how the DBMS/application interprets time zones. Do not use string comparison in a local date format, such as `'01/02/2025'`, to replace a standardized `DATE` or `TIMESTAMP` value.

Example filtering the entire month of February using a `DATE` column:

```sql
SELECT item_id, listed_on
FROM shop_items
WHERE listed_on >= DATE '2025-02-01'
  AND listed_on < DATE '2025-03-01'
ORDER BY listed_on, item_id;
-- 3, 4, 5
```

Writing **`>=` start boundary and `<` start of the next month** expresses the range clearly and also translates well when moving to timestamp types.

### 6.3. Character strings: lexicographical order depends on collation

Ordering operators can also be used with text columns:

```sql
SELECT item_id, sku
FROM shop_items
WHERE sku >= 'M'
ORDER BY sku, item_id;
```

However, character ordering is **not arithmetic**. The result depends on how the DBMS and **collation** compare strings, such as case sensitivity, accents/diacritics, and Unicode characters. Do not use text comparisons in place of numeric or date comparisons just because values happen to be stored in `VARCHAR`.

Across different systems, `'a' = 'A'` may behave differently depending on type and collation; trailing length, diacritics, and Unicode normalization can also have an effect. To filter SKU codes or categories, adopt consistent storage conventions and understand the active collation configuration.

## 7. NULL and three-valued logic in filter conditions

Suppose `rating` has no value yet for some products. Consider:

```sql
SELECT item_id, rating
FROM shop_items
WHERE rating >= 4.5
ORDER BY item_id;
```

The result is **1, 2, 7**. Values 4.5, 4.8, and 4.6 satisfy the condition; 4.0 and 4.2 do not. The two rows with `rating = NULL` (4 and 6) **are not selected**, because comparing with `NULL` returns **`UNKNOWN`**.

| Expression | Result |
|---|---|
| `4.5 = 4.5` | `TRUE` |
| `4.0 >= 4.5` | `FALSE` |
| `NULL >= 4.5` | `UNKNOWN` |
| `NULL = NULL` | `UNKNOWN` |
| `NULL <> 4.5` | `UNKNOWN` |
| `NULL IS NULL` | `TRUE` |

In `WHERE`, **only rows whose condition evaluates to `TRUE` are kept**. Both `FALSE` and `UNKNOWN` are filtered out.

### 7.1. How to check for NULL correctly

Do not write:

```sql
-- Wrong for the intended purpose: fails to select rows with NULL values.
SELECT item_id
FROM shop_items
WHERE rating = NULL;
```

Instead:

```sql
SELECT item_id
FROM shop_items
WHERE rating IS NULL
ORDER BY item_id;
-- 4, 6
```

To select products that already have a rating:

```sql
SELECT item_id
FROM shop_items
WHERE rating IS NOT NULL
ORDER BY item_id;
-- 1, 2, 3, 5, 7
```

**`NULL` is different from 0**. A product with a rating of 0 (if one existed) is still a product with a known rating; a product with `rating IS NULL` has not been rated or has an undetermined rating.

### 7.2. Null-aware comparisons on both sides

PostgreSQL and several other systems support:

```sql
-- PostgreSQL:
SELECT item_id
FROM shop_items
WHERE rating IS DISTINCT FROM 4.5
ORDER BY item_id;
-- 2, 3, 4, 5, 6, 7
```

`IS DISTINCT FROM` treats `NULL` as a distinct comparison case: two `NULL`s are considered **not distinct** in this operation; a `NULL` and a known value are **distinct**. Its result is never `UNKNOWN`. `IS NOT DISTINCT FROM` is the negated form, useful when a null-safe equality comparison is needed.

Do not automatically replace every `<>` with `IS DISTINCT FROM`. If the business requirement is **"known rating and not equal to 4.5"**, the original `<>` operator is right. Only include `NULL` in the result set when that is intentional.

## 8. Combining comparison operators with AND, OR, and NOT

A filter condition often consists of multiple comparisons. **`AND`** requires all conditions to be met simultaneously; **`OR`** allows at least one condition to be met; **`NOT`** negates a logical result.

Example: "products in stock, priced under 200,000":

```sql
SELECT item_id, item_name, stock_qty, price
FROM shop_items
WHERE stock_qty > 0
  AND price < 200000
ORDER BY item_id;
-- 1, 3, 5, 7
```

Example: "products in the BOOK or DEVICE category":

```sql
SELECT item_id, category
FROM shop_items
WHERE category = 'BOOK'
   OR category = 'DEVICE'
ORDER BY item_id;
-- 1, 2, 3, 4, 7
```

When comparing a single column against a fixed set of values, you can use `IN`:

```sql
WHERE category IN ('BOOK', 'DEVICE')
```

This is equivalent to `category = 'BOOK' OR category = 'DEVICE'` for known category values.

### 8.1. Use parentheses to express the right precedence

SQL normally evaluates **`NOT` before `AND`, and `AND` before `OR`**. Therefore:

```sql
-- Does not match the requirement "both categories and both must be in stock":
WHERE category = 'BOOK'
   OR category = 'DEVICE' AND stock_qty > 0
```

The expression above is interpreted as:

```sql
WHERE category = 'BOOK'
   OR (category = 'DEVICE' AND stock_qty > 0)
```

It will keep out-of-stock BOOK products (ID 2). If the goal is **both BOOK and DEVICE must be in stock**, add parentheses:

```sql
SELECT item_id, category, stock_qty
FROM shop_items
WHERE (category = 'BOOK' OR category = 'DEVICE')
  AND stock_qty > 0
ORDER BY item_id;
-- 1, 3, 4, 7
```

Using parentheses whenever a condition mixes `AND` and `OR` helps readers verify the business intent, even when operator precedence is already known.

### 8.2. NOT does not turn UNKNOWN into TRUE

For an unrated product:

```sql
WHERE NOT (rating = 4.5)
```

`rating = 4.5` produces `UNKNOWN`; `NOT UNKNOWN` is still `UNKNOWN`. Consequently, that condition **does not select** the two products with `rating IS NULL`. If you want to include unrated products as well, use `rating <> 4.5 OR rating IS NULL` or an appropriate null-safe comparison.

## 9. Comparisons in WHERE, JOIN ON, and HAVING

Comparison operators retain the same core meaning but are applied at different logical stages of a query:

| Location | Purpose | Example |
|---|---|---|
| `WHERE` | Filter rows before aggregation | `WHERE price >= 150000` |
| `JOIN ... ON` | Specify which row pairs match | `ON o.customer_id = c.customer_id` |
| `HAVING` | Filter **groups** after `GROUP BY` | `HAVING COUNT(*) >= 2` |
| `CASE WHEN` | Decide branches by condition | `WHEN stock_qty = 0 THEN 'OUT'` |

With the current table, we can filter **categories that have at least two products**:

```sql
SELECT category, COUNT(*) AS item_count
FROM shop_items
GROUP BY category
HAVING COUNT(*) >= 2
ORDER BY category;
```

All three categories qualify: `BOOK` has 3 products, `DEVICE` has 2, `STATIONERY` has 2. `HAVING COUNT(*) >= 2` compares each **group's** aggregate value, whereas `WHERE price >= 150000` filters individual **rows**.

When using `LEFT JOIN`, placing a comparison condition in `ON` vs. `WHERE` can change whether unmatched rows are preserved: `ON` determines the join matching condition; `WHERE` filters the **result after joining**. If a right-side column is `NULL` due to having no matching row, a comparison condition in `WHERE` can evaluate to `UNKNOWN` and discard that row. You must therefore place conditions according to whether you want to keep or filter out rows.

## 10. `<` and `>` for filtering vs. ORDER BY for sorting

Beginners easily confuse **ordering comparisons** with **result sorting**:

- `WHERE price > 150000`: decides **which rows are kept**, without guaranteeing row order.
- `ORDER BY price DESC`: decides **the display order of rows**; without `WHERE`, no rows are excluded based on price.

Example: find products priced at 150,000 or higher and sort by descending price:

```sql
SELECT item_id, item_name, price
FROM shop_items
WHERE price >= 150000
ORDER BY price DESC, item_id ASC;
```

| item_id | item_name | price |
|---:|---|---:|
| 4 | Keyboard | 350000.00 |
| 2 | Java Fundamentals | 180000.00 |
| 7 | DB Design | 180000.00 |
| 3 | Optical Mouse | 150000.00 |

Two products have the same price of 180,000. `ORDER BY price DESC, item_id ASC` specifies an additional **tie-breaker key** so the order between them is predictable. With only `ORDER BY price DESC`, the order of two tied rows is **not guaranteed**. Never rely on the incidental order `SELECT` happens to return without `ORDER BY` to infer greater/lesser values.

For `NULL` in sorting, whether it comes first or last depends on the DBMS and `ASC`/`DESC`. PostgreSQL supports `NULLS FIRST` and `NULLS LAST` to be explicit, for example:

```sql
SELECT item_id, rating
FROM shop_items
ORDER BY rating DESC NULLS LAST, item_id ASC;
```

How `NULL` is positioned when **sorting** is different from getting `UNKNOWN` when **comparing in `WHERE`**; do not mix up these two rules.

## 11. Choosing conditions from business language

A requirement written in natural language can map to multiple operators; the most important part is identifying **boundaries** and how missing values are handled.

| Requirement | Suggested condition | Notes |
|---|---|---|
| Price **exactly** 180,000 | `price = 180000` | Exact equality |
| Price **different from** 180,000 | `price <> 180000` | Does not automatically include `NULL` |
| Price **under** 150,000 | `price < 150000` | Excludes equality |
| Price **at most** 150,000 | `price <= 150000` | Includes equality |
| Price **over** 150,000 | `price > 150000` | Excludes equality |
| Price **at least** 150,000 | `price >= 150000` | Includes equality |
| Stock **from 1 to 4** | `stock_qty >= 1 AND stock_qty <= 4` | Both ends included |
| Listed **before** 2025-02-01 | `listed_on < DATE '2025-02-01'` | Excludes Feb 1 |
| Listed **in February 2025** | `listed_on >= DATE '2025-02-01' AND listed_on < DATE '2025-03-01'` | Half-open interval |
| Not yet rated | `rating IS NULL` | Do not use `rating = NULL` |
| Known rating and not 4.5 | `rating <> 4.5` | Excludes `NULL` rows |
| Rating not 4.5 **or unrated** | `rating <> 4.5 OR rating IS NULL` | Only when required by business logic |

In applications, values used in comparisons often come from users. **Do not concatenate user input strings directly** into SQL, such as building `WHERE price > ...` via text concatenation. Use **prepared statements/parameterized queries** so the DBMS handles values according to their data types while also mitigating SQL injection.

JDBC example (conceptual, assuming a `connection` object already exists):

```java
String sql = """
    SELECT item_id, item_name, price
    FROM shop_items
    WHERE price >= ?
    ORDER BY price, item_id
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new BigDecimal("150000.00"));
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("item_id") + ": " +
                rs.getString("item_name"));
        }
    }
}
```

This snippet illustrates the `?` parameter placeholder; to compile into a complete program, you need to import the JDBC/`BigDecimal` classes and set up a `Connection`. In Java/Spring applications, you can use JDBC, `JdbcTemplate`, or an appropriate ORM; those tools still ultimately need to express comparison conditions clearly.

## 12. Common mistakes when using comparison operators

### Mistake 1 — Confusing `=` with `==` or `<>` with `!=`

**Standard SQL uses `=` and `<>`**. Some DBMSs support `!=`, but you should not assume `==` is a valid equality operator everywhere. Do not mechanically carry Java comparison syntax over to SQL.

### Mistake 2 — Missing boundary values

"At least 5" means `>= 5`, not `> 5`. "Under 5" means `< 5`, not `<= 5`. Test with a row whose value **equals the threshold** to catch off-by-one discrepancies.

### Mistake 3 — Using `= NULL` or assuming `<>` includes NULL

Standard comparisons with `NULL` produce `UNKNOWN`. Use `IS NULL`/`IS NOT NULL` and decide explicitly whether rows with missing data belong in the result.

### Mistake 4 — Comparing numbers or dates stored as strings

If `price` is `VARCHAR`, ordering comparisons may follow string order instead of numeric order. If `listed_on` is text with inconsistent formatting, before/after date conditions can fail. Design columns with the right types; if casting is unavoidable, validate and clean the data first.

### Mistake 5 — Comparing floating-point numbers with exact equality

Many `FLOAT`/`DOUBLE` calculations cannot represent every decimal fraction exactly. When exact values such as currency are needed, use `NUMERIC`/`DECIMAL`. For measurement data, you may need an **acceptable tolerance** criterion, such as `ABS(x - target) < epsilon` when appropriate for the domain.

### Mistake 6 — Forgetting parentheses when mixing AND and OR

`a = 1 OR b = 2 AND c > 0` is not the same as `(a = 1 OR b = 2) AND c > 0`. Add parentheses when grouping conditions explicitly is required.

### Mistake 7 — Assuming WHERE performs sorting

`WHERE price > 100000` only filters. Use `ORDER BY` when display order matters; add a tie-breaker key when rows can have equal values.

### Mistake 8 — Relying on implicit casting or default collation rules

Different DBMSs may handle `'10' = 10` or `'A' = 'a'` differently. Use appropriate data types and understand the collation in effect when text comparison matters.

## 13. Self-practice exercises

Predict the results on the `shop_items` table **before running the SQL**.

### Exercise 1 — Equal and not equal

```sql
SELECT item_id FROM shop_items
WHERE price = 180000
ORDER BY item_id;

SELECT item_id FROM shop_items
WHERE category <> 'DEVICE'
ORDER BY item_id;
```

**Answer:** the first query returns **2, 7**; the second returns **1, 2, 5, 6, 7**.

### Exercise 2 — Boundary values

```sql
SELECT item_id FROM shop_items
WHERE price > 120000 AND price <= 180000
ORDER BY item_id;
```

**Answer:** **2, 3, 7**. Product 1 costs exactly 120,000 so it does not satisfy `> 120000`; 180,000 is still included because of `<= 180000`.

### Exercise 3 — Combining stock and category

Requirement: find products in **BOOK or DEVICE**, **in stock**, priced **no more than 180,000**. Write the query and compare:

```sql
SELECT item_id, category, price, stock_qty
FROM shop_items
WHERE category IN ('BOOK', 'DEVICE')
  AND stock_qty > 0
  AND price <= 180000
ORDER BY item_id;
```

**Answer:** **1, 3, 7**. Product 2 is out of stock; product 4 is priced at 350,000.

### Exercise 4 — Listing date

```sql
SELECT item_id FROM shop_items
WHERE listed_on >= DATE '2025-02-01'
  AND listed_on < DATE '2025-03-01'
ORDER BY item_id;
```

**Answer:** **3, 4, 5**. Feb 1 is included; Mar 1 is excluded.

### Exercise 5 — NULL values

Compare the two queries:

```sql
-- A: known ratings only, not equal to 4.5
SELECT item_id FROM shop_items
WHERE rating <> 4.5
ORDER BY item_id;

-- B: not equal to 4.5 or not yet rated
SELECT item_id FROM shop_items
WHERE rating <> 4.5 OR rating IS NULL
ORDER BY item_id;
```

**Answer:** A returns **2, 3, 5, 7**; B returns **2, 3, 4, 5, 6, 7**. Explained via three-valued logic: comparing with `NULL` yields `UNKNOWN`, so `IS NULL` is needed if you want to include missing-data cases.

### Exercise 6 — Comparing and sorting

Write a query to retrieve products **priced at 120,000 or more**, displayed by **descending price**, and by **ascending ID** if prices are equal.

```sql
SELECT item_id, item_name, price
FROM shop_items
WHERE price >= 120000
ORDER BY price DESC, item_id ASC;
```

**Answer by ID:** **4, 2, 7, 3, 1**. If you omit `ORDER BY`, you may still get all matching rows, but **you must not rely on their order**.

## Conclusion

The comparison operators **`=`, `<>`, `<`, `<=`, `>`, `>=`** are the foundation for translating business questions into SQL conditions. `=` checks equality, `<>` checks inequality, and the four ordering operators define greater/lesser relationships and whether boundary values are included.

To write accurate queries, verify the **data types of the compared values**, account for **`NULL` and three-valued logic**, use parentheses when combining `AND`/`OR`, and keep **`WHERE` for filtering** separate from **`ORDER BY` for sorting**. These habits keep queries readable, predictable, and free of the boundary bugs that commonly occur in real-world systems.
