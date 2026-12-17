# NULL in Arithmetic Expressions and String Concatenation

In a sales application, a product's price is **125,000 VND**, the quantity is **2**, yet the staff member has not entered a discount amount. If the `discount_amount` column is `NULL`, what does `2 * 125000 - discount_amount` return? In a customer management system, if `middle_name` is `NULL`, does the concatenation expression `first_name || ' ' || middle_name || ' ' || last_name` produce a complete full name?

Both situations lead to an important rule: **`NULL` indicates a missing or undetermined value; many SQL operators propagate that state to the result**. Especially in arithmetic operations and string concatenation, replacing `NULL` with `0` or an empty string is not merely a syntax issue; it is also a **decision about data meaning**.

This lesson belongs to the **NULL and Comparisons** chapter of **DATABASE_FUNDAMENTALS**. Understanding how `NULL` behaves is foundational for designing data types, integrity constraints, writing SQL, joining tables, building reports, and handling results consistently across database management systems (DBMSs).

After this lesson, you will be able to:

- Explain why expressions like `NULL + 10`, `0 * NULL`, and string concatenation with `NULL` can yield unexpected results.
- Distinguish **no data**, **zero value**, **empty string**, and **defaulted value**.
- Use `COALESCE`, `NULLIF`, `CASE`, `IS NULL`, and string concatenation functions according to business rules.
- Differentiate concatenation methods across PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite.
- Avoid bugs in `SUM`/`AVG` aggregations, full-name formatting, discount calculation, and missing-data classification.

## 1. What Is `NULL`, and What Is `NULL` Not?

In SQL, `NULL` is a **marker that a value is absent or undetermined**. It does not itself explain *why* the data is missing: uncollected, not applicable, hidden, unknown, or pending processing can all be represented by `NULL` if the model is designed that way.

| Value | Possible Meaning | Equal to `NULL`? |
| --- | --- | --- |
| `NULL` | Value not yet available, unknown, or not applicable; business rules are needed to interpret it. | It is itself the missing-value marker. |
| `0` | A known number with value zero. | No. |
| `''` | A string of length 0, per DBMS rules. | In many DBMSs, distinct from `NULL`; Oracle treats empty strings differently. |
| `'NULL'` | A four-character string `N`, `U`, `L`, `L`. | No. |
| `'0'` | A string containing the digit `0`. | No; may be cast to a number in some contexts. |
| `DEFAULT` | Directive to use the column's default value when applicable write syntax is used. | Not a standalone value; a default **can** be defined as `NULL`. |

For example: a `discount_amount` column equal to `0` may mean **confirmed no discount**; equal to `NULL` may mean **discount rate not yet confirmed**. If all `NULL`s are replaced with `0`, the application loses the ability to distinguish those two cases.

Similarly, a middle name of `''` may represent an explicitly entered empty string, whereas `NULL` may mean data has not been collected yet. Some systems intentionally normalize both to the same state, but that must be decided based on business requirements.

**Oracle note:** For character string types such as `VARCHAR2`, current Oracle Database treats zero-length strings as `NULL`. Thus, one must not assume `''` and `NULL` are always distinct in every DBMS.

## 2. Basic Rule: `NULL` Propagates Through Most Arithmetic Operations

Common arithmetic operators include addition (`+`), subtraction (`-`), multiplication (`*`), and division (`/`). In common SQL evaluation, **if an operand is `NULL`, the result of that arithmetic operation is `NULL`**.

| Expression | Common SQL Result | Explanation |
| --- | --- | --- |
| `10 + 5` | `15` | Both numbers are known. |
| `10 + NULL` | `NULL` | Cannot determine the exact number to add. |
| `100 - NULL` | `NULL` | Subtrahend is unknown. |
| `NULL * 3` | `NULL` | One factor is unknown. |
| `0 * NULL` | `NULL` | SQL **does not automatically replace a missing value with a number**, even when real-number math suggests 0. |
| `NULL / 2` | `NULL` | Dividend is unknown. |
| `(10 + NULL) * 2` | `NULL` | `NULL` originates in the addition and then keeps propagating. |
| `10 + COALESCE(NULL, 0)` | `10` | `COALESCE` substitutes the missing value with 0 before adding. |

Example (can be tried in PostgreSQL):

```sql
SELECT
    10 + NULL             AS addition_unknown,
    100 - NULL            AS subtraction_unknown,
    0 * NULL              AS zero_times_unknown,
    (10 + NULL) * 2       AS propagated_unknown,
    10 + COALESCE(NULL, 0) AS addition_with_default;
```

The first four columns receive `NULL`; the last column receives `10`.

This does not mean SQL cannot perform arithmetic with missing data. It means **you must explicitly choose how to handle missing data**: keep the result undetermined, use a sensible default, or exclude the record per business policy.

