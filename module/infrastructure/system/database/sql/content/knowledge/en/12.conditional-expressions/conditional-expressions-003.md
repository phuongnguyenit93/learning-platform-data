# Common Result Type Across CASE Branches

When writing `CASE` in SQL, a single statement can return different values depending on conditions: an order status as text, a payment amount as a number, a due date as a date, or a verification flag as `TRUE`/`FALSE`. However, in many DBMSs such as **PostgreSQL**, all `THEN` and `ELSE` branches of **a single `CASE` expression** must resolve to **a single common result data type** before the query is executed.

This is easy to overlook because we often read `CASE` thinking: “if the condition is true, take that branch and ignore the rest”. Choosing the **value** conditionally and determining the **data type** for the entire expression are two separate steps.

This lesson focuses on **Database SQL → Conditional Branching in SQL → Common Result Type Across CASE Branches**: why returning a number in one branch and a string in another can fail; how `NULL` affects type resolution; when SQL converts types implicitly and when you must use `CAST`; and how to design stable result columns for queries and APIs. Primary examples use **PostgreSQL**, along with key differences to note in other DBMSs.

## 1. CASE is an expression with a data type

Two common forms of `CASE`:

**Searched CASE**: evaluates multiple separate conditions.

```sql
CASE
    WHEN condition_1 THEN result_1
    WHEN condition_2 THEN result_2
    ELSE result_default
END
```

**Simple CASE**: compares one expression against candidate values.

```sql
CASE expression
    WHEN value_1 THEN result_1
    WHEN value_2 THEN result_2
    ELSE result_default
END
```

Both produce **a single result value** wherever they appear. For example:

```sql
SELECT
    120 AS amount,
    CASE
        WHEN 120 >= 100 THEN 'Large order'
        ELSE 'Small order'
    END AS amount_group;
```

The result of `CASE` is the string `'Large order'`. More importantly, regardless of which branch is chosen, this `CASE` expression is **a text-returning expression** under the DBMS's type resolution rules.

Distinguish three expression positions:

| Position | Responsibility | Data type requirement |
| --- | --- | --- |
| `WHEN condition` in searched CASE | Decides branch selection | Condition must be a valid logical expression; PostgreSQL requires type `BOOLEAN` |
| `CASE expression WHEN value` in simple CASE | Identifies matching branch | Values must be comparable according to DBMS conversion and operator rules |
| `THEN result` and `ELSE result` | Supplies the final value | Results must have a common data type determinable by the DBMS |

**The data type of the condition does not determine the data type of the result.** For example, `WHEN amount > 0` is a boolean condition, whereas `THEN 'Has amount'` is text.

## 2. Why is a common result type required?

A column in a SQL result set is typically described by metadata consisting of **column name and data type**. Applications, JDBC/ODBC drivers, reporting tools, or outer queries need to know how to read that column.

Consider the expression:

```sql
SELECT CASE
    WHEN TRUE THEN 10
    ELSE 20
END AS chosen_number;
```

Both branches return integers, so the result type is easy to determine.

Now consider writing:

```sql
SELECT CASE
    WHEN TRUE THEN 10
    ELSE 'No data'
END AS chosen_value;
```

The DBMS must decide whether the entire `chosen_value` column is **numeric** or **text**. Just because the first branch evaluates to true does not mean the remaining branch is allowed to carry an arbitrary incompatible type.

In PostgreSQL, `'No data'` starts out as an untyped string literal (`unknown`). Combined with an integer branch, the DBMS may try to cast that literal to a numeric type and raise an error saying **the string cannot be converted to integer**. Even if you explicitly cast the string to `TEXT`, `INTEGER` and `TEXT` branches will still error because no common type exists under PostgreSQL's resolution rules.

A heterogeneous `CASE` result is not automatically treated as “return whatever type fits each row”, especially in DBMSs with static typing like PostgreSQL.

### Selected value differs from resolved type

Picture two phases:

```text
SQL statement containing CASE
         │
         ▼
Analysis and type resolution
    ├─ Validate WHEN conditions
    ├─ Inspect types of THEN and ELSE results
    ├─ Find a valid common result type
    └─ Apply needed casts or raise an error
         │
         ▼
Row-by-row execution
    ├─ Find the selected WHEN condition
    └─ Return value of the resolved result type
```

Do not count on a `WHEN` condition always being true to bypass an incompatible `THEN`/`ELSE` branch type.

## 3. How PostgreSQL infers the type of CASE

PostgreSQL has a *type resolution* mechanism for `CASE`, `UNION`, and several other constructs. For `CASE`, the DBMS examines all result expressions, including `THEN` and `ELSE`.

A practical way to understand it:

