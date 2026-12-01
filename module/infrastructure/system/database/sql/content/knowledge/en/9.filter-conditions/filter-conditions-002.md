# Combining Conditions with AND, OR, NOT, and Parentheses in SQL

When querying data, a single condition like `price < 1000000` is often not enough to express the full requirement. For example: "Retrieve **active products** that are **in stock**, belong to **books or electronics**, and are **not discontinued**." To turn such requirements into accurate SQL, we use the logical operators **`AND`**, **`OR`**, **`NOT`**, and **parentheses `(...)`**.

The most important point is that **conditions are combined according to precedence rules**, and SQL also has the logical value **`UNKNOWN`** when an expression involves `NULL`. Because of this, a `WHERE` clause without proper parentheses can filter the wrong rows, even when every individual condition is written correctly.

This lesson focuses on how to read, write, test, and combine conditions in SQL using a data table that you can create and re-run. The examples mainly use common syntax with a PostgreSQL `BOOLEAN` column; boolean types and certain optimizations may differ across database management systems.

## 1. A SQL condition is a logical expression

A *predicate* is an expression that returns a logical result used to decide which rows are kept. Common simple conditions include:

| Condition type | Example | Meaning |
|---|---|---|
| Equality comparison | `category = 'books'` | Category is books |
| Greater-than comparison | `price > 500000` | Price over 500,000 |
| Less-than-or-equal comparison | `stock <= 5` | Stock at most 5 |
| Inequality comparison | `status <> 'CANCELLED'` | Status is not "cancelled" |
| Value set check | `category IN ('books', 'electronics')` | Belongs to one of the two categories |
| Range check | `price BETWEEN 100000 AND 500000` | Price in range, inclusive of both ends |
| String pattern check | `name LIKE 'SQL%'` | Name starts with SQL (depending on DBMS comparison rules) |
| Missing value check | `stock IS NULL` | Stock quantity is unknown |

SQL uses the logical outcomes **`TRUE`**, **`FALSE`**, and **`UNKNOWN`**. In `WHERE`, only rows evaluating to **`TRUE`** are selected; rows yielding `FALSE` or `UNKNOWN` are excluded. `UNKNOWN` usually arises when comparing with `NULL`, such as `stock > 0` if `stock` has not been specified.

Semantically, we can combine simple conditions to form complex conditions:

```text
Condition A: category = 'books'
Condition B: price < 1000000
Condition C: stock > 0

A AND B        → Is a book AND price under 1 million
A OR B         → Is a book OR price under 1 million (can be both)
NOT A          → Does not belong to books, if category is known
(A OR B) AND C → (Is a book or inexpensive) AND in stock
```

In natural language, the word "or" is sometimes understood as "only one of the two." However, **`OR` in SQL is inclusive OR**: if both A and B are true, the result is still `TRUE`.

## 2. Sample data for running queries

Create a small products table in PostgreSQL. The `stock` and `active` fields can be `NULL` so we can clearly observe three-valued logic.

```sql
CREATE TEMP TABLE demo_products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(80) NOT NULL,
    category VARCHAR(30) NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    stock INTEGER,
    active BOOLEAN
);

INSERT INTO demo_products
    (product_id, product_name, category, price, stock, active)
VALUES
    (1, 'Laptop',        'electronics', 25000000,  5,    TRUE),
    (2, 'Mouse',         'electronics',   350000,  0,    TRUE),
    (3, 'SQL Book',      'books',         200000, 12,    TRUE),
    (4, 'Java Course',   'courses',      1200000,  0,    TRUE),
    (5, 'Headphones',    'electronics',   800000,  7,   FALSE),
    (6, 'Database Book', 'books',        1500000,  0,   FALSE),
    (7, 'USB Cable',     'accessories',   180000, 15,    TRUE),
    (8, 'Monitor',       'electronics',  4500000,  3,    TRUE),
    (9, 'Adapter',       'accessories',   250000, NULL,  NULL);
```

| ID | Product | Category | Price | Stock | Active |
|---:|---|---|---:|---:|---|
| 1 | Laptop | electronics | 25,000,000 | 5 | TRUE |
| 2 | Mouse | electronics | 350,000 | 0 | TRUE |
| 3 | SQL Book | books | 200,000 | 12 | TRUE |
| 4 | Java Course | courses | 1,200,000 | 0 | TRUE |
| 5 | Headphones | electronics | 800,000 | 7 | FALSE |
| 6 | Database Book | books | 1,500,000 | 0 | FALSE |
| 7 | USB Cable | accessories | 180,000 | 15 | TRUE |
| 8 | Monitor | electronics | 4,500,000 | 3 | TRUE |
| 9 | Adapter | accessories | 250,000 | NULL | NULL |