### Why Is `0 * NULL` Still `NULL`?

In ordinary algebra, `0 × x = 0` for any definite number `x`. However, `NULL` **is not an ordinary variable holding a value**. SQL applies missing-value handling rules to arithmetic operations rather than applying algebraic identities to turn `NULL` into a known number. This is a classic illustration that **SQL semantics differ from pure mathematical computation**.

## 3. Data Table Illustration: Calculating Totals When Discount Is Unknown

Suppose a sales table stores `quantity`, `unit_price`, and `discount_amount`. Policy for the example:

- `discount_amount = 0`: confirmed that the order **has no discount**.
- `discount_amount > 0`: confirmed discount amount.
- `discount_amount IS NULL`: discount amount **not yet confirmed**; final total is undetermined.

Test table using PostgreSQL syntax:

```sql
CREATE TABLE order_lines (
    line_id         INTEGER PRIMARY KEY,
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    unit_price      NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    discount_amount NUMERIC(12, 2)
        CHECK (discount_amount >= 0)
);

INSERT INTO order_lines (line_id, quantity, unit_price, discount_amount)
VALUES
    (1, 2, 125.00, NULL),  -- Discount unknown
    (2, 1, 200.00, 20.00), -- Discount 20
    (3, 3,  50.00,  0.00); -- Confirmed no discount
```

Expected result table:

| line_id | quantity | unit_price | discount_amount | Gross amount | Net amount |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 125.00 | `NULL` | 250.00 | `NULL` |
| 2 | 1 | 200.00 | 20.00 | 200.00 | 180.00 |
| 3 | 3 | 50.00 | 0.00 | 150.00 | 150.00 |

Query:

```sql
SELECT
    line_id,
    quantity * unit_price AS gross_amount,
    quantity * unit_price - discount_amount AS net_amount
FROM order_lines
ORDER BY line_id;
```

In row 1, `250 - NULL` returns `NULL`. This value conveys important information: **the net amount is not yet known**.

The constraint `CHECK (discount_amount >= 0)` **does not forbid `NULL`**: comparing with `NULL` yields `UNKNOWN`, and SQL `CHECK` constraints typically reject only **FALSE** conditions. To force a field to have a value, you need `NOT NULL` and corresponding business workflow design.

**Remember:** `NULL` in source data usually propagates into **computed columns**. If a report unexpectedly shows blank amount cells, check all operands in the expression before patching the presentation layer.

## 4. `COALESCE`: Replacing Missing Values with a Fallback

The `COALESCE(a, b, ...)` function returns the **first non-`NULL` argument**, according to the DBMS's data type rules. If all arguments are `NULL`, the result is `NULL`.

```sql
SELECT
    COALESCE(NULL, 0)           AS fallback_number,
    COALESCE(NULL, NULL, 25)    AS first_present_number,
    COALESCE(NULL, NULL)        AS all_missing;
```

The respective results are `0`, `25`, and `NULL`.

In the billing problem, **if business rules define `NULL` to mean no discount**, you *can* write:

```sql
SELECT
    line_id,
    quantity * unit_price
        - COALESCE(discount_amount, 0) AS net_amount
FROM order_lines
ORDER BY line_id;
```

The results will be **250.00**, **180.00**, and **150.00**, respectively.

However, under the **data policy set in Section 3**, `NULL` means **discount unknown**, so replacing it with 0 turns an *undetermined* row into a *determined* one. In that case, calculating with `COALESCE` is **business-wrong even though syntactically valid**.

There are two reasonable design directions, depending on context:

1. **No discount is represented by 0:** declare `discount_amount NUMERIC(...) NOT NULL DEFAULT 0`, while ensuring application data adheres to that definition.
2. **Discount amount may be undetermined:** keep the column nullable and return the final total only once the discount is known; use another status column if you need to distinguish *unknown*, *not applicable*, and *pending approval*.

### `COALESCE` Is Not a “Fix Every `NULL`” Function

`COALESCE` is a **value-selection rule**, incapable of knowing on its own whether the fallback value is correct. Ask yourself: **“If data is missing, is the fallback value guaranteed to be right by business rules?”**

Examples:

- An ungraded score is **not necessarily** 0 points.
- An uncalculated refund amount is **not necessarily** 0 VND.
- Login counts with no data in a time window **may** be 0, if the model and collection pipeline guarantee “no row” truly means “zero occurrences”.

### Return Type of `COALESCE`

Arguments must be compatible under the DBMS's type conversion rules. For instance, `COALESCE(discount_amount, 0)` makes sense when the column is numeric, whereas `COALESCE(discount_amount, 'chưa biết')` may fail with a type conversion error. If you want to display text like “unknown”, separate **numeric calculation** from **UI formatting**, or use `CASE` and explicit casting intentionally.

