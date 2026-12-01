# `IN`, `NOT IN`, and Value Lists

In SQL, the **`IN`** condition checks whether a value matches **at least one element of a set of values**. The **`NOT IN`** condition tests the negation of that check. These are commonly used filtering tools in `WHERE`, `HAVING`, `JOIN` conditions, and `CASE` expressions whenever a problem involves multiple accepted or excluded values.

For example, instead of writing `status = 'PAID' OR status = 'SHIPPED'`, you can write `status IN ('PAID', 'SHIPPED')`. However, do not rush to infer that `NOT IN` always returns all remaining rows: in SQL, **`NULL` can cause comparisons to evaluate to `UNKNOWN`**, and `WHERE` only retains rows where the condition is `TRUE`. That exact behavior creates one of the most common pitfalls when using `NOT IN` with lists or subqueries.

This lesson belongs to the **Filter Conditions** section of Database SQL and covers meaning, syntax, differences from `OR`/`AND`, interaction with `NULL`, subqueries, dynamic lists, parameterization, and optimization considerations. Hands-on examples use **PostgreSQL**; the core logical principles apply to SQL in general, while array syntax or parameter binding mechanisms can vary across DBMSs.

## 1. Basic syntax: selecting and excluding values

Common syntax:

```sql
expression IN (value_1, value_2, value_3, ...)

expression NOT IN (value_1, value_2, value_3, ...)
```

When querying an orders table:

```sql
-- Select orders with paid or shipped status.
SELECT order_id, status
FROM orders
WHERE status IN ('PAID', 'SHIPPED');

-- Exclude orders with canceled or pending status.
SELECT order_id, status
FROM orders
WHERE status NOT IN ('CANCELED', 'PENDING');
```

In both cases, SQL compares **the value of the left-hand expression** against the values in the right-hand list. The list must be enclosed in parentheses. An element can be a constant, parameter, expression returning a compatible value, or a value set provided by a subquery.

### 1.1. `IN` corresponds closely to multiple `OR` conditions

For operands without `NULL` and with the same comparison semantics, the clause:

```sql
WHERE status IN ('PAID', 'SHIPPED')
```

is logically equivalent to:

```sql
WHERE status = 'PAID'
   OR status = 'SHIPPED'
```

Therefore, `IN` is usually easier to read when checking multiple values of **the same expression**. Adding elements to the list does not require repeating the column name.

### 1.2. `NOT IN` corresponds closely to multiple `AND` conditions

For a list of known values:

```sql
WHERE status NOT IN ('CANCELED', 'PENDING')
```

is equivalent to:

```sql
WHERE status <> 'CANCELED'
  AND status <> 'PENDING'
```

The key point is **`AND`**, not `OR`. If you use `OR` in the negated expression, nearly every known status will pass:

```sql
-- Wrong for excluding both statuses:
WHERE status <> 'CANCELED'
   OR status <> 'PENDING'
```

An order with status `CANCELED` is still different from `PENDING`, so the second branch is TRUE; a `PENDING` order is still different from `CANCELED`, so the first branch is TRUE. `NOT IN` accurately expresses "not equal to any forbidden element" when the list does not trigger the `NULL` trap.

## 2. Self-contained PostgreSQL dataset

To observe each case precisely, create two temporary tables in a PostgreSQL session:

```sql
CREATE TEMP TABLE demo_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TEMP TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_customers(customer_id),
    status TEXT NULL,
    payment_method TEXT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    order_date DATE NOT NULL
);

INSERT INTO demo_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO demo_orders
    (order_id, customer_id, status, payment_method, total_amount, order_date)
VALUES
    (101, 1, 'PAID',     'CARD',     150.00, DATE '2026-05-01'),
    (102, 1, 'PENDING',  'CASH',      50.00, DATE '2026-05-02'),
    (103, 2, 'SHIPPED',  'CARD',     250.00, DATE '2026-05-03'),
    (104, 2, 'CANCELED', NULL,       300.00, DATE '2026-05-04'),
    (105, 3, 'PAID',     'TRANSFER', 100.00, DATE '2026-05-05'),
    (106, 3, NULL,       'CASH',      75.00, DATE '2026-05-06'),
    (107, 4, 'PENDING',  NULL,        25.00, DATE '2026-05-07'),
    (108, 4, 'PAID',     'CASH',       80.00, DATE '2026-05-08');
```

Data summary:

| order_id | Customer | status | payment_method | total_amount |
| ---: | --- | --- | --- | ---: |
| 101 | An | PAID | CARD | 150.00 |
| 102 | An | PENDING | CASH | 50.00 |
| 103 | Binh | SHIPPED | CARD | 250.00 |
| 104 | Binh | CANCELED | NULL | 300.00 |
| 105 | Chi | PAID | TRANSFER | 100.00 |
| 106 | Chi | NULL | CASH | 75.00 |
| 107 | Dung | PENDING | NULL | 25.00 |
| 108 | Dung | PAID | CASH | 80.00 |

In the sample table, `NULL` is genuine SQL NULL, not the string `'NULL'`. The dataset intentionally includes one order with **unknown status** and two orders with **missing payment method**, to highlight the difference between "does not match listed values" and "insufficient information to decide."