To keep results readable and verifiable, the queries below usually include `ORDER BY product_id`. Without `ORDER BY`, SQL **does not guarantee the return order** even if rows were inserted in ID order.

## 3. `AND`: satisfying conditions simultaneously

`A AND B` yields `TRUE` only if **both A and B are `TRUE`**. `AND` narrows down results according to multiple mandatory requirements.

Requirement: "Retrieve products that are **active and in stock**."

```sql
SELECT product_id, product_name, stock
FROM demo_products
WHERE active = TRUE
  AND stock > 0
ORDER BY product_id;
```

**Result:** IDs **1, 3, 7, 8**.

- IDs 1, 3, 7, 8: both `active = TRUE` and `stock > 0` are true.
- IDs 2, 4: active, but out of stock (`stock = 0`).
- ID 5: in stock, but `active = FALSE`.
- ID 6: inactive and out of stock.
- ID 9: both `active` and `stock` are `NULL`; the expression does not evaluate to `TRUE`, so it is excluded.

More than two conditions can be combined:

```sql
-- Active, in stock, in electronics, priced under 5 million.
SELECT product_id, product_name
FROM demo_products
WHERE active = TRUE
  AND stock > 0
  AND category = 'electronics'
  AND price < 5000000
ORDER BY product_id;
-- Only ID 8: Monitor.
```

`AND` is logically associative: `(A AND B) AND C` is equivalent to `A AND (B AND C)` for standard SQL logical values. Because of this, a pure `AND` chain is less prone to precedence confusion than mixing `AND` with `OR`.

However, **do not confuse condition syntax with physical evaluation order**. The DBMS can optimize, push down, merge, or reorder expression evaluation according to the query plan; the order in which `AND` branches are written does not guarantee top-to-bottom evaluation.

## 4. `OR`: satisfying at least one condition

`A OR B` yields `TRUE` when **at least one of A or B is `TRUE`**. If both are true, the row is still selected **once** (a source row is not duplicated just because both `OR` branches are true).

Requirement: "Retrieve **books or products priced under 300,000**."

```sql
SELECT product_id, product_name, category, price
FROM demo_products
WHERE category = 'books'
   OR price < 300000
ORDER BY product_id;
```

**Result:** IDs **3, 6, 7, 9**.

- ID 3: is a book **and** priced under 300,000.
- ID 6: is a book even though priced at 1,500,000.
- IDs 7, 9: not books, but priced under 300,000.
- ID 3 **does not appear twice**, even though it satisfies both branches.

Some `OR` conditions can be shortened using `IN`:

```sql
-- The two expressions below share the same intent when category is not NULL.
WHERE category = 'books' OR category = 'electronics'

WHERE category IN ('books', 'electronics')
```

In a complete query, choose one condition form for the `WHERE` clause; the two lines above merely illustrate equivalent ways to write it, not two consecutive `WHERE` clauses.

For multiple equality comparisons on **the same column**, `IN` is usually easier to read. For different conditions such as "is a book **or** is inexpensive", `OR` remains the natural representation.

### Is `OR` the same as XOR?

No. If you only want "**exactly one of the two conditions**", you must explicitly express excluding the case where both are true—for example, when A and B are conditions guaranteed not to be `NULL`:

```sql
-- Select products in books or priced under 300000, but not both simultaneously.
SELECT product_id, product_name
FROM demo_products
WHERE
      (category = 'books' AND price >= 300000)
   OR (category <> 'books' AND price < 300000)
ORDER BY product_id;
-- IDs 6, 7, 9; ID 3 is excluded because it satisfies both conditions.
```

This pattern relies on the assumption that `category` and `price` are `NOT NULL` in the demo table. When columns can be `NULL`, you need to define your `UNKNOWN`-handling policy before constructing an XOR-equivalent exclusion.

## 5. `NOT`: negating a condition

`NOT A` flips `TRUE` to `FALSE` and `FALSE` to `TRUE`. If A is `UNKNOWN`, `NOT A` **is still `UNKNOWN`**.

Requirement: "Retrieve products **not belonging to the electronics category**."

```sql
SELECT product_id, product_name, category
FROM demo_products
WHERE NOT (category = 'electronics')
ORDER BY product_id;
-- IDs 3, 4, 6, 7, 9.
```

In the demo table, `category` is `NOT NULL`, so you can write the equivalent:

```sql
WHERE category <> 'electronics'
```

Using parentheses after `NOT` helps readers see **exactly which part of the expression is negated**. This is especially important when negating compound conditions.

### 5.1. Negating a group of conditions

Requirement: "Retrieve products that are **not simultaneously active and in stock**."