## 5. Using `CASE` to Preserve “Unknown” Information

If unit price and quantity are known while discount is unconfirmed, we can compute the total conditionally:

```sql
SELECT
    line_id,
    quantity * unit_price AS gross_amount,
    CASE
        WHEN discount_amount IS NULL THEN NULL
        ELSE quantity * unit_price - discount_amount
    END AS net_amount,
    CASE
        WHEN discount_amount IS NULL THEN 'pending_discount'
        ELSE 'confirmed'
    END AS calculation_status
FROM order_lines
ORDER BY line_id;
```

`CASE` expresses **business branches** explicitly. In the example, `net_amount` remains `NULL` when the discount is unknown, while the application receives `calculation_status` to display an appropriate state.

Alternatively, `CASE` is not strictly needed for `net_amount` since subtraction naturally returns `NULL`; however, adding the status column clarifies **why** the amount is missing. For complex requirements (pending approval, calculation error, missing product info), have a clear status design rather than collapsing every cause into a single `NULL`.

## 6. String Concatenation: Spaces, Middle Names, and Missing Data

In standard SQL and many relational systems, the `||` operator performs **string concatenation**. In DBMSs where this operator follows `NULL`-propagation rules, if **one operand is `NULL`**, the entire concatenation expression can return `NULL`.

PostgreSQL example:

```sql
SELECT
    'Xin chào ' || 'An'        AS message_ok,
    'Xin chào ' || NULL        AS message_missing,
    'A' || '' || 'B'            AS empty_between,
    'A' || NULL || 'B'          AS missing_between;
```

Result:

| Expression | Result in PostgreSQL |
| --- | --- |
| `'Xin chào ' || 'An'` | `'Xin chào An'` |
| `'Xin chào ' || NULL` | `NULL` |
| `'A' || '' || 'B'` | `'AB'` |
| `'A' || NULL || 'B'` | `NULL` |

Worth noting: **an empty string `''` is still a valid string in PostgreSQL**; it differs from `NULL`.

### Common Bug Example When Concatenating Full Names

Suppose the `people` table has an optional middle name column:

```sql
CREATE TABLE people (
    person_id   INTEGER PRIMARY KEY,
    first_name  VARCHAR(60) NOT NULL,
    middle_name VARCHAR(60),
    last_name   VARCHAR(60) NOT NULL
);

INSERT INTO people (person_id, first_name, middle_name, last_name)
VALUES
    (1, 'An', NULL, 'Nguyễn'),
    (2, 'Bình', 'Văn', 'Trần'),
    (3, 'Chi', '', 'Lê');
```

In the example, to illustrate display ordering, we choose the **first – middle – last** format matching column order `first_name`, `middle_name`, `last_name`; real applications must choose an order fitting user conventions.

```sql
SELECT
    person_id,
    first_name || ' ' || middle_name || ' ' || last_name
        AS display_name
FROM people
ORDER BY person_id;
```

Result:

- Person 1: **`NULL`**, because `middle_name` is `NULL` and the entire `||` concatenation propagates `NULL`.
- Person 2: **`Bình Văn Trần`**.
- Person 3: **`Chi  Lê`** — has **two consecutive spaces**, because `middle_name` is an empty string.

There are two separate bugs to fix: **`NULL` propagation** and **extra separators**. Replacing `NULL` with an empty string alone does not eliminate extra spaces.

## 7. `COALESCE` in String Concatenation: Use in the Right Place

A direct fix with `COALESCE`:

```sql
SELECT
    person_id,
    first_name || ' ' || COALESCE(middle_name, '') || ' ' || last_name
        AS display_name
FROM people
ORDER BY person_id;
```

The expression no longer returns `NULL` when only the middle name is missing, yet both person 1 and person 3 end up with **two spaces** between first and last name.

You can write a conditional expression:

```sql
SELECT
    person_id,
    first_name
      || CASE
            WHEN middle_name IS NULL OR TRIM(middle_name) = ''
              THEN ''
            ELSE ' ' || TRIM(middle_name)
         END
      || ' ' || last_name AS display_name
FROM people
ORDER BY person_id;
```

In PostgreSQL, the result will be:

| person_id | display_name |
| ---: | --- |
| 1 | `An Nguyễn` |
| 2 | `Bình Văn Trần` |
| 3 | `Chi Lê` |

This option **keeps space formatting** under our control. It also handles cases where `middle_name` contains only whitespace (since `TRIM` removes leading/trailing spaces).

If strings have complex formatting rules (multilingual names, title prefixes, country-specific addresses), it may be more appropriate to perform **display formatting in the application layer**, while SQL stores each attribute in a clear structure.

