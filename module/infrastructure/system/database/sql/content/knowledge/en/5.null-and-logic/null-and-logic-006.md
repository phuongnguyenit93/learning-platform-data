# NULL in Calculations, String Concatenation, and Data Functions

In **Database SQL**, `NULL` appears when a column has no value yet, information has not been recorded, or an expression has no defined result. When passing `NULL` into arithmetic calculations, text concatenation, or function calls, the result can differ greatly from intuition built in ordinary programming languages. Understanding how SQL handles `NULL` prevents undercounting revenue, turning "unknown" into 0, generating wrong display labels, or miscounting rows.

This lesson focuses on **values produced by expressions**: arithmetic operators, string concatenation, scalar functions, and aggregate functions. Differences among PostgreSQL, MySQL/MariaDB, SQL Server, SQLite, and Oracle Database are noted so you do not apply one system's syntax mistakenly to another.

## 1. What Is NULL Inside an Expression?

`NULL` in SQL means **no known or provided value in the context being evaluated**. It is not equivalent to any specific numeric or character value.

| Value | Interpretation | Same as `NULL`? |
| --- | --- | --- |
| `NULL` | No SQL value | Is `NULL` itself |
| `0` | Number zero, known | No |
| `''` | Empty string in most DBMSs | No, except Oracle's specific handling of empty strings |
| `'NULL'` | String consisting of four characters `N`, `U`, `L`, `L` | No |
| `FALSE` | Boolean false value | No |
| `'unknown'` | A descriptive text string | No |

Example in PostgreSQL:

```sql
SELECT
    NULL IS NULL AS missing_value,
    0 IS NULL AS zero_is_missing,
    '' IS NULL AS empty_text_is_missing,
    'NULL' IS NULL AS word_null_is_missing;
```

Only the first expression returns `TRUE`. In **Oracle Database**, an empty string `''` is currently treated as `NULL` in character string contexts; therefore results involving empty strings must be interpreted according to the DBMS in use.

### "Unknown" Differs from "Equal"

`NULL = NULL` does not yield `TRUE`; standard comparisons with `NULL` return the logical state **UNKNOWN**. To test whether a value is missing, use:

```sql
WHERE column_name IS NULL
WHERE column_name IS NOT NULL
```

This rule affects `CASE WHEN`, `WHERE`, and conditional functions: a `WHEN` branch is chosen only when its condition is `TRUE`, not `FALSE` or `UNKNOWN`.

## 2. NULL Propagation in Arithmetic Calculations

With standard arithmetic operators, if an operand is `NULL`, the result is usually `NULL`: the resulting number cannot be determined when a required component is missing.

```sql
-- Simple SQL examples:
SELECT 10 + NULL AS addition_result;
SELECT 10 - NULL AS subtraction_result;
SELECT 10 * NULL AS multiplication_result;
SELECT 10 / NULL AS division_result;
```

All four columns evaluate to `NULL`. This property is **not** a mathematical rule saying "NULL is zero"; it is SQL's evaluation rule for missing data.

For example:

```sql
-- unit_price: unit price; quantity: quantity
SELECT unit_price * quantity AS line_amount
FROM order_items;
```

If `unit_price = 100` and `quantity = NULL`, the line amount cannot be concluded to be 0 or 100. The `line_amount` result is `NULL`. Conversely, if `quantity = 0` and unit price is 100, the product equals **0** because the quantity is known to be 0.

| `unit_price` | `quantity` | `unit_price * quantity` | Meaning |
| ---: | ---: | ---: | --- |
| 100 | 2 | 200 | Enough data to calculate |
| 100 | 0 | 0 | Quantity is known to be 0 |
| 100 | `NULL` | `NULL` | Quantity is unknown |
| `NULL` | 2 | `NULL` | Unit price is unknown |
| `NULL` | `NULL` | `NULL` | Both values are missing |

**Specifically:** `0 * NULL` is also `NULL`, not 0. SQL does not apply algebraic simplification to treat a missing value as zero.

### Order of Operations Does Not Eliminate NULL

```sql
SELECT
    (100 + NULL) * 2 AS first_result,
    100 + (NULL * 2) AS second_result;
```

Both are `NULL`. Likewise, `ROUND(NULL, 2)` in standard DBMSs returns `NULL`. Many standard math and type-conversion functions still return `NULL` when a required input is missing:

```sql
-- PostgreSQL:
SELECT
    ABS(NULL::numeric) AS abs_missing,
    ROUND(NULL::numeric, 2) AS rounded_missing,
    CAST(NULL AS numeric(10, 2)) AS converted_missing;
```