```sql
SELECT product_id, product_name, active, stock
FROM demo_products
WHERE NOT (active = TRUE AND stock > 0)
ORDER BY product_id;
-- IDs 2, 4, 5, 6.
```

Do not write `NOT active = TRUE AND stock > 0` and assume the whole condition is inverted. `NOT` has its own precedence and its scope depends on how the expression is parsed. Writing `NOT (...)` is clearest.

Notably, ID 9 has `active IS NULL` and `stock IS NULL`, so `active = TRUE AND stock > 0` is `UNKNOWN`, and its negation remains `UNKNOWN`: **ID 9 does not appear**. Negation does not mean retrieving every row not selected by the original condition when `NULL` values exist.

### 5.2. `NOT` with specialized operators

SQL also offers negations closer to natural language:

```sql
-- Not belonging to the two listed categories.
SELECT product_id FROM demo_products
WHERE category NOT IN ('books', 'courses');

-- Name does not start with M, according to the DBMS's LIKE rules.
SELECT product_id FROM demo_products
WHERE product_name NOT LIKE 'M%';

-- Price is not between 300000 and 1000000.
SELECT product_id FROM demo_products
WHERE price NOT BETWEEN 300000 AND 1000000;
```

Be careful with `NOT IN` if the list or subquery contains `NULL`; the three-valued logic section below explains why the result can be surprising. Do not infer that every negation automatically includes rows with missing values.

## 6. Parentheses and precedence: the most common cause of wrong filtering

In common SQL logical expressions, the precedence order is:

| Precedence (high → low) | Operator | Example |
|---:|---|---|
| 1 | `NOT` | `NOT A` |
| 2 | `AND` | `A AND B` |
| 3 | `OR` | `A OR B` |

Comparisons such as `=`, `>`, `<` or predicates such as `IN`, `LIKE` have their own syntax rules to form conditions A/B before logical combination. Exact precedence details for special operators can vary across DBMSs; the safest approach when mixing multiple conditions is to **use parentheses to express your intent**.

Given conditions A, B, and C:

```sql
A OR B AND C
```

is interpreted as:

```sql
A OR (B AND C)
```

and **not**:

```sql
(A OR B) AND C
```

These two expressions can produce different result sets.

### 6.1. Example where changing parentheses changes the result

Requirement: "Retrieve items **in books or electronics**, and **priced under one million**."

Correct way:

```sql
SELECT product_id, product_name, category, price
FROM demo_products
WHERE (category = 'books' OR category = 'electronics')
  AND price < 1000000
ORDER BY product_id;
-- IDs 2 (Mouse), 3 (SQL Book), 5 (Headphones).
```

If you omit the parentheses:

```sql
SELECT product_id, product_name, category, price
FROM demo_products
WHERE category = 'books'
   OR category = 'electronics' AND price < 1000000
ORDER BY product_id;
-- IDs 2, 3, 5, 6.
```

Because `AND` has higher precedence than `OR`, the expression without parentheses is interpreted as:

```sql
category = 'books'
OR (category = 'electronics' AND price < 1000000)
```

Thus ID 6 (`Database Book`) is returned even though its price is 1,500,000: simply being a book satisfies the first branch. Meanwhile, the parenthesized version applies the price threshold to **both books and electronics**.

This is a classic business logic bug: the query **runs successfully**, yet returns the wrong dataset.

### 6.2. Writing conditions grouped by business meaning

A more complex requirement:

> Retrieve products that are active, in stock, and belong to books **or** electronics, with a price of no more than 5 million.

This can be translated clearly into four conditions:

```text
A = active = TRUE
B = stock > 0
C = category = 'books' OR category = 'electronics'
D = price <= 5000000

Combined: A AND B AND (C) AND D
```

SQL:

```sql
SELECT product_id, product_name, category, price, stock
FROM demo_products
WHERE active = TRUE
  AND stock > 0
  AND (category = 'books' OR category = 'electronics')
  AND price <= 5000000
ORDER BY product_id;
-- IDs 3 (SQL Book) and 8 (Monitor).
```

ID 1 (`Laptop`) is in stock and active, but its price exceeds 5 million; ID 5 (`Headphones`) is in stock with a valid price, but is no longer active; ID 7 belongs to accessories and is excluded.

When writing long conditions, **group clauses by meaning**: target scope, status, "one of several options" conditions, exclusion conditions, and value ranges. This makes the statement easy to verify when requirements change.

### 6.3. Nested parentheses

Multiple levels can be nested when needed:

```sql
SELECT product_id, product_name
FROM demo_products
WHERE (active = TRUE AND stock > 0)
  AND (
         (category = 'books' AND price <= 500000)
      OR (category = 'electronics' AND price <= 5000000)
  )
ORDER BY product_id;
-- IDs 3 and 8.
```

