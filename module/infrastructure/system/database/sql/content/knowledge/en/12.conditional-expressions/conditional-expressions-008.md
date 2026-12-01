# Limits of Using CASE to Prevent Expression Evaluation Errors

## 1. CASE branches values, but it is not a “shield” against every error

In SQL, `CASE` is a **conditional expression**: based on conditions, it picks a result value. When programming, learners easily associate `CASE` with an `if/else` statement in Java or Python and assume that any calculation inside an unselected branch **will never be touched under any circumstances**.

That assumption holds only within a limited scope. In ordinary row-by-row calculations, `CASE` generally selects the matching branch without needing to evaluate unselected branches. However, SQL is **parsed, optimized, and planned** before or during execution. Certain expressions can be processed at a different point than top-down intuition suggests—especially:

- **Constants and pre-computable expressions (constant folding):** the optimizer may evaluate an expression right at plan time.
- **Aggregate functions (`SUM`, `AVG`, `MIN`, `MAX`, …):** aggregate input expressions can be computed before an enclosing `CASE` receives the aggregated value.
- **Conditions combined with `AND`/`OR`:** evaluation order across predicates is not a fixed execution contract.
- **Casting and type resolution:** SQL may require `CASE` branches to be type-compatible before knowing which branch will be selected.
- **Functions with domain errors, side effects, or DBMS-dependent behavior:** `CASE` cannot act as a general-purpose exception-handling mechanism.

This lesson aims to show **when `CASE` fits**, recognize **its error-protection limits**, and write safer SQL expressions for division by zero, type casting, math functions, and data aggregation.

**Core principle:** prioritize **making the operands of risky operations safe** using constructs like `NULLIF`, pre-cast validation, or input normalization. Use `CASE` to express **business rules**, rather than assuming it enforces a physical execution order over every surrounding calculation.

## 2. Reviewing the two forms of CASE

### 2.1. Searched CASE: an independent condition per branch

~~~sql
CASE
    WHEN <condition_1> THEN <value_1>
    WHEN <condition_2> THEN <value_2>
    ELSE <default_value>
END
~~~

Inventory classification example:

~~~sql
SELECT
    product_id,
    stock_quantity,
    CASE
        WHEN stock_quantity = 0 THEN 'OUT_OF_STOCK'
        WHEN stock_quantity < 5 THEN 'LOW_STOCK'
        ELSE 'IN_STOCK'
    END AS stock_status
FROM products;
~~~

Conditions are checked in **`CASE`'s logical priority order**: the first `WHEN` branch whose condition is `TRUE` determines the result. `WHEN` branches evaluating to `FALSE` or `UNKNOWN` are skipped. If no branch matches, `ELSE` is used; omitting `ELSE` returns `NULL`.

This form suits complex checks: value ranges, `NULL` checks, multi-column combinations, or safety checks before a calculation.

### 2.2. Simple CASE: comparing one expression against multiple values

~~~sql
CASE status
    WHEN 'NEW' THEN 'New'
    WHEN 'DONE' THEN 'Completed'
    ELSE 'Other'
END
~~~

Simple `CASE` works well when comparing one expression against specific values. Watch out for `NULL`:

~~~sql
-- Does NOT work as a NULL check:
CASE status
    WHEN NULL THEN 'Unspecified'
    ELSE 'Has status'
END
~~~

A comparison like `status = NULL` never evaluates to `TRUE`. Use searched `CASE`:

~~~sql
CASE
    WHEN status IS NULL THEN 'Unspecified'
    ELSE 'Has status'
END
~~~

This lesson mainly uses **searched `CASE`**, because risk checks need to be written explicitly.

## 3. Sample data to observe risky scenarios

Primary examples are written for **PostgreSQL**, reflecting how PostgreSQL `NUMERIC`, `NULLIF`, aggregates, and the query optimizer behave. Principles of logical evaluation order apply broadly, while exact error messages and planning details vary across DBMSs.

~~~sql
CREATE TABLE metrics (
    metric_id     INTEGER PRIMARY KEY,
    metric_name   VARCHAR(60) NOT NULL,
    numerator     NUMERIC(12, 2),
    denominator   NUMERIC(12, 2),
    raw_rate      VARCHAR(40),
    score         NUMERIC(12, 2)
);

INSERT INTO metrics (
    metric_id, metric_name, numerator, denominator, raw_rate, score
)
VALUES
    (1, 'Normal',           100.00,  20.00, '12.50',      9.00),
    (2, 'Zero denominator',  70.00,   0.00, 'N/A',         0.00),
    (3, 'NULL numerator',      NULL,   5.00, '8.0',        -2.00),
    (4, 'NULL denominator',  50.00,    NULL, 'abc',        16.00),
    (5, 'Negative value',     0.00, -10.00, NULL,         25.00),
    (6, 'Normal 2',          36.00,   6.00, '1000000000',  4.00);
~~~

Column meanings:

- `numerator`: numerator, may be missing.
- `denominator`: denominator, may be zero or missing.
- `raw_rate`: text data from an unnormalized source, may fail numeric casting.
- `score`: value used for `SQRT` and `LN` examples; includes negative and zero values.

Several operations fail if written directly:

~~~sql
-- In PostgreSQL: a row has denominator = 0, so the query can error.
SELECT
    metric_id,
    numerator / denominator AS ratio