The `::numeric` syntax is PostgreSQL-specific casting. In portable SQL, you can write `CAST(NULL AS DECIMAL(10, 2))`.

## 3. Division and NULLIF: Protecting Against Division by Zero

`NULL` in the denominator yields a missing result, whereas an **actual zero divisor** can trigger a division-by-zero error (exact behavior varies by DBMS). `NULLIF` lets you express "if the denominator is invalid, do not compute" without inventing a wrong result.

`NULLIF(a, b)` returns:

- `NULL` if `a` and `b` are equal under SQL comparison;
- the value of `a` if they are not equal;
- `NULL` when `a` itself is `NULL`.

PostgreSQL example:

```sql
SELECT
    100.0 / NULLIF(4, 0) AS amount_per_item,
    100.0 / NULLIF(0, 0) AS no_valid_divisor,
    100.0 / NULLIF(NULL::integer, 0) AS unknown_divisor;
```

The results are **25**, `NULL`, and `NULL`, respectively. `NULLIF(0, 0)` returns `NULL` so division does not attempt to divide by zero.

In an orders table:

```sql
SELECT
    order_id,
    total_amount,
    item_count,
    total_amount / NULLIF(item_count, 0) AS average_per_item
FROM orders;
```

When `item_count` is 0 or `NULL`, `average_per_item` is `NULL`. This is a calculation policy: "without a valid denominator, the result is undefined". If business logic requires raising an error or returning a distinct status for zero quantity, use `CASE` instead of silently treating both cases the same.

Note that if both numerator and denominator are **integer types**, some DBMSs perform integer division (truncating the fractional part). Cast to an appropriate decimal type when fractional precision is needed:

```sql
-- Portable CAST syntax:
SELECT CAST(5 AS DECIMAL(12, 2)) / NULLIF(2, 0) AS result;
```

## 4. COALESCE: Fallback Value When Data Is Missing

`COALESCE(value1, value2, ...)` is a standard SQL expression returning the **first non-NULL argument**. It is the standard way to provide an intentional fallback value.

```sql
SELECT
    COALESCE(NULL, 10) AS example_one,
    COALESCE(NULL, NULL, 25) AS example_two,
    COALESCE(0, 10) AS zero_is_not_missing,
    COALESCE('Entered', 'Not entered') AS text_value;
```

The results are 10, 25, 0, and `Entered`, respectively. Because **0 differs from NULL**, `COALESCE(0, 10)` always keeps 0.

### Placing COALESCE in the Right Spot in an Expression

The three expressions below carry different meanings:

```sql
SELECT
    COALESCE(unit_price * quantity, 0) AS total_a,
    COALESCE(unit_price, 0) * quantity AS total_b,
    COALESCE(unit_price, 0) * COALESCE(quantity, 0) AS total_c
FROM order_items;
```

| Expression | When `unit_price` or `quantity` Is Missing | Business Consequence |
| --- | --- | --- |
| `COALESCE(unit_price * quantity, 0)` | Resulting `NULL` is converted to 0 | Turns every undetermined calculation into 0 |
| `COALESCE(unit_price, 0) * quantity` | Only missing unit price becomes 0; missing quantity still yields `NULL` | Effectively treats unentered unit price as 0 |
| `COALESCE(unit_price, 0) * COALESCE(quantity, 0)` | Both missing inputs become 0 | Can mask unentered data |

All three are valid SQL, yet they are **not semantically equivalent**. For financial data, replacing an unknown unit price or quantity with 0 can produce figures that look valid when they are not. Use `COALESCE` only when business rules genuinely define `NULL` as carrying that default value.

One reasonable scenario: if `discount_amount = NULL` is **explicitly defined by convention** as "no discount", you can write:

```sql
SELECT
    unit_price * quantity - COALESCE(discount_amount, 0) AS net_amount
FROM order_items;
```

Even then, a missing unit price or quantity still yields `NULL`, preserving uncertainty in the primary input data.

### Data Type Considerations for COALESCE

Arguments must be compatible with how the DBMS infers or converts types. For example, `COALESCE(price, 'unknown')` can fail if `price` is numeric and the string cannot be cast to a number. For display labels, explicitly cast numbers to text:

```sql
-- PostgreSQL:
SELECT COALESCE(CAST(unit_price AS text), '(no price yet)') AS price_label
FROM order_items;
```

