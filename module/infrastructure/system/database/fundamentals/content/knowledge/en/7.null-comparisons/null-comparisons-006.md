# NULL in Filter Conditions, Negation, and NOT IN

Suppose a sales system needs to filter **orders that do not use discount code `SALE10`**. A developer writes:

```sql
SELECT order_id
FROM orders
WHERE NOT (discount_code = 'SALE10');
```

The query returns orders using codes other than `SALE10`, yet **does not return orders without a discount code**, if those are stored as `NULL`. The result can be surprising: “not using `SALE10`” in everyday language seems to include having no code at all, whereas SQL must obey **`NULL`'s three-valued logic**.

Another, more dangerous trap appears in `NOT IN`: just **a single `NULL` value** in the list or subquery can prevent rows that match none of the real values from **being selected**. This lesson explains how that works and how to fix it properly according to business requirements.

In the **NULL and Comparisons** chapter of the **DATABASE_FUNDAMENTALS** module, understanding `NULL` is fundamental to writing accurate SQL, designing columns and integrity constraints, joining tables by keys, controlling missing data, and building reliable reporting queries. The examples below use standard SQL with PostgreSQL as the illustrative context; a few syntax details and optimizations may vary by DBMS.

## 1. What Does NULL Represent?

`NULL` is a marker that **no definite value is stored for that attribute**. It does not implicitly mean “false”, “no”, “zero”, or “empty string”.

| Stored Value | Interpretation in the Discount Code Example |
| --- | --- |
| `'SALE10'` | Order recorded with code `SALE10`. |
| `'VIP'` | Order recorded with code `VIP`. |
| `''` | Empty string; if allowed to be stored, its meaning must be defined by the application. |
| `NULL` | No definite discount code in the column; may mean “not applicable”, “unknown”, or “not yet recorded” depending on the data contract. |

The last point is crucial: **SQL does not automatically know why data is missing**. If you need to distinguish “no code”, “not checked yet”, and “corrupted data”, a nullable column may not suffice. An extra status column or input validation rules may be required to clarify the meaning.

In SQL expressions:

- `2 = 2` yields `TRUE`.
- `2 = 3` yields `FALSE`.
- `2 = NULL`, `NULL = 2`, and `NULL = NULL` all yield **UNKNOWN** under ordinary SQL comparison semantics.

`UNKNOWN` is a **truth-value result of an expression**, not an actual boolean value stored in a column. Using `IS NULL` is the direct way to check for missing-value status.

## 2. Three Truth Values: TRUE, FALSE, and UNKNOWN

SQL applies **three-valued logic** in conditional expressions involving `NULL`. Three outcomes are possible:

| Condition Result | Meaning in SQL |
| --- | --- |
| **TRUE** | The condition is determined to be true. |
| **FALSE** | The condition is determined to be false. |
| **UNKNOWN** | Cannot determine true or false under SQL logic rules. |

### 2.1. Negation NOT

| Condition `p` | `NOT p` |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Therefore, `NOT (discount_code = 'SALE10')` **does not turn** an UNKNOWN result into TRUE. When `discount_code` is `NULL`, the comparison `discount_code = 'SALE10'` is UNKNOWN; negating it remains UNKNOWN.

### 2.2. AND and OR

| `p AND q` | q = TRUE | q = FALSE | q = UNKNOWN |
| --- | --- | --- | --- |
| p = TRUE | TRUE | FALSE | UNKNOWN |
| p = FALSE | FALSE | FALSE | FALSE |
| p = UNKNOWN | UNKNOWN | FALSE | UNKNOWN |

| `p OR q` | q = TRUE | q = FALSE | q = UNKNOWN |
| --- | --- | --- | --- |
| p = TRUE | TRUE | TRUE | TRUE |
| p = FALSE | TRUE | FALSE | UNKNOWN |
| p = UNKNOWN | TRUE | UNKNOWN | UNKNOWN |

These tables help verify combinations properly:

- `FALSE AND UNKNOWN` is FALSE: one already-false condition makes the entire AND false.
- `TRUE OR UNKNOWN` is TRUE: one true condition makes the entire OR true.
- `TRUE AND UNKNOWN` and `FALSE OR UNKNOWN` are both UNKNOWN.
- `NOT UNKNOWN` remains UNKNOWN.