## 3. `IN` with a constant list

To retrieve orders in PAID or SHIPPED:

```sql
SELECT order_id, status, total_amount
FROM demo_orders
WHERE status IN ('PAID', 'SHIPPED')
ORDER BY order_id;
```

Result:

| order_id | status | total_amount |
| ---: | --- | ---: |
| 101 | PAID | 150.00 |
| 103 | SHIPPED | 250.00 |
| 105 | PAID | 100.00 |
| 108 | PAID | 80.00 |

`IN` does not generate extra rows. It only determines whether each row satisfies the filter condition. If the list repeats an element:

```sql
WHERE status IN ('PAID', 'PAID', 'SHIPPED')
```

the membership result is still the same as `IN ('PAID', 'SHIPPED')`. Listing `'PAID'` twice does not duplicate order rows.

### 3.1. Single-element list

```sql
WHERE status IN ('PAID')
```

is equivalent to `status = 'PAID'` under standard comparison rules. For a fixed single-value condition, `=` is usually simpler. However, SQL-generating applications often use `IN` to keep one-value and multi-value cases uniform; empty lists still require separate handling.

### 3.2. Lists with compatible data types

When `customer_id` is an integer:

```sql
SELECT order_id, customer_id
FROM demo_orders
WHERE customer_id IN (1, 3)
ORDER BY order_id;
```

Elements in the list must have **compatible types** with the compared expression. For numeric columns, use numeric literals or bind properly typed parameters. For dates, use explicitly typed literals:

```sql
SELECT order_id, order_date
FROM demo_orders
WHERE order_date IN (DATE '2026-05-01', DATE '2026-05-05')
ORDER BY order_id;
```

Do not rely on the DBMS automatically guessing or converting arbitrary strings into numbers/dates; casting behavior and comparison rules vary across engines.

### 3.3. `IN` does not check substrings

```sql
WHERE status IN ('PAID', 'SHIPPED')
```

tests **equality with an element**; it does not mean status contains the word "PAID" or has the prefix "SHIP". When text pattern matching is needed, use `LIKE`, `ILIKE` (PostgreSQL), or appropriate text search tools:

```sql
-- Prefix matching example, a different task from IN:
WHERE status LIKE 'SHIP%'
```

Similarly, `IN ('1,2,3')` is **a single text string**, not three numeric elements 1, 2, and 3.

## 4. `NOT IN` with a list containing no NULL

To exclude statuses CANCELED and PENDING:

```sql
SELECT order_id, status
FROM demo_orders
WHERE status NOT IN ('CANCELED', 'PENDING')
ORDER BY order_id;
```

Result:

| order_id | status |
| ---: | --- |
| 101 | PAID |
| 103 | SHIPPED |
| 105 | PAID |
| 108 | PAID |

Order 106 with status NULL **does not appear**. This is not because NULL equals CANCELED or PENDING, but because SQL cannot assert that an unknown value is "different from both." `NOT IN` with a NULL left-hand side can return UNKNOWN.

If the goal is "not in the excluded group **and must have a known status**", you can make it explicit:

```sql
SELECT order_id, status
FROM demo_orders
WHERE status IS NOT NULL
  AND status NOT IN ('CANCELED', 'PENDING')
ORDER BY order_id;
```

With the sample data, the result matches the previous query, but **the NULL-handling intent is stated explicitly**, making the business rule easier to understand.

If the goal is different—for example, "unknown statuses should also be kept for review"—you must write it explicitly:

```sql
SELECT order_id, status
FROM demo_orders
WHERE status NOT IN ('CANCELED', 'PENDING')
   OR status IS NULL
ORDER BY order_id;
```

This query also includes order **106**. Choosing which condition to write must be driven by business requirements, rather than treating keeping or dropping NULL as a purely syntactic decision.

## 5. Three-valued logic explains every NULL trap

SQL has three logical outcomes: **TRUE**, **FALSE**, and **UNKNOWN**. When comparing with a NULL value:

```sql
SELECT
    'PAID' = 'PAID'    AS certainly_true,   -- TRUE
    'PAID' = 'PENDING' AS certainly_false,  -- FALSE
    'PAID' = NULL     AS unknown_compare,  -- NULL / UNKNOWN
    NULL = NULL       AS also_unknown;     -- NULL / UNKNOWN
```

`WHERE` and `HAVING` only retain TRUE conditions; FALSE and UNKNOWN conditions are removed from the result. Negating UNKNOWN does not turn it into TRUE:

| Condition value | `NOT` condition |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

### 5.1. `IN` with a NULL in the list

```sql
SELECT
    'PAID'    IN ('PAID', NULL) AS paid_match,
    'SHIPPED' IN ('PAID', NULL) AS shipped_match,
    NULL::TEXT IN ('PAID', NULL) AS null_match;
```

The results in order are:

- `'PAID' IN ('PAID', NULL)` → **TRUE**, because a matching element was found; UNKNOWN from another element does not alter the conclusion.
- `'SHIPPED' IN ('PAID', NULL)` → **UNKNOWN**, because it does not match PAID and comparing with NULL is inconclusive.
- `NULL IN ('PAID', NULL)` → **UNKNOWN**, because no equality comparison can confirm TRUE.