The first branch applies a 500,000 cap to books; the second branch applies a 5 million cap to electronics. Parentheses prevent accidentally applying `stock > 0` to only one branch.

## 7. Truth tables for `AND`, `OR`, and `NOT`

In two-valued logic, expressions only have `TRUE` and `FALSE`. SQL uses **three-valued logic** when a condition cannot be determined due to `NULL`: `TRUE` (T), `FALSE` (F), `UNKNOWN` (U).

### 7.1. Two binary operators

| A | B | `A AND B` | `A OR B` |
|---|---|---|---|
| T | T | T | T |
| T | F | F | T |
| T | U | U | T |
| F | T | F | T |
| F | F | F | F |
| F | U | F | U |
| U | T | U | T |
| U | F | F | U |
| U | U | U | U |

Important cases:

- `FALSE AND UNKNOWN = FALSE`: one condition is already false, so the entire `AND` expression cannot be true.
- `TRUE OR UNKNOWN = TRUE`: one condition is already true, so the entire `OR` expression is definitely true.
- `TRUE AND UNKNOWN = UNKNOWN`: the other condition is unknown, so no conclusion can be reached.
- `FALSE OR UNKNOWN = UNKNOWN`: the other condition is unknown, so no conclusion can be reached.

### 7.2. Negation

| A | `NOT A` |
|---|---|
| T | F |
| F | T |
| U | U |

`NOT UNKNOWN` remains `UNKNOWN`. This is why negating a `WHERE` clause does not always yield the full complement of the selected row set.

### 7.3. SQL `NULL` and the `UNKNOWN` outcome

PostgreSQL example:

```sql
SELECT
    (NULL::INTEGER > 0) AS comparison_result,
    (TRUE AND (NULL::INTEGER > 0)) AS and_result,
    (TRUE OR  (NULL::INTEGER > 0)) AS or_result,
    NOT (NULL::INTEGER > 0) AS not_result;
```

`NULL > 0` has the logical result `UNKNOWN`, represented by PostgreSQL as a boolean `NULL` in query output. Among the four columns above, `comparison_result`, `and_result`, and `not_result` are all `NULL`; `or_result` is `TRUE`.

If an expression in `SELECT` evaluates to `UNKNOWN`, it can still appear as a `NULL` cell; however, when the same expression is used in `WHERE`, the row is not kept unless the result is `TRUE`.

## 8. Handling `NULL` explicitly when combining conditions

The sample table has ID 9 with both `stock` and `active` set to `NULL`. Let's see how it passes through different expressions:

| `WHERE` condition | Is ID 9 selected? | Why |
|---|---|---|
| `stock > 0` | No | `UNKNOWN` |
| `NOT (stock > 0)` | No | `NOT UNKNOWN = UNKNOWN` |
| `stock IS NULL` | Yes | `TRUE` |
| `stock > 0 OR stock IS NULL` | Yes | `UNKNOWN OR TRUE = TRUE` |
| `active = TRUE` | No | `UNKNOWN` |
| `NOT (active = TRUE)` | No | `UNKNOWN` |
| `active IS NOT TRUE` | Yes | `TRUE` because value is not `TRUE`, including `NULL` |
| `active = TRUE OR active IS NULL` | Yes | Has a `TRUE` branch |

### 8.1. State explicitly if you want to include undetermined data

Requirement: "Retrieve products that are **in stock or have unrecorded stock**."

```sql
SELECT product_id, product_name, stock
FROM demo_products
WHERE stock > 0
   OR stock IS NULL
ORDER BY product_id;
-- IDs 1, 3, 5, 7, 8, 9.
```

If you only use `NOT (stock = 0)`, ID 9 will not be selected because `NULL = 0` is `UNKNOWN`, and `NOT UNKNOWN` remains `UNKNOWN`.

### 8.2. `IS TRUE`, `IS FALSE`, `IS UNKNOWN`

Some DBMSs such as PostgreSQL support the boolean type and truth-value checks:

```sql
-- PostgreSQL: only rows where active is genuinely TRUE.
SELECT product_id FROM demo_products
WHERE active IS TRUE;

-- PostgreSQL: includes FALSE and NULL.
SELECT product_id FROM demo_products
WHERE active IS NOT TRUE
ORDER BY product_id;
-- IDs 5, 6, 9.
```

Compare with:

```sql
SELECT product_id FROM demo_products
WHERE NOT (active = TRUE)
ORDER BY product_id;
-- Only IDs 5, 6; ID 9 is UNKNOWN and excluded.
```

