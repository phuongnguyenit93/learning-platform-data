# Why Comparing Equal to NULL Differs from Checking IS NULL

Suppose a store records the shipping date of each order. Unshipped orders do not have a shipping date yet, so the `shipped_at` column is left `NULL`. A developer wants to list unshipped orders and writes:

```sql
SELECT order_id
FROM orders
WHERE shipped_at = NULL;
```

According to standard SQL semantics, this query **finds no rows with `shipped_at` equal to `NULL`**. The correct statement for checking missing data is:

```sql
SELECT order_id
FROM orders
WHERE shipped_at IS NULL;
```

The reason is that **`NULL` represents the absence of a value**, while `=` is a **comparison between two values**. When one side has no value to compare, the result is typically **`UNKNOWN`**. Meanwhile, `IS NULL` is defined specifically to test **whether an expression is `NULL` or not**, so its result is `TRUE` or `FALSE`.

This lesson belongs to the **NULL and Comparisons** chapter, focusing on SQL semantics in relational database management systems. Understanding `NULL` properly helps you write queries, check business conditions, use keys and integrity constraints, avoid errors when joining tables, and handle missing data.

## 1. After This Lesson, What Can You Do?

- Explain the differences among `NULL`, the number `0`, the empty string `''`, and the boolean value `FALSE`.
- Distinguish the results of `column = NULL`, `column <> NULL`, `column IS NULL`, and `column IS NOT NULL`.
- Use **three-valued logic** (`TRUE`, `FALSE`, `UNKNOWN`) to reason about `WHERE`, `AND`, `OR`, and `NOT` conditions.
- Identify filtering bugs caused by `NOT IN`, `JOIN`, `COUNT(column)`, and `CHECK` constraints when `NULL` is present.
- Choose the right way to check for missing data, perform `NULL`-aware comparisons, and design nullable columns.

## 2. What Does NULL Actually Represent?

### 2.1. NULL Is a Marker for No Value

In SQL, `NULL` is a **marker indicating that a value is absent** at a data position. The cause may be:

- **Unknown:** the customer's phone number has not been received yet.
- **Not yet occurred:** the order was just created, so it does not have a shipping date yet.
- **Not applicable:** an attribute has no meaning for a certain type of record.

These causes **differ in business terms**. A `NULL` column by itself does not reveal which cause is occurring. If distinguishing them is necessary, the system should include an additional status or appropriate data structure.

Example with orders:

| order_id | status | shipped_at | Meaning |
|---:|---|---|---|
| 101 | `PAID` | `NULL` | Paid but not shipped yet. |
| 102 | `SHIPPED` | `2026-12-05` | Shipped on a specific date. |
| 103 | `CANCELLED` | `NULL` | Order cancelled, no shipping date. |
| 104 | `SHIPPED` | `2026-12-07` | Shipped on another specific date. |
| 105 | `PAID` | `NULL` | Paid but not shipped yet. |

There are **three** rows with `shipped_at IS NULL`, but only **two** rows with status `PAID`. Therefore, **“has no shipping date” is not completely synonymous with “awaiting shipment”**.

### 2.2. NULL Is Not 0, Empty String, or the Word "NULL"

| Value | Interpretation |
|---|---|
| `NULL` | No value at this data position. |
| `0` | A number with value zero. |
| `''` | A string of length 0 in DBMSs that distinguish empty strings from `NULL`. |
| `'NULL'` | A string consisting of four letters `N`, `U`, `L`, `L`. |
| `FALSE` | A definite false truth value. |

For instance, `discount_percent = 0` means **the discount rate is known and equals 0**; `discount_percent IS NULL` may mean **the discount rate has not been determined yet**, depending on business logic.

**DBMS note:** Oracle Database traditionally treats empty character strings as `NULL` in many character-type contexts. The examples here distinguishing `''` from `NULL` reflect common practice and are not a guarantee of identical behavior across all DBMSs. When working with a specific product, verify its behavior.

## 3. Why Is `= NULL` Wrong for Finding NULL Values?

