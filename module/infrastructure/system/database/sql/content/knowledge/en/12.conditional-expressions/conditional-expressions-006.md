# Combining CASE, NULLIF, and COALESCE in SQL

In SQL queries, real-world data is rarely uniform: some orders have an unknown status, users leave emails blank, quantities equal `0`, discounts are not entered, or multiple sources provide the same piece of information. Handling all of these with a simple comparison expression can produce wrong or confusing results. SQL provides **`CASE`**, **`NULLIF`**, and **`COALESCE`** to branch conditionally, turn sentinel values into `NULL`, and pick an appropriate fallback value.

These three tools are often used **together**, yet each has a distinct responsibility:

| Tool | Core idea | Example |
| --- | --- | --- |
| `CASE` | Selects a result based on **conditions** | Paid order returns `'COMPLETED'`, cancelled order returns `'STOPPED'` |
| `NULLIF(a, b)` | Returns `NULL` when two expressions **are equal**; otherwise returns `a` | Converts a zero denominator to `NULL` |
| `COALESCE(a, b, ...)` | Returns **the first non-`NULL` expression** | Uses a secondary contact name if the primary one is missing |

Typical example:

~~~sql
COALESCE(NULLIF(btrim(email), ''), '(not provided)')
~~~

In PostgreSQL, `btrim` strips leading and trailing whitespace; `NULLIF` turns an empty trimmed string into `NULL`; and `COALESCE` picks a display label when no value remains. If you need to classify based on more complex conditions, you place that expression inside a `CASE`.

This lesson uses **PostgreSQL** for hands-on examples. `CASE`, `NULLIF`, and `COALESCE` are standard SQL building blocks, though details such as inferred data types, empty strings, and vendor-specific functions still require attention.

## 1. Foundation: NULL and three-valued logic

`NULL` means **missing or unknown value**. It is not equivalent to `0`, `FALSE`, `''`, or the literal string `'NULL'`:

~~~sql
SELECT
    NULL = NULL AS so_sanh_null,
    NULL = 0 AS so_sanh_so_khong,
    NULL IS NULL AS kiem_tra_null;
~~~

In SQL, the two `=` comparisons above produce the logical value **`UNKNOWN`** (often displayed as `NULL`), while `IS NULL` returns `TRUE`. That directly affects branching:

~~~sql
SELECT CASE
         WHEN NULL = NULL THEN 'EQUAL'
         ELSE 'NOT_TRUE_BRANCH'
       END AS ket_qua;
~~~

The result is `NOT_TRUE_BRANCH` because `CASE WHEN` only selects a branch whose condition evaluates to **`TRUE`**. Conditions evaluating to `FALSE` or `UNKNOWN` are skipped.

When checking for missing data:

~~~sql
SELECT CASE
         WHEN NULL IS NULL THEN 'NO_DATA_YET'
         ELSE 'PRESENT'
       END AS ket_qua;
~~~

The result is `NO_DATA_YET`. Keep this in mind before combining expressions, because both `NULLIF` and `COALESCE` depend on the special semantics of `NULL`.

## 2. Creating the practice table

We will use a small orders table containing intentional `NULL`s, empty strings, and zero quantities. The following runs in a **PostgreSQL** session; the `TEMP` table exists only for that connection session.

~~~sql
CREATE TEMP TABLE don_hang_case (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL,
    kenh_ban TEXT,
    trang_thai TEXT,
    so_luong INTEGER CHECK (so_luong >= 0),
    don_gia NUMERIC(12, 2) NOT NULL CHECK (don_gia >= 0),
    giam_gia NUMERIC(12, 2) CHECK (giam_gia >= 0),
    email TEXT,
    ngay_giao DATE
);

INSERT INTO don_hang_case
    (id, khach_hang_id, kenh_ban, trang_thai,
     so_luong, don_gia, giam_gia, email, ngay_giao)
VALUES
    (101, 1, 'WEB',      'DA_THANH_TOAN', 2, 100000, 10000,
     ' an@example.com ', DATE '2026-10-10'),
    (102, 1, 'APP',      'MOI',           1, 250000, NULL,
     '', NULL),
    (103, 2, NULL,       'DA_HUY',        0, 150000, 0,
     NULL, NULL),
    (104, 3, 'CUA_HANG', NULL,            NULL, 200000, NULL,
     'binh@example.com', DATE '2026-10-12'),
    (105, 4, 'WEB',      'DA_THANH_TOAN', 3, 120000, 20000,
     '   ', NULL),
    (106, 5, 'APP',      'DA_THANH_TOAN', 0, 50000, NULL,
     'chi@example.com', NULL),
    (107, 6, NULL,       'MOI',           4, 75000, 0,
     ' DUNG@EXAMPLE.COM  ', DATE '2026-10-15'),
    (108, 7, 'WEB',      'MOI',           2, 90000, NULL,
     NULL, NULL);
~~~

Notable cases:

| id | status | quantity | discount | email |
| ---: | --- | ---: | ---: | --- |
| 101 | `DA_THANH_TOAN` | 2 | 10,000 | Leading/trailing whitespace |
| 102 | `MOI` | 1 | `NULL` | `''` (empty string) |
| 103 | `DA_HUY` | 0 | 0 | `NULL` |
| 104 | `NULL` | `NULL` | `NULL` | Non-empty email |
| 105 | `DA_THANH_TOAN` | 3 | 20,000 | `'   '` (spaces only) |
| 106 | `DA_THANH_TOAN` | 0 | `NULL` | Non-empty email |
| 107 | `MOI` | 4 | 0 | Uppercase and whitespace |
| 108 | `MOI` | 2 | `NULL` | `NULL` |

The cases `so_luong = 0` and `so_luong IS NULL` are intentionally kept distinct: **0 is a known value; NULL is an unentered/unknown value**. Similarly, a `NULL` discount should be treated as `0` only if business rules truly define “no discount entered” as “zero discount”.

## 3. CASE: conditional branching expression

`CASE` is an **expression** that returns a value, not a procedural control-flow statement. It can appear in `SELECT`, `WHERE`, `ORDER BY`, aggregate expressions, `UPDATE SET`, and many other SQL contexts.

There are two main forms: **searched CASE** and **simple CASE**.

### 3.1. Searched CASE: each WHEN is a condition

~~~sql
CASE
    WHEN condition_1 THEN value_1
    WHEN condition_2 THEN value_2
    ELSE default_value
END
~~~

The DBMS chooses the result of the **first `WHEN` branch whose condition is `TRUE`**. If no branch matches, it takes `ELSE`. If `ELSE` is omitted, the default result of the `CASE` expression is `NULL`.

Example classifying by order price:

~~~sql
SELECT
    id,
    don_gia,
    CASE
        WHEN don_gia >= 200000 THEN 'HIGH'
        WHEN don_gia >= 100000 THEN 'MEDIUM'
        ELSE 'LOW'
    END AS nhom_gia
FROM don_hang_case
ORDER BY id;
~~~

Here, the `>= 200000` branch comes first, so a unit price of 250,000 is classified as `HIGH`, rather than `MEDIUM`. If you reverse the order:

~~~sql
CASE
    WHEN don_gia >= 100000 THEN 'MEDIUM'
    WHEN don_gia >= 200000 THEN 'HIGH'
    ELSE 'LOW'
END
~~~

the `HIGH` branch will never be selected for values of 200,000 or more, because `>= 100000` already matches first. **The order of `WHEN` clauses is part of the semantics**, especially when conditions overlap.

### 3.2. CASE and NULL

If a status has not been entered, you may want to classify it explicitly:

~~~sql
SELECT
    id,
    trang_thai,
    CASE
        WHEN trang_thai IS NULL THEN 'UNSPECIFIED'
        WHEN trang_thai = 'DA_THANH_TOAN' THEN 'COMPLETED'
        WHEN trang_thai = 'DA_HUY' THEN 'CLOSED_UNSUCCESSFUL'
        WHEN trang_thai = 'MOI' THEN 'IN_PROGRESS'
        ELSE 'OTHER_STATUS'
    END AS nhom_trang_thai
FROM don_hang_case
ORDER BY id;
~~~

Row 104 with `trang_thai = NULL` enters the `IS NULL` branch. If you omitted that branch, row 104 would fall into `ELSE`, lumping **an unknown value** together with **unexpected but known values** in `OTHER_STATUS`—which can hide information needed for operations.

### 3.3. Simple CASE: comparing one expression against multiple values

Second form:

~~~sql
CASE expression
    WHEN value_1 THEN result_1
    WHEN value_2 THEN result_2
    ELSE other_result
END
~~~

Example:

~~~sql
SELECT
    id,
    CASE trang_thai
        WHEN 'MOI' THEN 'Pending'
        WHEN 'DA_THANH_TOAN' THEN 'Paid'
        WHEN 'DA_HUY' THEN 'Cancelled'
        ELSE 'Other or unknown'
    END AS hien_thi
FROM don_hang_case
ORDER BY id;
~~~

`simple CASE` works well when matching **one expression** against several specific values. However, it does not mean `WHEN NULL` will match a `NULL` column:

~~~sql
-- Do NOT use this form to catch NULL cases:
CASE trang_thai
    WHEN NULL THEN 'NO_STATUS'
    ELSE 'OTHER'
END
~~~

Because ordinary equality comparison with `NULL` never returns `TRUE`, use **searched CASE** with `WHEN trang_thai IS NULL` whenever missing data needs dedicated handling.

### 3.4. CASE does not modify the table itself

~~~sql
SELECT
    id,
    CASE WHEN so_luong IS NULL THEN 'MISSING_QTY'
         ELSE 'HAS_QTY'
    END AS ket_qua_kiem_tra
FROM don_hang_case;
~~~

The `CASE` result here is **a computed column in the query output**. It does not update `so_luong`, does not add a physical column to the table, and does not replace a data constraint. To persist labels, design a real or generated column or run an explicit write statement.

## 4. NULLIF: converting a special value to NULL

Syntax:

~~~sql
NULLIF(expression_1, expression_2)
~~~