1. If all result expressions share the same non-`unknown` type, that type is normally kept.
2. Untyped string literals and uncast `NULL` values can participate as type `unknown`; they **do not always force** the result to become `TEXT`.
3. If every result is `unknown`, PostgreSQL normally chooses `TEXT`.
4. When multiple distinct types are present, PostgreSQL applies **type categories**, **preferred types**, and **implicit cast** rules to pick a candidate type. If no suitable type exists, the query is rejected.
5. Even after a common type is chosen, a literal may still **fail to convert** to that type, causing an error.
6. Special types such as domains, arrays, enums, or user-defined types have their own rules; do not infer behavior solely from a type's display name.

In PostgreSQL's type resolution algorithm, the `ELSE` expression is examined before `THEN` expressions when considering type candidates. That is an implementation detail for complex casting edge cases; beginners should prioritize **writing branches with the same explicit type** rather than relying on order to coax a desired type.

### Inspecting types with pg_typeof

PostgreSQL provides the `pg_typeof(expression)` function to inspect the resolved type of an expression:

```sql
SELECT
    pg_typeof(
        CASE WHEN TRUE THEN 10 ELSE 20 END
    ) AS integer_case_type,

    pg_typeof(
        CASE WHEN TRUE THEN 10 ELSE 20.5 END
    ) AS decimal_case_type,

    pg_typeof(
        CASE WHEN TRUE THEN 'A' ELSE 'B' END
    ) AS text_case_type;
```

In PostgreSQL, the resolved types above are `integer`, `numeric`, and `text`, respectively.

`pg_typeof` is a **PostgreSQL-specific** function. Other DBMSs have different metadata inspection tools or type inference rules; do not copy this exact syntax verbatim to MySQL or SQL Server.

## 4. Practice table for CASE scenarios

To work on a consistent dataset, open a **practice PostgreSQL** connection and create a temporary table:

```sql
CREATE TEMP TABLE case_result_lab (
    order_id        INTEGER PRIMARY KEY,
    order_status    TEXT,
    quantity        INTEGER,
    amount          NUMERIC(12, 2),
    discount_amount NUMERIC(12, 2),
    paid_at         DATE
);

INSERT INTO case_result_lab (
    order_id, order_status, quantity,
    amount, discount_amount, paid_at
)
VALUES
    (1, 'NEW',       2,   50.00, NULL,  NULL),
    (2, 'PAID',      5,  120.00, 10.00, DATE '2026-04-01'),
    (3, 'CANCELLED', 0,    0.00, NULL,  NULL),
    (4, 'REFUNDED',  1,   50.00, 50.00, DATE '2026-04-03'),
    (5, NULL,       3,     NULL, NULL,  NULL);

SELECT *
FROM case_result_lab
ORDER BY order_id;
```

The `case_result_lab` table is a **temporary table** that exists only for the current session. Run the table creation statement once per session; if the name already exists, open a new session or choose another practice table name.

| `order_id` | `order_status` | `quantity` | `amount` | `discount_amount` | `paid_at` |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | NEW | 2 | 50.00 | `NULL` | `NULL` |
| 2 | PAID | 5 | 120.00 | 10.00 | 2026-04-01 |
| 3 | CANCELLED | 0 | 0.00 | `NULL` | `NULL` |
| 4 | REFUNDED | 1 | 50.00 | 50.00 | 2026-04-03 |
| 5 | `NULL` | 3 | `NULL` | `NULL` | `NULL` |

The following sections use this table to demonstrate patterns that yield stable common types.

## 5. Branches all returning text

A common case is mapping status codes to display labels:

```sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'PAID' THEN 'Paid'
        WHEN order_status = 'NEW' THEN 'New order'
        WHEN order_status = 'CANCELLED' THEN 'Cancelled'
        WHEN order_status = 'REFUNDED' THEN 'Refunded'
        ELSE 'Unspecified'
    END AS status_label
FROM case_result_lab
ORDER BY order_id;
```

All result values are string literals, so PostgreSQL resolves the result type to `TEXT`.

| Order | `status_label` |
| ---: | --- |
| 1 | New order |
| 2 | Paid |
| 3 | Cancelled |
| 4 | Refunded |
| 5 | Unspecified |

Even though the underlying `order_status` is `NULL`, the expression has `ELSE 'Unspecified'` and returns a string. This is a **display rule**: the stored data remains `NULL`.

If the label should preserve missingness for downstream handling, omit `ELSE` or use `ELSE NULL::TEXT`; unmatched rows then return `NULL`.

### Untyped string literals are not always TEXT

In PostgreSQL, an uncast literal like `'42'` initially carries the special `unknown` type in certain contexts. Placed alongside a numeric result, the DBMS can deduce it should be a number:

```sql
SELECT
    CASE WHEN TRUE THEN 42 ELSE '0' END AS numeric_result,
    pg_typeof(
        CASE WHEN TRUE THEN 42 ELSE '0' END
    ) AS numeric_result_type;
```

The resolved type is `integer`: the literal `'0'` can be converted to an integer.

However, this does **not** mean any string can be paired with a number. Only a string representing a valid value of the target type will convert.

## 6. Mixing integers and decimals

Example:

```sql
SELECT
    CASE
        WHEN TRUE THEN 7
        ELSE 2.75
    END AS result_value,
    pg_typeof(
        CASE WHEN TRUE THEN 7 ELSE 2.75 END
    ) AS result_type;
```

PostgreSQL resolves `7` (integer) and `2.75` (numeric literal) to type `NUMERIC`. The value in this example is `7`, yet the **expression type** is `NUMERIC`.

With the practice table:

```sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'PAID' THEN amount
        ELSE 0
    END AS paid_amount,
    pg_typeof(
        CASE
            WHEN order_status = 'PAID' THEN amount
            ELSE 0
        END
    ) AS result_type
FROM case_result_lab
ORDER BY order_id;
```

The `amount` column is `NUMERIC(12,2)`, while `0` is an integer literal. PostgreSQL finds the common type `numeric`. The `paid_amount` results are `0`, `120.00`, `0`, `0`, `0` for rows 1..5.

Here `ELSE 0` means “orders not in PAID status count as 0 in the report”. That is a business choice, not something `CASE` requires. If you must distinguish “not applicable” from 0, `ELSE NULL::NUMERIC` is more appropriate.

### INTEGER and BIGINT

Integer types differ in range. If one branch has a `BIGINT` value and another has `INTEGER`, PostgreSQL can infer `BIGINT`:

```sql
SELECT pg_typeof(
    CASE
        WHEN TRUE THEN 1::INTEGER
        ELSE 3000000000::BIGINT
    END
) AS common_integer_type;
```

The result is `bigint`. Picking the wider type allows representing larger integer values within `BIGINT` range, though it does not mean intermediate operations before `CASE` will automatically avoid overflow.

For example, if `THEN` adds two `INTEGER` values that overflow, having `BIGINT` in `ELSE` does not make the addition inside `THEN` execute in `BIGINT`. When wide arithmetic is needed, cast **before computing**:

```sql
CASE
    WHEN some_condition
        THEN integer_column::BIGINT + 1::BIGINT
    ELSE 0::BIGINT
END
```

This illustrates expression structuring; `some_condition` and `integer_column` are placeholder names for a real query.

### NUMERIC and DOUBLE PRECISION

When mixing exact decimal numbers with floating-point numbers, the common type can become an approximate type under the DBMS's type conversion rules. In PostgreSQL:

```sql
SELECT pg_typeof(
    CASE
        WHEN TRUE THEN 1.25::NUMERIC
        ELSE 2.5::DOUBLE PRECISION
    END
) AS mixed_numeric_type;
```

This yields `double precision`. That matters when computing monetary values: **a single approximate branch can turn the entire expression into an approximate type**. To preserve exact decimal arithmetic for financial logic, use `NUMERIC` consistently across branches instead of accidental `FLOAT`.

## 7. Why do numeric and text branches often cause errors?

Consider the following expression:

```sql
-- PostgreSQL: example error converting a string literal to integer
SELECT CASE
    WHEN TRUE THEN 100
    ELSE 'Not applicable'
END AS value_or_message;
```

The error does not depend on whether `TRUE` or `FALSE` is picked for a given row. While resolving the common result type, PostgreSQL sees an integer branch and an untyped string literal; when it tries to parse the string literal as an integer, conversion fails.

If you explicitly cast the string to `TEXT`:

```sql
-- PostgreSQL: example of types with no direct common resolution
SELECT CASE
    WHEN TRUE THEN 100::INTEGER
    ELSE 'Not applicable'::TEXT
END;
```

the query is still invalid because integer and text are not implicitly unified into a single `CASE` result type this way in PostgreSQL.

### Approach 1: Convert all branches to TEXT when the result is a display label

```sql
SELECT order_id,
       CASE
           WHEN amount IS NULL THEN 'No amount'
           ELSE amount::TEXT
       END AS amount_display
FROM case_result_lab
ORDER BY order_id;
```

Both branches return `TEXT`. The `amount_display` column is **text for display**, no longer a number you can pass directly to `SUM` or `AVG`.

To keep calculating with numbers, keep the numeric column separate and generate the label only at the reporting or application layer:

```sql
SELECT order_id,
       amount AS amount_numeric,
       CASE
           WHEN amount IS NULL THEN 'No amount'
           ELSE amount::TEXT
       END AS amount_display
FROM case_result_lab
ORDER BY order_id;
```

This saves the application from parsing strings like `'No amount'` back into numeric data.

### Approach 2: Keep all branches NUMERIC if the result needs calculation

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN amount
           WHEN order_status = 'REFUNDED' THEN -amount
           ELSE 0::NUMERIC
       END AS signed_amount
FROM case_result_lab
ORDER BY order_id;
```

Every result is numeric or converts to numeric. In the sample data, `signed_amount` produces `0`, `120.00`, `0`, `-50.00`, `0`.

If an unknown status should yield a **missing value**, use `ELSE NULL::NUMERIC` instead of 0. Choosing between `0` and `NULL` must reflect business meaning.

### Approach 3: Separate status labels from numeric values

In an API, it is usually cleaner to return:

```sql
SELECT
    order_id,
    CASE
        WHEN amount IS NULL THEN 'missing'
        ELSE 'known'
    END AS amount_status,
    amount AS amount_value