**You cannot equate UNKNOWN with FALSE in all logical operations.** They only have the same effect in certain filtering contexts, notably `WHERE`.

### 2.3. WHERE Keeps Only Rows Resulting in TRUE

Suppose a `WHERE` condition is evaluated as follows:

| Record | Condition Result | Does `WHERE` Keep the Row? |
| --- | --- | --- |
| A | TRUE | Yes |
| B | FALSE | No |
| C | UNKNOWN | No |

Because `WHERE` keeps only **TRUE**, an excluded row **does not mean** the condition was proven FALSE; it may also have been UNKNOWN.

This explains nearly all common filtering bugs involving `NULL`, `NOT`, and `NOT IN`.

## 3. Sample Data: Orders and Customers

So the examples can be verified, suppose we create three tables. Here is an illustrative SQL schema:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(80) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    status VARCHAR(20) NOT NULL,
    discount_code VARCHAR(20),
    delivered_at DATE
);

CREATE TABLE blocked_customers (
    entry_id BIGINT PRIMARY KEY,
    customer_id BIGINT
);

INSERT INTO customers (customer_id, full_name) VALUES
    (1, 'Lan'),
    (2, 'Minh'),
    (3, 'Hòa'),
    (4, 'An');

INSERT INTO orders
    (order_id, customer_id, status, discount_code, delivered_at)
VALUES
    (101, 1, 'paid',      NULL,     NULL),
    (102, 2, 'shipped',   'SALE10', NULL),
    (103, 1, 'delivered', NULL,    '2026-12-10'),
    (104, 3, 'cancelled', 'VIP',    NULL),
    (105, 4, 'pending',   NULL,     NULL);

INSERT INTO blocked_customers (entry_id, customer_id) VALUES
    (1, 2),
    (2, NULL);
```

The `orders` dataset currently has:

| order_id | customer_id | status | discount_code | delivered_at |
| ---: | ---: | --- | --- | --- |
| 101 | 1 | paid | **NULL** | NULL |
| 102 | 2 | shipped | SALE10 | NULL |
| 103 | 1 | delivered | **NULL** | 2026-12-10 |
| 104 | 3 | cancelled | VIP | NULL |
| 105 | 4 | pending | **NULL** | NULL |

And `blocked_customers` has two rows:

| entry_id | customer_id |
| ---: | ---: |
| 1 | 2 |
| 2 | **NULL** |

`blocked_customers.customer_id` intentionally **allows `NULL`** to illustrate missing or uncleaned data. In real business design, if a “blocked customer” entry must have a customer ID, use `NOT NULL` and control source data. This lesson keeps `NULL` to analyze query consequences.

## 4. Comparing with =, <>, IS NULL, and IS NOT NULL

### 4.1. Ordinary Comparisons Do Not Recognize NULL

The following query **returns no orders**:

```sql
SELECT order_id
FROM orders
WHERE discount_code = NULL;
```

Even for orders 101, 103, and 105 which have `discount_code IS NULL`, `discount_code = NULL` evaluates to UNKNOWN, not TRUE.

The same happens with inequality:

```sql
SELECT order_id
FROM orders
WHERE discount_code <> NULL;
```

The result is still **zero rows**. The `<>` operator cannot by itself find “non-NULL values”.

### 4.2. Using IS NULL and IS NOT NULL

Find orders **without a discount code value**:

```sql
SELECT order_id
FROM orders
WHERE discount_code IS NULL
ORDER BY order_id;
```

Result: **101, 103, 105**.

Find orders with a **definite discount code**:

```sql
SELECT order_id
FROM orders
WHERE discount_code IS NOT NULL
ORDER BY order_id;
```

Result: **102, 104**.

| Condition | When Column Is `'VIP'` | When Column Is `NULL` |
| --- | --- | --- |
| `col = 'SALE10'` | FALSE | UNKNOWN |
| `col <> 'SALE10'` | TRUE | UNKNOWN |
| `NOT (col = 'SALE10')` | TRUE | UNKNOWN |
| `col IS NULL` | FALSE | TRUE |
| `col IS NOT NULL` | TRUE | FALSE |

`IS NULL` and `IS NOT NULL` are **predicates testing missing-value status**, always returning TRUE or FALSE under ordinary SQL semantics.

### 4.3. When “Not Equal to X” Includes NULL?

Ask: Do **“orders not using code `SALE10`”** include orders with no discount code?

If **excluding missing values**, write:

```sql
SELECT order_id
FROM orders
WHERE discount_code <> 'SALE10'
ORDER BY order_id;
```

Result: **104**. These are orders with a **known code different from `SALE10`**.

If **including orders missing a discount code**, express:

```sql
SELECT order_id
FROM orders
WHERE discount_code <> 'SALE10'
   OR discount_code IS NULL