For three-state status data ("active/inactive/unknown"), using `IS NOT TRUE` must be an **intentional** decision. You should not let a row whose active status has not been confirmed be automatically treated as discontinued if that impacts business workflows.

### 8.3. `COALESCE` is not just a syntax trick

`COALESCE(stock, 0)` replaces `NULL` with `0` when evaluating the expression:

```sql
SELECT product_id
FROM demo_products
WHERE COALESCE(stock, 0) > 0;
```

This is convenient if the business **explicitly defines** "no stock information" as equivalent to zero for display decisions. However, `NULL` ("unknown") and `0` ("known to be out of stock") do not carry the same semantics; forcing them to be equal can mask data quality issues. Also, applying a function to a column can affect normal index usage; measure the query plan if data volume is large.

### 8.4. The `NOT IN` pitfall with `NULL`

Look at the following statement:

```sql
-- Often returns 0 rows in the example because the list contains NULL.
SELECT product_id, category
FROM demo_products
WHERE category NOT IN ('books', NULL);
```

Because `x NOT IN ('books', NULL)` is logically equivalent to `x <> 'books' AND x <> NULL`, any value other than `'books'` yields `TRUE AND UNKNOWN = UNKNOWN`, while `'books'` yields `FALSE`. In `WHERE`, neither `FALSE` nor `UNKNOWN` is selected.

If you only want to exclude books, use:

```sql
SELECT product_id, category
FROM demo_products
WHERE category <> 'books';
```

When negating results from a subquery, you should usually consider `NOT EXISTS` with an appropriate join/correlation condition, especially when the right-hand set may contain `NULL`. `NOT EXISTS` does not automatically guarantee correct business logic if the correlation condition or missing-value rules are not clearly defined.

## 9. Logical transformations with `AND`, `OR`, and `NOT`

Knowing equivalence rules helps simplify conditions and avoid mistakes when adding new branches.

### 9.1. De Morgan's Laws

For logical expressions A and B, including `UNKNOWN` under SQL logic:

```text
NOT (A AND B)  ≡  (NOT A) OR  (NOT B)

NOT (A OR B)   ≡  (NOT A) AND (NOT B)
```

Example: "not simultaneously active and in stock":

```sql
WHERE NOT (active = TRUE AND stock > 0)
```

can be written equivalently as:

```sql
WHERE NOT (active = TRUE)
   OR NOT (stock > 0)
```

Both expressions still produce `UNKNOWN` in the appropriate cases: **De Morgan's laws do not turn three-valued logic into two-valued logic**.

Example: "neither books nor electronics":

```sql
WHERE NOT (
    category = 'books' OR category = 'electronics'
)
```

is equivalent to:

```sql
WHERE category <> 'books'
  AND category <> 'electronics'
```

Because `category` in the demo table is `NOT NULL`, both forms are easy to understand. If `category` could be `NULL`, both forms exclude `NULL` rows by default; to include "category unknown", add `OR category IS NULL` with appropriate parentheses.

### 9.2. Distributing `AND` and `OR`

```text
A AND (B OR C)  ≡  (A AND B) OR (A AND C)

A OR (B AND C)  ≡  (A OR B) AND (A OR C)
```

The first rule is very useful when a requirement has a common condition:

```sql
WHERE active = TRUE
  AND (category = 'books' OR category = 'electronics')
```

has the same meaning as:

```sql
WHERE (active = TRUE AND category = 'books')
   OR (active = TRUE AND category = 'electronics')
```

Prefer the form that is easier to read and accurately reflects the business logic; there is no reason to distribute an expression just to make it longer. The query optimizer can perform many equivalent transformations automatically.

### 9.3. Simplifying with value sets and common conditions

When `OR` branches all compare the **same column** for equality, `IN` is usually clearer:

```sql
-- Instead of writing three OR branches:
WHERE category = 'books'
   OR category = 'electronics'
   OR category = 'accessories'

-- You can express it as:
WHERE category IN ('books', 'electronics', 'accessories')
```

With repeated conditions:

```sql
WHERE (active = TRUE AND price < 500000)
   OR (active = TRUE AND stock > 10)
```

can be factored into:

```sql
WHERE active = TRUE
  AND (price < 500000 OR stock > 10)
```

Placing the shared condition outside the parentheses ensures both options are subject to the `active = TRUE` rule. With `NULL`, these equivalences still follow SQL logical semantics; however, be careful if expressions contain functions with side effects or casts that could throw errors.

## 10. Do not rely on "short-circuiting" to guard error-prone expressions

In some programming languages, `A AND B` may skip evaluating B when A is false, or `A OR B` may skip B when A is true. In SQL, **do not rely on the evaluation order of conditions**: the optimizer is allowed to reorder or rewrite expressions depending on the execution plan.