Therefore, if you write:

```sql
SELECT order_id, status
FROM demo_orders
WHERE status IN ('PAID', NULL)
ORDER BY order_id;
```

the query **only returns PAID orders**, not order 106 with status NULL. To select both PAID and missing statuses, write:

```sql
WHERE status IN ('PAID')
   OR status IS NULL
```

**Putting a NULL inside an IN list is not a substitute syntax for `IS NULL`.**

### 5.2. `NOT IN` with NULL: a list "tainted by UNKNOWN"

```sql
SELECT
    'PAID' NOT IN ('CANCELED', NULL)     AS paid_not_in,
    'CANCELED' NOT IN ('CANCELED', NULL) AS canceled_not_in,
    NULL::TEXT NOT IN ('CANCELED', NULL) AS null_not_in;
```

Result:

| Expression | Logical value |
| --- | --- |
| `'PAID' NOT IN ('CANCELED', NULL)` | UNKNOWN |
| `'CANCELED' NOT IN ('CANCELED', NULL)` | FALSE |
| `NULL NOT IN ('CANCELED', NULL)` | UNKNOWN |

Reason: `x NOT IN ('CANCELED', NULL)` is closely equivalent to `x <> 'CANCELED' AND x <> NULL`. The comparison `x <> NULL` yields UNKNOWN. If x equals CANCELED, the first side is FALSE so the whole AND is FALSE; if x does not equal CANCELED, the first side is TRUE and the AND result is UNKNOWN. **No case produces TRUE**, so WHERE keeps zero rows.

Testing on the table:

```sql
SELECT order_id, status
FROM demo_orders
WHERE status NOT IN ('CANCELED', NULL);
-- No rows with the sample data.
```

Key takeaway: **a single NULL in the right-hand value set can cause NOT IN to return nothing—even for values completely different from all known elements**. That is why you must guard against NULL before using a list supplied by someone else or by a subquery.

### 5.3. Truth table for a two-element list

| Left-hand value | `IN ('PAID','SHIPPED')` | `NOT IN ('PAID','SHIPPED')` | `IN ('PAID',NULL)` | `NOT IN ('PAID',NULL)` |
| --- | --- | --- | --- | --- |
| `'PAID'` | TRUE | FALSE | TRUE | FALSE |
| `'SHIPPED'` | TRUE | FALSE | UNKNOWN | UNKNOWN |
| `'PENDING'` | FALSE | TRUE | UNKNOWN | UNKNOWN |
| NULL | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Note: this table assumes the right-hand list is **non-empty**, so every case with a NULL left-hand side produces UNKNOWN under normal comparison. Empty lists have distinct semantics; see section 9.

## 6. `IN` with a subquery

The list does not have to be hardcoded. You can use a subquery returning **a single column** as the value set:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM demo_customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM demo_orders AS o
    WHERE o.status = 'PAID'
)
ORDER BY c.customer_id;
```

The subquery returns the customer_id values of PAID orders: 1, 3, 4. The final result consists of **An, Chi, and Dung**. Customer An has one PAID order, Dung has one PAID order, and even if a customer had many PAID orders, the outer query still returns **at most one row per row in customers**.

### 6.1. Why doesn't `IN (subquery)` duplicate rows?

Even if the subquery returns:

```text
customer_id
-----------
1
1
3
4
```

the check `c.customer_id IN (...)` still only returns TRUE/FALSE/UNKNOWN for each row `c`. **Duplicate values in the subquery do not multiply rows of the outer query**.

Therefore, `DISTINCT` inside the subquery is usually **unnecessary for correct membership semantics**:

```sql
-- DISTINCT is unnecessary for IN semantics in this example.
SELECT c.customer_name
FROM demo_customers AS c
WHERE c.customer_id IN (
    SELECT DISTINCT o.customer_id
    FROM demo_orders AS o
    WHERE o.status = 'PAID'
);
```

The optimizer can handle deduplication, semi-joins, or other strategies; whether adding DISTINCT helps performance depends on the plan and data, and it should not be treated as a mandatory requirement of IN.

### 6.2. The subquery must have matching column count and compatible type

With a single expression on the left:

```sql
WHERE customer_id IN (
    SELECT customer_id
    FROM demo_orders
)
```

the subquery must supply **one column** of a compatible type. Writing `SELECT customer_id, status` here is invalid because the left-hand side is a single value while the right-hand side has two columns. Multi-column row comparison has its own syntax, covered in section 10.

### 6.3. `IN` and `EXISTS` can express the same requirement

The problem "customers with at least one PAID order" can also use `EXISTS`:

```sql
SELECT c.customer_id, c.customer_name
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

`EXISTS` returns TRUE if the subquery produces **at least one row**; it does not need to compare a left-hand expression against an output value set. In this example, both `IN` and `EXISTS` yield the same result because customer keys are non-NULL and the correlation condition is clear.

Do not unconditionally conclude that EXISTS is always faster than IN or vice versa. PostgreSQL and modern DBMSs can often transform many such queries into a **semi-join** or equivalent plan. Inspect EXPLAIN on realistic data if performance matters.