`text` is PostgreSQL's text type; other DBMSs may use `VARCHAR` or their own cast syntax. Verify the resulting type and length, especially when mixing numbers, dates, and strings.

In some systems, expressions in unchosen branches may still undergo type checking or optimization before execution. Do not use `COALESCE` as a general error-hiding mechanism; it is specifically for handling **`NULL` values**.

## 5. CASE: Distinguishing NULL from 0 and Other States

`CASE` is appropriate when output depends on multiple conditions rather than a single fallback value.

```sql
SELECT
    order_id,
    CASE
        WHEN quantity IS NULL THEN 'Unknown quantity'
        WHEN quantity = 0 THEN 'Quantity is 0'
        WHEN quantity > 0 THEN 'Has quantity'
        ELSE 'Negative or out-of-range quantity'
    END AS quantity_status
FROM order_items;
```

Branch order matters: `WHEN quantity IS NULL` isolates the missing state explicitly. If no branch evaluates to true and there is no `ELSE`, `CASE` returns `NULL`.

Do not write:

```sql
-- Semantically WRONG: quantity = NULL does not return TRUE
CASE WHEN quantity = NULL THEN 'Missing' ELSE 'Present' END
```

Write `quantity IS NULL` instead.

### COALESCE, NULLIF, and CASE Solve Three Different Problems

| Expression | Primary Purpose | Example |
| --- | --- | --- |
| `COALESCE(x, y)` | Pick a fallback value when `x` is missing | `COALESCE(note_text, '(no note)')` |
| `NULLIF(x, y)` | Turn a specific value into `NULL` when equal to `y` | `NULLIF(item_count, 0)` |
| `CASE WHEN ... THEN ... ELSE ... END` | Branch according to business conditions | Distinguish unknown, zero, and positive quantities |

These expressions can be combined:

```sql
SELECT
    CASE
        WHEN item_count IS NULL THEN 'Quantity not entered'
        WHEN item_count = 0 THEN 'Cannot compute price per item'
        ELSE 'Calculable'
    END AS status,
    total_amount / NULLIF(item_count, 0) AS amount_per_item
FROM orders;
```

The `status` column preserves the reason a calculation could not proceed, while the numeric `amount_per_item` column still represents an undefined outcome with `NULL`.

## 6. NULL in String Concatenation: Not All DBMSs Behave Alike

Suppose you need to build a full name:

`first_name = 'An'`, `last_name = NULL`.

The catch is that when concatenating strings with a missing value, the DBMS **may return `NULL` or ignore the missing argument**, depending on the operator/function and DBMS.

### The `||` Concatenation Operator

In standard SQL as well as PostgreSQL/SQLite, the `||` operator concatenates text; if one operand is `NULL`, the entire expression normally returns `NULL`.

```sql
-- PostgreSQL / SQLite:
SELECT 'Hello ' || 'An' AS full_message;
SELECT 'Hello ' || NULL AS message_with_null;
```

The second expression returns `NULL` in both DBMSs.

To build an intentional display string, use `COALESCE`:

```sql
-- PostgreSQL / SQLite:
SELECT 'Hello ' || COALESCE(NULL, '(no name yet)') AS message;
```

The result is `Hello (no name yet)`. This is a presentation choice; it does not mean the table actually stores a default name.

**Oracle Database has a different rule:** Oracle currently treats empty strings as `NULL`; `||` with a non-`NULL` string typically returns the remaining string (`'A' || NULL` returns `'A'`), rather than returning `NULL` as PostgreSQL does. Do not extrapolate Oracle's behavior to PostgreSQL/SQLite.

### CONCAT and CONCAT_WS Functions

`CONCAT` does not share the same `NULL` rule across all systems. The table below shows common behavior in modern DBMS releases:

| DBMS | Concatenation Example | Handling When an Argument Is `NULL` |
| --- | --- | --- |
| **PostgreSQL** | `CONCAT('A', NULL, 'B')` | Ignores `NULL`; result is `AB` |
| **MySQL / MariaDB** | `CONCAT('A', NULL, 'B')` | Entire result is `NULL` |
| **SQL Server** | `CONCAT('A', NULL, 'B')` | Converts `NULL` to empty string; result is `AB` |
| **SQLite** | `'A' || NULL || 'B'` | Result is `NULL`; `concat()` exists only in SQLite versions supporting it, with its own `NULL`-skipping behavior |
| **Oracle Database** | `'A' || NULL || 'B'` | Typically returns `AB` under current Oracle concatenation semantics |