FROM metrics
ORDER BY metric_id;
~~~

~~~sql
-- PostgreSQL: strings 'N/A' or 'abc' cannot be cast to NUMERIC.
SELECT metric_id, CAST(raw_rate AS NUMERIC)
FROM metrics;
~~~

~~~sql
-- PostgreSQL: SQRT does not accept negative values.
SELECT metric_id, SQRT(score)
FROM metrics;
~~~

The goal is to display or summarize data **without crashing the entire query** just because a few rows contain unsuitable values. Still, how errors are handled must come from business requirements: dropping rows, returning `NULL`, flagging errors, or rejecting input data all carry different meanings.

## 4. CASE protects row-level calculations logically

An intuitive pattern to avoid division by zero:

~~~sql
SELECT
    metric_id,
    numerator,
    denominator,
    CASE
        WHEN denominator = 0 THEN NULL
        ELSE numerator / denominator
    END AS ratio
FROM metrics
ORDER BY metric_id;
~~~

With the sample data in PostgreSQL, this expression works for **row-level** division:

| metric_id | numerator | denominator | ratio |
| ---: | ---: | ---: | ---: |
| 1 | 100.00 | 20.00 | 5 |
| 2 | 70.00 | 0.00 | NULL |
| 3 | NULL | 5.00 | NULL |
| 4 | 50.00 | NULL | NULL |
| 5 | 0.00 | -10.00 | 0 |
| 6 | 36.00 | 6.00 | 6 |

Reasoning:

- Row 2 chooses `THEN NULL`, avoiding division by zero in `ELSE`.
- Rows 3 and 4 have a `NULL` operand; arithmetic division with `NULL` returns `NULL`.
- Row 5 has a negative but **non-zero** denominator, so division is valid in SQL. If business rules forbid negative denominators, add an explicit check.

This `CASE` form is **a sensible way to write** row-level division. Trouble starts when developers generalize it into a rule claiming “`CASE` always protects anything placed in `THEN` or `ELSE`, at every query level”. The next sections show why that cannot be guaranteed.

## 5. First limit: constant expressions can be evaluated at plan time

Consider this SQL statement:

~~~sql
-- Do NOT rely on this as a general safety guarantee:
SELECT CASE
    WHEN 1 = 1 THEN 42
    ELSE 1 / 0
END AS answer;
~~~

Intuitively, `WHEN 1 = 1` is `TRUE` so `ELSE 1 / 0` will never be selected. However, PostgreSQL and DBMSs with constant optimization **can evaluate constant expressions during query planning**, before row-by-row branching happens. PostgreSQL explicitly notes that not evaluating unneeded `CASE` branches is **not an absolute guarantee**, and a constant expression like `1/0` can trigger a plan-time error even inside an unselected branch.

Key points to understand:

1. **Parsing and type checking** occur before row values are processed.
2. The optimizer is permitted to **fold constant expressions** for better plans.
3. A nonsensical expression like `1/0` can fail or be processed early depending on the DBMS mechanism.
4. A SQL query succeeding in one version/configuration does not make “dead branches are always harmless” a portable contract.

Never put a guaranteed-invalid calculation into any branch and expect evaluation order to hide it. When risky values come from table data, **build the safety condition directly into the operand** of the operation as shown in the `NULLIF` section below.

### 5.1. CASE does not bypass type checking

Example:

~~~sql
-- PostgreSQL can reject this immediately due to incompatible branch types.
SELECT CASE
    WHEN TRUE THEN 100
    ELSE 'not_a_number'
END;
~~~

PostgreSQL must determine **one common result type** for the `CASE` expression. Here, the untyped literal `'not_a_number'` may fail while PostgreSQL tries to coerce it to a numeric type, even though `WHEN TRUE` appears to always pick `100`.

A proper form aligns type intent:

~~~sql
-- When a text result is desired:
SELECT CASE
    WHEN TRUE THEN CAST(100 AS TEXT)
    ELSE 'not_a_number'
END AS display_value;
~~~

Or, if the column must be numeric, use `NULL` or a numeric value for non-applicable cases and format labels at the UI layer:

~~~sql
SELECT CASE
    WHEN TRUE THEN 100
    ELSE NULL
END AS numeric_value;
~~~

**Bottom line:** `CASE` chooses values conditionally; it **does not exempt** expressions from type resolution and cannot hide syntactically or type-wise invalid branches.

## 6. Second limit: aggregate functions can be evaluated before an enclosing CASE

This is a critical pitfall in reporting queries. Suppose you want the maximum division ratio across rows, returning `NULL` whenever any denominator is zero.

A seemingly reasonable SQL query:

~~~sql
-- UNSAFE: the aggregate in ELSE can be evaluated before CASE.
SELECT CASE
    WHEN MIN(denominator) = 0 THEN NULL
    ELSE MAX(numerator / denominator)
END AS max_ratio
FROM metrics
WHERE metric_id IN (1, 2);
~~~

In the filtered rows:

- Row 1: `numerator = 100`, `denominator = 20`.
- Row 2: `numerator = 70`, `denominator = 0`.