ORDER BY order_id;
```

Result: **101, 103, 104, 105**.

Both SQL statements can be valid; the difference is **the business definition for `NULL`**.

## 5. NOT Negation Is Not Simply “Get All Remaining Rows”

Consider the query:

```sql
SELECT order_id
FROM orders
WHERE discount_code = 'SALE10';
```

It returns **102**.

Change it to a negation:

```sql
SELECT order_id
FROM orders
WHERE NOT (discount_code = 'SALE10');
```

The result has only **104**, not the other four orders. Orders 101, 103, and 105 have `NULL`, making the negated condition **UNKNOWN**, so `WHERE` excludes them.

| order_id | discount_code | `col = 'SALE10'` | `NOT (col = 'SALE10')` | Kept in Negated Query? |
| ---: | --- | --- | --- | --- |
| 101 | NULL | UNKNOWN | UNKNOWN | No |
| 102 | SALE10 | TRUE | FALSE | No |
| 103 | NULL | UNKNOWN | UNKNOWN | No |
| 104 | VIP | FALSE | TRUE | Yes |
| 105 | NULL | UNKNOWN | UNKNOWN | No |

### 5.1. Negating Combined AND/OR Expressions

Example needing to filter orders that are **not cancelled and do not use SALE10**, under the rule that **orders without a code count as not using SALE10**.

Written concisely:

```sql
SELECT order_id
FROM orders
WHERE NOT (
    status = 'cancelled'
    OR discount_code = 'SALE10'
);
```

**Returns zero rows.** Orders 101, 103, and 105 have `status = 'cancelled'` as FALSE, but `discount_code = 'SALE10'` as UNKNOWN. Thus `FALSE OR UNKNOWN` is UNKNOWN; `NOT UNKNOWN` remains UNKNOWN.

Written correctly per the stated rule:

```sql
SELECT order_id
FROM orders
WHERE status <> 'cancelled'
  AND (
      discount_code <> 'SALE10'
      OR discount_code IS NULL
  )
ORDER BY order_id;
```

Result: **101, 103, 105**.

### 5.2. De Morgan's Laws Still Hold, But UNKNOWN Does Not Disappear

In ordinary SQL three-valued logic, the following two expressions are equivalent in truth value:

```sql
NOT (p OR q)
(NOT p) AND (NOT q)
```

Similarly:

```sql
NOT (p AND q)
(NOT p) OR (NOT q)
```

However, **rewriting using De Morgan's laws does not turn UNKNOWN into TRUE**. If `p` or `q` can be UNKNOWN, the equivalent sides can still evaluate to UNKNOWN.

When using `AND`, `OR`, `NOT`, **use parentheses** to clarify intent and avoid relying on operator precedence when code is edited later.

## 6. IN Tests Membership; NOT IN Can Trigger a NULL Trap

`IN` is shorthand for checking whether an expression matches **at least one** value in a set:

```sql
discount_code IN ('SALE10', 'VIP')
```

For values **containing no `NULL`**, you can picture:

```text
x IN (a, b)     logically equivalent to (x = a) OR (x = b)
x NOT IN (a, b) logically equivalent to (x <> a) AND (x <> b)
```

With `NULL`, inner comparisons can be UNKNOWN, causing `IN` or `NOT IN` to also become UNKNOWN.

### 6.1. What Does One NULL on the Right-Hand Side Change?

Consider:

```sql
SELECT 1
WHERE 1 NOT IN (2, NULL);
```

Intuition might say “1 differs from 2 and does not match NULL, so select 1”. Yet SQL evaluates:

```text
1 NOT IN (2, NULL)
≡ (1 <> 2) AND (1 <> NULL)
≡ TRUE AND UNKNOWN
≡ UNKNOWN
```

`WHERE` does not retain rows with UNKNOWN conditions, so the query returns zero rows.

| Expression | `IN` Result | `NOT IN` Result |
| --- | --- | --- |
| `2 IN (2, NULL)` | TRUE | FALSE |
| `1 IN (2, NULL)` | UNKNOWN | UNKNOWN |
| `NULL IN (2, NULL)` | UNKNOWN | UNKNOWN |
| `1 IN (2, 4)` | FALSE | TRUE |
| `2 IN (2, 4)` | TRUE | FALSE |

**Rule:** if the right-hand set of `NOT IN` contains `NULL`, a left-hand value **matching no definite value** leads to UNKNOWN, rather than automatically TRUE. If there is already an equal value, `NOT IN` is FALSE.

### 6.2. Trap with NOT IN Subqueries

Requirement: **“Retrieve customers who are not in the blocked list.”**

Written as:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers AS b
)
ORDER BY c.customer_id;
```