For example, suppose a text column `raw_amount` has the value `'ABC'`; the following query looks like it validates the numeric string before casting:

```sql
-- Do not assume the first condition will guard the cast condition:
SELECT *
FROM imported_rows
WHERE raw_amount ~ '^[0-9]+$'
  AND raw_amount::INTEGER > 100;
```

In PostgreSQL, the cast `'ABC'::INTEGER` can raise an error if the expression is evaluated on invalid data. Do not treat the order of two `AND` conditions as a safety guarantee. For untrusted input data, use proper data types from the start or a safe conversion strategy supported by the DBMS (such as `CASE` or an appropriate error-handling function), and then filter on the normalized value.

Similarly, the order of two `OR` branches is **not** a guarantee that the second branch will not execute if the first branch is true. SQL declares the logical result; how it is executed is up to the optimizer within the semantics guaranteed by the DBMS.

## 11. Combining conditions in `WHERE`, `HAVING`, and `JOIN ON`

The same `AND`, `OR`, and `NOT` operators can appear in multiple parts of a query, but **the targets being filtered are different**.

### 11.1. `WHERE` filters individual rows

```sql
SELECT product_id, product_name
FROM demo_products
WHERE (category = 'books' OR category = 'electronics')
  AND active = TRUE
ORDER BY product_id;
-- IDs 1, 2, 3, 8.
```

`WHERE` removes rows that fail the condition **before** rows are grouped when aggregation is present.

### 11.2. `HAVING` filters groups after aggregation

Requirement: "Retrieve categories that have at least two products, and at least one product with stock greater than 0."

```sql
SELECT
    category,
    COUNT(*) AS product_count,
    SUM(CASE WHEN stock > 0 THEN 1 ELSE 0 END) AS in_stock_count
FROM demo_products
GROUP BY category
HAVING COUNT(*) >= 2
   AND SUM(CASE WHEN stock > 0 THEN 1 ELSE 0 END) >= 1
ORDER BY category;
```

The result includes `accessories`, `books`, and `electronics`; `courses` has only one product so it fails `COUNT(*) >= 2`. `CASE WHEN stock > 0` inside the aggregate only counts 1 when the condition is `TRUE`; rows with `stock NULL` fall into `ELSE 0`.

Writing `HAVING COUNT(*) >= 2 OR ...` would change the meaning, since meeting either criterion alone would suffice.

### 11.3. `JOIN ON` defines table-matching conditions

Suppose a `product_promotions` table has `product_id`, `valid_from`, and `active`. When matching **currently active** promotions to products, you can combine conditions directly in `ON`:

```sql
-- Illustration: assume product_promotions already exists.
SELECT p.product_id, p.product_name, promo.promotion_id
FROM demo_products AS p
LEFT JOIN product_promotions AS promo
  ON promo.product_id = p.product_id
 AND promo.active = TRUE
 AND promo.valid_from <= CURRENT_DATE;
```

With `LEFT JOIN`, products without a matching promotion can still appear, with `NULL` in the promotion table columns. If you move `promo.active = TRUE` to `WHERE`, unmatched rows may be discarded, changing the result. You need to distinguish **filtering row pairs in `ON`** from **filtering final rows in `WHERE`** when using outer joins; the logical operators are the same, but where they apply is different.

## 12. Application cases: access control and search filters

### 12.1. Access-control filters require exact parentheses

Suppose a system only allows viewing documents **belonging to the current tenant**, and the document must be **public or created by the user**.

Correct way:

```sql
-- Use :tenant_id and :user_id parameters bound by the application.
SELECT document_id, title
FROM documents
WHERE tenant_id = :tenant_id
  AND (
       visibility = 'PUBLIC'
       OR created_by = :user_id
  );
```

Omitting parentheses:

```sql
WHERE tenant_id = :tenant_id
  AND visibility = 'PUBLIC'
   OR created_by = :user_id
```

is interpreted as:

```sql
(tenant_id = :tenant_id AND visibility = 'PUBLIC')
OR created_by = :user_id
```

The `created_by = :user_id` branch is now **no longer constrained by tenant** in the expression. If user IDs are not scoped to tenants by another mechanism, the query could return data outside the intended boundary. This is why access-scope conditions must be clearly grouped and applied to **every branch** of an `OR` expression.

Parenthesizing the query correctly alone is not a substitute for full authorization; the application must still bind parameters to the requester's verified identity and permissions.

### 12.2. Optional search filters

Suppose the user can pick one of two product categories, include only active items, and filter by maximum price:

```sql
SELECT product_id, product_name, category, price
FROM demo_products
WHERE active = TRUE
  AND category IN ('books', 'electronics')
  AND price <= 2000000
ORDER BY product_id;
-- IDs 2, 3.
```