Seeing `WHEN MIN(denominator) = 0`, an author might assume the first branch returns `NULL` and `MAX(numerator / denominator)` is never touched. In SQL, however, **inputs to aggregates** such as `MAX(numerator / denominator)` are typically computed during the aggregation stage **before** the outer `CASE` consumes aggregate outputs. In PostgreSQL, the division inside `MAX` can error before the `CASE` condition is applied.

Reordering branches does not fix the cause, because the bug sits in the **aggregate's input expression**. Make the division safe **inside** the aggregate:

~~~sql
SELECT
    MAX(
        numerator / NULLIF(denominator, 0)
    ) AS max_ratio
FROM metrics
WHERE metric_id IN (1, 2);
-- 5 (the row with denominator = 0 becomes NULL and MAX ignores NULL)
~~~

Or evaluate the condition **per row before feeding the aggregate**:

~~~sql
SELECT
    MAX(
        CASE
            WHEN denominator <> 0
                THEN numerator / denominator
            ELSE NULL
        END
    ) AS max_ratio
FROM metrics
WHERE metric_id IN (1, 2);
-- 5
~~~

Both forms share the semantics of **skipping undefined ratios** because `MAX` ignores `NULL`. If business rules instead require **invalidating the entire group whenever any denominator is zero**, check the group condition while still guarding the aggregate input:

~~~sql
SELECT
    CASE
        WHEN COUNT(*) FILTER (WHERE denominator = 0) > 0
            THEN NULL
        ELSE MAX(numerator / NULLIF(denominator, 0))
    END AS max_ratio
FROM metrics
WHERE metric_id IN (1, 2);
-- NULL because the group contains denominator = 0.
~~~

`FILTER (WHERE ...)` is PostgreSQL-supported syntax; on DBMSs without it, use conditional aggregation like `SUM(CASE WHEN denominator = 0 THEN 1 ELSE 0 END)` matching your intent.

**Remember:** a `CASE` wrapping an aggregate **does not guarantee protection** for risky calculations inside that aggregate. The reliable fix is making the **aggregate's argument** safe first.

## 7. Core safety pattern: NULLIF in division

### 7.1. How does NULLIF work?

`NULLIF(a, b)` returns:

- `NULL` if `a = b` evaluates to `TRUE`.
- The value `a` otherwise.

Thus:

~~~sql
SELECT
    NULLIF(0, 0) AS a,     -- NULL
    NULLIF(5, 0) AS b,     -- 5
    NULLIF(NULL, 0) AS c; -- NULL
~~~

Placing `NULLIF(denominator, 0)` in the **denominator** turns zero-denominator rows into division by `NULL`, which in standard SQL yields `NULL` instead of a division-by-zero error:

~~~sql
SELECT
    metric_id,
    numerator / NULLIF(denominator, 0) AS ratio
FROM metrics
ORDER BY metric_id;
~~~

This pattern is usually **shorter and sturdier** than wrapping division in an outer `CASE`. It puts protection **right where the error can occur**:

~~~text
numerator / denominator              -- May divide by 0
             |
             v
numerator / NULLIF(denominator, 0)   -- Denominator 0 => NULL
~~~

If `denominator` is already `NULL`, `NULLIF` also returns `NULL` and the division evaluates to `NULL`.

### 7.2. Do not arbitrarily replace NULL with 0

A frequently seen pattern:

~~~sql
SELECT
    metric_id,
    COALESCE(numerator / NULLIF(denominator, 0), 0) AS ratio
FROM metrics;
~~~

This avoids a division-by-zero error in the example, yet **replaces undefined results with 0**. You must ask:

- Does “the ratio is genuinely 0” mean the same thing as “the ratio cannot be computed”?
- Should reports treat this row as a data error, missing data, or legitimately zero?
- Will turning `NULL` into 0 distort averages, sums, or statistical rates?

In the sample data, row 5 has a valid ratio of `0 / -10 = 0`. Row 2 has `70 / 0`, which is undefined. Turning both into `0` destroys that distinction.

If business logic needs to distinguish states, return both a value column and a reason column:

~~~sql
SELECT
    metric_id,
    numerator / NULLIF(denominator, 0) AS ratio,
    CASE
        WHEN numerator IS NULL THEN 'MISSING_NUMERATOR'
        WHEN denominator IS NULL THEN 'MISSING_DENOMINATOR'
        WHEN denominator = 0 THEN 'ZERO_DENOMINATOR'
        ELSE 'VALID'
    END AS ratio_status
FROM metrics
ORDER BY metric_id;
~~~

Here `CASE` serves its proper role of **business classification**, while division is protected directly by `NULLIF` where it happens.

### 7.3. Data types and integer division

An error-free expression can still be **inaccurate in precision**:

~~~sql
-- Depending on DBMS and data types: may perform integer division.
SELECT 1 / 2 AS ratio;
~~~

In many DBMSs, dividing two integers returns an integer; other engines follow different promotion rules. When a decimal ratio is needed, cast intentionally:

~~~sql
SELECT
    CAST(1 AS NUMERIC(12, 4)) / NULLIF(2, 0) AS ratio;
-- 0.5 on systems supporting NUMERIC in the standard way.
~~~

Using `NUMERIC` columns as in the example gives a proper decimal ratio. For currency or ratios with rounding rules, also define precision/scale, overflow bounds, and when rounding occurs per business specifications.

`NULLIF` protects against **a zero denominator**, but does not prevent numeric overflow, cast failures, non-numeric inputs, or other domain violations.