FROM case_result_lab
ORDER BY order_id;
```

`amount_status` is text; `amount_value` stays numeric. A single `CASE` column does not have to carry two incompatible kinds of data simultaneously.

## 8. NULL in CASE: untyped and typed

`NULL` does not inherently carry a numeric, text, or date type unless typed in context. Consequently, an untyped `NULL` adapts to the common type of the remaining branches.

### With ELSE NULL or omitting ELSE

```sql
SELECT
    pg_typeof(
        CASE WHEN TRUE THEN 100 ELSE NULL END
    ) AS inferred_number_type,

    pg_typeof(
        CASE WHEN TRUE THEN DATE '2026-04-01' ELSE NULL END
    ) AS inferred_date_type;
```

The results are `integer` and `date`, respectively.

When **`ELSE` is omitted**, `CASE` semantics return `NULL` if no `WHEN` condition matches:

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN amount
       END AS amount_only_when_paid
FROM case_result_lab
ORDER BY order_id;
```

This column has type `numeric` due to `THEN amount`. Non-`PAID` orders return `NULL`; only order 2 returns `120.00`.

### All branches are NULL

```sql
SELECT pg_typeof(
    CASE WHEN TRUE THEN NULL ELSE NULL END
) AS all_null_type;
```

In PostgreSQL, when every result is untyped, it resolves to `text`. This is an easy surprise: not every `NULL`-returning expression automatically receives the type your application expects.

If the column must be `NUMERIC`:

```sql
SELECT
    CASE
        WHEN TRUE THEN NULL::NUMERIC
        ELSE NULL::NUMERIC
    END AS missing_numeric;
```

If the column must be `DATE`:

```sql
SELECT
    CASE
        WHEN TRUE THEN CAST(NULL AS DATE)
        ELSE CAST(NULL AS DATE)
    END AS missing_date;
```

Explicitly typing `NULL` helps when creating views, exporting reports, and returning stable column metadata to applications.

### Typed NULL can still conflict

Do not assume writing `NULL` in any branch is always safe:

```sql
-- PostgreSQL: NUMERIC and DATE have no valid common CASE type
SELECT CASE
    WHEN TRUE THEN NULL::NUMERIC
    ELSE DATE '2026-04-01'
END;
```

Even though the first branch's value is still `NULL`, that expression **already has type NUMERIC**. It participates in type resolution just like non-`NULL` expressions.

## 9. CASE for DATE, TIMESTAMP, and BOOLEAN values

### 9.1. Dates: do not mix dates with arbitrary text labels

A requirement like “if the order is paid, take the payment date; otherwise, no date” can be written:

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN paid_at
           ELSE NULL::DATE
       END AS confirmed_payment_date
FROM case_result_lab
ORDER BY order_id;
```

The result column has type `DATE`. Row 2 returns `2026-04-01`; all other rows return `NULL`.

Do not write `ELSE 'Unpaid'` if the result must be a date: PostgreSQL may try to cast that string to `DATE` and fail. If the UI needs a text message, create a separate text `payment_date_label` column:

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' AND paid_at IS NOT NULL
               THEN paid_at::TEXT
           ELSE 'No payment date'
       END AS payment_date_label
FROM case_result_lab
ORDER BY order_id;
```

In production data, `DATE` values should remain dates in the data layer; formatting date strings for end users is best handled by the application according to timezone and display locale (especially when working with `TIMESTAMP`).

### 9.2. BOOLEAN: returning logical values consistently

If you want to know whether an order is paid:

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN TRUE
           WHEN order_status IS NULL THEN NULL::BOOLEAN
           ELSE FALSE
       END AS is_paid
FROM case_result_lab
ORDER BY order_id;
```

The result type is `BOOLEAN`. For row 5, the status is missing so `is_paid` is `NULL`, rather than being lumped into `FALSE`.

If one branch returns `TRUE` and another returns the number `0`, you are mixing **boolean** and **integer**. PostgreSQL does not allow that as a standard common type. To return a numeric `0/1` flag, all branches should be `INTEGER`:

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN 1
           WHEN order_status IS NULL THEN NULL::INTEGER
           ELSE 0
       END AS paid_flag
FROM case_result_lab
ORDER BY order_id;
```

When passing data through an API, agree explicitly on whether flags are booleans, integers, or strings rather than mixing representations across branches.

## 10. Common type and NUMERIC precision/scale are separate concerns

A column declared `NUMERIC(12,2)` has:

- **Precision** 12: up to 12 significant decimal digits in standard format.
- **Scale** 2: two digits after the decimal point.

When that column enters a `CASE` expression, PostgreSQL usually resolves the **base type** as `numeric`. Do not assume the resulting expression always retains the exact precision and scale constraints of the original `NUMERIC(12,2)` column.