### 3.1. `=` Asks Whether Two Values Are Equal

With two known numbers:

```sql
SELECT CASE
    WHEN 5 = 5 THEN 'Bang nhau'
    ELSE 'Khong bang nhau'
END AS result;
```

The result is `Bang nhau` because the comparison has two definite values.

But with `NULL`:

```sql
SELECT CASE
    WHEN NULL = NULL THEN 'TRUE'
    WHEN NOT (NULL = NULL) THEN 'FALSE'
    ELSE 'UNKNOWN'
END AS result;
```

The result is **`UNKNOWN`**. Two “no value” markers **do not prove that two unknown values are equal**; nor do they prove they are different.

Under standard SQL ordinary comparison semantics, if one operand is `NULL`, equality, inequality, greater-than, or less-than comparisons yield `UNKNOWN`.

| SQL Expression | Truth Value |
|---|---|
| `5 = 5` | `TRUE` |
| `5 = 7` | `FALSE` |
| `5 = NULL` | `UNKNOWN` |
| `NULL = 5` | `UNKNOWN` |
| `NULL = NULL` | `UNKNOWN` |
| `NULL <> NULL` | `UNKNOWN` |
| `NULL > 5` | `UNKNOWN` |
| `NOT (NULL = 5)` | `UNKNOWN` |

**`UNKNOWN` is not `FALSE`.** This is the decisive point for understanding complex conditions involving `NULL`.

### 3.2. `IS NULL` Is a Test for the Absence of a Value

`IS NULL` asks directly: **does the expression evaluate to `NULL`?** It does not attempt to compare `NULL` with another value.

| SQL Expression | Truth Value |
|---|---|
| `NULL IS NULL` | `TRUE` |
| `5 IS NULL` | `FALSE` |
| `NULL IS NOT NULL` | `FALSE` |
| `5 IS NOT NULL` | `TRUE` |

Because `IS NULL` returns a definite result, it can be used to check for missing data. Conversely:

- `column = NULL`: yields `UNKNOWN`, even when the column actually contains `NULL`.
- `column <> NULL` or `column != NULL`: also yields `UNKNOWN`, **not** a way to find non-`NULL` values.
- `column IS NULL`: tests whether the column **currently has no value**.
- `column IS NOT NULL`: tests whether the column **has a value**.

`IS NULL` applies to expressions as well, not just columns. For example, if `NULLIF(value, 0)` returns `NULL`, then `NULLIF(value, 0) IS NULL` is `TRUE`, because `NULLIF` returns `NULL` when its two arguments are equal (and can also return `NULL` if the first argument is already `NULL`).

### 3.3. Visualized via Flowchart

```mermaid
flowchart TD
    A["shipped_at is currently NULL"] --> B{"shipped_at = NULL"}
    A --> C{"shipped_at IS NULL"}
    B --> D["UNKNOWN"]
    C --> E["TRUE"]
    D --> F["WHERE excludes row"]
    E --> G["WHERE keeps row"]
```

The diagram assumes the condition is placed directly inside `WHERE`. Because `WHERE` retains only rows whose condition is `TRUE`, an `UNKNOWN` result is not included in the query result.

## 4. Running Queries Yourself on the Orders Table

Suppose a DBMS supports common SQL date syntax as follows:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    shipped_at DATE NULL
);

INSERT INTO orders (order_id, status, shipped_at)
VALUES
    (101, 'PAID', NULL),
    (102, 'SHIPPED', DATE '2026-12-05'),
    (103, 'CANCELLED', NULL),
    (104, 'SHIPPED', DATE '2026-12-07'),
    (105, 'PAID', NULL);