## 7. `NOT IN (subquery)`: the most frequent source of bugs

Suppose a table stores statuses to exclude, yet its column allows NULL:

```sql
CREATE TEMP TABLE demo_blocked_statuses (
    status_code TEXT NULL
);

INSERT INTO demo_blocked_statuses (status_code)
VALUES ('CANCELED'), (NULL);
```

We want orders not in the blocked statuses:

```sql
SELECT o.order_id, o.status
FROM demo_orders AS o
WHERE o.status NOT IN (
    SELECT b.status_code
    FROM demo_blocked_statuses AS b
)
ORDER BY o.order_id;
```

Because the subquery returns `('CANCELED', NULL)`, **the result has zero rows**. Every status other than CANCELED hits UNKNOWN when compared with NULL; CANCELED yields FALSE; a NULL status also fails to yield TRUE. This can be a major defect if the application expects a list of valid orders.

### 7.1. Option 1: filter out NULL on the subquery side

If the business rule is to **ignore missing values in the blocked-status list**, you can write:

```sql
SELECT o.order_id, o.status
FROM demo_orders AS o
WHERE o.status NOT IN (
    SELECT b.status_code
    FROM demo_blocked_statuses AS b
    WHERE b.status_code IS NOT NULL
)
ORDER BY o.order_id;
```

This removes the NULL status from the blocklist table, yet still **does not select order 106 with status NULL on the left-hand side**, because `NULL NOT IN ('CANCELED')` returns UNKNOWN. If you only want to process orders with a known status, state it explicitly:

```sql
WHERE o.status IS NOT NULL
  AND o.status NOT IN (
      SELECT b.status_code
      FROM demo_blocked_statuses AS b
      WHERE b.status_code IS NOT NULL
  )
```

In this case, the result includes orders with status PAID, PENDING, or SHIPPED, with no CANCELED and no NULL. Filtering NULL out of the subquery **is only right when** NULL truly does not represent a status that should be blocked by system logic.

### 7.2. Option 2: use `NOT EXISTS` to express "no matching blocked record"

```sql
SELECT o.order_id, o.status
FROM demo_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_blocked_statuses AS b
    WHERE b.status_code = o.status
)
ORDER BY o.order_id;
```

`NOT EXISTS` checks whether there is any row `b` where `b.status_code = o.status` evaluates to **TRUE**. With `=`, a record where `b.status_code` is NULL never matches any status. The query above therefore excludes CANCELED while **retaining order 106 with status NULL**.

This does not mean `NOT EXISTS` "automatically fixes all NULL problems"; it expresses **a different business condition**. If you want only orders with a known status:

```sql
SELECT o.order_id, o.status
FROM demo_orders AS o
WHERE o.status IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM demo_blocked_statuses AS b
      WHERE b.status_code = o.status
  )
ORDER BY o.order_id;
```

If a NULL status is also considered a **blocked** entry when the blocklist contains NULL, PostgreSQL supports null-safe comparison:

```sql
SELECT o.order_id, o.status
FROM demo_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_blocked_statuses AS b
    WHERE b.status_code IS NOT DISTINCT FROM o.status
)
ORDER BY o.order_id;
```

Then a row with `b.status_code IS NULL` matches an order with `o.status IS NULL`, so order 106 is also excluded. `IS NOT DISTINCT FROM` treats two NULLs as matching for this comparison, unlike the ordinary `=` operator.

### 7.3. Decision table for `NOT IN` vs. `NOT EXISTS`

| Goal | Suitable expression |
| --- | --- |
| Exclude a **constant list guaranteed not to contain NULL**; missing statuses should not be selected | `status NOT IN ('CANCELED', 'PENDING')` |
| Exclude a blocklist from a table that may contain NULL; **ignore NULL blocklist rows** and accept only known source statuses | `status IS NOT NULL AND status NOT IN (SELECT code ... WHERE code IS NOT NULL)` |
| Exclude only rows with a **blocklist record matching by `=`**; allow source rows with NULL to remain | `NOT EXISTS (SELECT 1 ... WHERE b.code = o.status)` |
| Treat two NULLs as matching during blocklist checking | `NOT EXISTS (... WHERE b.code IS NOT DISTINCT FROM o.status)` |
| Surface all unknown cases separately rather than mixing them into valid lists | Handle `IS NULL` in a separate business branch (`CASE`, `WHERE`, reconciliation state) |

**Before switching `NOT IN` to `NOT EXISTS`, decide clearly how NULL is handled on both sides**. The two constructs are not equivalent in all cases.

## 8. Relationship with `AND`, `OR`, and parentheses

`IN` is a condition that can be combined with other conditions:

```sql
SELECT order_id, status, total_amount
FROM demo_orders
WHERE status IN ('PAID', 'SHIPPED')
  AND total_amount >= 100
ORDER BY order_id;
```

The result includes orders 101, 103, 105. Order 108 has status PAID but total amount 80, so it is excluded.

### 8.1. Avoiding `AND` and `OR` precedence mistakes