Example:

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN amount
           ELSE 1.2345::NUMERIC
       END AS result_amount
FROM case_result_lab
ORDER BY order_id;
```

`result_amount` has type `NUMERIC`, but values may display different numbers of decimal places depending on the branch and expression. If a **result column** must be enforced to two decimal places, apply `CAST` around the entire `CASE`:

```sql
SELECT order_id,
       CAST(
           CASE
               WHEN order_status = 'PAID' THEN amount
               ELSE 1.2345::NUMERIC
           END AS NUMERIC(12,2)
       ) AS result_amount
FROM case_result_lab
ORDER BY order_id;
```

This rounds the `ELSE` branch result to `1.23` under PostgreSQL's `numeric` rounding rules.

**Be careful:** `CAST(... AS NUMERIC(12,2))` does not just format display output. It can **round** values and **raise an overflow error** if a converted value exceeds the target type's range. Choose `precision` and `scale` according to the valid data domain, not arbitrary numbers picked solely for formatting.

If you only want two decimal places in the UI while preserving full calculation precision, you may need to separate the **numeric value** from **display formatting**.

## 11. Implicit conversion and explicit CAST

**Implicit conversion** occurs when the DBMS inserts a type conversion automatically where context allows. **Explicit conversion** is specified directly by the SQL author, for example:

```sql
CAST(expression AS target_type)
```

PostgreSQL also supports the shorthand syntax:

```sql
expression::target_type
```

Both syntaxes keep output types clear:

```sql
SELECT
    CASE
        WHEN TRUE THEN CAST(1 AS NUMERIC)
        ELSE CAST(2 AS NUMERIC)
    END AS numeric_value,

    CASE
        WHEN TRUE THEN CAST(1 AS TEXT)
        ELSE CAST(2 AS TEXT)
    END AS text_value;
```

Both outputs may look like `1`, but the first column is numeric and the second is text. That difference affects addition, comparisons, sorting, drivers, and rendering.

### CAST per branch or CAST the whole CASE?

The two approaches often differ in meaning:

**Cast before selecting a branch:**

```sql
CASE
    WHEN condition THEN expression_a::NUMERIC
    ELSE expression_b::NUMERIC
END
```

**Resolve a common result then cast afterward:**

```sql
CAST(
    CASE
        WHEN condition THEN expression_a
        ELSE expression_b
    END
    AS NUMERIC
)
```

The second approach **only works if `CASE` itself can already resolve a common type**. If `expression_a` is `TEXT` and `expression_b` is `INTEGER` (incompatible in PostgreSQL), wrapping `CAST(... AS NUMERIC)` around the outside will not fix the type-resolution error occurring **inside `CASE`**.

When mixing numeric strings and actual numbers, convert branches to a single type at their output:

```sql
SELECT CASE
    WHEN TRUE THEN '125.50'::NUMERIC
    ELSE 0::NUMERIC
END AS amount;
```

Casting a string that does not represent a valid number will still error even with an explicit `CAST`. Therefore, validate source data or design columns with the right data type from the start.

### CASE does not guarantee masking all expression errors in unselected branches

Normally, `CASE` does not need to evaluate the result expression of an unselected branch for each row. However, that rule does not mask every error: PostgreSQL may evaluate certain constants and expressions at plan time, before row-by-row branch selection. Constant division by zero or an invalid literal cast in another branch can still fail depending on query structure and evaluation stage.

In practice, ensure **every branch is syntactically and type-wise valid**; for sensitive operations, guard conditions appropriately within the expression itself.

## 12. Stable return types for application queries

Suppose an application reads a `net_amount` report field as a decimal number. An expression such as:

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID'
               THEN amount - COALESCE(discount_amount, 0)
           ELSE 'N/A'
       END AS net_amount
FROM case_result_lab;
```

mixes a numeric result with the label literal `'N/A'`. In PostgreSQL, it may fail type resolution/conversion and throw an error. Moreover, converting everything to strings prevents the application from receiving `net_amount` as a numeric column.

A cleaner result design:

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' AND amount IS NOT NULL
             THEN amount - COALESCE(discount_amount, 0)
           ELSE NULL::NUMERIC
       END AS net_amount,
       CASE
           WHEN order_status = 'PAID' AND amount IS NOT NULL
             THEN 'calculated'
           WHEN amount IS NULL THEN 'missing_amount'
           ELSE 'not_applicable'
       END AS net_amount_status