## 8. Third limit: you cannot trust AND/OR evaluation order

In a programming language like Java, you can rely on short-circuiting rules for `&&` and `||`. SQL differs because the optimizer is generally free to reorder predicate evaluation for efficiency while preserving logical semantics.

Consider a text column that needs conversion to a number:

~~~sql
-- UNSAFE if raw_rate contains 'abc' or 'N/A':
SELECT
    metric_id,
    CAST(raw_rate AS NUMERIC) AS rate
FROM metrics
WHERE raw_rate <> 'N/A'
  AND CAST(raw_rate AS NUMERIC) > 10;
~~~

An author might think the first predicate always removes `'N/A'` before `CAST` runs. However:

- `'abc'` is still present, so the first condition alone fails to filter bad data.
- Even with a more accurate regex/validity filter, **evaluation order across `AND` operands in `WHERE` is not a runtime guarantee** across all DBMSs or query plans.
- The optimizer may push down, merge, or reorder predicates to optimize the query.

Another variant that still should not be assumed safe:

~~~sql
-- Do not rely on regex definitely running before CAST.
WHERE raw_rate ~ '^[0-9]+(\.[0-9]+)?$'
  AND CAST(raw_rate AS NUMERIC) > 10
~~~

The `~` operator here is PostgreSQL-specific regex. It captures **format-filtering intent**, yet does not guarantee `CAST` runs strictly after the regex. Furthermore, matching digit syntax does not guarantee the value fits within the target type's numeric range.

**Principle:** never use `AND`/`OR` to force the DBMS into an imagined physical execution schedule for safety checks.

### 8.1. Guard directly inside the cast expression

If your DBMS offers **non-throwing cast functions**, consider using them:

~~~sql
-- SQL Server:
SELECT
    metric_id,
    TRY_CONVERT(decimal(12, 2), raw_rate) AS parsed_rate
FROM metrics;
~~~

~~~sql
-- BigQuery:
SELECT
    metric_id,
    SAFE_CAST(raw_rate AS NUMERIC) AS parsed_rate
FROM metrics;
~~~

~~~sql
-- Systems with TRY_CAST, e.g., certain versions/engines like DuckDB, Trino:
SELECT
    metric_id,
    TRY_CAST(raw_rate AS DECIMAL(12, 2)) AS parsed_rate
FROM metrics;
~~~

These functions have **different support levels and error rules**, and not all DBMSs share the same name/syntax. For example, SQL Server's `TRY_CONVERT`/`TRY_CAST` does not convert explicitly disallowed type pairs into `NULL`; consult dialect docs and test real cases.

When a DBMS lacks safe casting, you can:

1. **Validate and normalize data before storing it in typed numeric columns**.
2. Use a `CASE` expression checking format and range **before casting per-row variable values**, while keeping the evaluation limits above in mind.
3. Parse in the application layer using explicit parsers and error reporting.
4. Land raw/dirty data in a staging table and promote only validated values into typed numeric columns.

PostgreSQL example with a controlled decimal range on the sample data:

~~~sql
SELECT
    metric_id,
    raw_rate,
    CASE
        WHEN raw_rate ~ '^[0-9]{1,8}(\.[0-9]{1,2})?$'
            THEN CAST(raw_rate AS NUMERIC(10, 2))
        ELSE NULL
    END AS parsed_rate
FROM metrics
ORDER BY metric_id;
~~~

The regex here accepts **at most eight digits before the decimal point** and two digits after, rejecting negative signs and scientific notation. It fits **the constrained input contract of this example**, not general-purpose number parsing. If business inputs allow negative numbers, thousand separators, exponents, or whitespace, redesign the validation rule accordingly.

On the sample data, `'12.50'` and `'8.0'` convert to numbers; `'N/A'` and `'abc'` yield `NULL`; and `'1000000000'` fails the contract because it exceeds eight integer digits. Decide whether to flag invalid reasons separately instead of collapsing everything into `NULL`.

### 8.2. CTEs or subqueries are not evaluation barriers

Some try writing:

~~~sql
WITH valid_rows AS (
    SELECT *
    FROM metrics
    WHERE raw_rate ~ '^[0-9]+(\.[0-9]+)?$'
)
SELECT CAST(raw_rate AS NUMERIC)
FROM valid_rows;
~~~

Logically this looks like “filter first, cast second”. However, **CTEs, views, and derived tables do not automatically enforce** sequential execution like two separate statements. The DBMS can inline subqueries, push down predicates, and rewrite plans; CTE materialization varies by DBMS and version.

In PostgreSQL, `WITH ... MATERIALIZED` in supporting versions influences CTE materialization and optimization, yet it is a query-planning tool, not an error-handling substitute for valid inputs. Prefer safe expressions, properly typed columns, or dedicated validation pipelines matching system requirements.

## 9. Fourth limit: domain errors in math functions

Not all errors stem from division. Mathematical functions can require operands within specific domains:

- `SQRT(x)` requires `x >= 0` for standard real numbers.
- `LN(x)` or `LOG(x)` typically requires `x > 0`.
- Exponentiation, type casts, and arithmetic can overflow depending on type and magnitude.

In the sample data, row 3 has `score = -2`; `SQRT(-2)` raises a domain error in PostgreSQL.

### 9.1. Using CASE to produce a safe argument