**SQL Server:** the `+` operator is often used for string concatenation, and when one operand is `NULL`, the result is `NULL` under `CONCAT_NULL_YIELDS_NULL = ON` (always on in SQL Server 2017 and later). SQL Server's `CONCAT` function, however, treats `NULL` arguments as empty strings. So even within SQL Server, `'A' + NULL` and `CONCAT('A', NULL)` behave differently.

**MySQL:** `CONCAT_WS(separator, arg1, arg2, ...)` skips `NULL` arguments and joins the remaining values with `separator`. However, **if the separator itself is `NULL`, MySQL returns `NULL`**. Empty strings are still treated as values and can produce extra separators.

```sql
-- PostgreSQL:
SELECT
    'A' || NULL AS operator_result,
    CONCAT('A', NULL, 'B') AS concat_result,
    CONCAT_WS(' ', 'Nguyễn', NULL, 'An') AS full_name;

-- MySQL / MariaDB:
SELECT
    CONCAT('A', NULL, 'B') AS concat_result,
    CONCAT_WS(' ', 'Nguyễn', NULL, 'An') AS full_name;
```

Never write name-joining formulas without checking your DBMS's rules and the **distinction between NULL and empty strings**.

### Joining Names or Labels Without Extra Spaces

In PostgreSQL, `CONCAT_WS(' ', first_name, last_name)` is often more convenient than `first_name || ' ' || last_name` when either part is `NULL`:

```sql
-- PostgreSQL:
SELECT
    CONCAT_WS(' ', first_name, last_name) AS display_name
FROM customers;
```

The function skips `NULL` arguments while joining. However, if one component is `''` or whitespace-only, the data can still introduce extra spaces. You can normalize blank values before display:

```sql
-- PostgreSQL:
SELECT
    NULLIF(
        CONCAT_WS(
            ' ',
            NULLIF(TRIM(first_name), ''),
            NULLIF(TRIM(last_name), '')
        ),
        ''
    ) AS display_name
FROM customers;
```

Here `TRIM` strips leading/trailing spaces, `NULLIF(..., '')` turns post-trim empty strings into `NULL`, `CONCAT_WS` skips missing parts, and the outer `NULLIF` converts an empty result into `NULL` when both names are missing. This is an **example label-building rule**, not a requirement that names stored in the database must be altered or stripped.

## 7. NULL in String, Numeric, and Date Functions

Many ordinary functions are **strict / NULL-propagating**: when a required input is `NULL`, the output is `NULL`. Still, there are important exceptions like `COALESCE`, DBMS-dependent `CONCAT`, and aggregate functions.

PostgreSQL example:

```sql
SELECT
    UPPER(NULL::text) AS upper_missing,
    LOWER(NULL::text) AS lower_missing,
    TRIM(NULL::text) AS trimmed_missing,
    LENGTH(NULL::text) AS length_missing,
    ROUND(NULL::numeric, 2) AS rounded_missing,
    CAST(NULL AS date) AS date_missing;
```

All of the results above are `NULL`. Meanwhile, the string `'NULL'` is ordinary text data:

```sql
SELECT
    UPPER('null') AS upper_text,
    LENGTH('NULL') AS text_length;
```

The results are `NULL` **as a four-character string** and the number `4`; do not confuse the word "NULL" printed in a result grid with a SQL `NULL` value. Check how your SQL client displays the two.

### Combining NULLIF and COALESCE to Clean Display Inputs

Suppose users can submit empty or space-only notes, and the application wants to display "No note":

```sql
-- PostgreSQL and systems supporting standard TRIM syntax:
SELECT
    COALESCE(NULLIF(TRIM(note_text), ''), '(no note)') AS note_label
FROM order_items;
```

Step by step:

1. `TRIM(note_text)` strips leading and trailing spaces when `note_text` is not `NULL`.
2. `NULLIF(..., '')` converts the trimmed empty string to `NULL`.
3. `COALESCE(..., '(no note)')` produces the fallback label.

This formula encodes an **application rule**: treat blank notes as missing. If whitespace is meaningful data, do not apply this pattern.

**Oracle note:** because Oracle treats empty strings as `NULL` in many character contexts, checking `''` and result types may behave differently; re-verify rules when porting queries between DBMSs.

### Safe-Cast Functions Can Return NULL for Another Reason

Some DBMSs offer "try-cast" functions, such as `TRY_CAST` in SQL Server, which return `NULL` when conversion fails in certain cases. A `NULL` result can then mean either **missing input** or **malformed input**. If the business needs to tell them apart, store the error state and raw value separately rather than assuming every `NULL` shares one cause.