FROM case_result_lab
ORDER BY order_id;
```

Two columns convey two distinct meanings:

- `net_amount`: type `NUMERIC`, holding a valid number or `NULL`.
- `net_amount_status`: type `TEXT`, explaining why a value is present or absent.

For order 2, `net_amount = 110.00` and `status = 'calculated'`. For order 5, `net_amount` is `NULL` with status `'missing_amount'`. For orders 1, 3, and 4, `net_amount` is `NULL` and status is `'not_applicable'`.

This avoids turning a single column into a “sometimes number, sometimes text” mix—very helpful when mapping to Java `BigDecimal`, DTOs, JSON APIs, spreadsheets, or BI tools.

### CASE in ORDER BY also needs a common type

`CASE` appears not only in `SELECT` but also in `ORDER BY`, `WHERE`, `GROUP BY`, and nested expressions where syntax allows. For any single `CASE`, the common result type rule still applies.

Example generating numeric priority ordering:

```sql
SELECT order_id, order_status
FROM case_result_lab
ORDER BY
    CASE
        WHEN order_status = 'NEW' THEN 1
        WHEN order_status = 'PAID' THEN 2
        WHEN order_status = 'REFUNDED' THEN 3
        WHEN order_status = 'CANCELLED' THEN 4
        ELSE 5
    END,
    order_id;
```

All `THEN`/`ELSE` branches are integers; the sort expression has a consistent type. If you mixed `THEN 'First'` with `ELSE 2`, you would need to decide **whether the goal is numeric ordering or text labels** before fixing the type.

## 13. Using CASE with COALESCE and NULLIF

`COALESCE` and `NULLIF` can also appear inside branches; they affect the **value** and sometimes the **type** of the result expression.

### COALESCE provides a same-type default value

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID'
               THEN COALESCE(amount, 0::NUMERIC)
           ELSE NULL::NUMERIC
       END AS paid_amount
FROM case_result_lab
ORDER BY order_id;
```

`COALESCE(amount, 0::NUMERIC)` returns a numeric result, pairing cleanly with `ELSE NULL::NUMERIC`. Still, replacing a missing `amount` with 0 is a business decision: if a missing amount should be flagged as an error rather than treated as 0, do not use `COALESCE` like this.

### NULLIF protects denominators

```sql
SELECT order_id,
       CASE
           WHEN amount IS NULL THEN NULL::NUMERIC
           ELSE amount / NULLIF(quantity, 0)
       END AS amount_per_unit
FROM case_result_lab
ORDER BY order_id;
```

The `amount_per_unit` column has type `NUMERIC`. When `quantity = 0`, `NULLIF(quantity, 0)` returns `NULL`, making the division undefined instead of raising a division-by-zero error in PostgreSQL. Here the `ELSE` branch can return `NULL` even when `CASE` did not enter a `THEN NULL` branch.

If the application needs to know why no result exists (missing amount vs. zero quantity), add a separate status column. `NULL` itself does not carry the reason.

## 14. Simple CASE and searched CASE: the common-type rule stays the same

Both styles below return text labels:

```sql
SELECT order_id,
       CASE order_status
           WHEN 'NEW' THEN 'new'
           WHEN 'PAID' THEN 'paid'
           ELSE 'other'
       END AS simple_status,
       CASE
           WHEN order_status = 'NEW' THEN 'new'
           WHEN order_status = 'PAID' THEN 'paid'
           ELSE 'other'
       END AS searched_status
FROM case_result_lab
ORDER BY order_id;
```

The difference between the two forms lies in **how conditions are tested**:

- `simple CASE` compares one expression against the values in `WHEN`.
- `searched CASE` lets each `WHEN` be an arbitrary condition, such as `amount > 100 AND order_status = 'PAID'`.

Both still require a common result type across **`THEN` and `ELSE`**. There is no rule saying “simple CASE uses one type while searched CASE allows multiple types”.

For `NULL`, remember that `CASE order_status WHEN NULL THEN ...` is not the right way to detect missing values under standard comparison logic:

```sql
-- Do not use this to check order_status IS NULL
CASE order_status
    WHEN NULL THEN 'missing'
    ELSE 'known'
END
```

In PostgreSQL, ordinary comparisons with `NULL` never yield TRUE. Use searched CASE:

```sql
CASE
    WHEN order_status IS NULL THEN 'missing'
    ELSE 'known'
END
```

This is a matter of **branch-selection conditions**, separate from the **common result type** rule.

## 15. Differences to remember across DBMSs

The `CASE` keyword is universal, yet type systems vary across DBMSs.

| DBMS | Key points about CASE result types |
| --- | --- |
| **PostgreSQL** | Resolves a common type from all branches using type categories, preferred types, and conversion rules. A `CASE` has fixed result-type metadata; mixing `TEXT` and `INTEGER` does not create a per-row mixed column. |
| **SQL Server** | Result type is normally determined by **data type precedence** among result expressions; the remaining branches must convert accordingly, or an error occurs. |
| **MySQL** | Applies its own type-aggregation rules across `CASE` branches covering numeric, string, and date/time groups. Conversions and warnings depend on types and context; do not assume identical behavior to PostgreSQL. |
| **Oracle Database** | Result types must be compatible under Oracle's `CASE` rules; for numbers, Oracle applies **numeric precedence**. Character types, dates, and implicit casts must be checked separately. |
| **SQLite** | Uses **dynamic typing**; values returned by `CASE` can carry different storage classes per branch and per row, especially in standalone query expressions. Do not assume other DBMSs behave this way. |

### Example difference with SQLite