~~~sql
SELECT
    metric_id,
    SQRT(
        CASE
            WHEN score >= 0 THEN score
            ELSE NULL
        END
    ) AS root_score
FROM metrics
ORDER BY metric_id;
~~~

Instead of putting a risky `SQRT` inside a `CASE` output branch, this example ensures **the input passed to `SQRT`** is strictly non-negative or `NULL`. `SQRT(NULL)` returns `NULL` in PostgreSQL without touching negative numbers.

Similar pattern for logarithm:

~~~sql
SELECT
    metric_id,
    LN(
        CASE
            WHEN score > 0 THEN score
            ELSE NULL
        END
    ) AS ln_score
FROM metrics
ORDER BY metric_id;
~~~

If business rules dictate something different—for example, clamping negative scores to `0` before taking a square root instead of returning `NULL`—state that explicitly; never silently turn negative numbers into `0` just to avoid an error, as that turns **invalid data** into a fake valid number.

### 9.2. CASE is helpful, yet cannot handle every numeric error

A snippet like:

~~~sql
CASE
    WHEN score >= 0 THEN SQRT(score)
    ELSE NULL
END
~~~

is a readable row-level branching pattern that works well in simple examples. Still, if the calculation gets **pushed into an aggregate**, involves **failing constants at plan time**, or runs on a DBMS with different evaluation rules, you cannot generalize its safety mechanically.

Even without domain errors, huge values can still **overflow** during multiplication, addition, or casting. Checking positivity does not prove every subsequent operation is safe. Choose adequate numeric types and test ranges on realistic data.

## 10. Outer CASE does not protect expressions in other query layers

A summary table pinpointing “where the error happens”:

| Pattern | Risk | Better approach |
| --- | --- | --- |
| `CASE WHEN denominator = 0 THEN NULL ELSE numerator / denominator END` | Usually fine for row-level division, not a universal shield across all plans/expressions | Consider `numerator / NULLIF(denominator, 0)` |
| `CASE WHEN MIN(denominator) = 0 THEN NULL ELSE MAX(numerator / denominator) END` | Aggregate can evaluate division input before `CASE` | `MAX(numerator / NULLIF(denominator, 0))`, then apply group rules |
| `WHERE text_is_valid AND CAST(text AS NUMERIC) > 10` | No guaranteed predicate evaluation order | Safe cast or normalize data up front |
| `CASE WHEN TRUE THEN 1 ELSE 1/0 END` | Constants can be folded early during planning | Never embed always-invalid expressions in queries |
| `CASE WHEN TRUE THEN 1 ELSE 'abc' END` | Branches require compatible result types | Explicit `CAST` or uniform types |
| `CASE WHEN condition THEN some_function() END` | Functions vary by DBMS; may have side effects, errors, optimizer effects | Never use declarative expressions to control side-effect order |

### 10.1. User-defined functions and side effects

SQL declares **“what value to compute”**, not a reliable runtime for controlling the exact invocation count of functions with side effects. The DBMS may skip redundant calls, cache results, push predicates into plans, or evaluate expressions according to its optimizer rules.

For example, a custom function that sends notifications, writes logs, calls an API, or mutates state should never be guarded by thinking “putting it in a rarely true `CASE` branch guarantees it runs at most once”. UDF behavior and `VOLATILE`/`STABLE`/`IMMUTABLE` attributes depend on the DBMS and function declaration.

When business logic requires **ordered steps with side effects**, use transactions, stored procedures/sequential scripts with explicit contracts, or the application layer rather than guessing call order inside SQL expressions.

## 11. Designing aggregations with invalid rows

### 11.1. Distinguishing “average of ratios” from “ratio of sums”

Two mathematically different formulas:

~~~sql
-- Average of valid row-level ratios:
SELECT
    AVG(numerator / NULLIF(denominator, 0)) AS avg_row_ratio
FROM metrics;
~~~

~~~sql
-- Ratio of sum of numerators to sum of denominators:
SELECT
    SUM(numerator) / NULLIF(SUM(denominator), 0) AS ratio_of_sums
FROM metrics;
~~~

The two calculations **are not equivalent**. `AVG` ignores `NULL`s (skipping rows where the ratio cannot be computed). In a ratio of sums, `SUM` normally ignores `NULL`s per column independently; unless row eligibility is aligned, numerator and denominator sums can aggregate over **two different sets of rows**.

To ensure the ratio of sums uses only rows where both numerator and denominator are valid, apply a shared condition:

~~~sql
SELECT
    SUM(
        CASE
            WHEN numerator IS NOT NULL
             AND denominator IS NOT NULL
             AND denominator <> 0
                THEN numerator
            ELSE NULL
        END
    )
    /
    NULLIF(
        SUM(
            CASE
                WHEN numerator IS NOT NULL
                 AND denominator IS NOT NULL
                 AND denominator <> 0
                    THEN denominator
                ELSE NULL
            END
        ),
        0
    ) AS ratio_of_valid_sums
FROM metrics;
~~~

This query shows how to align **the participating row set** while still guarding the summed denominator. In production rules, decide whether negative denominators are allowed, whether individual zero denominators are allowed when the overall sum is non-zero, and how to display results when zero valid rows exist.

### 11.2. Window functions and pre-/post-aggregation expressions