`NULLIF(a, b)` returns `NULL` when `a = b` evaluates to `TRUE`; otherwise it returns `a` (subject to the DBMS's type resolution rules).

You can think of it as equivalent to `CASE`:

~~~sql
CASE
    WHEN a = b THEN NULL
    ELSE a
END
~~~

This describes the **general semantics**, not a guarantee that the optimizer executes it via that exact structure or evaluates expressions with side effects the exact same number of times across all DBMSs.

### 4.1. Examples with numbers and strings

~~~sql
SELECT
    NULLIF(0, 0) AS a,
    NULLIF(5, 0) AS b,
    NULLIF('MOI', 'MOI') AS c,
    NULLIF('MOI', 'DA_HUY') AS d;
~~~

Logical results:

| Expression | Result |
| --- | --- |
| `NULLIF(0, 0)` | `NULL` |
| `NULLIF(5, 0)` | `5` |
| `NULLIF('MOI', 'MOI')` | `NULL` |
| `NULLIF('MOI', 'DA_HUY')` | `'MOI'` |

`NULLIF` is useful when a **sentinel value represents missing data** in a legacy system, such as an empty string or `'N/A'`. Still, the transformation is valid only if business rules confirm that sentinel truly means “absent”.

### 4.2. NULLIF combined with TRIM

In PostgreSQL, `''` is distinct from `NULL`. If an email consists only of spaces, `NULLIF(email, '')` **will not** catch it:

~~~sql
SELECT
    NULLIF('   ', '') AS untrimmed,
    NULLIF(btrim('   '), '') AS trimmed;
~~~

`untrimmed` is `'   '`; `trimmed` is `NULL`. The required order is:

~~~sql
NULLIF(btrim(email), '')
~~~

`btrim` turns whitespace-only strings into an empty string, and then `NULLIF` converts the empty string into `NULL`. If `email` was already `NULL`, the result remains `NULL`.

Applied to the sample table:

~~~sql
SELECT
    id,
    email AS email_goc,
    NULLIF(btrim(email), '') AS email_sau_lam_sach
FROM don_hang_case
ORDER BY id;
~~~

Rows 102 (empty string), 105 (three spaces), 103, and 108 (`NULL`) all yield `email_sau_lam_sach = NULL`. Row 101 yields `'an@example.com'` after stripping spaces; row 107 still has uppercase `DUNG@EXAMPLE.COM` because `LOWER` has not been called yet.

### 4.3. NULLIF is not a row filter

~~~sql
SELECT id, NULLIF(so_luong, 0) AS so_luong_khac_khong
FROM don_hang_case;
~~~

Rows with `so_luong = 0` still **appear in the result**, only with the expression returning `NULL`. If you want to exclude zero-quantity rows completely, use `WHERE so_luong <> 0` or an appropriate business filter. Also note that `WHERE so_luong <> 0` does not keep rows where `so_luong IS NULL`.

### 4.4. NULLIF does not fix source data

Reading `NULLIF(so_luong, 0)` does not turn zero quantities into `NULL` in the stored table. If you do not want `0` stored as a missing-data state, redesign input rules and constraints rather than patching every query to mask ambiguous data.

## 5. COALESCE: choosing the first non-NULL value

Syntax:

~~~sql
COALESCE(expression_1, expression_2, ...)
~~~

The result is **the first non-`NULL` value** in argument order. If all arguments are `NULL`, the result is `NULL`.

~~~sql
SELECT
    COALESCE(NULL, 'secondary_value', 'later_value') AS a,
    COALESCE('primary_value', 'secondary_value') AS b,
    COALESCE(NULL::text, NULL::text) AS c;
~~~

Results: `a = 'secondary_value'`, `b = 'primary_value'`, `c = NULL`. Casting `NULL::text` in the third example gives PostgreSQL an explicit expression type.

### 5.1. Argument order reflects source priority

Suppose you have a display name, a legal name, and a default label:

~~~sql
COALESCE(ten_hien_thi, ten_phap_ly, '(unnamed customer)')
~~~

This means: use the display name if available; otherwise use the legal name; only if both are missing use the default label. Swapping the first two arguments changes **the priority policy**, not merely performance.

### 5.2. COALESCE does not skip 0, FALSE, or empty strings

~~~sql
SELECT
    COALESCE(0, 99) AS num,
    COALESCE(FALSE, TRUE) AS flag,
    COALESCE('', 'fallback') AS text_val;
~~~

In PostgreSQL, the results are **`0`**, **`FALSE`**, and **`''`**, respectively. All three values are **non-`NULL`**. Therefore, if you want `COALESCE` to skip `0` or `''` as an “invalid/missing” marker, you must **normalize with `NULLIF` first**:

~~~sql
SELECT
    COALESCE(NULLIF(0, 0), 99) AS fallback_num,
    COALESCE(NULLIF('', ''), 'fallback') AS fallback_text;
~~~

The results are `99` and `'fallback'`. However, when `0` is a valid measurement (such as zero remaining stock), replacing it with 99 **corrupts data**; never use `NULLIF` without a clear business justification.

### 5.3. COALESCE in calculations

Suppose `giam_gia IS NULL` means no discount was applied and business rules define the default discount as 0:

~~~sql
SELECT
    id,
    so_luong,
    don_gia,
    giam_gia,
    so_luong * don_gia - COALESCE(giam_gia, 0) AS thanh_tien
FROM don_hang_case
ORDER BY id;
~~~

For row 101: `2 * 100000 - 10000 = 190000`. For row 102: `1 * 250000 - 0 = 250000`. For row 104: `so_luong IS NULL`, so both the multiplication and total amount are **`NULL`**, even though `giam_gia` was replaced by 0. That is often the **right signal**: without knowing quantity, you cannot compute an exact line total.

If you write:

~~~sql
COALESCE(so_luong, 0) * don_gia - COALESCE(giam_gia, 0)
~~~

row 104 evaluates to `0`, accidentally conflating “quantity not entered” with “actual quantity is zero”. Apply this substitution only when business rules confirm both cases are equivalent.

## 6. Combining CASE, NULLIF, and COALESCE

The three expressions can be nested to handle multi-step rules:

~~~text
Source value
    |
    v
Clean / normalize input
    |
    v
NULLIF: convert sentinel values to NULL (if a rule applies)
    |
    v
CASE: choose handling based on conditions
    |
    v
COALESCE: pick a fallback source or display label
~~~

This is a **conceptual organization**, not a mandatory order in every SQL expression. Sometimes `COALESCE` sits inside a `CASE` branch; other times `CASE` sits inside `COALESCE`. First answer: **which values count as “missing”, what condition classifies them, and is a fallback allowed to replace them?**

### 6.1. Email: normalizing and classifying missing data

Illustrative requirements:

1. Trim leading/trailing ordinary spaces;
2. Treat an empty string after trimming as unentered;
3. When an email exists, produce a lowercase version for matching;
4. For display, show `'(not provided)'` when missing.

~~~sql
SELECT
    id,
    email,
    NULLIF(lower(btrim(email)), '') AS email_khoa_so_khop,
    COALESCE(
        NULLIF(lower(btrim(email)), ''),
        '(not provided)'
    ) AS email_hien_thi
FROM don_hang_case
ORDER BY id;
~~~

Sample results:

| id | email_khoa_so_khop | email_hien_thi |
| ---: | --- | --- |
| 101 | `an@example.com` | `an@example.com` |
| 102 | `NULL` | `(not provided)` |
| 103 | `NULL` | `(not provided)` |
| 105 | `NULL` | `(not provided)` |
| 107 | `dung@example.com` | `dung@example.com` |

This is only an **illustrative normalization policy**. Real email rules may treat the local-part differently from the domain; do not arbitrarily strip dots or `+` suffixes, or assume two accounts are identical just because normalized text keys match. The display value `'(not provided)'` must never be stored as a real email or unique key.

You can also add `CASE` to distinguish **missing data** from **likely malformed data**:

~~~sql
WITH email_chuan AS (
    SELECT
        id,
        NULLIF(lower(btrim(email)), '') AS email_key
    FROM don_hang_case
)
SELECT
    id,
    email_key,
    CASE
        WHEN email_key IS NULL THEN 'NO_EMAIL'
        WHEN email_key LIKE '%@%' THEN 'NEEDS_VERIFICATION'
        ELSE 'CHECK_FORMAT'
    END AS ket_qua
FROM email_chuan
ORDER BY id;
~~~

`LIKE '%@%'` is only a **very basic check for the `@` character**, not full email validation. The `NEEDS_VERIFICATION` label reminds you that even an email-looking string still needs a proper verification workflow.

### 6.2. Quantity: distinguishing NULL, 0, and positive numbers

Suppose the application needs a display label:

~~~sql
SELECT
    id,
    so_luong,
    CASE
        WHEN so_luong IS NULL THEN 'NOT_ENTERED'
        WHEN so_luong = 0 THEN 'ZERO'
        WHEN so_luong > 0 THEN 'HAS_QUANTITY'
        ELSE 'INVALID_VALUE'
    END AS nhom_so_luong
FROM don_hang_case
ORDER BY id;
~~~

On the sample data, row 104 is `NOT_ENTERED`, rows 103 and 106 are `ZERO`, and the rest have positive quantities. The final branch cannot occur right now because of `CHECK (so_luong >= 0)`, yet it documents the policy for invalid data if the schema ever changes.

To produce a **denominator value for ratio calculations** that skips zero quantities:

~~~sql
SELECT
    id,
    so_luong,
    NULLIF(so_luong, 0) AS so_luong_lam_mau_so
FROM don_hang_case
ORDER BY id;
~~~

`NULLIF` turns `0` into `NULL` in the **calculation expression**, without losing the ability to distinguish causes in the original column. When you need to report “not entered” separately from “zero”, use `CASE` to build labels as above rather than relying solely on `NULLIF`.

### 6.3. Safe division by zero with NULLIF

Suppose you need to compute the **average price per unit**:

~~~sql
SELECT
    id,
    so_luong,
    (
        so_luong * don_gia - COALESCE(giam_gia, 0)
    ) / NULLIF(so_luong, 0) AS gia_binh_quan_moi_don_vi
FROM don_hang_case
ORDER BY id;
~~~

Cases:

| id | so_luong | Expression result |
| ---: | ---: | --- |
| 101 | 2 | `95000.00` from `(200000 - 10000) / 2` |
| 102 | 1 | `250000.00` |
| 103 | 0 | `NULL` because `NULLIF` turned denominator into `NULL` |
| 104 | `NULL` | `NULL` because quantity is unknown |
| 105 | 3 | Approximately `113333.33` if rounded to two decimals |
| 106 | 0 | `NULL` avoiding division by zero |

This is **safe division protecting against a zero denominator**. When `NULLIF(so_luong, 0)` returns `NULL`, the division yields `NULL` instead of a division-by-zero error in PostgreSQL. The sample expression evaluates as `NUMERIC` because `don_gia` is `NUMERIC`, avoiding integer-division truncation seen in some other calculations.

If you need to display exactly two decimal places, you can use:

~~~sql
SELECT
    id,
    ROUND(
        (so_luong * don_gia - COALESCE(giam_gia, 0))
        / NULLIF(so_luong, 0),
        2
    ) AS gia_binh_quan
FROM don_hang_case
ORDER BY id;
~~~

**Should a `NULL` result be replaced with 0?** Only if business rules dictate that “average price cannot be computed” should be shown as 0. In financial reports and zero-denominator division, `0` can mislead readers into thinking an actual zero average was computed. A clearer pattern uses `CASE` to separate the reason:

~~~sql
SELECT
    id,
    CASE
        WHEN so_luong IS NULL THEN 'MISSING_QUANTITY'
        WHEN so_luong = 0 THEN 'CANNOT_DIVIDE_BY_ZERO'
        ELSE 'COMPUTED'
    END AS trang_thai_tinh,
    ROUND(
        (so_luong * don_gia - COALESCE(giam_gia, 0))
        / NULLIF(so_luong, 0),
        2
    ) AS gia_binh_quan
FROM don_hang_case
ORDER BY id;
~~~

Here `CASE` states the **reason** while `NULLIF` protects the denominator.

### 6.4. CASE nesting COALESCE: prioritizing non-empty status values

Example report needing a status display column:

~~~sql
SELECT
    id,
    CASE
        WHEN trang_thai = 'DA_THANH_TOAN'
            THEN 'Paid'
        WHEN trang_thai = 'DA_HUY'
            THEN 'Cancelled'
        WHEN trang_thai = 'MOI'
            THEN 'Pending'
        ELSE COALESCE(
            NULLIF(btrim(trang_thai), ''),
            'Unspecified'
        )
    END AS trang_thai_hien_thi
FROM don_hang_case
ORDER BY id;
~~~

Standard statuses map to readable labels. `ELSE` keeps any other entered status (trimmed) if present, falling back to `'Unspecified'` when the status is `NULL` or blank after trimming. Here **`CASE` governs the business rules**, while `NULLIF` and `COALESCE` handle the fallback case.

## 7. Using CASE in statistics and aggregations

`CASE` is especially helpful when computing multiple metrics from **the same set of rows**. You can place conditions inside `SUM`, `COUNT`, `AVG`, or other aggregate expressions.

### 7.1. Counting orders by status

~~~sql
SELECT
    COUNT(*) AS tong_so_don,
    SUM(CASE WHEN trang_thai = 'MOI' THEN 1 ELSE 0 END) AS so_don_moi,
    SUM(CASE WHEN trang_thai = 'DA_THANH_TOAN' THEN 1 ELSE 0 END)
        AS so_don_da_thanh_toan,
    SUM(CASE WHEN trang_thai = 'DA_HUY' THEN 1 ELSE 0 END) AS so_don_huy,
    SUM(CASE WHEN trang_thai IS NULL THEN 1 ELSE 0 END)
        AS so_don_chua_ro
FROM don_hang_case;
~~~

With the eight sample rows:

| tong_so_don | so_don_moi | so_don_da_thanh_toan | so_don_huy | so_don_chua_ro |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 3 | 3 | 1 | 1 |

In `SUM(CASE ... THEN 1 ELSE 0 END)`, each row contributes **1 if the condition is true, 0 otherwise**. Thanks to `ELSE 0`, every row contributes a defined number to the metric, even when status is `NULL`.

PostgreSQL also offers aggregate `FILTER`:

~~~sql
SELECT
    COUNT(*) AS tong_so_don,
    COUNT(*) FILTER (WHERE trang_thai = 'MOI') AS so_don_moi,
    COUNT(*) FILTER (WHERE trang_thai = 'DA_THANH_TOAN')
        AS so_don_da_thanh_toan
FROM don_hang_case;
~~~

`FILTER (WHERE ...)` states the condition directly on the aggregate function, though support varies across DBMSs; the `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` pattern is widespread across multi-engine SQL.

### 7.2. COUNT(CASE ...) vs. SUM(CASE ...)

~~~sql
SELECT
    COUNT(CASE WHEN trang_thai = 'MOI' THEN 1 END) AS dem_don_moi,
    SUM(CASE WHEN trang_thai = 'MOI' THEN 1 ELSE 0 END)
        AS cong_don_moi
FROM don_hang_case;
~~~

Both return `3` on the sample data:

- `COUNT(expr)` counts only **non-`NULL`** results. When `CASE` omits `ELSE`, unmatched rows return `NULL` and are skipped.
- `SUM(CASE ... ELSE 0 END)` adds up the 1s and 0s.

**Trap:**

~~~sql
COUNT(CASE WHEN trang_thai = 'MOI' THEN 1 ELSE 0 END)
~~~

counts **all eight rows** because both 1 and 0 are **non-`NULL`**. To count conditionally with `COUNT`, let unmatched rows return `NULL`; to use `ELSE 0`, use `SUM`.

### 7.3. SUM with NULL and empty result sets

Example summing only paid order amounts:

~~~sql
SELECT
    SUM(
        CASE
            WHEN trang_thai = 'DA_THANH_TOAN'
                THEN so_luong * don_gia - COALESCE(giam_gia, 0)
            ELSE 0
        END
    ) AS doanh_thu_da_thanh_toan
FROM don_hang_case;
~~~

On the sample data, the total is **530,000**:

- Order 101: `2 * 100000 - 10000 = 190000`;
- Order 105: `3 * 120000 - 20000 = 340000`;
- Order 106: `0 * 50000 - 0 = 0`.

This is an **illustrative** calculation assuming order-level discounts apply to the line total. In real systems, paid amounts and revenue depend on refunds, taxes, fees, revenue recognition, and status history; never infer accounting rules from column names alone.

If **`WHERE` leaves zero rows**, `SUM(...)` in PostgreSQL normally returns `NULL`, not 0:

~~~sql
SELECT
    SUM(tong) AS tong_goc,
    COALESCE(SUM(tong), 0) AS tong_hien_thi
FROM (
    SELECT so_luong * don_gia AS tong
    FROM don_hang_case
    WHERE trang_thai = 'NON_EXISTENT_STATUS'
) AS x;
~~~

`tong_goc = NULL`, `tong_hien_thi = 0`. Replacing `NULL` with 0 can make sense for **a zero-record revenue sum**, but not necessarily for `AVG` when there is no data, because “no observations” is different from “an average of 0”.

### 7.4. Classifying into groups then GROUP BY

Example grouping orders by status category:

~~~sql
WITH don_da_phan_loai AS (
    SELECT
        id,
        CASE
            WHEN trang_thai IS NULL THEN 'UNKNOWN'
            WHEN trang_thai = 'DA_THANH_TOAN' THEN 'COMPLETED'
            WHEN trang_thai = 'DA_HUY' THEN 'CLOSED'
            ELSE 'IN_PROGRESS'
        END AS nhom
    FROM don_hang_case
)
SELECT
    nhom,
    COUNT(*) AS so_don
FROM don_da_phan_loai
GROUP BY nhom
ORDER BY nhom;
~~~

A CTE defines the `CASE` formula **once**, then aggregates by the resulting group label. Still, classification rules must be clear: `ELSE 'IN_PROGRESS'` would absorb unexpected non-null status strings if the table lacks a status constraint. To catch anomalous statuses, add an explicit `ELSE 'OTHER'` branch as needed.

## 8. Branching in WHERE, ORDER BY, and JOIN

`CASE`, `NULLIF`, and `COALESCE` are not limited to the `SELECT` list.

### 8.1. WHERE: filtering missing data after normalization

To find orders **without a meaningful email** (including `NULL`, empty strings, and whitespace-only strings):

~~~sql
SELECT id, email
FROM don_hang_case
WHERE NULLIF(btrim(email), '') IS NULL
ORDER BY id;
~~~

Result: IDs **102, 103, 105, 108**. In PostgreSQL, `btrim(NULL)` is `NULL`; `NULLIF('', '')` is `NULL`. Thus a single `IS NULL` check covers all three forms of missing data under the chosen rule.

If you only wrote:

~~~sql
WHERE email IS NULL
~~~

it would **miss** rows 102 (`''`) and 105 (`'   '`). That difference is why normalizing source data or defining clear input contracts matters.

### 8.2. ORDER BY: business-defined status priority

Alphabetical ordering does not necessarily match processing workflow order. To order `MOI` first, `DA_THANH_TOAN` next, and `DA_HUY` last:

~~~sql
SELECT id, trang_thai
FROM don_hang_case
ORDER BY
    CASE
        WHEN trang_thai = 'MOI' THEN 1
        WHEN trang_thai = 'DA_THANH_TOAN' THEN 2
        WHEN trang_thai = 'DA_HUY' THEN 3
        ELSE 4
    END,
    id;
~~~

`CASE` creates a temporary **numeric sort key**. `id` serves as a tie-breaker so row order within each group remains deterministic without overwriting stored status values.

### 8.3. JOIN: fallback values require explicit rules

Suppose a sales-channel configuration table is declared:

~~~sql
CREATE TEMP TABLE kenh_ban_mau (
    ma_kenh TEXT PRIMARY KEY,
    ten_hien_thi TEXT
);

INSERT INTO kenh_ban_mau (ma_kenh, ten_hien_thi)
VALUES
    ('WEB', 'Website'),
    ('APP', 'App'),
    ('CUA_HANG', NULL);
~~~

To display the channel label—preferring the configured name, falling back to the channel code if the name is blank, and using a default label if the order has no code:

~~~sql
SELECT
    d.id,
    COALESCE(
        NULLIF(btrim(k.ten_hien_thi), ''),
        NULLIF(btrim(d.kenh_ban), ''),
        '(unknown channel)'
    ) AS kenh_hien_thi
FROM don_hang_case AS d
LEFT JOIN kenh_ban_mau AS k
    ON k.ma_kenh = d.kenh_ban
ORDER BY d.id;
~~~

`WEB` shows `Website`; `APP` shows `App`; `CUA_HANG` falls back to `CUA_HANG` because its configured name is `NULL`; rows without a channel show `(unknown channel)`.

**Note:** `COALESCE` is a **value-source selection** policy, not a replacement for `ON` join predicates or join integrity. Forcing distinct codes together via `COALESCE` or default values inside a join condition can accidentally link unrelated records.

## 9. Data types, casting, and evaluation order

All three expressions are concise, yet easy to break when incompatible types are mixed.

### 9.1. CASE branches must have reconcilable types

~~~sql
SELECT
    CASE
        WHEN TRUE THEN 10
        ELSE 20
    END AS gia_tri_so;
~~~

Both outputs are numbers. By contrast:

~~~sql
-- Do not mix numbers with text labels unintentionally:
-- CASE WHEN so_luong IS NULL THEN 'NOT_SET' ELSE so_luong END
~~~

can fail when PostgreSQL looks for a common type between `'NOT_SET'` and `INTEGER`. If text display is needed, cast **the numeric branch** to text as well:

~~~sql
SELECT
    id,
    CASE
        WHEN so_luong IS NULL THEN 'NOT_SET'
        ELSE so_luong::text
    END AS so_luong_hien_thi
FROM don_hang_case
ORDER BY id;
~~~

Conversely, if the result is used for calculations, keep it numeric and put missing-data status in a separate label column.

`COALESCE` likewise requires arguments that unify into a compatible result type:

~~~sql
SELECT COALESCE(so_luong, 0) AS so_luong_de_tinh
FROM don_hang_case;
~~~

In PostgreSQL, `COALESCE(so_luong, 'unknown')` is invalid when `so_luong` is an integer without explicit casting, because text cannot be interpreted as an integer. Producing a display label is a separate concern from numeric computation.

### 9.2. NULLIF uses comparison operators with type rules

`NULLIF(a,b)` requires a valid `a = b` comparison. With differing types, the DBMS may apply implicit conversion or reject the expression. Its return type follows type/operator resolution rules—do not assume every `NULLIF(a,b)` always keeps `a`'s exact type in every combination.

A safe habit is passing **two arguments of the same or clearly compatible types**, such as `NULLIF(so_luong, 0)` when `so_luong` is `INTEGER`, or `NULLIF(btrim(email), '')` for text.

### 9.3. Do not rely absolutely on short-circuiting to prevent every error

**Semantically**, `CASE` picks the first matching branch and `COALESCE` picks the first non-`NULL` argument. PostgreSQL generally evaluates only needed branches at execution time. However, **the query planner may pre-evaluate constant expressions or perform optimizations**, so do not treat it as an ironclad guarantee that errors in unselected branches are always suppressed.

For instance, an invalid constant expression like `1 / 0` can be caught by PostgreSQL at plan time even inside a `CASE` branch that appears unreachable.

For row-level division:

~~~sql
numerator / NULLIF(denominator, 0)
~~~

is clearer and more reliable than depending solely on evaluation order across separate `WHERE` predicates. For fallible input casts, use DBMS-supported validation and safe conversion mechanisms rather than assuming the left side of `AND` always executes first.

### 9.4. Recognize when a fallback value masks bad data

`COALESCE(giam_gia, 0)` is reasonable **if `NULL` means no discount applied**. However:

~~~sql
COALESCE(so_luong, 0)
~~~

can be wrong if `NULL` means “quantity not yet entered”. Supplying a substitute number so SQL avoids returning `NULL` **does not mean the result is business-accurate**. Surface missing states, apply `NOT NULL` where appropriate, or clean data at ingestion to minimize guessing later.

## 10. Performance and clarity

Adding `CASE`, `NULLIF`, or `COALESCE` may lengthen a query, yet **there is no blanket rule that using functions is always slow**. Cost depends on row count, data types, expression complexity, indexes, collation, and the execution plan.

### 10.1. Wrapping columns in functions can affect index usage

~~~sql
SELECT id
FROM don_hang_case
WHERE COALESCE(so_luong, 0) > 2;
~~~

If you only want rows where `so_luong > 2`, a cleaner predicate is:

~~~sql
SELECT id
FROM don_hang_case
WHERE so_luong > 2;
~~~

Both expressions match the exact same rows under ordinary numeric comparison: `NULL` is excluded in both. A direct predicate on the column is generally easier to match against a standard B-tree index, though the optimizer makes the final call. Do not add `COALESCE` to every `WHERE` clause just to avoid `NULL` if it adds nothing to the intended filter.

For normalized email lookups:

~~~sql
WHERE lower(btrim(email)) = 'an@example.com'
~~~

a plain index on `email` may not apply. PostgreSQL supports **expression indexes** if this query runs frequently on large tables, though expression indexes require naming conventions, write-maintenance considerations, and alignment with agreed collation/normalization rules.

### 10.2. Use CTEs/subqueries to avoid repeating formulas

When a normalization step is referenced multiple times:

~~~sql
WITH du_lieu_chuan AS (
    SELECT
        id,
        NULLIF(lower(btrim(email)), '') AS email_key,
        so_luong,
        don_gia,
        COALESCE(giam_gia, 0) AS muc_giam_gia
    FROM don_hang_case
)
SELECT
    id,
    email_key,
    CASE
        WHEN email_key IS NULL THEN 'NO_EMAIL'
        ELSE 'HAS_EMAIL'
    END AS tinh_trang_email,
    so_luong * don_gia - muc_giam_gia AS thanh_tien
FROM du_lieu_chuan
ORDER BY id;
~~~

CTEs **name transformation steps** and avoid copying identical expressions repeatedly. A CTE does not automatically guarantee single physical evaluation, because the DBMS may inline or rewrite it depending on version and context. Its main value is helping readers follow structure and business rules clearly.

### 10.3. Inspect execution plans when needed

In PostgreSQL:

~~~sql
EXPLAIN
SELECT id
FROM don_hang_case
WHERE NULLIF(btrim(email), '') IS NULL;
~~~

`EXPLAIN` shows the estimated plan, though an eight-row temp table does not represent production performance. When tuning real workloads, test with representative data and indexes and compare plans against expectations. `EXPLAIN ANALYZE` actually executes the query to measure timing; use it only in appropriate environments and moments.

## 11. Differences and equivalents across DBMSs

`CASE`, `NULLIF`, and `COALESCE` exist across modern DBMSs, though several engines offer proprietary shorthand or have distinct behavior:

| Purpose | PostgreSQL | MySQL | SQL Server | Oracle Database |
| --- | --- | --- | --- | --- |
| Conditional branching | `CASE WHEN ... THEN ... END` | `CASE`; also has `IF()` | `CASE`; also has `IIF()` | `CASE`; also has `DECODE()` with its own rules |
| Turn matching value into NULL | `NULLIF(a,b)` | `NULLIF(a,b)` | `NULLIF(a,b)` | `NULLIF(a,b)` |
| First non-NULL value | `COALESCE(a,b,...)` | `COALESCE`, `IFNULL(a,b)` | `COALESCE`, `ISNULL(a,b)` | `COALESCE`, `NVL(a,b)` |
| Trim boundary spaces | `btrim(s)`, `TRIM(s)` | `TRIM(s)` | `TRIM(s)` on supported versions | `TRIM(s)` |
| Empty string vs. NULL | `''` differs from `NULL` | `''` normally differs from `NULL` | `''` differs from `NULL` | Empty strings in common string types are usually treated as `NULL` |

### 11.1. SQL Server: ISNULL is not identical to COALESCE

In SQL Server, `ISNULL(expr, replacement)` is a proprietary **two-argument** function. `COALESCE(expr1, expr2, ...)` accepts multiple arguments and follows `CASE`-like type resolution rules. `ISNULL` has different **return type, length, and nullability metadata** rules than `COALESCE`. Swapping one for the other simply because they match on sample rows can trigger unexpected casts or string truncation elsewhere.

In SQL Server, `COALESCE` is evaluated as a rewritten `CASE` expression, meaning argument expressions can be evaluated more than once in certain contexts—especially subqueries or non-deterministic expressions. For subquery-dependent logic, check isolation levels, query decomposition, or alternative patterns.

### 11.2. Oracle: empty strings and NVL/DECODE

Oracle commonly treats empty character strings `''` as `NULL`; thus:

~~~sql
COALESCE(NULLIF(TRIM(email), ''), 'NOT_PROVIDED')
~~~

must be understood under Oracle's semantics rather than assuming `TRIM('')` produces a distinct empty string like PostgreSQL. The high-level goal—“display a label when email has no content”—may be similar, yet intermediate steps and string constraints can behave differently.

`NVL(a,b)` is traditional in Oracle for two values, while `COALESCE` fits multi-source fallbacks. `DECODE` uses special comparison rules—including `NULL` matching—so never replace it mechanically with **simple `CASE` using `WHEN NULL`**. For explicit three-valued logic and portability, prefer `CASE WHEN ... IS NULL`.

### 11.3. MySQL: IFNULL/IF and type coercion

MySQL provides `IFNULL(a,b)` and `IF(condition, true_result, false_result)` as concise shortcuts. Nevertheless, `COALESCE` and `CASE` are more portable across DBMSs. MySQL's automatic type conversion and string comparison behavior can differ from PostgreSQL; when working with currency, date/time, and Unicode strings, verify types and collations explicitly.

### 11.4. PostgreSQL: a few additional capabilities

PostgreSQL supports:

- `NULLIF(a,b)` and `COALESCE(...)` directly;
- `CASE` in nearly any valid expression position;
- `IS DISTINCT FROM` / `IS NOT DISTINCT FROM` for **null-safe** comparisons when needed;
- `FILTER (WHERE ...)` on supporting aggregate functions;
- Type casts `::text`, `::numeric`, and text helpers like `btrim`, `regexp_replace`.

Example comparing two missing values explicitly:

~~~sql
SELECT
    NULL IS NOT DISTINCT FROM NULL AS cung_thieu,
    NULL IS DISTINCT FROM 0 AS null_khac_so_khong;
~~~

Both expressions return `TRUE`. This is a **null-safe comparison**, different from `COALESCE` substituting a fake sentinel value for `NULL`. When checking if two columns hold the same value or are both missing without losing information, this is often cleaner than mapping both to `-1`.

## 12. Common misconceptions and right approaches

| Common misconception | Why it is wrong | Proper approach |
| --- | --- | --- |
| “`CASE WHEN x = NULL` catches missing values.” | Comparing `=` with `NULL` yields `UNKNOWN`. | Use `WHEN x IS NULL`. |
| “Simple `CASE x WHEN NULL` catches `NULL`.” | Simple CASE relies on standard equality comparison. | Use searched CASE with `IS NULL`. |
| “`WHEN` order does not matter.” | The first true branch wins; later branches can be shadowed. | Put higher-priority/specific conditions first. |
| “`NULLIF(x,0)` deletes rows where x = 0.” | It only returns `NULL` for the expression, without filtering rows. | Use `WHERE` to filter, `NULLIF` to transform values. |
| “`COALESCE(0,99)` returns 99.” | `0` is non-`NULL`. | Only use `NULLIF(0,0)` when 0 genuinely means unusable/missing. |
| “`COALESCE('', 'other')` skips empty strings.” | PostgreSQL distinguishes empty strings from `NULL`. | `COALESCE(NULLIF(btrim(s),''),'other')`. |
| “Replacing every `NULL` with 0 makes data cleaner.” | Can erase the distinction between unknown and an actual zero. | Define per-column policies explicitly. |
| “`SUM` over zero rows always equals 0.” | `SUM` over an empty set returns `NULL` in PostgreSQL. | `COALESCE(SUM(...),0)` when empty sums should display as 0. |
| “`COUNT(CASE ... ELSE 0 END)` counts only matching rows.” | COUNT counts 0 too because it is non-`NULL`. | `COUNT(CASE WHEN ... THEN 1 END)` or `SUM(CASE ... ELSE 0 END)`. |
| “`CASE`/COALESCE always prevents errors in unselected branches.” | Optimizations and expression evaluation occur across different stages. | Write safe expressions; do not depend unconditionally on physical order. |
| “`COALESCE` always produces the exact same type across DBMSs.” | Type inference, collation, and nullability metadata differ. | Verify types and cast explicitly when needed. |
| “`NULLIF` and `COALESCE` can replace `NOT NULL`.” | They only transform expression outputs when queries run. | Use constraints to protect stored data. |

## 13. Practice exercises with solutions

The exercises below use `don_hang_case` from section 2. Predict outputs first, then compare against the solutions. When asked to display or compute values, distinguish **actual stored values** from **display labels**.

### Exercise 1: Simple CASE and NULL

~~~sql
SELECT
    id,
    CASE trang_thai
        WHEN 'MOI' THEN 'Pending'
        WHEN NULL THEN 'Missing'
        ELSE 'Other'
    END AS hien_thi
FROM don_hang_case
WHERE id = 104;
~~~

**Question:** What label does row 104 return?

**Solution:** `'Other'`, not `'Missing'`, because `WHEN NULL` does not match `NULL` in simple CASE. Fix with:

~~~sql
SELECT
    id,
    CASE
        WHEN trang_thai IS NULL THEN 'Missing'
        WHEN trang_thai = 'MOI' THEN 'Pending'
        ELSE 'Other'
    END AS hien_thi
FROM don_hang_case
WHERE id = 104;
~~~

### Exercise 2: Does COALESCE skip 0?

~~~sql
SELECT
    COALESCE(0, 5) AS a,
    COALESCE(NULLIF(0, 0), 5) AS b;
~~~

**Solution:** `a = 0`, `b = 5`. The first treats 0 as a valid non-null value; the second explicitly turns 0 into `NULL` before picking a fallback.

### Exercise 3: Whitespace-only strings

~~~sql
SELECT
    COALESCE(email, '(not set)') AS a,
    COALESCE(NULLIF(btrim(email), ''), '(not set)') AS b
FROM don_hang_case
WHERE id = 105;
~~~

**Solution:** `a` is the string with **three spaces**, not the fallback label; `b = '(not set)'` because `btrim` yields an empty string and `NULLIF` converts it to `NULL`.

### Exercise 4: Computing unit price

Compute each order's average price as `(so_luong * don_gia - giam_gia) / so_luong`, without failing when `so_luong = 0`. If `giam_gia IS NULL`, treat discount as zero. Write the expression.

**One solution:**

~~~sql
SELECT
    id,
    ROUND(
        (so_luong * don_gia - COALESCE(giam_gia, 0))
        / NULLIF(so_luong, 0),
        2
    ) AS gia_binh_quan
FROM don_hang_case
ORDER BY id;
~~~

For IDs 103 and 106 (`so_luong = 0`), the result is `NULL` instead of dividing by zero. For ID 104 (`so_luong = NULL`), the result is also `NULL`, though **for a different reason**; if the UI must show an exact explanation, add a status column with `CASE`.

### Exercise 5: Counting paid orders

Given:

~~~sql
SELECT
    COUNT(CASE WHEN trang_thai = 'DA_THANH_TOAN' THEN 1 ELSE 0 END)
        AS dem_a,
    COUNT(CASE WHEN trang_thai = 'DA_THANH_TOAN' THEN 1 END)
        AS dem_b,
    SUM(CASE WHEN trang_thai = 'DA_THANH_TOAN' THEN 1 ELSE 0 END)
        AS dem_c
FROM don_hang_case;
~~~

**Solution:** `dem_a = 8`, `dem_b = 3`, `dem_c = 3`. For `COUNT`, `0` is still a non-`NULL` value; `SUM` actually sums the `1`/`0` indicators.

### Exercise 6: Multi-level fallback values

Suppose a customer table has three columns: `ten_uu_tien`, `ten_phap_ly`, `ma_khach`. Display the first non-empty value after trimming spaces; if all three are missing, display `'(unknown)'`.

**One PostgreSQL solution:**

~~~sql
SELECT
    COALESCE(
        NULLIF(btrim(ten_uu_tien), ''),
        NULLIF(btrim(ten_phap_ly), ''),
        NULLIF(btrim(ma_khach), ''),
        '(unknown)'
    ) AS ten_hien_thi
FROM bang_khach_hang;
~~~

`bang_khach_hang` is a **hypothetical** table name used solely to illustrate the expression, not created in the sample dataset. Running it verbatim requires a table with those three columns. Argument order encodes business priority; putting `'(unknown)'` first would make every row return that label.

### Exercise 7: Branching on quantity status

Return `'NOT_ENTERED'` when `so_luong IS NULL`, `'OUT_OF_STOCK'` when 0, and `'IN_STOCK'` otherwise.

**Solution:**

~~~sql
SELECT
    id,
    CASE
        WHEN so_luong IS NULL THEN 'NOT_ENTERED'
        WHEN so_luong = 0 THEN 'OUT_OF_STOCK'
        ELSE 'IN_STOCK'
    END AS trang_thai_so_luong
FROM don_hang_case
ORDER BY id;
~~~

These are illustrative quantity labels; in real sales systems, “out of stock” usually relates to **product inventory**, not directly to quantity on an order line. When applying in production, pick columns matching actual business rules.

### Exercise 8: Sorting statuses by priority

Show `MOI` first, `DA_THANH_TOAN` next, `DA_HUY` after that, unknown/`NULL` last, then sort by ID. Write the `ORDER BY`.

**Solution:**

~~~sql
SELECT id, trang_thai
FROM don_hang_case
ORDER BY
    CASE
        WHEN trang_thai = 'MOI' THEN 1
        WHEN trang_thai = 'DA_THANH_TOAN' THEN 2
        WHEN trang_thai = 'DA_HUY' THEN 3
        ELSE 4
    END,
    id;
~~~

`CASE` builds a temporary priority sort key without altering stored status values in the table.

### Exercise 9: No data for AVG

~~~sql
SELECT
    AVG(don_gia) AS gia_trung_binh,
    COALESCE(AVG(don_gia), 0) AS gia_trung_binh_hien_thi
FROM don_hang_case
WHERE trang_thai = 'NON_EXISTENT';
~~~

**Solution:** `gia_trung_binh` is `NULL`, while the `COALESCE` column displays `0`. However, displaying 0 can mislead readers into thinking the actual average of the data is 0; in statistical reports, displaying “insufficient data” is often better.

### Exercise 10: Combining all three expressions

Requirement: from `email`, strip boundary spaces, turn empty strings into `NULL`; if missing return `'NEEDS_UPDATE'`, if ending with `@example.com` return `'SAMPLE_DOMAIN'`, otherwise `'OTHER_DOMAIN'`. Write the query using `CASE`, `NULLIF`, and `COALESCE`.

**One solution:**

~~~sql
WITH chuan_hoa AS (
    SELECT
        id,
        NULLIF(lower(btrim(email)), '') AS email_key
    FROM don_hang_case
)
SELECT
    id,
    CASE
        WHEN COALESCE(email_key, '') = '' THEN 'NEEDS_UPDATE'
        WHEN email_key LIKE '%@example.com' THEN 'SAMPLE_DOMAIN'
        ELSE 'OTHER_DOMAIN'
    END AS nhom_email
FROM chuan_hoa
ORDER BY id;
~~~

`NULLIF` normalizes the input, `COALESCE` lets the first branch test for missingness under the illustrative policy, and `CASE` classifies. You could write the first branch more concisely as `WHEN email_key IS NULL`, which is also correct and usually clearer; this exercise uses all three expressions intentionally to show how they combine.

The `LIKE '%@example.com'` predicate is a very simple **string suffix check**; it does not prove an email is valid or belongs to the user.

## 14. Guide to choosing the right expression

| Requirement | Typical expression | Things to watch |
| --- | --- | --- |
| Branching across multiple conditions | `CASE WHEN ... THEN ... ELSE ... END` | Branch order, `UNKNOWN`, result type |
| Matching one value against specific values | `CASE x WHEN ... THEN ... END` | Never use `WHEN NULL` to catch `NULL` |
| Supplying a fallback when a column is missing | `COALESCE(col, fallback_val)` | Does not skip 0, FALSE, or empty strings |
| Prioritizing source A, then B, then C | `COALESCE(A, B, C)` | Argument order is a business rule |
| Converting a sentinel into NULL | `NULLIF(col, sentinel)` | Does the sentinel truly mean missing? |
| Treating whitespace-only strings as missing | `NULLIF(btrim(col), '')` | Which characters `btrim` removes |
| Displaying a label when a string is missing | `COALESCE(NULLIF(btrim(col), ''), label)` | Never store display labels as raw source values |
| Preventing division by zero | `numerator / NULLIF(denominator, 0)` | A `NULL` result may need a separate reason column |
| Counting rows meeting a condition | `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` | `COUNT(... ELSE 0)` counts zeros too |
| Turning a `NULL` sum into 0 for display | `COALESCE(SUM(expr), 0)` | `NULL` should not always become 0 |
| Sorting by business priority | `ORDER BY CASE WHEN ... THEN n ... END` | Add a tie-breaker for stable ordering |
| Distinguishing bad data from missing data | `CASE` for labels and separate value expressions | Avoid masking errors with fake values |

**Conclusion:** `CASE` answers **“under this condition, which result should be chosen?”**; `NULLIF` answers **“should this special value be treated as missing?”**; and `COALESCE` answers **“when missing, which fallback source takes priority?”**. When combining all three in SQL, maintain a clear boundary between **real values, unknown values, calculation rules, and display labels**. A short expression can prevent division by zero or clean up empty strings, yet only sound business modeling and proper data constraints ensure results never silently hide critical information.