The right-hand set from `blocked_customers` is **`{2, NULL}`**.

| Customer | Compared to 2 | Compared to NULL | `NOT IN` Result | Kept? |
| --- | --- | --- | --- | --- |
| Lan (ID 1) | `1 <> 2` → TRUE | `1 <> NULL` → UNKNOWN | UNKNOWN | No |
| Minh (ID 2) | `2 <> 2` → FALSE | `2 <> NULL` → UNKNOWN | FALSE | No |
| Hòa (ID 3) | TRUE | UNKNOWN | UNKNOWN | No |
| An (ID 4) | TRUE | UNKNOWN | UNKNOWN | No |

**Result: zero rows**, even though only ID 2 is blocked according to definite data.

```mermaid
flowchart TD
    A["customer_id NOT IN (2, NULL)"] --> B{"Matches a definite value?"}
    B -->|Yes, e.g., ID 2| C["FALSE: do not select"]
    B -->|No, e.g., ID 1| D["Must compare against NULL"]
    D --> E["UNKNOWN"]
    E --> F["WHERE excludes row"]
    G["Solution: NOT EXISTS or filter NULL from right set"] --> H["Selects accurately per business semantics"]
```

This consequence is particularly likely when the exclusion list comes from **a nullable column in a subquery** and the author does not control source data quality.

### 6.3. Special Case: Empty Right-Hand Set

Do not memorize the wrong rule that “when the left operand is `NULL`, `NOT IN` **always** returns UNKNOWN”. If the **right-hand subquery has zero rows**, `IN` against an empty set is FALSE and `NOT IN` is TRUE, even when the left side is `NULL`.

Example:

```sql
SELECT CASE
    WHEN NULL NOT IN (
        SELECT b.customer_id
        FROM blocked_customers AS b
        WHERE 1 = 0
    )
    THEN 'TRUE'
    ELSE 'NOT_TRUE'
END AS result;
```

The result is **`TRUE`** because the subquery is guaranteed empty.

Similarly, `NOT EXISTS` with an empty subquery also returns TRUE. This is a property of **empty-set membership testing**; no direct `NULL <> value` comparison is performed.

## 7. Safer Alternatives: NOT EXISTS, Filtering NULL, and Anti-Join

A proper exclusion query must define **which relationship counts as a match**. For “customers not blocked by customer ID”, IDs must be equal and `NULL` data in the blocklist must not be treated as a valid customer ID.

### 7.1. NOT EXISTS: Checking That No Matching Row Exists

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result:

| customer_id | full_name |
| ---: | --- |
| 1 | Lan |
| 3 | Hòa |
| 4 | An |

**Why does it work?** For customers 1, 3, and 4, the subquery finds no row where `b.customer_id = c.customer_id` is TRUE. The row `b.customer_id IS NULL` does not satisfy equality, so it produces no match. `NOT EXISTS` returns TRUE when **there is no matching row**.

`EXISTS` / `NOT EXISTS` returns TRUE or FALSE depending on **whether the subquery has rows**, without getting “tainted by UNKNOWN” just because some row's column is `NULL`. Conditions inside the subquery still use normal three-valued logic.

`SELECT 1` simply notes that **no specific column value is needed**, because `EXISTS` checks row existence; `SELECT *` generally has the same semantics here.

### 7.2. Filtering NULL Out of the Right-Hand Set Before Using NOT IN