Window expressions (`OVER`), aggregates, and `CASE` each have distinct scoping rules. Example computing a row's share of the overall total:

~~~sql
SELECT
    metric_id,
    numerator,
    numerator
    /
    NULLIF(SUM(numerator) OVER (), 0) AS share_of_total
FROM metrics
ORDER BY metric_id;
~~~

`NULLIF` sits **directly on the windowed denominator**, avoiding division by zero when the total is 0. Wrapping `numerator / SUM(...) OVER ()` in an outer `CASE` with another condition requires careful attention to execution semantics and business logic; guarding the denominator directly communicates intent far better.

Placing `CASE` **inside the argument** of an aggregate or window function is a clean way to produce conditional inputs. Conversely, placing an unguarded calculation inside an aggregate and checking it only **after aggregation** is the exact bug warned about in section 6.

## 12. CASE and business branching: using it in the right place

`CASE` remains highly useful—it is not an “unsafe” feature. The pitfall is **over-extrapolating about evaluation order**.

Example classifying each row's calculation status:

~~~sql
SELECT
    metric_id,
    CASE
        WHEN numerator IS NULL THEN 'MISSING_NUMERATOR'
        WHEN denominator IS NULL THEN 'MISSING_DENOMINATOR'
        WHEN denominator = 0 THEN 'ZERO_DENOMINATOR'
        WHEN denominator < 0 THEN 'NEGATIVE_DENOMINATOR'
        ELSE 'VALID'
    END AS calculation_status,
    numerator / NULLIF(denominator, 0) AS raw_ratio
FROM metrics
ORDER BY metric_id;
~~~

Here `CASE` determines the **status label**, while division is guarded directly by `NULLIF`. Whether negative denominators are allowed in division is surfaced as an explicit **business rule** rather than buried inside arithmetic.

If `raw_ratio` should only be populated when `denominator > 0`, write:

~~~sql
SELECT
    metric_id,
    CASE
        WHEN numerator IS NOT NULL
         AND denominator > 0
            THEN numerator / NULLIF(denominator, 0)
        ELSE NULL
    END AS accepted_ratio
FROM metrics
ORDER BY metric_id;
~~~

`NULLIF` keeps the division safe locally, while `CASE` encodes the rule “accept positive denominators only”. For negative denominators, the result is `NULL` because **business rules reject it**, not because negative division is a SQL error.

### 12.1. CASE in ORDER BY

A pure branching example unrelated to hiding errors:

~~~sql
SELECT metric_id, metric_name, denominator
FROM metrics
ORDER BY
    CASE
        WHEN denominator IS NULL THEN 2
        WHEN denominator = 0 THEN 1
        ELSE 0
    END,
    metric_id;
~~~

This sorts valid denominators first, zero denominators next, and missing denominators last. `CASE` defines a **business sort key**; it does not govern physical evaluation order for all expressions in the query.

### 12.2. CASE in UPDATE

~~~sql
UPDATE metrics
SET raw_rate = CASE
    WHEN raw_rate IS NULL THEN 'MISSING'
    ELSE raw_rate
END
WHERE metric_id = 5;
~~~

`CASE` computes the conditional value to write. This **modifies stored data**; ensure an accurate `WHERE` filter, proper transaction boundaries, and clear impact analysis before running on production. If `raw_rate` feeds numeric parsing, writing `'MISSING'` into the same column can complicate later type conversions; this is purely a syntax illustration, not an optimal schema recommendation.

## 13. DBMS differences to know

| Topic | PostgreSQL | SQL Server | MySQL / MariaDB | SQLite |
| --- | --- | --- | --- | --- |
| `CASE` | Supported with three-valued logic; has constant-folding and aggregate caveats | Supported; docs warn aggregate expressions in `WHEN` may evaluate before `CASE` | Supported; error handling and casting depend on SQL mode and context | Supported; dynamic typing and different coercion rules |
| Division by zero | Normally raises an error | Normally raises an error or behaves per session/expression settings | Error/warning/`NULL` can depend on SQL mode and `SELECT`/DML context | Division by zero normally returns `NULL` |
| `NULLIF(a, b)` | Supported | Supported | Supported | Supported |
| Safe casting | No universal built-in `TRY_CAST` in core PostgreSQL SQL | `TRY_CAST` / `TRY_CONVERT` within supported conversions | Custom conversion rules; checks depend on mode/functions | Dynamic typing may not raise errors like strict engines |
| Regex | `~` operator | Different syntax, version-specific features | `REGEXP` or regex functions | Lacks a full built-in `REGEXP` engine by default |
| CTE / materialization | Supports inlining/materialization depending on version and syntax | CTEs are normally query expressions, not materialized by default | Depends on optimizer/version | Depends on plan and materialization hints |

The goal is not memorizing every dialect quirk. When writing cross-DBMS SQL, verify:

- **Target types** of arithmetic and conversions.
- Error rules for division, casting, and domain functions.
- Support for `TRY_CAST`/`SAFE_CAST` or alternative patterns.
- Which predicates can be optimized or pushed down in plans.
- Unit tests covering valid inputs, `NULL`, `0`, mistyped text, out-of-range values, and large datasets.

Never conclude a query is “cross-platform safe” simply because it succeeded on a few rows in one DBMS.

## 14. Method for designing safe expressions