## 8. `CONCAT` and `CONCAT_WS`: Same Goal, Different Behavior Across DBMSs

Besides `||`, many DBMSs provide a `CONCAT` function to join strings, and some support `CONCAT_WS` (*concatenate with separator*) to join with a delimiter.

**Key takeaway:** Do not assume every function named `CONCAT` handles `NULL` identically.

| DBMS | Common Concatenation Methods | `NULL` Behavior to Remember |
| --- | --- | --- |
| **PostgreSQL** | `a || b`, `concat(a, b, ...)`, `concat_ws(sep, ...)` | `||` typically propagates `NULL`; `concat` skips `NULL` arguments; `concat_ws` skips `NULL` arguments and inserts the separator between remaining arguments. |
| **MySQL** | `CONCAT(a, b, ...)`, `CONCAT_WS(sep, ...)` | `CONCAT` returns `NULL` if **any** argument is `NULL`; `CONCAT_WS` skips `NULL` arguments but **does not skip empty strings**. |
| **SQL Server** | `CONCAT(a, b, ...)`, `CONCAT_WS(sep, ...)`, concatenation with `+` | `CONCAT` typically treats `NULL` arguments as empty strings; `+` with `NULL` propagates `NULL` in modern SQL Server versions (depending on configuration/version history). |
| **Oracle Database** | `a || b` and `CONCAT(a, b)` | Oracle treats empty strings as `NULL` for ordinary character types; when concatenating, a real string may still be kept if the other side is `NULL`. |
| **SQLite** | `||` operator; string functions depend on version | `||` propagates `NULL`; other string-joining functions and their `NULL` handling must be checked against the version in use. |

The table above states **typical product behavior**; verify documentation for your actual DBMS version and driver when writing SQL intended to run across multiple systems.

### Same Expression, Different Results

Example:

```sql
-- PostgreSQL:
SELECT CONCAT('A', NULL, 'B');
-- Result: 'AB'

-- MySQL:
SELECT CONCAT('A', NULL, 'B');
-- Result: NULL

-- PostgreSQL and MySQL:
SELECT CONCAT_WS('-', 'A', NULL, 'B');
-- Result: 'A-B'
```

With `CONCAT_WS`, note that **skipping `NULL` does not mean skipping empty strings**:

```sql
SELECT CONCAT_WS('-', 'A', '', 'B');
-- PostgreSQL/MySQL example: 'A--B'
```

Hence, if you want to skip whitespace-only strings as well, normalize each part to `NULL` before passing to `CONCAT_WS`:

```sql
-- PostgreSQL or MySQL, after checking type/function compatibility:
SELECT CONCAT_WS(' ',
       NULLIF(TRIM(first_name), ''),
       NULLIF(TRIM(middle_name), ''),
       NULLIF(TRIM(last_name), '')
) AS display_name
FROM people;
```

In this example, `NULLIF(TRIM(middle_name), '')` converts an empty (or spaces-only) middle name to `NULL`; `CONCAT_WS` can skip that part and avoid generating extra separators. If **all components are blank**, decide whether the application expects an empty string, `NULL`, or an error message rather than assuming it is a valid full name.

### Choosing Intentionally

- **Need to preserve `NULL` to signal missing data:** use concatenation with `NULL`-propagation semantics or check `IS NULL`/`CASE` before joining.
- **Skip optional missing components:** use `CONCAT_WS` with input normalization if the DBMS supports the desired behavior.
- **Need complex conditional formatting:** use `CASE` or move formatting to the application tier.
- **Need portability across DBMSs:** write dialect-specific queries or test SQL-generation libraries; do not copy assumptions that identically named functions share identical semantics.

## 9. `NULLIF`: Turning a Special Value into `NULL`