If the **left-hand column is guaranteed `NOT NULL`**, such as `customers.customer_id` being a primary key, you can use:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers AS b
    WHERE b.customer_id IS NOT NULL
)
ORDER BY c.customer_id;
```

The result is also **1, 3, 4**. The `IS NOT NULL` filter removes the value that could cause `NOT IN` to return UNKNOWN for non-matching customers.

**Note:** this approach still requires considering **`NULL` on the left-hand side** if the compared column allows missing values. With a nullable left side and a non-empty right set, `NULL NOT IN (...)` still typically yields UNKNOWN; `NOT EXISTS` instead may treat a left row missing an ID as “no matching row”. Explicitly define whether records missing IDs should be included in the result.

### 7.3. LEFT JOIN ... IS NULL to Select Unmatched Rows

Another way to express it:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN blocked_customers AS b
    ON b.customer_id = c.customer_id
WHERE b.entry_id IS NULL
ORDER BY c.customer_id;
```

Result: **1, 3, 4**.

Here `b.entry_id` is a primary key that **cannot be `NULL` when a matching row `b` genuinely exists**. Thus `b.entry_id IS NULL` is a reliable signal that `LEFT JOIN` found no corresponding row.

Do not arbitrarily pick **a nullable right-side column** to test for non-match: if that column is `NULL` in a real matched row, `WHERE right_column IS NULL` could mistakenly retain the row.

### 7.4. Which One to Choose?

| Approach | When Easy to Use | Conditions to Verify |
| --- | --- | --- |
| `NOT EXISTS` with key correlation | Good default to express “no matching record exists”. | Define the match condition accurately, especially with nullable keys and `NULL` semantics. |
| `NOT IN` + `IS NOT NULL` filter in subquery | Left side guaranteed non-`NULL`; want to keep `NOT IN`. | Subquery returns no `NULL`; consider empty right set and nullable left side. |
| `LEFT JOIN ... WHERE right_non_null_key IS NULL` | Need to express an anti-join using a left join. | Test using a right-side column guaranteed non-`NULL` when matched. |

No approach is always faster in every DBMS. The DBMS may optimize these forms into equivalent **anti-joins** depending on constraints, statistics, and indexes. To decide on performance, inspect the **execution plan** on real data; first choose the **correct semantics**.

## 8. NULL on the Left-Hand Side: Clarify “Unmatched” vs. “Missing Identifier”

Suppose a data import system has an `external_orders` table with a nullable `customer_id` column. There are two different business requirements:

1. **Exclude blocked customers; records with unknown customer belong to a verification queue**. In this case, you may need to **separately exclude rows with `customer_id IS NULL`** from the valid list query.
2. **Only find records without a match in the blocklist**, even when the customer ID is unknown. Here `NOT EXISTS` with ordinary `=` can retain rows missing an ID, because no comparison evaluates to TRUE.

Example for the first case:

```sql
SELECT e.external_order_id
FROM external_orders AS e
WHERE e.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers AS b
      WHERE b.customer_id = e.customer_id
  );
```

`external_orders` is a **hypothetical table** in this example. The condition `e.customer_id IS NOT NULL` explicitly states that records missing an ID are not considered valid customers.

### 8.1. NULL-Safe Comparison: IS DISTINCT FROM

Some SQL systems, including PostgreSQL, support:

```sql
a IS DISTINCT FROM b
a IS NOT DISTINCT FROM b
```

These two predicates handle `NULL` with deterministic comparison results:

| a | b | `a = b` | `a IS NOT DISTINCT FROM b` | `a IS DISTINCT FROM b` |
| --- | --- | --- | --- | --- |
| 1 | 1 | TRUE | TRUE | FALSE |
| 1 | 2 | FALSE | FALSE | TRUE |
| 1 | NULL | UNKNOWN | FALSE | TRUE |
| NULL | NULL | UNKNOWN | TRUE | FALSE |

If business logic wants to treat **two `NULL` values as the same missing value** during matching, `IS NOT DISTINCT FROM` can be used. For instance:

```sql
SELECT e.external_order_id
FROM external_orders AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id IS NOT DISTINCT FROM e.customer_id
);
```