In SQLite, you can inspect the runtime type of the returned value:

```sql
-- SQLite (not a PostgreSQL static result-type example)
SELECT typeof(
    CASE WHEN 1 = 1 THEN 100 ELSE 'n/a' END
) AS selected_storage_class;
```

The result can be `integer` because the selected branch returns a number. If the condition changes to pick `'n/a'`, `typeof(...)` returns `text`. **This reflects how SQLite classifies values**, unlike PostgreSQL's mechanism of resolving one common static type for `CASE`.

Even in SQLite, when inserting results into a constrained table, a `STRICT` table, or an application expecting a stable schema, target types still need management. Designing APIs with stable types is always valuable regardless of DBMS flexibility.

### Avoid assuming “CASE always returns the first branch's type”

That assumption is false in many DBMSs. In PostgreSQL, the type is resolved from **all** `THEN` and `ELSE` results. In SQL Server, a higher-precedence type can be chosen even if it is not in the first branch. In SQLite, the value's type can depend on whichever branch executes.

Therefore, when writing cross-DBMS SQL, specify types explicitly with `CAST` whenever the application relies on an exact type.

## 16. Common errors and how to fix them

| Symptom | Cause | Fix |
| --- | --- | --- |
| `CASE types integer and text cannot be matched` in PostgreSQL | Branch results have two types with no common type | Pick a single target type for the business case; `CAST` each branch consistently |
| `invalid input syntax for type integer` on a text literal | PostgreSQL tries to convert an `unknown` literal to a number, but its content is not numeric | Do not mix text labels with numeric values; split out a label column or cast all results to `TEXT` |
| `CASE` result becomes `NUMERIC` even though one branch is `INTEGER` | The DBMS selected a common numeric type capable of holding decimals | Identify the intended return type and cast explicitly if needed |
| Monetary values turn into `DOUBLE PRECISION` | A floating-point branch entered type resolution | Use `NUMERIC`/`DECIMAL` consistently for monetary data |
| `CASE WHEN ... THEN NULL ELSE NULL END` gets an unexpected type | All `NULL` results are untyped, so the DBMS picks a default type | Write `NULL::NUMERIC`, `NULL::DATE`, or an explicit cast |
| One branch is DATE and another is `'No date'` | A text label does not convert to a valid date | Return `DATE`/`NULL::DATE` and create a separate display column |
| `CAST(CASE ... END AS ...)` still raises a type error | The `CASE` branches themselves could not agree on a common type | `CAST` inside each `THEN`/`ELSE` branch first |
| Returned data gets rounded or overflows after casting | Target numeric type has limited precision/scale | Choose type and rounding rules to match the real value domain |
| `TRUE/FALSE` flags mixed with `0/1` numbers | Boolean and integer are different result types | Pick one representation contract: boolean or integer |
| Division still errors even in an unselected branch | Constant expressions or planning steps may evaluate early; or the guard condition fails to protect the expression | Ensure all expressions are valid and guard denominators with `NULLIF` or proper conditions |
| Same CASE yields a different result type after migrating DBMSs | DBMS-specific type resolution and coercion rules | Check the target DBMS, use explicit `CAST`, and inspect output metadata |

## 17. Self-practice exercises

Use the temporary `case_result_lab` table created in section 4 in PostgreSQL. For each exercise, **predict the result type first**, then predict each row's value.

### Exercise 1. Branches with the same integer type

Predict the type returned by `pg_typeof`:

```sql
SELECT pg_typeof(
    CASE WHEN TRUE THEN 10 ELSE 20 END
);
```

Why does the `TRUE` condition not eliminate the need to resolve the `ELSE` branch's type?

### Exercise 2. Integer and decimal branches

```sql
SELECT pg_typeof(
    CASE WHEN TRUE THEN 10 ELSE 20.75 END
);
```

What is the result type? Rewrite it so both branches explicitly have type `NUMERIC`.

### Exercise 3. Numeric branch and text label

Is the following query valid in PostgreSQL?

```sql
SELECT order_id,
       CASE
           WHEN amount IS NULL THEN 'No amount'
           ELSE amount
       END AS amount_or_message
FROM case_result_lab;
```

Fix it for two requirements: (a) the column is strictly for text display; (b) the column stays numeric for calculations, and the message is returned in a separate column.

### Exercise 4. Untyped NULL

Predict the types:

```sql
SELECT
    pg_typeof(CASE WHEN TRUE THEN 5 ELSE NULL END),
    pg_typeof(CASE WHEN TRUE THEN NULL ELSE NULL END);
```

Write a `CASE` returning `NULL` in every branch that has type `DATE`.

### Exercise 5. Amount column

Using `case_result_lab`, create column `signed_amount`:

- `PAID`: return `amount`.
- `REFUNDED`: return `-amount`.
- Other statuses: return `0` as `NUMERIC`.

What are the values ordered by `order_id`?

### Exercise 6. Payment date