`NULLIF(a, b)` returns `NULL` if `a` and `b` compare equal; otherwise it returns `a` (following the DBMS's expression and data type rules).

Example:

```sql
SELECT
    NULLIF(0, 0)       AS zero_becomes_missing,
    NULLIF(15, 0)      AS unchanged_value,
    NULLIF('', '')     AS empty_becomes_missing;
```

In PostgreSQL, the results are `NULL`, `15`, and `NULL`, respectively. In other DBMSs, **empty string** behavior in particular may differ and must be checked.

### Avoiding Division by Zero

An application has `total_amount` and `quantity`, and wants to compute average value per unit. If `quantity = 0`, division is undefined.

```sql
SELECT
    total_amount / NULLIF(quantity, 0) AS amount_per_unit
FROM report_rows;
```

This example assumes a `report_rows` table with `total_amount` and `quantity` columns. If `quantity = 0`, `NULLIF(quantity, 0)` returns `NULL`; with appropriate numeric types, the division result is `NULL` instead of attempting to divide by 0. **Data types** can affect integer vs. decimal division: check how your DBMS computes when fractional results are needed.

Alternatively:

```sql
SELECT
    CASE
        WHEN quantity IS NULL OR quantity = 0 THEN NULL
        ELSE total_amount / quantity
    END AS amount_per_unit
FROM report_rows;
```

The `CASE` approach makes the rule more explicit. However, an expression returning `NULL` only indicates **no result**, without explaining whether the cause was zero quantity, missing quantity, or undetermined amount. If users need an explanation, return an extra status column or handle errors in the application layer.

## 10. `SUM` and `AVG`: Aggregations Usually Ignore `NULL` Values

A surprising distinction:

- **Row-by-row arithmetic** such as `price - discount` usually yields `NULL` when `discount` is missing.
- **Aggregate functions** such as `SUM(expression)`, `AVG(expression)`, and `COUNT(expression)` usually **ignore** rows whose expression evaluates to `NULL`.

Considering the three rows from Section 3, known net amounts are **180.00** and **150.00**, while row 1 is `NULL`.

```sql
SELECT
    COUNT(*) AS all_lines,
    COUNT(quantity * unit_price - discount_amount) AS known_net_lines,
    SUM(quantity * unit_price - discount_amount) AS sum_known_net,
    AVG(quantity * unit_price - discount_amount) AS avg_known_net
FROM order_lines;
```

Expected output:

| all_lines | known_net_lines | sum_known_net | avg_known_net |
| ---: | ---: | ---: | ---: |
| 3 | 2 | 330.00 | 165.00 |

However, **330.00 is not the confirmed total revenue of all three lines** under the chosen business policy! It is **the sum of known net amounts**. Row 1 is skipped because the expression evaluated to `NULL`.

If there are no non-`NULL` values, `SUM` and `AVG` return `NULL` (with exceptions for certain product/function specifics). `COUNT(expression)` returns **0** when there are no non-`NULL` values.

### `SUM(COALESCE(x, 0))` and `COALESCE(SUM(x), 0)` Differ

Two expressions may produce the same number in some datasets, yet **have different meanings**:

```sql
SELECT
    SUM(COALESCE(discount_amount, 0)) AS total_treat_missing_as_zero,
    COALESCE(SUM(discount_amount), 0) AS total_or_default_zero
FROM order_lines;
```

- `SUM(COALESCE(x, 0))` replaces **each missing value** with 0 before aggregating. Appropriate only if treating missing as 0 is business-valid. If **there are no input rows**, `SUM` still usually returns `NULL`.
- `COALESCE(SUM(x), 0)` aggregates **known** values, then replaces a **`NULL` aggregate result** with 0 if no valid values existed. It does not alter individual row values, yet can **mask the “no values at all” state**.
- `AVG(COALESCE(x, 0))` usually **differs** from `AVG(x)`, because missing cases are included in the denominator with value 0. Do not do this if `NULL` means ungraded or unknown metrics.

For example, two known quiz scores are `8` and `10`, and the third has no score (`NULL`):

```text
AVG(score)                  = (8 + 10) / 2 = 9
AVG(COALESCE(score, 0))     = (8 + 10 + 0) / 3 = 6
```

Both calculations can be right **for different definitions**. If ungraded items get counted as 0, the second result is wrong for the meaning “average score of graded quizzes”.

### When You Need to Know Whether a Group Has Missing Data

You can count both rows and known values:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(discount_amount) AS known_discount_count,
    COUNT(*) - COUNT(discount_amount) AS missing_discount_count
FROM order_lines;
```

With the sample data: `row_count = 3`, `known_discount_count = 2`, `missing_discount_count = 1`.

If the requirement is “return the sum only when **every row** is determined”, you can write:

```sql
SELECT CASE
         WHEN COUNT(*) > 0
              AND COUNT(*) = COUNT(quantity * unit_price - discount_amount)
           THEN SUM(quantity * unit_price - discount_amount)
         ELSE NULL
       END AS total_net_only_if_complete
FROM order_lines;
```

On the sample data, this query returns `NULL` because one net amount is still undetermined. Thus the report does not accidentally interpret 330 as the final sum of all three lines.

## 11. `NULL` Comparisons and Filter Conditions Involving Arithmetic and Strings

In SQL, comparisons with `NULL` like `=`, `<>`, `>`, `<` usually return **`UNKNOWN`** under three-valued logic; `WHERE` keeps only rows where the condition is **`TRUE`**.

Example:

```sql
SELECT line_id
FROM order_lines
WHERE discount_amount = NULL;
-- Cannot find rows with NULL this way.
```

Instead use:

```sql
SELECT line_id
FROM order_lines
WHERE discount_amount IS NULL;
-- line_id = 1
```

And:

```sql
SELECT line_id
FROM order_lines
WHERE discount_amount = 0;
-- line_id = 3, excludes the NULL row.
```

The condition `discount_amount <> 0` does **not** include `NULL`, because the comparison result remains `UNKNOWN`. If you want to filter values **different from 0 or unknown**, state it explicitly:

```sql
SELECT line_id
FROM order_lines
WHERE discount_amount <> 0 OR discount_amount IS NULL;
```

### Example with String Conditions

Suppose you need to find customers **who have not entered a middle name**, which could include both `NULL` and empty strings:

```sql
SELECT person_id
FROM people
WHERE middle_name IS NULL
   OR TRIM(middle_name) = '';
```

In PostgreSQL, the query returns person 1 (missing middle name) and person 3 (empty middle name). Using only `middle_name = ''` **skips `NULL`**. Using only `IS NULL` **fails to catch empty strings**.

In Oracle Database, the relationship between empty strings and `NULL` differs, so logic/queries must be tested against the product.

### When You Need to Compare Including Both Sides Being `NULL`

In supporting DBMSs, `IS NOT DISTINCT FROM` compares two expressions by treating **both being `NULL` as equal**. PostgreSQL example:

```sql
SELECT
    (NULL IS NOT DISTINCT FROM NULL) AS both_missing_equal,
    (5 IS NOT DISTINCT FROM NULL)    AS only_one_missing;
-- true, false
```

This is useful when checking for changed data, synchronizing, or reconciling. Not every DBMS/version supports the same syntax; verify the dialect in use.

## 12. `NULL` in `LEFT JOIN`: Missing Columns Can Come from Unmatched Relationships

`NULL` data does not come only from missing stored columns. `LEFT JOIN` can produce **`NULL` right-side columns** when there is no matching record.

Suppose we have `customers` and `payments` tables:

```sql
-- Illustrative syntax: payment amount may allow NULL depending on design.
SELECT
    c.customer_id,
    p.amount,
    p.amount * 1.10 AS amount_with_fee
FROM customers AS c
LEFT JOIN payments AS p
  ON p.customer_id = c.customer_id;
```

For a customer **with no payments yet**, `p.amount` is `NULL` in the result due to `LEFT JOIN`. The expression `p.amount * 1.10` also returns `NULL`.

If the goal is to **count payments**, do not use `COUNT(*)` directly on a `LEFT JOIN` result and infer that every customer has at least one payment:

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows,
    COUNT(p.payment_id) AS payment_count
FROM customers AS c
LEFT JOIN payments AS p
  ON p.customer_id = c.customer_id
GROUP BY c.customer_id;
```

`COUNT(*)` can be 1 even when there are no payments, because `LEFT JOIN` still preserves one row for the customer. `COUNT(p.payment_id)` returns 0 if `payment_id` is a non-`NULL` key and there is no matching record.

Similarly, do not rush to write `COALESCE(p.amount, 0)` just because right-side data is blank: whether 0 means **no payment** or **a 0 VND payment** must be distinguished per business rules.

## 13. `NOT NULL`, `DEFAULT`, and `CHECK`: Protecting Meaning at Write Time

Many bugs in the calculation layer stem from **a schema not expressing requirements properly**.

### `NOT NULL`

If a field must always be determined before saving, use `NOT NULL`:

```sql
CREATE TABLE product_prices (
    product_id INTEGER PRIMARY KEY,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);
```

This prevents unpriced entries in `price`. However, if business workflows require saving a product before pricing it, you may need to **separate publication status** or design a draft storage location; do not simply add `NOT NULL` and force the application to fill in 0.

### `DEFAULT`

`DEFAULT` determines the value when a write statement **omits the column** or requests the default, per DBMS syntax:

```sql
CREATE TABLE cart_items (
    item_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0)
);
```

If an insert supplies only `item_id`, `quantity` can receive 1. However, **explicitly passing `NULL`** is usually **not the same as omitting the column**: with `NOT NULL`, inserting `quantity = NULL` will be rejected in standard DBMSs.

Therefore, never assume that “having `DEFAULT 0` automatically turns every `NULL` into 0”.

### `CHECK`

`CHECK` validates a condition, yet normally **does not block `NULL`** if the condition becomes `UNKNOWN`:

```sql
-- Insufficient to forbid NULL:
discount_amount NUMERIC(12, 2) CHECK (discount_amount >= 0)

-- If a value is mandatory:
discount_amount NUMERIC(12, 2) NOT NULL
    CHECK (discount_amount >= 0)
```

When building a schema, specify separately **whether absence is allowed** and **what values are valid when present**.

## 14. NULL at the API and Application Layer: Do Not Lose Data States

Services often exchange JSON with databases. In JSON, the following three states are **not equivalent**:

```json
{"discountAmount": null}
{"discountAmount": 0}
{}
```

- `"discountAmount": null`: the field is sent with value **null**.
- `"discountAmount": 0`: the field is sent with numeric value **0**.
- Missing `discountAmount` key: the field is **omitted**, which may mean “no change” in a partial-update API.

The exact meaning must be defined by the **API contract**. For instance, on `PATCH /orders/123`, omitting a key might mean keeping the old value, whereas sending `null` might request clearing the value. Do not assume every endpoint behaves identically.

If the application automatically converts `null` to `0` before saving, the DBMS can no longer distinguish an undetermined state from 0. Conversely, if the application sends the string `"NULL"` into a text column, that is **text**, not SQL `NULL`.

When writing SQL, pass missing values via **driver/ORM parameters**, never manual query string concatenation:

```text
Parameterized safe SQL:
  UPDATE order_lines SET discount_amount = :discount WHERE line_id = :id

Parameters:
  discount = NULL (driver null value)
  id = 1
```

Placeholder names `:discount` and `:id` are **illustrative notation**; PostgreSQL drivers typically use `$1`, `$2`, while other drivers may use `?` or custom markers. Proper typed parameter binding preserves the distinction among `NULL`, empty string, and 0, while preventing SQL injection.

## 15. Query Performance When Using `COALESCE` and `NULL` Conditions

`COALESCE` is useful, but wrapping a column directly in a function inside `WHERE` can change how the DBMS uses indexes. Example:

```sql
-- Select only records confirmed to have a 0 discount:
SELECT *
FROM order_lines
WHERE discount_amount = 0;

-- Select both 0-discount and undetermined-discount rows:
SELECT *
FROM order_lines
WHERE discount_amount = 0 OR discount_amount IS NULL;

-- Also merges NULL into 0 conditionally, but may struggle to use
-- a regular index on discount_amount in some DBMSs:
SELECT *
FROM order_lines
WHERE COALESCE(discount_amount, 0) = 0;
```

The last two statements **select the same rows (`discount_amount = 0` or `NULL`)** in the sample data, yet **do not share the same meaning** as the first. If `NULL` means “discount unknown”, do not treat those rows as “no-discount orders” just to write shorter SQL.

On large datasets, appropriate indexes may be needed for queries searching for 0, searching for `NULL`, or filtering by status. The DBMS optimizer may support expression indexes, filtered/partial indexes, or other mechanisms. **You cannot conclude whether a query uses an index without inspecting the execution plan** of the specific DBMS.

In OLAP reporting, replacing `NULL` with 0 **before aggregation** also alters statistical calculations. Therefore, performance evaluation must follow verification that **the query matches the intended data semantics**.

## 16. Common Bugs and How to Spot Them

| Symptom | Possible Cause | Right Direction to Fix |
| --- | --- | --- |
| `total = price * quantity - discount` yields `NULL` even with price and quantity present. | `discount` is `NULL`. | Clarify “discount unknown” vs. “no discount”; use `COALESCE(discount, 0)` only if business-guaranteed. |
| Full name becomes completely blank when middle name is missing. | `||` concatenation propagates `NULL`. | Check optional parts; use `CASE` or `CONCAT_WS` depending on DBMS. |
| Full name shows two spaces. | Middle name is `''`, or `NULL` became `''`, yet separators were still joined. | Normalize components and insert a space only for non-empty parts. |
| `COUNT(*)` and `COUNT(amount)` differ. | `COUNT(amount)` ignores `NULL` values; `JOIN` effects may also exist. | Check record count and known-value count; verify grain. |
| `AVG(score)` is higher than expected. | Ungraded scores (`NULL`) are excluded from the average. | Confirm whether average is defined over graded submissions or total submissions. |
| `SUM(net_amount)` looks complete but actually misses many orders. | `SUM` ignores `NULL` `net_amount` values. | Additionally report missing-row count, completeness status, or check with `CASE`. |
| `WHERE column = NULL` finds no missing records. | `= NULL` comparison yields `UNKNOWN`. | Use `IS NULL`. |
| SQL runs on PostgreSQL, yet string concatenation differs on MySQL. | `CONCAT` and concatenation operators have different `NULL` semantics. | Check dialect/version; write behavior tests on target DBMS. |
| `DEFAULT 0` yet application insert with `NULL` fails. | `NULL` was sent explicitly, unlike omitting the column. | Align API contract and insert behavior; do not mask missing data. |
| String `'NULL'` appears in reports. | Text “NULL” was stored, not SQL `NULL`. | Fix parameter binding or ingestion rules; avoid arbitrary data edits if it has custom meaning. |

A good debugging workflow:

1. **Read the column definition:** is `NULL` allowed, is there `DEFAULT` or `CHECK`?
2. **Inspect source data:** how many `NULL`s and empty strings, how many zeros?
3. **Evaluate step by step:** separate `gross_amount`, `discount_amount`, and `net_amount`, or individual string parts before joining.
4. **Confirm dialect:** which DBMS are the operators, functions, and data types running on?
5. **Check aggregation semantics:** do `SUM`/`AVG` skip any rows due to `NULL`?
6. **Align business policy:** what is “unknown”, what defaults to 0 or empty string?
7. **Test edge cases:** all values `NULL`, whitespace-only strings, empty table, quantity equal to 0, unmatched `LEFT JOIN` results.

## 17. Output Prediction Exercises

### Exercise 1. Addition with `NULL`

```sql
SELECT 50 + NULL AS a,
       50 + COALESCE(NULL, 0) AS b;
```

**Answer:** `a = NULL`; `b = 50`. `COALESCE` selected 0 for the missing value. In real scenarios, use 0 only if it matches data rules.

### Exercise 2. Multiplying by 0

```sql
SELECT 0 * NULL AS result;
```

**Answer:** `NULL` in ordinary SQL. `NULL` is not zero and arithmetic operators usually propagate `NULL`.

### Exercise 3. Sum of Order Lines

With the created `order_lines` data, what is `SUM(quantity * unit_price - discount_amount)`?

**Answer:** **330.00** because `SUM` skips the row whose expression is `NULL`. That is **not** the confirmed total amount across all lines.

### Exercise 4. Average of Values with One `NULL`

A `scores` table has values `8`, `10`, `NULL`. What are `AVG(score)` and `AVG(COALESCE(score, 0))` respectively?

**Answer:** **9** and **6**. The second expression treats a missing score as 0; appropriate only if business rules define it that way.

### Exercise 5. Concatenating Strings with `NULL`

In PostgreSQL:

```sql
SELECT 'An' || ' ' || NULL || ' Nguyễn' AS full_name;
```

**Answer:** `NULL`. If you want to skip optional parts, use `CASE` or `CONCAT_WS` with appropriate empty-string handling.

### Exercise 6. `CONCAT` Between MySQL and PostgreSQL

```sql
SELECT CONCAT('A', NULL, 'B') AS combined;
```

**Answer:** In PostgreSQL the result is typically `'AB'`; in MySQL the result is `NULL`. You cannot deduce identical behavior merely from the function name.

### Exercise 7. Is `COALESCE` Always Right?

The `discount_amount` column is `NULL` because the discount is pending approval. Should `COALESCE(discount_amount, 0)` be used to calculate the final payable amount?

**Answer:** **No** if a confirmed amount is needed. `0` means “confirmed no discount”, while `NULL` means “unknown how much discount”. Keep the pending state and compute the final amount only when data is complete.

### Exercise 8. `IS NULL` and Empty String

In PostgreSQL, the `people` table has one person with `middle_name = NULL` and one person with `middle_name = ''`. Which condition finds both?

**Answer:**

```sql
WHERE middle_name IS NULL OR middle_name = ''
```

You can use `TRIM(middle_name) = ''` if you also want to catch whitespace-only strings. This rule must be reviewed when deploying on Oracle Database.

### Exercise 9. `SUM` with All Missing Values

If a group has three rows, yet `net_amount` on all three is `NULL`, what do `SUM(net_amount)` and `COUNT(net_amount)` typically return?

**Answer:** `SUM(net_amount) = NULL` and `COUNT(net_amount) = 0`. `SUM` does not automatically return 0 when there are no valid numeric values.

### Exercise 10. Does `CHECK` Automatically Forbid `NULL`?

```sql
CREATE TABLE metrics (
    metric_id INTEGER PRIMARY KEY,
    measured_value INTEGER CHECK (measured_value >= 0)
);
```

Can a row with `measured_value = NULL` be inserted?

**Answer:** Under common SQL `CHECK` handling, **yes**: the condition `NULL >= 0` yields `UNKNOWN`, not `FALSE`. To forbid missing values, add `NOT NULL`.

---

**Key Takeaway:** `NULL` is a marker for a missing or undetermined value. **Ordinary arithmetic typically propagates `NULL`**; string concatenation may propagate or skip `NULL` **depending on the operator and DBMS**; and **`SUM`/`AVG` typically ignore `NULL` values**. `COALESCE` and `NULLIF` help express missing-data handling, yet **no function decides on its own that substituting 0 or an empty string is business-valid**. Preserve clear data semantics, use appropriate constraints, and test results on the actual DBMS before putting them into production.