In this example, a row `b.customer_id IS NULL` will **match** a row `e.customer_id IS NULL`; therefore `NOT EXISTS` excludes rows missing an ID. This is **a specific business rule**, not a default true in every case.

DBMSs differ in support for `NULL`-safe comparison syntax. When SQL portability is needed, verify syntax and behavior on the target system.

### 8.2. COALESCE Can Mask Business Differences

`COALESCE(x, fallback)` returns the first non-`NULL` value. Example:

```sql
SELECT order_id,
       COALESCE(discount_code, 'NO_CODE') AS display_discount
FROM orders
ORDER BY order_id;
```

This function is useful for **displaying labels** or intentionally mapping missing values. However:

```sql
COALESCE(discount_code, 'NONE') <> 'SALE10'
```

only matches the semantics “missing code is treated as a code other than SALE10” if `'NONE'` is a chosen placeholder symbol and does not collide with real business codes. Do not automatically convert `NULL` to `0` or `FALSE` in every calculation: “unknown”, “absent”, and “zero” can be three distinct cases.

## 9. NULL in JOINs: ON and WHERE Conditions Can Change Results

With **INNER JOIN**, rows participate in the join only when the `ON` condition is TRUE. If comparing two equal values where one side is `NULL`, the expression is typically UNKNOWN, so no match is produced.

With **LEFT JOIN**, the difference is even clearer: left-hand rows are still preserved when there is no matching right-hand row, and right-hand columns are filled with `NULL`.

Example needing to display **all customers** along with blocklist ID if any:

```sql
SELECT c.customer_id, c.full_name, b.entry_id
FROM customers AS c
LEFT JOIN blocked_customers AS b
  ON b.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Customer 2 has `entry_id = 1`; customers 1, 3, and 4 have `entry_id IS NULL` because they did not match.

If a filter on the right side is placed in `WHERE`:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN blocked_customers AS b
  ON b.customer_id = c.customer_id
WHERE b.customer_id = 2;
```

unmatched rows are eliminated because `b.customer_id` is `NULL`, so the left join in this example **produces results similar to an inner join when filtered**. This filter does not preserve all customers as originally intended.

If you want to **keep all customers**, while joining right-hand info only when the blocked ID is 2, place the extra condition in `ON`:

```sql
SELECT c.customer_id, c.full_name, b.entry_id
FROM customers AS c
LEFT JOIN blocked_customers AS b
  ON b.customer_id = c.customer_id
 AND b.customer_id = 2
ORDER BY c.customer_id;
```

**Distinction:** `ON` defines the matching condition, whereas `WHERE` filters the result rows after logical joining. With outer joins, moving a condition from `ON` to `WHERE` can change the row set, especially when columns on the unmatched side contain `NULL`.

## 10. NULL in CHECK, HAVING, and Aggregate Functions

UNKNOWN handling differs by SQL context; do not apply `WHERE`'s rule mechanically everywhere.

### 10.1. CHECK Typically Accepts UNKNOWN

Example:

```sql
CREATE TABLE discount_rules (
    rule_id BIGINT PRIMARY KEY,
    percent_off DECIMAL(5, 2),
    CHECK (percent_off >= 0 AND percent_off <= 100)
);
```

If `percent_off` is `NULL`, the `CHECK` expression can evaluate to UNKNOWN, yet **a `CHECK` constraint in ordinary SQL does not treat UNKNOWN as a violation**. To require a percentage to be present, additionally declare:

```sql
percent_off DECIMAL(5, 2) NOT NULL
```

This is why `CHECK (col IN (...))` cannot replace `NOT NULL` when a column is required.

### 10.2. HAVING Also Keeps Only Groups Where the Condition Is TRUE

With a summary table or grouped query, `HAVING` filters groups whose condition is TRUE. A `HAVING` expression yielding UNKNOWN does not keep that group.

For example:

```sql
SELECT customer_id, MAX(delivered_at) AS latest_delivery
FROM orders
GROUP BY customer_id
HAVING MAX(delivered_at) >= DATE '2026-12-01';
```

Only customer **1** has a delivered order with a definite `delivered_at` on or after 2026-12-01. For customers with only `NULL` in `delivered_at`, `MAX(delivered_at)` returns `NULL`, the comparison is UNKNOWN, and the group is excluded.

### 10.3. COUNT(*) and COUNT(col) Differ

```sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(discount_code) AS orders_with_known_code
FROM orders;
```

Result:

| total_orders | orders_with_known_code |
| ---: | ---: |
| 5 | 2 |

`COUNT(*)` counts every row; `COUNT(discount_code)` counts only non-`NULL` values. Many aggregate functions like `SUM`, `AVG`, and `MAX` usually ignore `NULL` values; if there are no definite input values, the result of many such aggregate functions can be `NULL`, whereas `COUNT` returns a count.

Therefore, when analyzing metrics, distinguish “no measured data”, “measured result equal to 0”, and “no record”.

## 11. Design Practices to Reduce NOT IN and Negation Bugs

Best practices do not lie only in SQL; they start with **the schema and data rules**.

1. **Use `NOT NULL` for required data.** If a row in the blocklist must have a customer ID, `blocked_customers.customer_id` should be strictly controlled, and may need a foreign key or unique constraint.
2. **Define the meaning of `NULL`.** If one column shares `NULL` for “not applicable”, “unknown”, and “sync error”, queries and reports become hard to interpret properly.
3. **Use `IS NULL` / `IS NOT NULL` to check for missing values.** Do not substitute `= NULL` or `<> NULL`.
4. **For set-exclusion queries, prefer expressing “no matching row exists” with `NOT EXISTS`** when appropriate. If using `NOT IN`, check for `NULL` on both sides and the empty right-set case.
5. **Write negated conditions alongside missing-data semantics.** `NOT (x = a)` does not mean including all `x IS NULL` rows.
6. **Use safe parameterization from the application** and handle empty input lists intentionally. Syntax like `IN ()` is invalid in many DBMSs; do not construct SQL via uncontrolled string concatenation.
7. **Test with edge-case data.** Every filter query should have test cases for matching values, non-matching values, left-side `NULL`, right-side `NULL`, and empty right-hand sets.
8. **Measure performance on real data.** `NOT EXISTS`, anti-join, and `NOT IN` may be transformed by the optimizer in different ways. Data types, indexes, and correlation conditions affect the execution plan.

In particular, **do not “fix” query bugs by automatically changing every `NULL` to a default value**. This can lose information about missing data, leading to inaccurate reports or unclear business contracts.

### A Verification Flow When a Query Returns Too Few Rows

```mermaid
flowchart TD
    A["WHERE or HAVING returns too few rows"] --> B["Are there nullable columns or subquery results?"]
    B -->|Yes| C["Evaluate TRUE / FALSE / UNKNOWN on sample data"]
    B -->|No| D["Check JOIN, conditions, and datasets"]
    C --> E{"Using NOT, <> or NOT IN?"}
    E -->|Yes| F["Clarify meaning of NULL on both sides"]
    E -->|No| G["Check IS NULL, AND, OR, parentheses, and ON/WHERE"]
    F --> H["Consider NOT EXISTS, filtering NULL, or null-safe predicates"]
    G --> I["Write query reflecting exact business logic"]
    H --> I
    D --> I
    I --> J["Test match / non-match / NULL / empty cases"]
```

## 12. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “`NULL` is `FALSE`.” | `NULL` indicates no definite value; comparisons can yield UNKNOWN. |
| “`NULL = NULL` is TRUE.” | Ordinary equality comparison with `NULL` yields UNKNOWN; use `IS NULL` or an appropriate null-safe predicate. |
| “`WHERE col <> 'X'` also gets `NULL` rows.” | `NULL` rows yield UNKNOWN and are not kept by `WHERE`. |
| “`NOT` turns all filtered-out cases into selected ones.” | `NOT UNKNOWN = UNKNOWN`, so negation does not automatically include rows missing data. |
| “`NOT IN` is always safe to exclude all rows from a subquery.” | A single `NULL` on the right can turn all non-matching values into UNKNOWN. |
| “Adding `IS NOT NULL` in the subquery is always enough.” | Must consider nullable left side and semantics when the right set is empty. |
| “`NOT EXISTS` automatically treats two `NULL`s as equal.” | With `a = b`, two `NULL`s do not create a TRUE match; a null-safe predicate is needed if business logic considers them a match. |
| “`LEFT JOIN` and filtering the right column in `WHERE` always preserves all left rows.” | Filters in `WHERE` can eliminate unmatched rows because right-side columns are `NULL`. |
| “`CHECK` rejects rows with an UNKNOWN expression.” | In ordinary SQL, `CHECK` accepts TRUE or UNKNOWN; add `NOT NULL` when needed. |
| “`COUNT(col)` counts all records.” | It counts non-`NULL` values; `COUNT(*)` counts all rows. |