When facing a “use `CASE` to avoid errors” task, follow this reasoning sequence.

### Step 1 — Identify which operations can actually fail

| Operation | Risky condition | Safe outcome to decide |
| --- | --- | --- |
| `a / b` | `b = 0` | `NULL`, drop row, or raise business error? |
| `CAST(text AS NUMERIC)` | Invalid text or out of range | `NULL`, error status, or reject data? |
| `SQRT(x)` | `x < 0` | `NULL` or another domain policy? |
| `LN(x)` | `x <= 0` | `NULL` or flag as invalid? |
| `a * b` on bounded types | Numeric overflow | Wider type, range check, or exclude row? |
| User-defined functions | Business errors / side effects | Redesign so it does not rely on short-circuiting |

### Step 2 — Protect at the operand or at data ingestion

Examples:

~~~sql
numerator / NULLIF(denominator, 0)
~~~

~~~sql
SQRT(CASE WHEN score >= 0 THEN score ELSE NULL END)
~~~

~~~sql
-- Depending on dialect support:
TRY_CAST(raw_rate AS DECIMAL(12, 2))
~~~

Turn invalid inputs into a meaningful state **before the failing operation ever receives them**. When that state is `NULL`, verify carefully that downstream operations handle `NULL` as intended.

### Step 3 — Place CASE at the business-logic layer

Example separating error labels from values:

~~~sql
SELECT
    metric_id,
    CASE
        WHEN denominator = 0 THEN 'ZERO_DENOMINATOR'
        WHEN denominator IS NULL THEN 'MISSING_DENOMINATOR'
        ELSE 'OK'
    END AS status,
    numerator / NULLIF(denominator, 0) AS ratio
FROM metrics;
~~~

This is easy to read, makes data-error rates measurable, and avoids tying calculation success to assumptions about evaluation order.

### Step 4 — Identify aggregate/window stages and query boundaries

If a risky expression appears **inside `SUM`, `AVG`, `MAX`, or a window function**, guard **inside the argument or denominator of that function**. A `CASE` placed outside handles the **result** of that stage, not as a reliable barrier for calculations inside earlier stages.

### Step 5 — Handle data errors in the right place

One system may accept `NULL` when a ratio cannot be computed. Another may need to **reject** records with a zero denominator, log validation failures, and keep bad rows out of main tables. For external data, staging and ingestion-time validation are usually far easier to control than hiding errors differently in every report.

Never use `COALESCE(..., 0)` to tidy up reports if doing so makes invalid data look like valid numbers.

## 15. Common misconceptions

| Misconception | Analysis |
| --- | --- |
| “`CASE` always works like Java `if/else`, never touching unselected branches.” | SQL has constant folding, type checking, and aggregation stages; no universal physical execution guarantee exists. |
| “Putting `MAX(1/x)` inside `ELSE` is enough to prevent division by zero.” | Aggregate inputs can be evaluated before the outer `CASE`. |
| “Writing `WHERE x <> 0 AND 1/x > 10` is guaranteed safe.” | Do not rely on `AND` evaluation order; use `1 / NULLIF(x, 0)` where division occurs. |
| “`COALESCE(1 / x, 0)` avoids division-by-zero errors automatically.” | The division is an argument that must be evaluated; if it errors before returning `NULL`, `COALESCE` never catches it. |
| “`NULLIF` fixes all math errors.” | It only converts a single matching comparison value to `NULL`; it does not fix bad casts, overflow, negative logs, etc. |
| “Once a regex filters rows, every string can be cast safely.” | Regex must match type, range, and format rules; placing it on one side of `AND` does not guarantee execution order. |
| “A CTE acts as a barrier ensuring the inner query finishes before the outer one.” | Optimizers can inline/rewrite queries; materialization depends on DBMS and syntax. |
| “`CASE` returning `NULL` on errors means the data is now clean.” | `NULL` merely signals no result; you still need rules and error tracking. |
| “Once `CASE` picks a value, other branch types do not matter.” | The common result type is resolved during SQL analysis. |
| “A query dividing by 0 to yield `NULL` in SQLite behaves identically in PostgreSQL.” | DBMSs have different error and type rules. |

## 16. Practice exercises

Exercises use the `metrics` table from section 3. For queries marked **unsafe**, read them to understand the failure; never use them in production code.

### Exercise 1 — Safe division

Write a query returning `metric_id` and `ratio = numerator / denominator`, returning `NULL` for `ratio` whenever denominator is 0 or `NULL`.

**Answer:**

~~~sql
SELECT
    metric_id,
    numerator / NULLIF(denominator, 0) AS ratio
FROM metrics
ORDER BY metric_id;
~~~

Results: row 1 is `5`, row 2 is `NULL`, rows 3 and 4 are `NULL`, row 5 is `0`, row 6 is `6`. Row 3 is missing numerator, row 4 is missing denominator.

### Exercise 2 — Finding an aggregate error

Where can the following SQL fail?

~~~sql
SELECT CASE
    WHEN MIN(denominator) = 0 THEN NULL
    ELSE MAX(numerator / denominator)
END
FROM metrics
WHERE metric_id IN (1, 2);
~~~