In SQL, `AND` has higher precedence than `OR`. The clause:

```sql
WHERE status IN ('PAID', 'SHIPPED')
  AND total_amount >= 100
   OR customer_id = 2
```

is interpreted as:

```sql
WHERE (
    status IN ('PAID', 'SHIPPED')
    AND total_amount >= 100
)
OR customer_id = 2
```

Thus every order for customer 2 can be returned, **including CANCELED order 104**. If the intent is to select only PAID/SHIPPED that also either have a large enough amount **or** belong to customer 2, you need:

```sql
WHERE status IN ('PAID', 'SHIPPED')
  AND (total_amount >= 100 OR customer_id = 2)
```

The two clauses produce different results. Never rely on line breaks or indentation instead of parentheses to define condition grouping.

### 8.2. Combining multiple `IN` conditions on different columns

```sql
SELECT order_id, status, payment_method
FROM demo_orders
WHERE status IN ('PAID', 'SHIPPED')
  AND payment_method IN ('CARD', 'TRANSFER')
ORDER BY order_id;
```

This condition requires **both**: status in the allowed group and payment method in the allowed group. With the sample data, orders 101, 103, 105 match; order 108 is PAID but uses CASH, so it is excluded.

An `IN` condition on a NULL `payment_method` returns UNKNOWN when there is no definite match; inside an AND expression, TRUE from status combined with UNKNOWN from payment method yields UNKNOWN, so the row is filtered out by WHERE.

## 9. Empty lists: `IN ()` cannot be written in PostgreSQL

A dynamic filter may receive a set of statuses chosen by the user. For example, they pick three statuses, one status, or **no status at all**.

In PostgreSQL and many DBMSs:

```sql
-- Syntax error in PostgreSQL:
SELECT order_id FROM demo_orders WHERE status IN ();

-- Also a syntax error:
SELECT order_id FROM demo_orders WHERE status NOT IN ();
```

Never concatenate strings into `IN ()` and send that to the database. For an empty list, the application must define the intended semantics:

- **"No values selected" means return no records:** use an always-FALSE condition for `IN`, such as `WHERE FALSE`.
- **"No forbidden values" means exclude nothing for the blocklist:** use an always-TRUE condition for `NOT IN`, such as omitting that filter condition.
- **"No filter selected" means return all statuses:** omit the `IN` condition rather than treating it as an empty set. This is a different UI/API policy.

In set logic, `x IN` empty-set yields FALSE and `x NOT IN` empty-set yields TRUE, **even when x is NULL**, because there are no elements to compare against. However, `IN ()` syntax is rejected by PostgreSQL; it must be expressed using valid SQL.

### 9.1. A subquery returning zero rows is still valid

```sql
SELECT order_id
FROM demo_orders
WHERE customer_id IN (
    SELECT customer_id
    FROM demo_customers
    WHERE FALSE
);
-- No result: subquery returns an empty set.
```

Unlike `IN ()`, a subquery can validly return **0 rows**. `NOT IN (subquery returning empty set)` evaluates to TRUE for every outer row. Distinguish this situation from a list **containing NULL**; an empty set contains no NULL value to trigger UNKNOWN.

### 9.2. Arrays and `ANY`/`ALL` in PostgreSQL

PostgreSQL provides a convenient form when an application-supplied list varies in length:

```sql
-- Find statuses belonging to the array.
SELECT order_id, status
FROM demo_orders
WHERE status = ANY (ARRAY['PAID', 'SHIPPED']::TEXT[])
ORDER BY order_id;

-- Exclude statuses belonging to the array.
SELECT order_id, status
FROM demo_orders
WHERE status <> ALL (ARRAY['CANCELED', 'PENDING']::TEXT[])
ORDER BY order_id;
```

`status = ANY(array)` has semantics close to `status IN (...)`; `status <> ALL(array)` is close to `status NOT IN (...)` for equality/inequality comparisons. They still follow **NULL logic**; if the array contains a NULL element, excluding via `<> ALL` can produce UNKNOWN just like the NOT IN trap.

An empty array can be passed validly:

```sql
SELECT
    'PAID' = ANY ('{}'::TEXT[])   AS in_empty_array,     -- FALSE
    'PAID' <> ALL ('{}'::TEXT[])  AS not_in_empty_array; -- TRUE
```

This also holds with NULL on the left when the array is empty, because there are no elements to compare against. A **SQL NULL array** (such as `NULL::TEXT[]`) is different from an **empty array** (`'{}'::TEXT[]`): do not conflate the two cases.

`ANY`/`ALL` with arrays is a useful PostgreSQL feature for parameterization. Other DBMSs offer table-valued syntax, table-valued parameters, or other techniques.

## 10. `IN` with multiple columns: row-value comparisons

Not every IN condition uses a single column. PostgreSQL supports comparing **tuples (row values)**:

```sql
SELECT order_id, customer_id, status
FROM demo_orders
WHERE (customer_id, status) IN (
    (1, 'PAID'),
    (3, 'PAID')
)
ORDER BY order_id;
```