## 13. Worked Practice Exercises

### Exercise 1 — Finding Missing Values Properly

With the `orders` table, which statement retrieves orders without a `discount_code`?

```sql
-- A
SELECT order_id FROM orders WHERE discount_code = NULL;

-- B
SELECT order_id FROM orders WHERE discount_code IS NULL;
```

**Answer:** B. The result is **101, 103, 105**. Statement A yields UNKNOWN on each row, keeping none.

### Exercise 2 — Negating a Condition

Query:

```sql
SELECT order_id
FROM orders
WHERE NOT (discount_code = 'SALE10');
```

Which orders does it return, and how do you also get `discount_code IS NULL` orders?

**Answer:** Returns only **104**. To include orders missing a code:

```sql
SELECT order_id
FROM orders
WHERE discount_code <> 'SALE10'
   OR discount_code IS NULL
ORDER BY order_id;
```

The result is **101, 103, 104, 105**.

### Exercise 3 — Computing Truth Values

Given `p = UNKNOWN`, `q = FALSE`. Compute:

1. `NOT p`.
2. `p AND q`.
3. `p OR q`.
4. `NOT (p OR q)`.

**Answer:** **UNKNOWN, FALSE, UNKNOWN, UNKNOWN**, respectively.

### Exercise 4 — NOT IN with NULL in the Right-Hand Set

Evaluate `3 NOT IN (1, 2, NULL)` and `2 NOT IN (1, 2, NULL)`.

**Answer:** The first expression yields **UNKNOWN** because 3 matches no known value yet still compares against `NULL`. The second expression yields **FALSE** because `2` matches the left-hand side.

### Exercise 5 — Fixing the Blocklist Query

Why does the query below return zero customers even though only ID 2 is blocked according to definite data?

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id FROM blocked_customers
);
```

**Answer:** The subquery also returns `NULL`; `NOT IN` for non-matching customers becomes UNKNOWN. It can be fixed with:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **1, 3, 4**.

### Exercise 6 — NULL on the Left-Hand Side

An external import table has `customer_id = NULL`. Should you conclude “this customer is not blocked” merely because `NOT EXISTS` finds no matching ID?

**Answer:** Not enough business information to conclude that. `NOT EXISTS` with `b.customer_id = e.customer_id` can return TRUE because no comparison evaluates to TRUE. If customers **without an ID** must be held for separate review, filter `e.customer_id IS NOT NULL` when building the valid customer list.

### Exercise 7 — CHECK with a Nullable Column

Does the declaration:

```sql
percent_off DECIMAL(5, 2)
    CHECK (percent_off BETWEEN 0 AND 100)
```

prevent `NULL`?

**Answer:** Not under ordinary SQL `CHECK` semantics. If the column must have a percentage number, add `NOT NULL`.

### Exercise 8 — LEFT JOIN and Identifying “No Match”

Why should an anti-join query test `b.entry_id IS NULL`, where `entry_id` is a non-`NULL` primary key, rather than testing a nullable right-side description column?

**Answer:** A genuinely matched row `b` always has a non-`NULL` `entry_id`; when unmatched, `LEFT JOIN` generates `NULL` values on the right side. If you test a nullable description column, a genuinely matched row whose description lacks a value could be misidentified as “unmatched”.

## Key Takeaways

**`NULL` does not mean `FALSE`.** When using comparisons, `NOT`, `AND`, `OR`, and `IN`/`NOT IN`, SQL can produce **UNKNOWN**; `WHERE` retains only rows whose condition is **TRUE**. Thus, negating a condition does not necessarily retrieve all remaining rows.

**`NOT IN` especially requires controlling `NULL` values in the right-hand set.** For “no related row exists” problems, `NOT EXISTS` usually expresses intent more clearly; when using `NOT IN`, ensure the right set contains no `NULL` and understand how a nullable left side is handled. Finally, let **the business meaning of missing data** decide whether to include or exclude a row—and express that rule explicitly in SQL.