```

The examples use the `DATE` type and `DATE 'YYYY-MM-DD'` literals following syntax commonly seen in relational DBMSs; details may differ across PostgreSQL, MySQL, SQL Server, SQLite, and other products.

### 4.1. The Wrong Way: `= NULL`

```sql
SELECT order_id
FROM orders
WHERE shipped_at = NULL;
```

**Result under standard SQL semantics:** zero rows. For each row, the comparison has a `NULL` operand, so the condition evaluates to `UNKNOWN`.

### 4.2. The Right Way: `IS NULL`

```sql
SELECT order_id
FROM orders
WHERE shipped_at IS NULL
ORDER BY order_id;
```

Result:

```text
order_id
--------
101
103
105
```

These are **all orders without a shipping date value**, including cancelled orders.

### 4.3. Finding Rows That Actually Have a Shipping Date

```sql
SELECT order_id, shipped_at
FROM orders
WHERE shipped_at IS NOT NULL
ORDER BY order_id;
```

Result:

```text
order_id | shipped_at
---------+-----------
102      | 2026-12-05
104      | 2026-12-07
```

`WHERE shipped_at <> NULL` **cannot replace** `IS NOT NULL`, because `<> NULL` also yields `UNKNOWN`.

### 4.4. Combining with Business Conditions

To find orders **that are paid but not shipped yet**:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
  AND shipped_at IS NULL
ORDER BY order_id;
```

The result is `101` and `105`. This query matches the business meaning better than `shipped_at IS NULL` alone, because it excludes cancelled order `103`.

## 5. Three-Valued Logic in SQL

Most programming languages introduce conditional expressions as either true (`TRUE`) or false (`FALSE`). SQL needs an additional **`UNKNOWN`** state to represent an undetermined condition when `NULL` is present.

### 5.1. Negation `NOT` Does Not Turn UNKNOWN into TRUE

| Condition P | `NOT P` |
|---|---|
| `TRUE` | `FALSE` |
| `FALSE` | `TRUE` |
| `UNKNOWN` | `UNKNOWN` |

If `shipped_at` is `NULL`:

- `shipped_at = DATE '2026-12-05'` is `UNKNOWN`.
- `NOT (shipped_at = DATE '2026-12-05')` remains `UNKNOWN`.

Therefore, **“not equal to the 5th” does not automatically include rows without a date**.

Example:

```sql
SELECT order_id
FROM orders
WHERE NOT (shipped_at = DATE '2026-12-05')
ORDER BY order_id;
```

The result is only `104`. If you also want rows without a date:

```sql
SELECT order_id
FROM orders
WHERE shipped_at <> DATE '2026-12-05'
   OR shipped_at IS NULL
ORDER BY order_id;
```

The result is `101`, `103`, `104`, and `105`.

### 5.2. How Do AND and OR Handle UNKNOWN?

The table below lists the main cases. Both operands are boolean conditions:

| P | Q | `P AND Q` | `P OR Q` |
|---|---|---|---|
| `TRUE` | `TRUE` | `TRUE` | `TRUE` |
| `TRUE` | `FALSE` | `FALSE` | `TRUE` |
| `TRUE` | `UNKNOWN` | `UNKNOWN` | `TRUE` |
| `FALSE` | `FALSE` | `FALSE` | `FALSE` |
| `FALSE` | `UNKNOWN` | `FALSE` | `UNKNOWN` |
| `UNKNOWN` | `UNKNOWN` | `UNKNOWN` | `UNKNOWN` |

Two easy principles to remember:

- With `AND`, **one definitely false side** makes the whole expression false, even if the other side is undetermined.
- With `OR`, **one definitely true side** makes the whole expression true, even if the other side is undetermined.

### 5.3. WHERE, HAVING, and CASE Can Skip UNKNOWN

`WHERE` keeps only rows where the condition evaluates to `TRUE`; both `FALSE` and `UNKNOWN` are excluded. `HAVING` filters groups in the same way.

In `CASE WHEN ... THEN ... ELSE ... END`, a `WHEN` branch is selected only when its condition is `TRUE`. An `UNKNOWN` condition does not trigger the `THEN` branch, and execution moves on to check subsequent branches or uses `ELSE`. **Entering `ELSE` does not mean the original expression was definitely `FALSE`**.

Example:

```sql
SELECT order_id,
       CASE
           WHEN shipped_at IS NULL THEN 'Chua co ngay giao'
           ELSE 'Da co ngay giao'
       END AS shipping_date_state
FROM orders
ORDER BY order_id;
```