The result is order 101 (customer 1, PAID) and order 105 (customer 3, PAID). This checks the **pair (customer_id, status)**, which matches independent `customer_id IN (1, 3) AND status = 'PAID'` across all combinations only when the listed pairs already cover every combination. For example:

```sql
WHERE (customer_id, status) IN (
    (1, 'PAID'),
    (2, 'SHIPPED')
)
```

selects only the two listed combinations. Splitting it into `customer_id IN (1, 2) AND status IN ('PAID', 'SHIPPED')` could select **four combinations** instead of two when matching data exists.

### 10.1. Row values and NULL

Comparing two rows evaluates their components. If one column pair already differs for certain, the two rows are not equal; if no pair differs for certain yet a NULL component remains, equality comparison can yield UNKNOWN.

```sql
SELECT
    ROW(1, NULL::TEXT) = ROW(1, NULL::TEXT)
        AS both_unknown,           -- NULL / UNKNOWN
    ROW(1, NULL::TEXT) = ROW(2, NULL::TEXT)
        AS definitely_different;   -- FALSE
```

Thus the NULL trap in row-wise `IN`/`NOT IN` also needs attention, though you cannot simply claim "any NULL in any component makes every row UNKNOWN": clearly differing columns can be enough to conclude FALSE for a pair comparison.

If a problem requires comparing multiple attributes simultaneously with specific NULL rules, use column-by-column `IS [NOT] DISTINCT FROM` or build an explicit EXISTS condition.

## 11. Parameterizing value lists safely

IN lists in applications often come from multi-select UI filters or business ID lists. Never concatenate user input directly into SQL strings:

```text
Do not do:
sql = "SELECT ... WHERE status IN (" + userInput + ")"
```

This introduces risks of **SQL injection**, quoting errors, type mismatches, and syntax errors when the list is empty. Only pass values into queries through **properly typed bound parameters**.

### 11.1. A separate placeholder per value

For a list with exactly three elements:

```sql
SELECT order_id, status
FROM demo_orders
WHERE status IN (?, ?, ?);
```

In JDBC, you can bind the three parameters sequentially using `PreparedStatement.setString(...)`. Each `?` represents **one value**, not an entire SQL list.

Consequently:

```sql
WHERE status IN (?)
```

with the string `'PAID,SHIPPED'` bound compares status against the **single string** `PAID,SHIPPED`, rather than splitting it into two values. The result will differ from `IN ('PAID', 'SHIPPED')`.

For variable-length lists, the application can generate **the matching number of placeholders** from the validated element count and bind each value individually; handle **empty lists** according to the policy described earlier. Never let user-supplied content directly control SQL syntax, table/column names, or quotes.

### 11.2. `PREPARE` example for PostgreSQL arrays

In PostgreSQL, you can hold a single explicitly typed array parameter:

```sql
PREPARE find_orders_by_status(TEXT[]) AS
SELECT order_id, status
FROM demo_orders
WHERE status = ANY ($1)
ORDER BY order_id;

EXECUTE find_orders_by_status(
    ARRAY['PAID', 'SHIPPED']::TEXT[]
);

-- Empty array: no orders match.
EXECUTE find_orders_by_status('{}'::TEXT[]);
```

In Java/JDBC with the PostgreSQL driver, you can create a SQL array and bind it to `PreparedStatement` via APIs such as `Connection.createArrayOf` and `PreparedStatement.setArray` when supported by the driver and data type. Conceptual example:

```java
String sql = """
    SELECT order_id, status
    FROM demo_orders
    WHERE status = ANY (?)
    ORDER BY order_id
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    Array statuses = connection.createArrayOf(
        "text", new String[] {"PAID", "SHIPPED"}
    );
    try {
        ps.setArray(1, statuses);
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                int orderId = rs.getInt("order_id");
                String status = rs.getString("status");
                // Map results to the target object.
            }
        }
    } finally {
        statuses.free();
    }
}
```

This Java snippet assumes `Connection connection` and imports for `java.sql.Array`, `PreparedStatement`, and `ResultSet`. It is not a standalone program; use your project's actual driver capabilities, connection management library, and error-handling conventions. PostgreSQL arrays support lists of any length, including empty, though you still must define how **NULLs inside the array and NULLs in the column** are handled.

### 11.3. Large ID lists

When users filter by thousands or tens of thousands of IDs, an overly long IN list can cause high parsing overhead, oversized query text, parameter-limit errors, or unstable plans. Depending on the system, consider:

- Array parameters and `= ANY(...)` in PostgreSQL;
- A temporary table holding IDs with the proper data type and suitable constraints/indexes;
- A staging or junction table if the list represents actual business data that belongs in storage;
- `JOIN`, `EXISTS`, or a semi-join over a controlled ID set;
- Capping the number of input IDs at the API layer if allowed by business rules.

**There is no fixed threshold** at which IN must be rewritten as JOIN. Cost depends on element count, table row count, selectivity, statistics, parameter binding method, and actual indexes.

## 12. `IN` differs from `JOIN` when the value set has duplicates

Suppose the desired status list has two rows, both `PAID`:

```sql
WITH selected_statuses(status) AS (
    VALUES ('PAID'), ('PAID')
)
SELECT o.order_id, o.status
FROM demo_orders AS o
JOIN selected_statuses AS s
    ON s.status = o.status
ORDER BY o.order_id;
```