When building dynamic SQL, ensure each `OR` condition group is wrapped in parentheses before joining with mandatory filters via `AND`. User-supplied values must be passed via proper query parameters (*parameter binding*), never concatenated as raw SQL strings, to avoid syntax errors and SQL injection risks.

### 12.3. Negating an exception without altering the main rule

Requirement: "Active products, in stock, **unless** they belong to accessories or cost over 5 million."

If the meaning is to exclude both exception cases, the expression is:

```sql
SELECT product_id, product_name
FROM demo_products
WHERE active = TRUE
  AND stock > 0
  AND NOT (
       category = 'accessories'
       OR price > 5000000
  )
ORDER BY product_id;
-- IDs 3 and 8.
```

By De Morgan's law, the exclusion expression can be written as:

```sql
AND category <> 'accessories'
AND price <= 5000000
```

However, using `NOT (...)` often tracks the requirement "not one of these exceptions" more closely, especially when the exception group involves multiple criteria.

## 13. Performance: correct expressions first, optimization second

Adding `AND`/`OR`/`NOT` does not inherently make a query fast or slow by a fixed formula. The DBMS chooses an execution plan based on indexes, statistics, selectivity, table size, and joins.

Several principles:

1. **Highly selective conditions** can help reduce row counts, but the written order of `AND` is not a guaranteed execution order. Do not reorder lines thinking SQL reads top-to-bottom.
2. **`OR` across multiple columns** sometimes causes the DBMS to combine multiple indexes, perform a table scan, or pick a different plan. Depending on the engine, `UNION`/`UNION ALL` may be considered for suitable cases, but duplicate rows and set semantics must be handled accurately before making that change.
3. **`NOT` and `<>`** can yield large result sets; index effectiveness depends on data distribution and optimizer strategy. There is no universal rule that `NOT` always disables index usage.
4. **Functions on columns** such as `LOWER(name)` or `COALESCE(stock, 0)` may require expression indexes or dedicated mechanisms if queries frequently rely on them.
5. **Parentheses** primarily protect semantics. A good optimizer can recognize equivalent expressions; adding parentheses does not meaningfully make a query "heavier."

PostgreSQL example:

```sql
EXPLAIN
SELECT product_id, product_name
FROM demo_products
WHERE active = TRUE
  AND (category = 'books' OR category = 'electronics')
  AND price < 1000000;
```

`EXPLAIN` shows the estimated plan. On a demo table with only 9 rows, a sequential table scan can be a completely reasonable choice. Do not use results from a tiny test table to conclude that an index or condition style is optimal for millions of records.

## 14. Method for translating natural-language requirements into SQL conditions

You can follow this sequence:

1. **Break the requirement into simple clauses**: for example, "active" → `active = TRUE`; "in stock" → `stock > 0`; "books" → `category = 'books'`.
2. **Identify "all must hold" groups** to join with `AND`.
3. **Identify "at least one holds" groups** to join with `OR`.
4. **Identify excluded parts** and wrap the entire excluded part in `NOT (...)`, or use appropriate negated comparisons.
5. **Wrap `OR` groups in parentheses** whenever there are outer `AND` conditions.
6. **Decide how to handle `NULL`**: should missing data be excluded, accepted, or surfaced separately?
7. **Trace boundary data manually to verify the result**, especially rows matching only one branch, matching both branches, containing `NULL`, and sitting right on threshold boundaries.

Example requirement:

> Select active products that belong to electronics **or** books, priced under 2 million, while excluding out-of-stock products **unless** stock has not yet been recorded.

Breakdown:

```text
A = active = TRUE
B = category = 'electronics' OR category = 'books'
C = price < 2000000
D = stock > 0 OR stock IS NULL

Combined condition: A AND (B) AND C AND (D)
```

SQL:

```sql
SELECT product_id, product_name
FROM demo_products
WHERE active = TRUE
  AND (category = 'electronics' OR category = 'books')
  AND price < 2000000
  AND (stock > 0 OR stock IS NULL)
ORDER BY product_id;
-- ID 3 (SQL Book).
```