Using `IS NULL` here makes the branching meaning clear and avoids depending on comparisons with `NULL`.

## 6. Common Mistakes When Filtering Data

### 6.1. Using `<>` to Retrieve All Different Values, Including NULL

Suppose the `customers` table has a nullable `city` column.

```sql
-- Retrieves only customers with a definite city different from 'Ha Noi'.
SELECT customer_id
FROM customers
WHERE city <> 'Ha Noi';
```

This statement does **not** retrieve customers with `city IS NULL`, because `NULL <> 'Ha Noi'` yields `UNKNOWN`.

If the business wants “no city data **or** a city different from Hanoi”:

```sql
SELECT customer_id
FROM customers
WHERE city <> 'Ha Noi'
   OR city IS NULL;
```

The two queries have **different meanings**. Neither query is automatically “more right” without first determining how missing data should be handled.

### 6.2. `NOT IN` Can Return Unexpected Results When the List Contains NULL

Consider:

```sql
SELECT order_id
FROM orders
WHERE order_id NOT IN (101, NULL);
```

With the sample data, the query **returns zero rows**. Reason: `NOT IN` is equivalent to a condition requiring the value to **differ from every element** in the list. For `order_id = 102`, the expression must check:

```text
102 <> 101     -> TRUE
102 <> NULL    -> UNKNOWN
TRUE AND UNKNOWN -> UNKNOWN
```

`WHERE` does not keep `UNKNOWN` conditions. For `101`, there is an element equal to `101`, so it becomes `FALSE`.

A more realistic scenario is the query:

```sql
SELECT o.order_id
FROM orders AS o
WHERE o.order_id NOT IN (
    SELECT archived_order_id
    FROM archived_orders
);
```

If the subquery returns **at least one `NULL`** and no element immediately makes `NOT IN` become `FALSE`, the result for values outside the list can become `UNKNOWN` and be excluded. Therefore, `NOT IN` must be used carefully when inner data may contain `NULL`.

A usually safer way to write **no related record exists** is `NOT EXISTS`:

```sql
SELECT o.order_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM archived_orders AS a
    WHERE a.archived_order_id = o.order_id
);
```

Because `orders.order_id` is a non-`NULL` primary key, a row with `archived_order_id = NULL` cannot match via `=` and therefore does not eliminate all orders. The example assumes the `archived_orders` table exists; table structure and keys must be designed according to business requirements.

### 6.3. Confusing a NULL Parameter with a Request to Find NULL

Suppose an API receives a `:search_email` parameter and the application writes:

```sql
SELECT customer_id
FROM customers
WHERE email = :search_email;
```

When `:search_email` is passed as `NULL`, the condition `email = NULL` yields `UNKNOWN`, **not the question “is email empty?”**.

The application needs to distinguish three intents:

1. **Find a specific email:** use `email = :search_email` with a non-`NULL` parameter.
2. **Find customers without an email:** use `email IS NULL`.
3. **Do not filter by email:** omit the `email` condition from the query or use an explicitly designed optional filter mechanism.

If you write `WHERE (:search_email IS NULL OR email = :search_email)`, then when the parameter is `NULL`, the query **skips the email filter**; it does **not** filter out rows with `NULL` email. This idiom can be convenient in some search APIs, but requires checking performance and index plans on the specific DBMS.

## 7. NULL Affects JOIN, COUNT, and Aggregations

### 7.1. JOIN with Nullable Keys

Suppose the `orders` table has an optional `coupon_id` column and the `coupons` table has key `coupon_id`. When executing:

```sql
SELECT o.order_id, c.coupon_code
FROM orders AS o
JOIN coupons AS c
  ON o.coupon_id = c.coupon_id;
```

Orders with `o.coupon_id IS NULL` **find no matching record** through an ordinary `=` condition. If you need to display **all orders**, including those without a coupon code, use `LEFT JOIN`:

```sql
SELECT o.order_id, c.coupon_code
FROM orders AS o
LEFT JOIN coupons AS c
  ON o.coupon_id = c.coupon_id;
```