## 8. Aggregate Functions Do Not Propagate NULL Like Row-by-Row Addition

A crucial difference: standard aggregate functions `SUM`, `AVG`, `MIN`, `MAX`, and `COUNT(expression)` **ignore `NULL` values in the input set**. Only `COUNT(*)` counts rows, including rows with `NULL` columns.

Suppose `quantity` contains:

```text
2
NULL
3
0
5
```

Results:

| Expression | Result | Explanation |
| --- | ---: | --- |
| `COUNT(*)` | 5 | There are 5 rows |
| `COUNT(quantity)` | 4 | There are 4 non-`NULL` quantity values |
| `SUM(quantity)` | 10 | Sum of 2, 3, 0, 5 |
| `AVG(quantity)` | 2.5 | Divided by 4 known values |
| `AVG(COALESCE(quantity, 0))` | 2 | Missing value turned into 0, then divided by 5 rows |
| `MIN(quantity)` | 0 | Ignores `NULL`, takes smallest value |
| `MAX(quantity)` | 5 | Ignores `NULL`, takes largest value |

`AVG(COALESCE(quantity, 0))` **differs in business meaning** from `AVG(quantity)`. The first formula implicitly assumes unentered values equal 0, pulling the average down. Do not put `COALESCE` inside aggregate functions out of habit.

### When No Values Remain to Aggregate

If a group or dataset has zero non-`NULL` values:

- `COUNT(expression)` returns `0`.
- `SUM(expression)`, `AVG(expression)`, `MIN(expression)`, and `MAX(expression)` usually return `NULL`.
- On an empty set, an aggregate query without `GROUP BY` still typically returns one row with `COUNT(*) = 0` and `SUM(...) = NULL`.

PostgreSQL example:

```sql
SELECT
    COUNT(*) AS matched_rows,
    COUNT(quantity) AS known_quantities,
    SUM(quantity) AS sum_of_known_quantities
FROM order_items
WHERE order_id = -1;
```

When no `order_id = -1` exists, `matched_rows` is 0 and `sum_of_known_quantities` is `NULL`. If a report requires a sum of 0 for an empty set, you can write `COALESCE(SUM(quantity), 0)`. Note that this substitution happens **after aggregation**; it is not the same as treating each missing row's quantity as 0.

### Summing Per-Row Expressions Differs from Summing Columns Separately

These two formulas can yield different numbers:

```sql
SELECT
    SUM(unit_price * quantity) AS sum_of_valid_line_amounts,
    SUM(unit_price) * SUM(quantity) AS product_of_sums
FROM order_items;
```

`SUM(unit_price * quantity)` sums only **products where both operands are present**. `SUM(unit_price) * SUM(quantity)` sums prices and quantities across two potentially different non-`NULL` subsets and then multiplies those totals; it is **not an order total formula**.

If you need to know how many rows lacked enough data to be included in the sum, report the missing-row count alongside `SUM`:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(unit_price * quantity) AS calculable_rows,
    COUNT(*) - COUNT(unit_price * quantity) AS incomplete_rows,
    SUM(unit_price * quantity) AS known_amount
FROM order_items;
```

That way, the report shows both the sum of calculable rows and how many rows could not be computed.

## 9. Differences Among COUNT, Operators, and Multi-Argument Functions

The rule "any `NULL` makes the result `NULL`" **cannot be applied blindly to every SQL function**. Distinguish:

| Category | Example | Typical Rule |
| --- | --- | --- |
| Row-level arithmetic | `price * qty` | If a required operand is missing, result is `NULL` |
| Standard math/string function | `ROUND(price, 2)`, `UPPER(name)` | Usually returns `NULL` when required input is `NULL` |
| Fallback function | `COALESCE(x, y)` | Picks first non-`NULL` argument |
| Conditional NULL generator | `NULLIF(x, 0)` | Returns `NULL` if equal to comparison value |
| Conditional expression | `CASE WHEN ... THEN ...` | Picks the branch whose condition holds |
| Concatenation function | `CONCAT(...)` | **DBMS-dependent**; do not assume all systems skip `NULL` |
| Aggregate function | `SUM(x)`, `AVG(x)` | Ignores `NULL` values |
| Counting function | `COUNT(*)` / `COUNT(x)` | Counts all rows / counts non-`NULL` values |

Even functions like `GREATEST` and `LEAST` differ by DBMS with respect to `NULL`: PostgreSQL generally ignores `NULL` arguments and returns `NULL` only when no valid argument remains; some other systems return `NULL` if **any** argument is `NULL`. Therefore, do not use `GREATEST`/`LEAST` for cross-DBMS business logic without verifying the rules of the version you are running.

### DBMS-Specific NULL Replacement Functions

Standard SQL defines `COALESCE`; DBMSs also provide proprietary names:

| DBMS | Common Function / Construct | Notes |
| --- | --- | --- |
| PostgreSQL | `COALESCE(x, y)`, `NULLIF(x, y)` | Uses standard syntax directly; SQL Server's `ISNULL` is not a function in PostgreSQL |
| MySQL / MariaDB | `IFNULL(x, y)`, `COALESCE(...)` | `IFNULL` takes two arguments |
| SQL Server | `ISNULL(x, y)`, `COALESCE(...)` | `ISNULL` and `COALESCE` differ in type inference and nullability metadata |
| SQLite | `IFNULL(x, y)`, `COALESCE(...)` | `IFNULL` takes two arguments |
| Oracle Database | `NVL(x, y)`, `COALESCE(...)` | `NVL` has different type conversion and evaluation rules from `COALESCE` in some cases |

Examples:

```sql
-- Portable across many systems:
SELECT COALESCE(discount_amount, 0) AS discount_to_display
FROM order_items;