Each PAID order will match **two rows** from `selected_statuses`, so it appears twice in the JOIN result. Conversely:

```sql
SELECT order_id, status
FROM demo_orders
WHERE status IN ('PAID', 'PAID')
ORDER BY order_id;
```

each PAID order appears **once** according to the source rows. `IN` is a **membership test**, whereas `JOIN` **combines rows**; they can return different row counts if the JOIN source has duplicates.

If filtering via a lookup table, choose `EXISTS` to preserve non-duplicating semantics, or enforce uniqueness on the key set using constraints or a controlled deduplication step. Do not sprinkle `DISTINCT` over JOIN results to mask relationship mistakes without understanding data granularity.

## 13. Performance and execution plans

A query:

```sql
SELECT order_id, status, total_amount
FROM demo_orders
WHERE status IN ('PAID', 'SHIPPED');
```

can be executed via sequential scan, index scan, bitmap index scan, or other optimizations depending on table size and data distribution. In PostgreSQL, many IN conditions are represented or optimized via **ScalarArrayOpExpr** and corresponding index operations; do not infer a fixed physical plan just from seeing IN syntax.

### 13.1. Indexing the filtered column

For large tables and sufficiently selective conditions, an index can help:

```sql
CREATE INDEX idx_demo_orders_status
ON demo_orders (status);
```

The DBMS may still choose **Seq Scan** if the table is very small (such as the eight-row sample data), if most rows match the condition, or if using the index costs more. Creating an index adds storage overhead and maintenance cost during INSERT/UPDATE/DELETE, so do not create an index merely because you see IN.

### 13.2. `NOT IN` can have low selectivity

In a table with many statuses other than CANCELED, the condition:

```sql
WHERE status NOT IN ('CANCELED')
```

may match the majority of rows. An index on status is not necessarily cheaper than scanning the whole table. If the application frequently queries a small set of allowed statuses, `IN` can express the requirement clearly and have different selectivity, but **only switch when the business semantics match**—never replace `NOT IN` with `IN` purely for optimization.

### 13.3. Comparing plans with EXPLAIN

```sql
EXPLAIN
SELECT order_id, status, total_amount
FROM demo_orders
WHERE status IN ('PAID', 'SHIPPED')
ORDER BY order_id;
```

In an environment with representative data, you can observe actual execution:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_amount
FROM demo_orders
WHERE status IN ('PAID', 'SHIPPED')
ORDER BY order_id;
```

Plain `EXPLAIN` shows the estimated plan; `EXPLAIN ANALYZE` **actually runs the query** and reports runtime metrics. When reading it, inspect the scan type, estimated vs. actual row counts, where filter conditions are applied, buffer/I/O usage, and timing. On the tiny demo table, results only test mechanics and are not enough to draw conclusions for production data.

For `IN (subquery)` and `EXISTS`, the optimizer can build semi-joins, hash joins, nested loops, or other variants. With `NOT IN`, NULL handling makes transforming into an anti-join non-trivial in general; **three-valued logic** must be preserved. Therefore, choose the **semantically right construct first**, and then tune using the actual execution plan.

## 14. Common mistakes

| Mistake / assumption | Why is it a problem? | How to handle it |
| --- | --- | --- |
| Thinking `IN ('PAID', 'SHIPPED')` finds strings containing "PAID" | IN tests equality, not substrings | Use LIKE or text search tools for patterns |
| `NOT IN ('A','B')` equals `<> 'A' OR <> 'B'` | OR is nearly always TRUE for known values | Use AND in negated expressions, or NOT IN |
| `IN ('PAID', NULL)` selects rows with status NULL | `NULL = NULL` is UNKNOWN | Add `OR status IS NULL` if needed |
| `NOT IN ('CANCELED', NULL)` selects remaining statuses | A NULL in the list can make the condition UNKNOWN | Keep unintentional NULLs out of lists; consider NOT EXISTS |
| `NOT IN (SELECT code ...)` is safe when code is nullable | One NULL returned by the subquery can wipe out all results | Filter NULLs in the subquery or use NOT EXISTS with clear semantics |
| Replacing NOT IN with NOT EXISTS is always equivalent | NULL in the left-hand column can make the two return different results | Specify NULL behavior on both sides |
| `IN ()` is valid for an empty list | PostgreSQL throws a syntax error | Handle emptiness in app code, or use empty arrays/relations |
| `IN (?)` with string `'1,2,3'` means three elements | A placeholder is **one value** | Bind each element separately or use an array parameter |
| Concatenating user-supplied lists directly into SQL | Risks SQL injection and type errors | Use prepared statements and parameter binding |
| JOIN with a list table is always identical to IN | Duplicate values can multiply JOIN row counts | Use EXISTS/IN or guarantee a unique key set |
| IN is always faster than OR or EXISTS | Plan depends on statistics, indexes, and table size | Read EXPLAIN and measure on representative data |
| A list of 1, 2, 3 is a single string `'1,2,3'` | Type and element count differ | Use `IN (1, 2, 3)` with proper numeric types |
| Using IN to test all combinations of two columns at once | `row IN ((a,b),(c,d))` differs from two independent IN conditions | Match the condition to the truly valid pairs |

## 15. Practice exercises

The exercises use `demo_customers`, `demo_orders`, and where needed, `demo_blocked_statuses` from earlier sections. **Predict the results before running** to test your understanding of the semantics.

### Exercise 1 — Selecting two statuses

Write a query returning `order_id`, `status`, and `total_amount` for PAID or SHIPPED orders, sorted by `order_id`. Then rewrite it using two `=` comparisons joined with `OR`. Are the results identical when a row's status is NULL?

Hint: for a known non-NULL list, both forms share the same three-valued semantics. Rows with status NULL are not kept by WHERE.

### Exercise 2 — Excluding multiple statuses

Retrieve orders that are neither CANCELED nor PENDING, accepting only orders with a known status. Compare:

```sql
WHERE status NOT IN ('CANCELED', 'PENDING')
```

with:

```sql
WHERE status <> 'CANCELED'
  AND status <> 'PENDING'
  AND status IS NOT NULL