Write a `CASE` returning `paid_at` if the order is `PAID`, otherwise `NULL::DATE`. Use `pg_typeof` to verify the result type.

### Exercise 7. Three-state boolean flag

Create column `is_paid`: `TRUE` if `PAID`, `NULL` if `order_status IS NULL`, otherwise `FALSE`. Why should you not return `0` in `ELSE` if you want type `BOOLEAN`?

### Exercise 8. Scale and CAST outside CASE

Given the expression:

```sql
CASE
    WHEN order_status = 'PAID' THEN amount
    ELSE 1.2345::NUMERIC
END
```

Show how to cast **the entire result value** to `NUMERIC(12,2)`. What will the `ELSE` branch value become in PostgreSQL?

### Exercise 9. CASE with a common type in ORDER BY

Write a query sorting `NEW` first, `PAID` next, `REFUNDED` then `CANCELLED`, and `NULL` status last. Use a `CASE` returning integer ranks in `ORDER BY`.

### Exercise 10. Proposing an API structure

An application wants to return the payment amount (number or missing) and the reason why it is missing. Propose two columns instead of one column that alternates between `NUMERIC` and `'N/A'`. Explain how this helps mapping to Java `BigDecimal` and APIs.

## 18. Solution hints

**Exercise 1:** `integer`. PostgreSQL resolves the type of the entire `CASE` expression before conditionally selecting a value.

**Exercise 2:** `numeric`. You can write:

```sql
SELECT pg_typeof(
    CASE
        WHEN TRUE THEN 10::NUMERIC
        ELSE 20.75::NUMERIC
    END
);
```

**Exercise 3:** In PostgreSQL, the string `'No amount'` cannot be converted to the numeric type of `amount`. Option (a):

```sql
SELECT order_id,
       CASE
           WHEN amount IS NULL THEN 'No amount'
           ELSE amount::TEXT
       END AS amount_display
FROM case_result_lab
ORDER BY order_id;
```

Option (b) keeps `amount` numeric and adds `amount_status`:

```sql
SELECT order_id,
       amount AS amount_value,
       CASE
           WHEN amount IS NULL THEN 'missing'
           ELSE 'known'
       END AS amount_status
FROM case_result_lab
ORDER BY order_id;
```

**Exercise 4:** The results are `integer` and `text`, respectively, in PostgreSQL. Example with type `DATE`:

```sql
SELECT CASE
    WHEN TRUE THEN NULL::DATE
    ELSE NULL::DATE
END AS missing_date;
```

**Exercise 5:**

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN amount
           WHEN order_status = 'REFUNDED' THEN -amount
           ELSE 0::NUMERIC
       END AS signed_amount
FROM case_result_lab
ORDER BY order_id;
```

Values in order: `0`, `120.00`, `0`, `-50.00`, `0`.

**Exercise 6:**

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN paid_at
           ELSE NULL::DATE
       END AS payment_date,
       pg_typeof(
           CASE
               WHEN order_status = 'PAID' THEN paid_at
               ELSE NULL::DATE
           END
       ) AS payment_date_type
FROM case_result_lab
ORDER BY order_id;
```

The result type is `date`.

**Exercise 7:**

```sql
SELECT order_id,
       CASE
           WHEN order_status = 'PAID' THEN TRUE
           WHEN order_status IS NULL THEN NULL::BOOLEAN
           ELSE FALSE
       END AS is_paid
FROM case_result_lab
ORDER BY order_id;
```

All branches are `BOOLEAN`; the number `0` is an integer, not a boolean in PostgreSQL.

**Exercise 8:**

```sql
SELECT order_id,
       CAST(
           CASE
               WHEN order_status = 'PAID' THEN amount
               ELSE 1.2345::NUMERIC
           END AS NUMERIC(12,2)
       ) AS result_amount
FROM case_result_lab
ORDER BY order_id;
```

The `ELSE` branch rounds to `1.23`.

**Exercise 9:**

```sql
SELECT order_id, order_status
FROM case_result_lab
ORDER BY
    CASE
        WHEN order_status = 'NEW' THEN 1
        WHEN order_status = 'PAID' THEN 2
        WHEN order_status = 'REFUNDED' THEN 3
        WHEN order_status = 'CANCELLED' THEN 4
        ELSE 5
    END,
    order_id;
```

**Exercise 10:** You can return `amount_value NUMERIC` (number or `NULL`) and `amount_status TEXT` (`'known'`, `'missing'`, or an appropriate business status). Java can then map `amount_value` to `BigDecimal` and `amount_status` to `String` or an enum, avoiding parsing strings mixed into a numeric column.

When writing a `CASE`, verify **whether the `WHEN` conditions have the right logic**, and then separately verify **what single common type all values in `THEN` and `ELSE` can share**. If the result is used for calculations, preserve the appropriate numeric/date/boolean type and represent missingness with `NULL` or a separate status column. If the result is strictly for display, cast explicitly to text. Defining the output type up front makes SQL queries easier to read, easier to port across DBMSs, and far less error-prone for consuming applications.