-- MySQL / MariaDB / SQLite:
SELECT IFNULL(discount_amount, 0) AS discount_to_display
FROM order_items;

-- SQL Server:
SELECT ISNULL(discount_amount, 0) AS discount_to_display
FROM order_items;

-- Oracle:
SELECT NVL(discount_amount, 0) AS discount_to_display
FROM order_items;
```

When writing portable content or cross-DBMS applications, `COALESCE` is usually the right starting point because it is standard SQL. Still, **do not claim** that vendor-specific functions are completely identical in **return type, nullability, and expression evaluation**.

## 10. Full Hands-On Lab with PostgreSQL

These examples use PostgreSQL to observe `NULL` behavior accurately in arithmetic, functions, and string concatenation. Run them in a **practice database**, using the dedicated table name `sql_null_lab`. Do not run table-drop commands in a database containing data you need to keep.

### 10.1. Creating Sample Data

```sql
CREATE TABLE sql_null_lab (
    item_id        INTEGER PRIMARY KEY,
    unit_price     NUMERIC(10, 2),
    quantity       INTEGER,
    discount_amount NUMERIC(10, 2),
    note_text      VARCHAR(100)
);

INSERT INTO sql_null_lab
    (item_id, unit_price, quantity, discount_amount, note_text)
VALUES
    (1, 100.00, 2,    10.00, 'express delivery'),
    (2,  80.00, NULL,  5.00, NULL),
    (3,  NULL,  3,    NULL,  'gift item'),
    (4,  50.00, 0,     0.00, ''),
    (5,  20.00, 5,    NULL,  NULL);
```

The table has five rows:

| item_id | unit_price | quantity | discount_amount | note_text |
| ---: | ---: | ---: | ---: | --- |
| 1 | 100 | 2 | 10 | express delivery |
| 2 | 80 | `NULL` | 5 | `NULL` |
| 3 | `NULL` | 3 | `NULL` | gift item |
| 4 | 50 | 0 | 0 | empty string |
| 5 | 20 | 5 | `NULL` | `NULL` |

### 10.2. Observing Arithmetic and Fallback Values

```sql
SELECT
    item_id,
    unit_price,
    quantity,
    unit_price * quantity AS gross_amount,
    discount_amount,
    unit_price * quantity
        - COALESCE(discount_amount, 0) AS net_amount
FROM sql_null_lab
ORDER BY item_id;
```

On row 1, `gross_amount = 200` and `net_amount = 190`. Row 2 lacks quantity and row 3 lacks unit price, so both monetary results are `NULL`. Row 4 has quantity 0, yielding 0, while row 5 has a pre-discount total of 100 and `COALESCE(discount_amount, 0)` yields a net total of 100.

In this example, **only `discount_amount = NULL` is mapped to 0 by convention**. Missing quantities and unit prices are not coerced.

### 10.3. Distinguishing Missing Values from Zero

```sql
SELECT
    item_id,
    CASE
        WHEN quantity IS NULL THEN 'Unknown'
        WHEN quantity = 0 THEN 'Zero'
        ELSE 'Known'
    END AS quantity_status,
    discount_amount / NULLIF(quantity, 0) AS discount_per_item