```

What is the difference in **expressed intent** when adding `IS NOT NULL`? Explain order 106.

### Exercise 3 — Missing NULL rows

Why does:

```sql
WHERE status IN ('PAID', NULL)
```

fail to return order 106 whose status is NULL? Rewrite the condition to allow both PAID and NULL without placing NULL inside the IN list.

### Exercise 4 — The subquery `NOT IN` trap

Try:

```sql
SELECT order_id
FROM demo_orders
WHERE status NOT IN (
    SELECT status_code
    FROM demo_blocked_statuses
);
```

Explain why zero rows are returned when the blocklist table contains `('CANCELED', NULL)`. Then write two queries:

1. Ignore NULL in the blocklist table while **excluding** orders with status NULL.
2. Exclude only when a blocked row matches by `=`, thereby **keeping** orders with status NULL.

Hint: option 1 uses `IS NOT NULL` on both sides or an equivalent form; option 2 uses `NOT EXISTS`.

### Exercise 5 — Customers who have paid

Retrieve the list of customers who have at least one PAID order using `IN (SELECT customer_id ...)`. Rewrite it using `EXISTS` correlated on `customer_id`. Explain why, if a customer has three PAID orders, the outer query does not automatically repeat that customer three times.

### Exercise 6 — Empty list in an API

An API accepts a list of statuses to filter by. Describe the behavior clearly when:

1. The list is `['PAID', 'SHIPPED']`.
2. The list has one value `['PAID']`.
3. The list is empty `[]`.
4. The parameter is **omitted**.

Do not assume 3 and 4 are the same: that depends on the API contract. Write how to generate valid SQL for case 3, or use `= ANY` with an empty PostgreSQL array.

### Exercise 7 — Checking two columns in pairs

Write a condition that selects exactly these `(customer_id, status)` combinations: `(1, 'PAID')` and `(2, 'SHIPPED')`. Why can splitting into `customer_id IN (1,2) AND status IN ('PAID','SHIPPED')` return more combinations than intended?

### Exercise 8 — Duplicate list entries and JOIN

Suppose a list table contains two rows both having the value PAID. Compare the row counts when using:

```sql
WHERE status IN ('PAID', 'PAID')
```

versus joining the orders table with the two-row PAID table. Which mechanism duplicates records? If you must filter via a list table while still keeping one row per order, propose using EXISTS or a uniqueness constraint on the list.

### Exercise 9 — Safe parameterization

A user enters the string `"PAID,SHIPPED"` in a filter. Why is binding that whole string to `IN (?)` not equivalent to two separate parameters? Show how to use individual placeholders or `= ANY` in PostgreSQL, and explain how to avoid building SQL via unchecked string concatenation.

## 16. Summary: understand the value set before choosing an operator

You can remember `IN` and `NOT IN` with this diagram:

```text
Expression x and value set S
        |
        +-- Is there an element s in S where x = s is TRUE?
        |        +-- Yes -> x IN S = TRUE
        |        +-- No
        |
        +-- Does any comparison x = s yield UNKNOWN?
        |        +-- Yes -> x IN S = UNKNOWN
        |        +-- No  -> x IN S = FALSE
        |
        +-- x NOT IN S = NOT (x IN S)
                 TRUE -> FALSE
                 FALSE -> TRUE
                 UNKNOWN -> UNKNOWN
```

This diagram also explains the empty-set case: there is no matching element and no UNKNOWN comparison, so `IN` is FALSE and `NOT IN` is TRUE. Remember that in PostgreSQL **`IN ()` syntax is invalid**, even though an empty relation or empty array still carries that logical meaning.

**Rule of thumb:** use `IN` to check whether a value belongs to an allowed set; use `NOT IN` when the excluded set **contains no NULL under a controlled rule**. When the value set comes from a table or external data, check NULL handling on both sides and consider `EXISTS`/`NOT EXISTS` with the right semantics. When lists are generated by application code, always handle the empty case and bind individual values or arrays with proper data types. Only after the semantics are right should you inspect the execution plan to decide how to optimize.