For orders without a matching right-hand record, `LEFT JOIN` outputs `NULL` in result columns from `coupons`. In complex queries, **`NULL` on the joined table side may be due to no match** rather than an underlying column originally containing `NULL`.

If you need to find orders without a corresponding `coupons` record, usually check a column **that cannot be NULL when a matching row exists** (e.g., `c.coupon_id` as primary key), or use `NOT EXISTS`; do not rely on a nullable column to conclude “no row”.

### 7.2. COUNT(*) Differs from COUNT(column)

With the five rows in the `orders` table above:

```sql
SELECT COUNT(*) AS total_orders,
       COUNT(shipped_at) AS orders_with_shipping_date
FROM orders;
```

Result:

| total_orders | orders_with_shipping_date |
|---:|---:|
| 5 | 2 |

- `COUNT(*)` counts **rows**.
- `COUNT(shipped_at)` counts **non-`NULL` `shipped_at` values**.

Therefore, the number of orders without a shipping date can be computed by:

```sql
SELECT COUNT(*) - COUNT(shipped_at) AS orders_without_shipping_date
FROM orders;
```

The result is `3`. You can use `WHERE shipped_at IS NULL` with `COUNT(*)` to express the same requirement directly.

Aggregate functions such as `SUM` and `AVG` typically **ignore `NULL` input values**. For a set of rows with no non-`NULL` numeric values, `SUM(column)` usually returns `NULL` (whereas `COUNT(column)` returns `0`). If a report requires displaying `0` instead of an absent total, decide explicitly at the presentation/business layer to avoid confusing “no data” with “actual sum is 0”.

### 7.3. Sort Order of NULL Depends on DBMS

`ORDER BY shipped_at` may place `NULL` first or last depending on the DBMS, ascending/descending sort direction, and syntax applied. Some systems support `NULLS FIRST` / `NULLS LAST`, though not all DBMSs and versions are identical.

When display ordering of missing data is an important requirement, **specify it explicitly and test** on the DBMS in use rather than guessing from `ASC` or `DESC`.

## 8. NULL and Integrity Constraints

### 8.1. NOT NULL Defines Required Data

`NOT NULL` asserts that a column must have a value. For orders, `order_id` and `status` are typically indispensable attributes; whereas `shipped_at` may not have a value yet at order creation.

```sql
CREATE TABLE sample_order_status (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    shipped_at DATE NULL
);
```

**Allowing `NULL` does not mean the column can accept arbitrary invalid values.** A date column must still contain a valid date when a value is present. Rules for keys, length, range, and integrity still apply per schema.

### 8.2. CHECK and UNKNOWN: A Seldom-Noticed Trap

In many DBMSs following standard SQL, **a `CHECK` constraint does not reject a row merely because the check expression evaluates to `UNKNOWN`**; a row is generally rejected only when the expression evaluates to `FALSE`.

Example:

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

If `quantity = NULL`, then `quantity > 0` yields `UNKNOWN`. With the `CHECK` above, the row can still be valid under SQL `CHECK` rules. If business logic requires **quantity to always be present and positive**, write:

```sql
CREATE TABLE valid_order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

Here:

- `NOT NULL` forbids missing quantity.
- `CHECK (quantity > 0)` forbids non-positive quantity.
- The primary key ensures each line item is uniquely identified within an order.

For `UNIQUE` on a nullable column, rules regarding multiple `NULL` rows **differ across DBMSs and depending on configuration/index**. Do not deduce uniqueness rules for missing values from how `=` works; check the DBMS specification and use constraints that satisfy business rules properly.

### 8.3. Business Constraints Needing Both Status and Value Presence

If an order has status `SHIPPED`, business rules may require **a shipping date to be mandatory**:

```sql
CREATE TABLE tracked_orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    shipped_at DATE,
    CHECK (status <> 'SHIPPED' OR shipped_at IS NOT NULL)
);
```

The condition means:

- If `status = 'SHIPPED'`, `shipped_at IS NOT NULL` must be true.
- If the status is different, this constraint does not force a shipping date.

This is a **cross-column dependency rule**; checking `shipped_at IS NULL` alone cannot substitute for understanding order status. If business rules prohibit a shipping date on cancelled orders, a separate rule must be defined and added.

## 9. When You Genuinely Need Two NULLs to “Match”

Sometimes the problem is not “find missing data” but **compare two optional values under a policy that considers both missing as a match**. Ordinary `=` does not satisfy this policy.

### 9.1. IS NOT DISTINCT FROM in Standard SQL

In DBMSs that support it, `IS NOT DISTINCT FROM` provides a **`NULL`-aware comparison**:

| Value A | Value B | `A IS NOT DISTINCT FROM B` |
|---|---|---|
| `5` | `5` | `TRUE` |
| `5` | `6` | `FALSE` |
| `5` | `NULL` | `FALSE` |
| `NULL` | `NULL` | `TRUE` |

Example finding records whose `optional_code` **matches a parameter, even when both are missing**:

```sql
-- Standard SQL; must confirm DBMS/version support.
SELECT record_id
FROM records
WHERE optional_code IS NOT DISTINCT FROM :optional_code;
```

`IS DISTINCT FROM` does the inverse check: returns `TRUE` when different under `NULL`-aware policy. Both predicates return `TRUE` or `FALSE`, never `UNKNOWN`, under standard semantics.

**Compatibility note:** PostgreSQL and many modern DBMSs support `IS [NOT] DISTINCT FROM`. In MySQL, the `<=>` operator performs `NULL`-safe equality comparison; syntax is not completely identical to standard SQL. When writing documentation or multi-DBMS code, verify syntax and data type/collation impacts on the target product.

### 9.2. Do Not Arbitrarily Replace NULL with a Sentinel Value to Compare

A commonly seen pattern is:

```sql
-- Discouraged if the placeholder value could be valid data.
WHERE COALESCE(optional_code, 'UNKNOWN') =
      COALESCE(:optional_code, 'UNKNOWN')
```

If `'UNKNOWN'` is also a valid code, a record with that code will be treated as equal to a record missing a code. Additionally, applying a function to a column can affect index usage.

**`COALESCE` is useful for producing an intentional fallback value**, such as:

```sql
SELECT customer_id,
       COALESCE(phone_number, 'Chua cap nhat') AS phone_display