FROM sql_null_lab
ORDER BY item_id;
```

`discount_per_item` for row 1 is 5; row 2 lacks quantity, rows 3 and 5 lack discount, and row 4 has divisor 0, so all four yield `NULL`. The `quantity_status` column explains **why** certain rows could not be computed or belong to a distinct state.

### 10.4. Concatenating Strings and Handling Notes

```sql
-- PostgreSQL: || propagates NULL; CONCAT ignores NULL.
SELECT
    item_id,
    'Note: ' || note_text AS using_operator,
    CONCAT('Note: ', note_text) AS using_concat,
    COALESCE(NULLIF(TRIM(note_text), ''), '(no note)') AS note_label
FROM sql_null_lab
ORDER BY item_id;
```

On rows 2 and 5, `using_operator` is `NULL` because `note_text` is missing, whereas `using_concat` leaves only the prefix `Note: `. `note_label` displays the fallback text. On row 4, `note_text` is an empty string rather than `NULL` in PostgreSQL; the formula uses `NULLIF(TRIM(...), '')` to display empty strings as "no note" **according to the chosen presentation rule**.

### 10.5. Aggregation: Ignoring NULL vs. Substituting Zero

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(quantity) AS known_quantity_rows,
    COUNT(note_text) AS non_null_note_rows,
    SUM(quantity) AS total_known_quantity,
    AVG(quantity::numeric) AS avg_known_quantity,
    AVG(COALESCE(quantity, 0)::numeric) AS avg_when_missing_is_zero
FROM sql_null_lab;
```

With the five sample rows: `COUNT(*) = 5`, `COUNT(quantity) = 4`, `COUNT(note_text) = 3` (the empty string is still counted because it is not `NULL`), `SUM(quantity) = 10`, `AVG(quantity) = 2.5`, and `AVG(COALESCE(quantity, 0)) = 2.0`.

The `::numeric` syntax is PostgreSQL casting to keep division precision clear. For more portable SQL across other systems, use `CAST(quantity AS DECIMAL(...))` with an appropriate precision.

### 10.6. Counting Rows Lacking Sufficient Data for Monetary Totals

```sql
SELECT
    COUNT(*) AS all_lines,
    COUNT(unit_price * quantity) AS calculable_lines,
    COUNT(*) - COUNT(unit_price * quantity) AS incomplete_lines,
    SUM(unit_price * quantity) AS known_gross_amount
FROM sql_null_lab;
```

The table has **5** rows, **3** calculable lines (1, 4, 5), **2** incomplete lines (2, 3), and a gross total of **300** across calculable lines. This is **not yet** the true grand total across all lines if the missing rows still need to be filled in.

### 10.7. Cleaning Up the Practice Table When Finished

```sql
-- Only run if sql_null_lab is the temporary test table you just created:
DROP TABLE sql_null_lab;
```

## 11. NULL in WHERE, GROUP BY, and Interpreting Report Output

An arithmetic condition can also yield `UNKNOWN`:

```sql
-- PostgreSQL and DBMSs with standard SQL logic semantics:
SELECT *
FROM order_items
WHERE unit_price * quantity > 100;
```

If `unit_price` or `quantity` is missing, the comparison does not evaluate to `TRUE`, so `WHERE` excludes the row. This **does not prove** that the row's product is less than or equal to 100.

If the business needs to also find rows with unknown totals for follow-up, state that explicitly:

```sql
SELECT *
FROM order_items
WHERE unit_price * quantity > 100
   OR unit_price IS NULL
   OR quantity IS NULL;
```

`GROUP BY` follows its own rule: `NULL` values are placed into the same group when grouping by a column, while `COUNT(column)` within that group still does not count `NULL` values of that column. For example:

```sql
SELECT note_text, COUNT(*) AS rows_in_group
FROM order_items
GROUP BY note_text;
```

The `note_text = NULL` group row can represent multiple source rows. This does not contradict `NULL = NULL` yielding `UNKNOWN`: SQL defines grouping semantics differently from regular equality comparison in a predicate.

When generating reports, display **total rows**, **valid rows**, and **missing-data rows** separately so readers do not mistake a `NULL`-excluding sum for a complete figure.

## 12. Common Mistakes When Using NULL in Expressions