**Answer:** `numerator / denominator` is an **input to the `MAX` aggregate**, which can be evaluated before the outer `CASE`; row 2 has a zero denominator. Fix with `MAX(numerator / NULLIF(denominator, 0))` and decide whether business logic wants `NULL` for the entire group when any zero denominator exists or wants to skip only the invalid row.

### Exercise 3 — Why isn't COALESCE enough?

Analyze:

~~~sql
SELECT
    COALESCE(numerator / denominator, 0)
FROM metrics;
~~~

**Answer:** `COALESCE` only replaces an already-produced `NULL`; it does not catch division-by-zero errors inside `numerator / denominator`. Write `COALESCE(numerator / NULLIF(denominator, 0), 0)` if business rules genuinely require replacing undefined outcomes with 0.

### Exercise 4 — Moving checks into math function arguments

Create `safe_root` equal to the square root of `score` when non-negative; for negative or `NULL` scores, return `NULL`.

**Answer:**

~~~sql
SELECT
    metric_id,
    SQRT(
        CASE
            WHEN score >= 0 THEN score
            ELSE NULL
        END
    ) AS safe_root
FROM metrics
ORDER BY metric_id;
~~~

Row 3 has `score = -2`, so `safe_root` is `NULL` without executing `SQRT(-2)`. For `score = 0`, the root is validly `0`.

### Exercise 5 — Choosing between CASE and safe cast

Column `raw_rate` holds values like `'12.50'`, `'N/A'`, `'abc'`, and `NULL`. A query needs values convertible to numbers greater than 10. Why is `WHERE raw_rate ~ 'regex' AND CAST(raw_rate AS NUMERIC) > 10` not a portable safety guarantee?

**Answer:** `AND` evaluation order is not a contract across all DBMSs/plans; moreover, regex must also bound numeric range. On DBMSs supporting safe conversion, apply `TRY_CONVERT`/`TRY_CAST`/`SAFE_CAST` accordingly and then compare the numeric result. Otherwise, use explicit range/type validation at ingestion or an appropriate `CASE` expression.

### Exercise 6 — Distinguishing two statistical formulas

Given two rows with `(numerator, denominator) = (10, 2)` and `(90, 18)`:

~~~sql
SELECT AVG(numerator / NULLIF(denominator, 0)) FROM ...;
SELECT SUM(numerator) / NULLIF(SUM(denominator), 0) FROM ...;
~~~

Both give `5` here. Change the second pair to `(90, 30)` and recompute.

**Answer:** average of row ratios is `(10/2 + 90/30) / 2 = (5 + 3)/2 = 4`; ratio of sums is `(10+90)/(2+30) = 100/32 = 3.125`. The two formulas represent different statistical meanings; `CASE` does not decide for you which formula to pick.

### Exercise 7 — Designing explicit error statuses

Write a `SELECT` returning `metric_id`, `ratio`, and `ratio_status` per these rules:

- Missing numerator → `MISSING_NUMERATOR`.
- Missing denominator → `MISSING_DENOMINATOR`.
- Zero denominator → `ZERO_DENOMINATOR`.
- Negative denominator → `NEGATIVE_DENOMINATOR`.
- Otherwise → `VALID`.

Compute `ratio` only when `ratio_status` is `VALID`.

**Suggested answer:**

~~~sql
SELECT
    metric_id,
    CASE
        WHEN numerator IS NOT NULL
         AND denominator > 0
            THEN numerator / NULLIF(denominator, 0)
        ELSE NULL
    END AS ratio,
    CASE
        WHEN numerator IS NULL THEN 'MISSING_NUMERATOR'
        WHEN denominator IS NULL THEN 'MISSING_DENOMINATOR'
        WHEN denominator = 0 THEN 'ZERO_DENOMINATOR'
        WHEN denominator < 0 THEN 'NEGATIVE_DENOMINATOR'
        ELSE 'VALID'
    END AS ratio_status
FROM metrics
ORDER BY metric_id;
~~~

Checking in this order clarifies priority: if both numerator and denominator are missing, missing numerator is reported first. If business logic needs to report multiple errors simultaneously, a single status column may be insufficient; return a list of errors or multiple check flags.

### Exercise 8 — Naming a scenario where CASE cannot protect

Explain why the snippet below is not a reliable way to prevent errors:

~~~sql
SELECT CASE
    WHEN 1 = 1 THEN 100
    ELSE 1 / 0
END;
~~~

**Answer:** the constant `1/0` can be evaluated by the optimizer at **plan time**; row-level `CASE` branch selection is not a guarantee that constant or aggregate expressions were never processed earlier. Never put always-failing calculations into a query expecting another branch to hide them.

## 17. Takeaways

`CASE` is a strong tool for **expressing branching rules and selecting values**. In simple row-level expressions, it usually avoids computing unselected branches. Never treat `CASE` as an **exception-catching mechanism** or an **execution-order contract** across all SQL expressions.

When the risk is division by zero, prefer `numerator / NULLIF(denominator, 0)`. When the risk sits in arguments to `SQRT`, `LN`, or casts, ensure **the argument passed to the function is valid** or use safe conversion functions supported by your DBMS. With aggregate functions, guard **expressions inside the aggregate** before using `CASE` to express result rules. For dirty text inputs, validate/normalize by type and value range rather than assuming `AND` or CTEs execute in the order you picture.

**The safest pattern places guards directly on the potentially failing operation while keeping the meaning of invalid data crystal clear.**