FROM customers;
```

However, this serves **display purposes** and does not alter whether the underlying `phone_number` is `NULL`. To check for missing data, prefer `IS NULL`; for `NULL`-aware comparison, use an operator or condition with defined semantics.

## 10. Process for Choosing the Right Condition in an Application

Before writing SQL, identify the **data goal**:

| Real Requirement | SQL Expression |
|---|---|
| Find orders without a shipping date | `WHERE shipped_at IS NULL` |
| Find orders with a shipping date | `WHERE shipped_at IS NOT NULL` |
| Find orders shipped on a specific date | `WHERE shipped_at = :date_value` with a non-`NULL` parameter |
| Find paid orders not yet shipped | `WHERE status = 'PAID' AND shipped_at IS NULL` |
| Find all orders with a date different from date X, **excluding missing values** | `WHERE shipped_at <> :date_x` |
| Find all orders with a date different from date X, **including missing values** | `WHERE shipped_at <> :date_x OR shipped_at IS NULL` |
| Find records with an optional value matching a parameter, including both `NULL` | `WHERE optional_code IS NOT DISTINCT FROM :code` if supported by DBMS |
| Find records without a corresponding linked record | `NOT EXISTS` with appropriate join condition |

During implementation:

1. **Define the meaning of `NULL` for each column**: unknown, not yet occurred, or not applicable; is an extra status column needed?
2. **Declare domains and constraints**: required values need `NOT NULL`; conditional values need `CHECK` or appropriate rules.
3. **Write queries matching intent**: test absence with `IS NULL`; compare definite values with `=`; compare two `NULL`s as matching using a dedicated mechanism.
4. **Use query parameters**: never concatenate SQL strings from user input. Distinguish a “no filter” parameter from a request to “find rows with `NULL` values”.
5. **Test all three data groups**: `NULL`, matching values, and non-matching values; with `NOT IN`, also test when the subquery returns `NULL`.
6. **Check performance**: `IS NULL` can be optimized and use indexes depending on DBMS, statistics, and data layout; do not avoid correct syntax merely assuming it always performs a full table scan.

## 11. Self-Check Exercises

**Scenario 1 — Filtering missing phone numbers.** The `customers` table has a nullable `phone_number` column. Write a condition to find customers who have not provided a number.

**Hint:** use `WHERE phone_number IS NULL`. The condition `phone_number = NULL` yields `UNKNOWN`, so it will not return the desired rows.

**Scenario 2 — Not Hanoi.** The `customers` table has a nullable `city` column. Reporting wants customers whose city is not `'Ha Noi'` **and customers who have not declared a city**. Write the condition.

**Hint:** `WHERE city <> 'Ha Noi' OR city IS NULL`. Using `<>` alone excludes rows without a city.

**Scenario 3 — NOT IN.** The exclusion list is `(101, NULL)`; check order `102` using `order_id NOT IN (101, NULL)`. What is the result of the condition?

**Hint:** `UNKNOWN`, because `102 <> 101` is `TRUE` while `102 <> NULL` is `UNKNOWN`. `WHERE` does not accept row `102`. If the list comes from a table that may contain `NULL`, consider `NOT EXISTS` on the join condition.

**Scenario 4 — CHECK.** The `order_items` table has `CHECK(quantity > 0)` while `quantity` does not declare `NOT NULL`. Will an insert with `quantity = NULL` definitely be rejected?

**Hint:** no. Under common SQL `CHECK` semantics, `UNKNOWN` is not enough to reject. Add `NOT NULL` if quantity is required.

**Scenario 5 — COUNT.** The `orders` table has 5 rows; `shipped_at` has values on only 2 rows. What do `COUNT(*)` and `COUNT(shipped_at)` return?

**Hint:** `5` and `2`, respectively. `COUNT(column)` does not count `NULL` values.

**Scenario 6 — Two missing values.** An application needs to compare two optional codes and treat them as matching if both are missing. Why is `a = b` insufficient?

**Hint:** `NULL = NULL` yields `UNKNOWN`. You can use `a IS NOT DISTINCT FROM b` on supporting DBMSs or equivalent `NULL`-safe syntax.

**Scenario 7 — Order status.** A row has `status = 'CANCELLED'` and `shipped_at IS NULL`. Should this row be displayed as “awaiting shipment” based solely on `shipped_at`?

**Hint:** no. `NULL` in `shipped_at` only states **there is no shipping date**. Combine status and business rules; a cancelled order is not an order awaiting shipment.

**Scenario 8 — CASE and UNKNOWN.** Which branch does `WHEN NULL = NULL THEN 'equal' ELSE 'other'` take? Does that prove the two values are definitely different?

**Hint:** it enters `ELSE`, because the `WHEN` expression is `UNKNOWN` and therefore not `TRUE`. The `other` result only means the `THEN` branch was not chosen; it does not prove the comparison was `FALSE`.

## Summary

**`NULL` is a marker for the absence of a value**, so ordinary comparisons like `= NULL` or `<> NULL` cannot determine equality/inequality and yield `UNKNOWN`. **`IS NULL` and `IS NOT NULL`** are designed to test directly whether an expression has or lacks a value, returning `TRUE` or `FALSE`.

From this difference stem many consequences: `WHERE` keeps only rows with `TRUE` conditions; `NOT` does not turn `UNKNOWN` into `TRUE`; `NOT IN` can produce surprises when containing `NULL`; `COUNT(column)` skips `NULL`; and `CHECK` must be combined with `NOT NULL` when data is required.

When designing and querying databases, ask **“Am I comparing two values, testing whether a value is missing, or wanting to treat two missing values as equivalent?”**. Choosing the right question leads to the right operator and keeps data, SQL queries, integrity constraints, and business outcomes consistent.