| Mistake | Why It Is Wrong or Risky | Proper Approach |
| --- | --- | --- |
| Thinking `100 + NULL = 100` | `NULL` is not 0 | Use `COALESCE(..., 0)` only if permitted by business logic |
| Thinking `0 * NULL = 0` | SQL still returns `NULL` in normal multiplication | Distinguish missing data from zero |
| Using `AVG(COALESCE(score, 0))` by habit | Injects 0s into the statistical sample | Use `AVG(score)` or document the missing = 0 rule |
| Assuming `SUM(x)` on an empty set is 0 | Standard aggregation returns `NULL` | Use `COALESCE(SUM(x), 0)` if reports require 0 |
| Using `COUNT(*)` to count populated values of a column | `COUNT(*)` counts all rows | Use `COUNT(column)` |
| Using `= NULL` to filter | Comparing with NULL yields UNKNOWN | Use `IS NULL` or `IS NOT NULL` |
| Concatenating with `||` and losing the whole label | One `NULL` operand turns the result `NULL` in many DBMSs | Use `COALESCE` or a DBMS-appropriate concatenation function |
| Assuming MySQL `CONCAT` skips NULL like PostgreSQL | MySQL `CONCAT` returns `NULL` if any argument is NULL | Use `CONCAT_WS` or `COALESCE` as needed |
| Using `COALESCE` to replace missing numbers with `'N/A'` in a numeric column | Can cause type errors or break math | Keep raw data properly typed; create a display label separately |
| Using `NULLIF(x, 0)` without recording status | Cannot distinguish a missing denominator from a zero denominator | Combine with `CASE` and a separate status column |
| Assuming empty strings always differ from NULL | Oracle follows a different rule | Check your DBMS, version, and data type |

## 13. Self-Practice Exercises

**Exercise 1 — Expression values.** Determine the standard SQL results of:

```sql
SELECT 7 + NULL;
SELECT 0 * NULL;
SELECT 15 / NULL;
SELECT COALESCE(NULL, 0) + 5;
SELECT NULLIF(0, 0);
```

Explain why the first three results are not ordinary numbers.

**Exercise 2 — Intentional fallback values.** Table `invoice_lines` has `quantity`, `unit_price`, and `discount_amount`, where only `discount_amount = NULL` is defined as 0. Write an expression for line total. When `quantity` is missing, the result must remain `NULL`.

**Exercise 3 — Avoiding division by zero.** Given `total_amount` and `item_count`, write an expression computing average amount per item, returning `NULL` when `item_count` is 0 or missing. Add a `CASE` expression to distinguish the two reasons.

**Exercise 4 — Aggregate functions.** Given `score` values `10, NULL, 20, 0`, calculate `COUNT(*)`, `COUNT(score)`, `SUM(score)`, `AVG(score)`, and `AVG(COALESCE(score,0))`. Which one gives the average of recorded scores?

**Exercise 5 — NULL strings.** Given `first_name = 'Lan'` and `last_name = NULL`, predict the result of `first_name || ' ' || last_name` in PostgreSQL. Write an expression that displays `Lan` without trailing whitespace.

**Exercise 6 — Comparing DBMSs.** Explain the difference between `CONCAT('A', NULL, 'B')` in PostgreSQL and MySQL; state which function is generally suitable for joining potentially missing name components in MySQL.

### Solution Hints

1. The first three results are `NULL`; `COALESCE(NULL,0) + 5` equals 5; `NULLIF(0,0)` is `NULL`. `NULL` represents an unknown value, not 0.
2. `unit_price * quantity - COALESCE(discount_amount, 0)`.
3. `CAST(total_amount AS DECIMAL(12,2)) / NULLIF(item_count, 0)` and status `CASE WHEN item_count IS NULL THEN 'Missing' WHEN item_count = 0 THEN 'Zero' ELSE 'Valid' END`.
4. `COUNT(*) = 4`; `COUNT(score) = 3`; `SUM(score) = 30`; `AVG(score) = 10`; `AVG(COALESCE(score,0)) = 7.5`. `AVG(score)` reflects the average of known scores.
5. In PostgreSQL, the `||` operator returns `NULL`. Use `CONCAT_WS(' ', first_name, last_name)` to get `Lan`; for empty strings, add handling if trailing spaces must be avoided.
6. PostgreSQL `CONCAT` ignores `NULL` and returns `AB`; MySQL `CONCAT` returns `NULL`. In MySQL, `CONCAT_WS(' ', first_name, last_name)` skips `NULL` components.

The key principle when writing SQL is that **NULL preserves "unknown" state in calculations, while functions follow differing handling rules**. Substitute NULL only when business rules specify a fallback value, check your DBMS's string concatenation rules explicitly, and always report missing-data counts when presenting aggregated figures.