ID 2 is active electronics with a low enough price, but `stock = 0`, so it is excluded. ID 6 is a book under 2 million, but `active = FALSE`, so it is excluded. In the sample data, ID 9 has `stock IS NULL`, but does not belong to either category and has unknown `active`, so it is not selected.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `A OR B AND C` when `(A OR B) AND C` was meant | Condition C applies only to branch B | Parenthesize according to business grouping |
| `NOT A AND B` when `NOT (A AND B)` was meant | Negates the wrong scope, producing a different result set | Wrap the entire group in `NOT (...)` |
| Assuming `OR` allows only one branch | Wrongly excludes rows satisfying both A and B | Remember `OR` is inclusive; write XOR explicitly if needed |
| Using `= NULL` or `<> NULL` | Expression usually yields `UNKNOWN` | Use `IS NULL` or `IS NOT NULL` |
| Using `NOT (stock > 0)` to include missing stock | `NULL` is still excluded | Add `OR stock IS NULL` if required by business logic |
| Using `NOT IN` with a set containing `NULL` | May return none of the expected "not in" rows | Control `NULL`s or use `NOT EXISTS` appropriately |
| Relying on `AND` evaluation order to avoid cast errors | DBMS may reorder expressions | Normalize or safely cast separately |
| Writing access-control `OR` outside tenant-scope parentheses | One branch is not constrained by the scope condition | Keep scope conditions outside the `(...)` group |
| Confusing `LEFT JOIN`'s `ON` condition with `WHERE` | Accidentally drops unmatched right-side rows | Clarify whether you are matching pairs or filtering final rows |
| Arbitrarily using `COALESCE` to turn `NULL` into 0 | Hides the "unknown" meaning | Define missing-data semantics explicitly |
| Omitting `ORDER BY` while expecting a fixed order | Row order can change between runs | Add `ORDER BY` and tie-breaker keys when needed |

## 16. Self-practice exercises

### Exercise 1. Checking operator precedence

On the sample table, which products does the following query select?

```sql
SELECT product_id
FROM demo_products
WHERE category = 'books'
   OR category = 'electronics' AND price < 1000000
ORDER BY product_id;
```

**Answer:** IDs **2, 3, 5, 6**. Because `AND` has higher precedence than `OR`, all books are selected (IDs 3, 6), while electronics are only selected if priced under one million (IDs 2, 5). If you want to apply the price cap to both categories, you must use `(category = 'books' OR category = 'electronics') AND price < 1000000`, which leaves IDs **2, 3, 5**.

### Exercise 2. Negation and `NULL`

```sql
SELECT product_id
FROM demo_products
WHERE NOT (stock > 0)
ORDER BY product_id;
```

**Answer:** IDs **2, 4, 6**, because those rows have `stock = 0`, making `stock > 0` evaluate to `FALSE` and its negation `TRUE`. ID 9 has `stock NULL`, so `NOT (stock > 0)` stays `UNKNOWN` and is excluded. To include ID 9, use `stock <= 0 OR stock IS NULL`.

### Exercise 3. Using `AND`/`OR` with parentheses

Requirement: "Active, in stock, and belonging to books or accessories."

**Answer:**

```sql
SELECT product_id, product_name
FROM demo_products
WHERE active = TRUE
  AND stock > 0
  AND (category = 'books' OR category = 'accessories')
ORDER BY product_id;
-- IDs 3 (SQL Book) and 7 (USB Cable).
```

### Exercise 4. Applying De Morgan's Law

Rewrite `NOT (category = 'books' OR price > 1000000)` without using `NOT` outside the group.

**Answer** when both `category` and `price` are `NOT NULL`:

```sql
category <> 'books'
AND price <= 1000000
```

The semantics remain equivalent when expressions produce `UNKNOWN` under SQL logic, but if the goal is to include rows with `NULL` values, you must add explicit handling with `IS NULL`.

### Exercise 5. Catching a scope-condition bug

```sql
WHERE tenant_id = :tenant_id
  AND status = 'PUBLIC'
   OR owner_id = :user_id
```

**Question:** why can this clause be wrong, and how do you fix it?

**Answer:** `OR owner_id = :user_id` falls outside the tenant condition due to operator precedence. If both options must belong to the current tenant, write:

```sql
WHERE tenant_id = :tenant_id
  AND (status = 'PUBLIC' OR owner_id = :user_id)
```

Application authorization must also verify that the tenant/user parameters are actually permitted; parentheses only ensure the SQL expression expresses the intended scope.

## Conclusion

`AND` connects **simultaneous** requirements, `OR` connects alternatives where **at least one** must hold, and `NOT` negates a condition or group of conditions. When mixing operators, **`NOT` takes precedence over `AND`, and `AND` takes precedence over `OR`**, making parentheses essential for SQL statements to express business logic accurately.

SQL conditions operate under **three-valued logic**: `NULL` can lead to `UNKNOWN`, and `WHERE` retains only rows whose condition is `TRUE`. To write reliable filters, group expressions by meaning, define how missing data is handled, check boundary cases, and avoid relying on implicit evaluation order across logical branches. These habits make queries easier to read, easier to maintain, and safe from silent result bugs in real-world applications.
