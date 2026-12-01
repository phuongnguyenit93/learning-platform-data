# Index-Friendly Predicates and Implicit Column Conversions in SQL

> **Module:** Database SQL  
> **Chapter:** Indexes and Query Plans  
> **Lesson:** Index-Friendly Predicates and Implicit Column Conversions

An index can help a database locate rows far faster than reading the entire table. Yet **having an index does not mean every SQL query filtering on that column uses the index effectively**. A query may write a condition that is unfriendly to the index, such as extracting the year via a function on a timestamp column or comparing a text column against a numeric parameter so the DBMS performs an **implicit data type conversion on every column value**. When that happens, the database may have to read and convert vast numbers of rows before knowing which ones match.

This lesson focuses on two closely linked skills:

1. **Writing index-friendly predicates**: helping the optimizer recognize direct key lookups or key ranges on indexed keys.
2. **Spotting and controlling implicit conversions**: knowing which side gets converted—column, constant, parameter, or entire expression—and how that impacts correctness, errors, CPU cost, index usage, and execution plans.

This topic concerns **both data correctness and performance**. Comparing a string against a number does not only risk losing an index seek—it can also conflate distinct codes such as `00123` and `123`.

---

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the practical meaning of **SARGable** (*Search ARGument able*) and distinguish index-seekable conditions from post-read filters.
- Understand why predicates written **directly on an indexed column** usually outperform functions or arithmetic wrapped around the column.
- Rewrite date, numeric, string, and range conditions into B-tree-friendly forms.
- Recognize when **CAST, CONVERT, TO_CHAR, TO_NUMBER, LOWER, UPPER, DATE, YEAR, COALESCE** alter standard index usability.
- Distinguish **casting on the parameter/constant side** from **casting on the column side**.
- Understand how type precedence, bind parameter types, collation, NULLs, and timezones change SQL execution.
- Avoid rigid myths like "any CAST makes an index unusable"; instead, inspect **execution plans** and understand semantics.
- Distinguish **index seek / range scan**, **index scan**, and **full table scan**, while understanding why an index is not always the cheapest plan.
- Handle **LIKE prefix** queries, `OR`, `IN`, `BETWEEN`, `IS NULL`, `JOIN`s, and composite indexes.
- Use **expression indexes, function-based indexes, or generated/computed column indexes** when expressions on columns are unavoidable.
- Identify implicit conversion signals and index usage in PostgreSQL, SQL Server, MySQL, Oracle, and SQLite.
- Bind properly typed parameters in Java/JDBC, preventing data bugs and parameter-driven plan regressions.
- Design performance and correctness tests when rewriting SQL predicates.

## 2. Practice Data Model

Suppose an e-commerce system has two tables:

~~~sql
CREATE TABLE khach_hang (
    ma_khach          VARCHAR(30) PRIMARY KEY,
    email             VARCHAR(200),
    ten_hien_thi      VARCHAR(100),
    trang_thai        VARCHAR(20) NOT NULL,
    ngay_dang_ky      TIMESTAMP NOT NULL,
    tenant_id         VARCHAR(20) NOT NULL
);

CREATE TABLE don_hang (
    ma_don            BIGINT PRIMARY KEY,
    ma_khach          VARCHAR(30) NOT NULL,
    tenant_id         VARCHAR(20) NOT NULL,
    ngay_dat          TIMESTAMP NOT NULL,
    tong_tien         DECIMAL(14, 2) NOT NULL,
    trang_thai        VARCHAR(20) NOT NULL,
    FOREIGN KEY (ma_khach) REFERENCES khach_hang(ma_khach)
);
~~~

Some illustrative indexes:

~~~sql
CREATE INDEX idx_kh_email
ON khach_hang (email);

CREATE INDEX idx_kh_tenant_ngay
ON khach_hang (tenant_id, ngay_dang_ky);

CREATE INDEX idx_dh_ngay
ON don_hang (ngay_dat);

CREATE INDEX idx_dh_khach_ngay
ON don_hang (ma_khach, ngay_dat);

CREATE INDEX idx_dh_tenant_status_date
ON don_hang (tenant_id, trang_thai, ngay_dat);
~~~

These `CREATE INDEX` definitions are widely applicable conceptual patterns. DBMSs differ in data types, collations, key length limits, index methods, schema syntax, and extra features.

Suppose we have these order rows:

| ma_don | ma_khach | tenant_id | ngay_dat | tong_tien | trang_thai |
|---:|---|---|---|---:|---|
| 1001 | C001 | T1 | 2026-10-03 09:15:00 | 250000 | MOI |
| 1002 | C002 | T1 | 2026-10-03 16:40:00 | 300000 | DA_GIAO |
| 1003 | C001 | T1 | 2026-10-04 00:00:00 | 90000 | MOI |
| 1004 | C003 | T2 | 2026-10-05 12:00:00 | 500000 | DA_GIAO |
| 1005 | C004 | T1 | 2026-11-01 08:00:00 | 100000 | HUY |

The examples use these rows to illustrate **semantics**, without asserting a guaranteed execution plan in the absence of real statistics, row counts, DBMS version, and configuration. Any suggested plan is a **hypothesis to verify with EXPLAIN**, not an observed measurement.

## 3. Why Can an Index Help Find Rows Quickly?

With a B-tree index on **don_hang.ngay_dat**, the DBMS can traverse the index structure to jump to values inside a range:

~~~sql
SELECT ma_don, ngay_dat, tong_tien
FROM don_hang
WHERE ngay_dat >= :bat_dau
  AND ngay_dat < :ket_thuc;
~~~

If the range contains few rows compared to a large table, seeking the start position and scanning until the end bound can be much cheaper than reading the entire table.

Conceptual visualization:

~~~text
INDEX on ngay_dat:
2026-09-30 ...
2026-10-01 ...
2026-10-03 09:15  -> order 1001
2026-10-03 16:40  -> order 1002
2026-10-04 00:00  -> order 1003
2026-10-05 ...
2026-11-01 ...

Seek from >= 2026-10-03
Stop before >= 2026-10-04
~~~

The database may still need to access the base table to fetch columns absent from the index, or use **index-only/covering** access when conditions allow. Actual effectiveness depends on row count, distribution, selectivity, row width, cache state, statistics, and I/O cost.

### 3.1. Seek/Range and Scan Are Plan Concepts

- **Index seek / index range scan**: locates a matching key region and reads entries within that region.
- **Index scan**: traverses many or all index entries and applies filters.
- **Table/heap/clustered scan**: reads most or all of the table according to its storage structure.
- **Residual filter/predicate**: condition evaluated after candidate entries have been fetched using part of a key.

Operator names and index utilization levels vary across DBMSs; never assume a query sought efficiently merely because the word "index" appears in an execution plan.

### 3.2. An Index Scan Is Not Always Bad

If you need 80% of a table, sequential scanning can be cheaper than hundreds of thousands of per-row index lookups. A narrow index can still help scanning, sorting, or covering needed columns.

**The goal is a plan with low real cost and accurate results, not forcing every statement into an index seek.**

## 4. What Is SARGable?

SARGable is standard shorthand for a predicate the optimizer can use as a **search argument** to bound lookups using an index structure, instead of evaluating a function on every column value before knowing where to search.

Typically index-friendly example:

~~~sql
WHERE ngay_dat >= :start_time
  AND ngay_dat < :end_time
~~~

Query to reconsider:

~~~sql
WHERE EXTRACT(YEAR FROM ngay_dat) = 2026
~~~

or in SQL Server:

~~~sql
WHERE YEAR(ngay_dat) = 2026
~~~

In the latter forms, a function wraps the `ngay_dat` column. A standard B-tree index on raw `ngay_dat` values does not directly provide a contiguous key range ordered **by YEAR output**. An expression index could work if explicitly created, or an optimizer might apply version-specific transformations.

### 4.1. Pragmatic Design Rule

For standard B-trees:

> Prefer leaving **the indexed column bare and untransformed** in comparisons, shifting transformations onto constants/parameters on the opposite side when semantically safe.

Common SARGable patterns:

~~~sql
cot = :value
cot > :lower
cot >= :lower AND cot < :upper
cot BETWEEN :a AND :b
cot IS NULL
cot IN (:a, :b, :c)
~~~

However, matching one of these shapes still **does not guarantee** the DBMS uses an index—especially if data types, collations, statistics, selectivity, or composite index layout are unfavorable.

### 4.2. SARGability Is Not an Absolute "Syntax Law"

Some DBMSs can:
- Rewrite simple transformations from the column onto the parameter.
- Derive ranges from simple expressions.
- Use function-based/expression indexes.
- Apply a **seek predicate** and evaluate the rest as a residual predicate.
- Choose skip scan, bitmap scan, adaptive plans, or table scans based on cost estimates.

Therefore, the accurate rule is **"expressions on columns risk preventing direct lookup on a raw-column index"**, not "any function or CAST on a column guaranteedly causes a full table scan".

## 5. Examples Table: Index-Friendly vs. Caution-Worthy Predicates

| Intent | Usually Index-Friendly Form | Form Potentially Hurting Base Index |
|---|---|---|
| Filter orders on a single day | `ngay_dat >= start AND ngay_dat < next_day` | `DATE(ngay_dat) = target_date` |
| Filter a year | `ngay_dat >= start_of_year AND ngay_dat < start_of_next_year` | `YEAR(ngay_dat) = target_year` |
| Filter numeric ID | `ma_don = numeric_parameter` | `CAST(ma_don AS VARCHAR) = text_parameter` |
| Compare text code | `ma_khach = text_parameter` | `CAST(ma_khach AS INTEGER) = numeric_parameter` |
| Case-insensitive name | Suitable collation/index or expression index | `LOWER(ten) = LOWER(:input)` when only raw index exists |
| Amount above threshold | `tong_tien >= :min_amount` | `ROUND(tong_tien, 0) >= :min_amount` |
| Prefix match | `email LIKE 'sale%'` when index/collation supports it | `email LIKE '%sale'` |
| Nullable values | `email IS NULL`, depending on DBMS index | `COALESCE(email,'') = ''` when only raw email index exists |
| Filter status | `trang_thai = 'MOI'` | `UPPER(trang_thai) = 'MOI'` if column is already normalized |
| Timestamp by local calendar day | Precomputed boundary instants | Per-row timezone conversion function inside WHERE |

This table lists **common patterns**, never replacing `EXPLAIN` on real data.

## 6. Functions on Timestamp Columns: From DATE/YEAR to Half-Open Intervals

Problem: fetch orders placed on 2026-10-03.

Forms that can forfeit direct use of an index on **ngay_dat**:

**MySQL or SQLite** on a suitable column:

~~~sql
SELECT ma_don
FROM don_hang
WHERE DATE(ngay_dat) = '2026-10-03';
~~~

**SQL Server:**

~~~sql
SELECT ma_don
FROM don_hang
WHERE CONVERT(date, ngay_dat) = '2026-10-03';
~~~

**PostgreSQL** on a timestamp column:

~~~sql
SELECT ma_don
FROM don_hang
WHERE ngay_dat::date = DATE '2026-10-03';
~~~

In each form, a conversion maps the timestamp column to a date value. Certain DBMSs or specialized indexes have specific optimizations, yet you should never assume a regular timestamp B-tree can seek ideally.

### 6.1. Rewriting as a `[start, end)` Interval

~~~sql
SELECT ma_don, ngay_dat
FROM don_hang
WHERE ngay_dat >= :start_of_day
  AND ngay_dat < :start_of_next_day;
~~~

With `start = 2026-10-03 00:00:00` and `end = 2026-10-04 00:00:00`:

- Order 1001 is selected.
- Order 1002 is selected.
- Order 1003 at exact `00:00` on Oct 04 is **not** selected.

This is friendly to a B-tree on `ngay_dat` because it specifies a direct contiguous value range.

### 6.2. Why Not End at 23:59:59?

~~~sql
WHERE ngay_dat BETWEEN '2026-10-03 00:00:00'
                  AND '2026-10-03 23:59:59'
~~~

can drop timestamps containing fractional seconds between `23:59:59.000...` and just before `00:00:00` of the next day.

`BETWEEN` includes **both endpoints**, risking boundary overlaps or missed fractional-second records if the end bound is imprecise.

### 6.3. Timezones and DST

If `ngay_dat` stores **UTC/instants** while users filter by **local calendar date**, compute the two midnight instants in the business timezone, convert them to the column's type/timezone, and filter over that range.

Not every local calendar day lasts exactly 24 hours across Daylight Saving Time transitions. In DST zones, blindly adding 24 UTC hours can miss "midnight of the next local day".

### 6.4. Years, Months, Hours

To fetch orders in 2026:

~~~sql
WHERE ngay_dat >= :start_2026
  AND ngay_dat < :start_2027
~~~

To fetch orders in October 2026:

~~~sql
WHERE ngay_dat >= :start_october
  AND ngay_dat < :start_november
~~~

If queries repeatedly require extracted year/month groupings, consider a **generated column / expression index** per DBMS, while locking down timezone semantics first.

## 7. Arithmetic Operations Around Columns

Suppose there is a B-tree index on `tong_tien`.

Form to reconsider:

~~~sql
SELECT ma_don
FROM don_hang
WHERE tong_tien + 10000 > 500000;
~~~

Algebraic rewrite:

~~~sql
WHERE tong_tien > 490000
~~~

keeps the column bare.

Similarly:

~~~sql
WHERE tong_tien * 2 >= 200000
~~~

may equal:

~~~sql
WHERE tong_tien >= 100000
~~~

**provided** data types, NULLs, precision, overflow limits, and DBMS arithmetic rules preserve equivalence.

### 7.1. Never Rewrite Arithmetic Blindly

Common traps:

- Dividing/multiplying by a negative number **flips** inequality direction.
- Division by zero is invalid.
- Integer arithmetic and integer truncation.
- DECIMAL rounding and overflow.
- FLOAT/DOUBLE precision artifacts or special values.
- `ROUND`/`TRUNC` functions lose information.
- `NULL` turns conditions into `UNKNOWN`.

For example:

~~~sql
WHERE tong_tien / 3 = 100000
~~~

must not blindly become `tong_tien = 300000` if division uses integer truncation or different rounding rules.

### 7.2. Arithmetic on Parameters Is Usually Better

~~~sql
WHERE tong_tien >= :base_price * 1.10
~~~

keeps the column unwrapped, while still requiring properly typed parameters and precision. For money, use DECIMAL/NUMERIC with explicit precision and scale.

## 8. What Is Implicit Conversion?

**Implicit conversion** occurs when SQL compares or computes operands of mismatched types, and the DBMS automatically converts one or more operands to another type to execute the operation.

Conceptual example:

~~~sql
SELECT *
FROM don_hang
WHERE ma_don = '1001';
~~~

Column `ma_don` is BIGINT, while literal `'1001'` is text. Depending on the DBMS's type resolution rules, it may convert the string literal to a number or resolve a suitable comparison operator against BIGINT.

If the engine converts **the constant** to a number:

~~~text
ma_don (BIGINT) = CAST('1001' AS BIGINT)
~~~

then the BIGINT index on `ma_don` can still be searched directly.

Yet if the engine must convert **the column** to text:

~~~text
CAST(ma_don AS VARCHAR) = '1001'
~~~

it is no longer comparing raw BIGINT keys in the regular index, risking loss of a simple index seek.

### 8.1. Do Not Guess Conversion Direction

**Conversion direction is not decided by which operand sits on the left of `=`.** It depends on:

- Data type precedence rules.
- Operator resolution and implicit cast rules.
- Exact column data type.
- Type of literal, expression, or bind parameter.
- Collation, precision, scale, and length.
- DBMS, version, and configuration.

One DBMS comparing text column against number converts the column's text to numbers; another rejects it for lacking an operator or applies different affinity rules.

### 8.2. Biggest Risk Is on the Column Side

If every column value must be CAST before comparing, the engine may have to:

1. Read most or all candidate rows.
2. Convert each column value.
3. Handle errors on unconvertible values.
4. Compare converted results.
5. Filter matching rows.

Not only does this burn CPU, it can also mean **the sort order of converted values differs from the index's stored key order**, preventing range derivation on the base index.

## 9. Text Columns Storing Codes Compared Against Numbers

Suppose a table:

~~~sql
CREATE TABLE ma_thanh_vien (
    ma_the VARCHAR(20) PRIMARY KEY,
    ten VARCHAR(100)
);
~~~

Rows:

| ma_the | ten |
|---|---|
| 00123 | Huy |
| 123 | Lan |
| 000123 | Mai |
| AB123 | An |

If you compare:

~~~sql
WHERE ma_the = 123
~~~

in a DBMS that converts column text values to numbers, `'00123'`, `'123'`, and `'000123'` can all evaluate to the numeric value **123**, while `'AB123'` can trigger an error, warning, or unexpected coercion.

Whereas for string business codes:

~~~sql
WHERE ma_the = '00123'
~~~

has exact meaning: only code `00123`. **Identifiers with leading zeros or alphabetic characters should never be treated as numbers simply because some look numeric.**

### 9.1. Impact on Indexes

If the index stores string sort order, converting all `ma_the` values to numbers breaks string-order seeking. This is a textbook case causing **both wrong data semantics and degraded performance**.

### 9.2. Never Bulk-CAST Dirty Data to "Fix" a Query

~~~sql
WHERE CAST(ma_the AS BIGINT) = 123
~~~

can fail on `'AB123'` and conflates leading-zero codes. The right fix is **defining schema types matching business semantics** and **binding matching parameter types**, not pushing every column value through CAST.

## 10. Choosing Which Side to Cast: Parameter vs. Column

A pragmatic goal:

~~~sql
WHERE cot_so = CAST(:input_as_text AS BIGINT)
~~~

is generally far better than:

~~~sql
WHERE CAST(cot_so AS VARCHAR(30)) = :input_as_text
~~~

when searching a numeric column and **you are certain the input is valid to cast to a number**.

Still, verify:

- How should invalid input fail?
- Does BIGINT cover the value domain?
- Can the driver/parameter bind BIGINT directly?
- Could leading zeros or units be lost?
- Is the query comparing a numeric ID or a text code?
- Can the DBMS coerce a valid input and still seek?

**Usually the cleanest solution is binding the exact matching type from the application layer**, instead of sending everything as strings and hoping the DBMS cleans it up.

### 10.1. Right Column Type, Wrong Parameter Type

If `don_hang.ma_don` is BIGINT, in Java/JDBC:

~~~java
ps.setLong(1, 1001L);
~~~

is normally much better than:

~~~java
ps.setString(1, "1001");
~~~

because binding a string can push the driver/server into unwanted type coercions. Some engines optimize it anyway, yet mismatched binding adds zero clarity.

### 10.2. Conversely: VARCHAR Code Means Bind VARCHAR

If `ma_the` is `VARCHAR(20)`, use:

~~~java
ps.setString(1, "00123");
~~~

do not use:

~~~java
ps.setLong(1, 123L);
~~~

because `00123` and `123` can be two distinct codes.

## 11. SQL Server: CONVERT_IMPLICIT and Data Type Precedence

In SQL Server, **data type precedence** determines which side gets converted.

A classic example: a `VARCHAR` code column compared against an **`INT` parameter**. SQL Server may convert **the `VARCHAR` column values to `INT`**, because `INT` has higher precedence than `VARCHAR` under SQL Server conversion rules.

~~~sql
-- ma_the is VARCHAR; @id is INT:
SELECT ma_the
FROM dbo.ma_thanh_vien
WHERE ma_the = @id;
~~~

The plan may show:

~~~text
CONVERT_IMPLICIT(int, ma_the, ...)
~~~

degrading seek ability on the VARCHAR index while risking conversion failures on non-numeric strings.

### 11.1. Match Parameter Types

~~~sql
DECLARE @id VARCHAR(20) = '00123';

SELECT ma_the
FROM dbo.ma_thanh_vien
WHERE ma_the = @id;
~~~

avoids converting the code column to integer and preserves leading-zero semantics.

### 11.2. VARCHAR vs. NVARCHAR

SQL Server has two common string families:

- **VARCHAR** with collation/code-page rules.
- **NVARCHAR** for Unicode.

If an indexed column is `VARCHAR` while a parameter is `NVARCHAR`, SQL Server may insert `CONVERT_IMPLICIT` on the column side per type precedence, affecting index usage. **Not every case loses index seek**: optimizations exist depending on collation, comparison type, and plan.

Do not convert an entire app to `VARCHAR` just to silence warnings. For Unicode and Vietnamese text, design column types properly, bind **consistent types**, and inspect actual plans.

### 11.3. Signals in the Execution Plan

In SQL Server's **actual execution plan**, look for:

- **CONVERT_IMPLICIT** inside Scalar Operators.
- **Seek Predicate** vs. **Predicate** (residual).
- **PlanAffectingConvert** warnings or similar plan warnings.
- Index Seek, Index Scan, Clustered Index Scan.
- Estimated vs. Actual Row Counts and logical reads.

Seeing `CONVERT_IMPLICIT` alone does not automatically prove slowness; check which side it wraps, whether it alters index access or cardinality estimates, and measured read/cost differences.

### 11.4. SARGable Does Not Solve Parameter Sniffing

SQL Server compiles plans based on initial parameter values and reuses them for parameters of different selectivity. That is **parameter sniffing / plan caching**, distinct from implicit conversion. Even a properly typed WHERE clause can suffer a poor cached plan under data skew; address statistics and plan reuse separately.

## 12. PostgreSQL: Operator Typing, Untyped Literals, and Explicit Casts

PostgreSQL has a strong type system with strict operator resolution and type inference rules.

Example:

~~~sql
SELECT ma_don
FROM don_hang
WHERE ma_don = 1001;
~~~

a BIGINT column against a numeric literal resolves cleanly to a matching operator.

With an untyped string literal in many contexts:

~~~sql
WHERE ma_don = '1001'
~~~

PostgreSQL usually infers the right type from the column or operator, yet **a typed `TEXT`/`VARCHAR` bind parameter** cannot always compare directly against BIGINT.

### 12.1. TEXT Parameter vs. BIGINT

A query receiving a parameter typed as text may require an explicit cast:

~~~sql
WHERE ma_don = CAST(:ma AS BIGINT)
~~~

instead of:

~~~sql
WHERE CAST(ma_don AS TEXT) = :ma
~~~

since the intent is numeric BIGINT comparison, keeping the column bare and validating input.

If the app already knows `ma_don` is BIGINT, binding a BIGINT parameter directly is cleaner.

### 12.2. PostgreSQL Does Not Silently Coerce Everything Just to Run

Comparing a number against a typed `TEXT` parameter often **fails with `operator does not exist`** rather than silently converting the whole column. Unlike SQL Server, Oracle, or MySQL, never assume PostgreSQL quietly casts text columns to numbers.

### 12.3. LIKE Prefix and Collation

Standard B-tree indexes on text support some prefix LIKE queries, though under non-C collations PostgreSQL may require **`text_pattern_ops`/`varchar_pattern_ops`** or alternative configs/indexes to seek efficiently, depending on type, collation, and version.

Example:

~~~sql
CREATE INDEX idx_kh_email_pattern
ON khach_hang (email varchar_pattern_ops);
~~~

This targets a `VARCHAR` column in PostgreSQL. `TEXT` uses a different operator class. Create it only when needed after inspecting plans.

### 12.4. EXPLAIN

~~~sql
EXPLAIN
SELECT ma_don
FROM don_hang
WHERE ma_don = 1001;
~~~

You can use:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ma_don
FROM don_hang
WHERE ngay_dat >= TIMESTAMP '2026-10-03 00:00:00'
  AND ngay_dat < TIMESTAMP '2026-10-04 00:00:00';
~~~

`EXPLAIN` without `ANALYZE` gives estimated plans; `EXPLAIN ANALYZE` **executes the query** to measure. On DML, `ANALYZE` **modifies data** unless wrapped safely in a rolled-back transaction; never run carelessly on production.

## 13. MySQL: String-to-Number Comparison Alters Both Semantics and Plans

MySQL applies flexible type coercion during comparisons.

If a code column is `VARCHAR` while the query passes a number:

~~~sql
SELECT ma_the
FROM ma_thanh_vien
WHERE ma_the = 123;
~~~

MySQL can convert both string and number to numeric comparison, causing `'00123'` and `'123'` to match identically. A string index may fail to seek efficiently because numeric ordering differs from lexicographic index order.

**Use the matching code type:**

~~~sql
SELECT ma_the
FROM ma_thanh_vien
WHERE ma_the = '00123';
~~~

### 13.1. Do Not Blame Every Number-String Comparison as Slow

If a numeric column compares against a valid numeric string literal:

~~~sql
WHERE ma_don = '1001'
~~~

MySQL can convert the literal to a number and still use the numeric column's index. That is why distinguishing **column-side** vs. **constant/parameter-side** conversion matters so much.

Still, for clarity and invalid-input safety, bind properly typed numbers rather than leaning on implicit conversion.

### 13.2. MySQL EXPLAIN

~~~sql
EXPLAIN
SELECT ma_don
FROM don_hang
WHERE ngay_dat >= '2026-10-03 00:00:00'
  AND ngay_dat < '2026-10-04 00:00:00';
~~~

Key columns to inspect:

- **type / access type** such as `const`, `ref`, `range`, `index`, `ALL`.
- **possible_keys** and the actually chosen **key**.
- Estimated **rows** and **filtered**.
- **Extra**, such as `Using where`, `Using index`, `Using filesort`.
- When supported, `EXPLAIN ANALYZE` for actual runtime metrics.

**`Using index`** relates to covering indexes, not automatically proving optimal seek/range access.

### 13.3. SQL Mode, Dirty Data, and Errors

MySQL coercion warnings/errors depend on SQL mode, statement type, and context. Never assume a `SELECT` that "appears to convert fine" proves numeric comparison on string codes is safe everywhere.

## 14. Oracle Database: Implicit Conversion and NLS

Oracle applies specific implicit conversion rules during comparisons.

A classic case: a **`VARCHAR2`** column storing codes or numeric text compared against a **`NUMBER`** bind. Oracle can apply **`TO_NUMBER`** on the column side to compare numerically:

~~~sql
SELECT ma_the
FROM ma_thanh_vien
WHERE ma_the = :numeric_bind;
~~~

If the column holds unconvertible strings, queries can fail with **`ORA-01722: invalid number`** in relevant contexts. And a standard B-tree index on `VARCHAR2` is not equivalent to an index on `TO_NUMBER(ma_the)`.

### 14.1. Bind the Right Type for Code Columns

~~~sql
WHERE ma_the = :text_bind
~~~

with a valid text bind preserves string semantics. If the value truly is a number, use `NUMBER` in the schema or a dedicated validated numeric column rather than `TO_NUMBER`-ing codes at query time.

### 14.2. Dates and NLS_DATE_FORMAT

Never rely on Oracle implicitly parsing:

~~~sql
WHERE ngay_dat = '03/10/2026'
~~~

because date format depends on session **`NLS_DATE_FORMAT`** settings and misses time-of-day components if `ngay_dat` holds hours/minutes.

For DATE and timestamp values, use **typed date/timestamp literals or typed binds**, plus a `[start, next_start)` range:

~~~sql
WHERE ngay_dat >= DATE '2026-10-03'
  AND ngay_dat < DATE '2026-10-04'
~~~

This fits appropriate Oracle types and contexts. For timezone-aware columns, use compatible binds/types and compute boundaries in the target timezone.

### 14.3. Column Functions and Function-Based Indexes

Oracle supports **function-based indexes**:

~~~sql
CREATE INDEX idx_kh_lower_email
ON khach_hang (LOWER(email));
~~~

When querying:

~~~sql
WHERE LOWER(email) = LOWER(:email)
~~~

the expression index can help if conditions, types, and plans align. Expression indexes **do not replace understanding collation/normalization**, and indexed functions must follow Oracle determinism rules.

### 14.4. Reading Plans

Oracle commonly uses `EXPLAIN PLAN` and `DBMS_XPLAN`, or live cursor plans, to inspect **`INDEX RANGE SCAN`**, **`TABLE ACCESS FULL`**, Predicate Information, and implicit functions. Estimated plans can diverge from executed plans; use live runtime plan tools and proper bind variables.

## 15. SQLite: Type Affinity, Expressions, and EXPLAIN QUERY PLAN

SQLite differs from traditional statically typed DBMSs via **storage classes / type affinity**.

A column declared `TEXT`/`VARCHAR` compares under affinity rules, and stored values can hold varying runtime storage classes. Comparing a column against a numeric parameter must therefore be checked against **SQLite's exact affinity rules**, never copying SQL Server's precedence table verbatim.

### 15.1. Indexes and Expressions

SQLite can use a column index for direct conditions:

~~~sql
SELECT *
FROM khach_hang
WHERE email = ?;
~~~

Yet:

~~~sql
SELECT *
FROM khach_hang
WHERE LOWER(email) = LOWER(?);
~~~

does not automatically use a plain B-tree on `email` the way a direct equality does. You can create an **expression index** when the function is permitted/deterministic:

~~~sql
CREATE INDEX idx_kh_lower_email_sqlite
ON khach_hang (LOWER(email));
~~~

Ensure the query expression matches the index expression under SQLite's rules; the optimizer does not prove arbitrary algebraic equivalences.

### 15.2. EXPLAIN QUERY PLAN

~~~sql
EXPLAIN QUERY PLAN
SELECT *
FROM khach_hang
WHERE email = ?;
~~~

Output may show **`SEARCH ... USING INDEX`** or **`SCAN`**. Use it to observe optimizer behavior, not as a permanent guarantee that plans never change across data, stats, or SQLite versions.

### 15.3. LIKE and Collation in SQLite

Whether SQLite uses a B-tree index for **`LIKE 'abc%'`** depends on specific **collation**, case-sensitivity settings, pattern structure, and whether the pattern is known at plan time. Never conclude every prefix LIKE seeks. For multilingual applications, examine built-in ASCII `LOWER`/`LIKE` limits and ICU extensions separately.

## 16. String Columns: LIKE Prefixes and Wildcards

Suppose there is an index on `email`.

The condition:

~~~sql
WHERE email LIKE 'sales%'
~~~

maps to a **prefix range** of strings depending on collation and DBMS, giving it a chance to use an index.

However:

~~~sql
WHERE email LIKE '%sales'
~~~

or:

~~~sql
WHERE email LIKE '%sales%'
~~~

starts with a wildcard. A standard B-tree index on the full string cannot identify a contiguous key range for "contains `sales` anywhere".

### 16.1. A Prefix Does Not Guarantee B-Tree Usage

It depends on:

- Collation / case sensitivity.
- Operator class or index collation.
- Literal pattern vs. bound parameter.
- Escape syntax and wildcards.
- Prefix distribution statistics.
- Prefix selectivity.
- DBMS and version.

### 16.2. Substring Searches Need Different Tools

If the real requirement is "email contains substring" or "name contains word", consider:

- DBMS full-text search for word/phrase matching.
- Trigram indexes in PostgreSQL with `pg_trgm`.
- Specialized search/ngram indexes supported by the DBMS.
- Dedicated search engines when warranted.

Never try to force `LIKE '%abc%'` into a B-tree seek with unfounded technical claims.

### 16.3. Escaping User-Entered Wildcards

`%` and `_` in `LIKE` are wildcards. If users search for a **literal underscore**, escape it using proper syntax:

~~~sql
WHERE email LIKE :pattern ESCAPE '!'
~~~

For example, build `:pattern` from an escaped prefix so only the trailing `%` acts as a wildcard while `%`/`_` inside user input are escaped with `'!'`.

Exact escape syntax must match your DBMS, paired with bound parameters to prevent SQL injection. **Wildcard escaping** and **SQL parameterization** solve two distinct problems.

## 17. LOWER/UPPER and Collation

To search emails case-insensitively:

~~~sql
WHERE LOWER(email) = LOWER(:input_email)
~~~

looks convenient, yet a regular index on `email` **is not equivalent** to an index on `LOWER(email)`.

Options:

1. Design a suitable **case-insensitive collation** and index under that collation.
2. Use an **expression / function-based index** on `LOWER(email)`.
3. Maintain an **`email_normalized`** column with controlled canonicalization and index it.
4. Use specialized types/features offered by the DBMS.

### 17.1. Case-Insensitive Does Not Mean Accent-Insensitive

In Vietnamese, whether **Hòa** and **Hoa** match depends on collation and business rules. `LOWER` alone does not solve Unicode normalization, diacritics, and locale rules.

### 17.2. Pick One Rule and Apply It Consistently

If the app populates `email_normalized = LOWER(email)` using one Unicode library while queries call a different database `LOWER`, edge cases can diverge. Define canonicalization consistently to preserve data integrity.

### 17.3. Never Alter Semantics for Speed

Do not switch `WHERE email = :email` to `LOWER(email) = LOWER(:email)` just to "match more easily" if usernames/emails have a case-sensitive policy. Establish correct semantics first.

## 18. COALESCE, ISNULL, NVL on Columns

Example:

~~~sql
WHERE COALESCE(trang_thai, 'MOI') = 'MOI'
~~~

If only an index on `trang_thai` exists, wrapping the column in a function can prevent direct use of the base index. You can rewrite it as:

~~~sql
WHERE trang_thai = 'MOI'
   OR trang_thai IS NULL
~~~

**when exact semantics match**: NULL is treated as `'MOI'`.

Depending on the DBMS, `OR` may optimize via multiple index probes, bitmaps, index unions, or scans; rewriting does not guarantee speedup. Inspect the plan.

### 18.1. Not Every COALESCE Rewrites Simply

~~~sql
WHERE COALESCE(so_luong, 0) > 5
~~~

if NULL `so_luong` is treated as 0, this is equivalent to:

~~~sql
WHERE so_luong > 5
~~~

because NULL fails `> 5` in both cases. Yet:

~~~sql
WHERE COALESCE(so_luong, 0) >= 0
~~~

is **not equivalent** to `so_luong >= 0`: the first **includes NULLs**, while the second excludes NULLs.

Verify three-valued logic before rewriting `WHERE` clauses for indexes.

### 18.2. NULLs and Indexes by DBMS

Many B-tree indexes handle **`IS NULL`** lookups well; PostgreSQL, SQL Server, MySQL, and SQLite behave accordingly per configuration. **Oracle B-trees normally omit entries when all index key columns are NULL**, so a single-column index on a nullable column does not inherently cover all NULLs; composite or function-based indexes change that.

Never claim **`IS NULL` can never use an index** or **`IS NULL` is always fast**.

## 19. CAST/CONVERT Wrapping Columns vs. Parameters

Three distinct shapes:

**A — Column left untransformed:**

~~~sql
WHERE ma_don = :numeric_id
~~~

**B — Casting parameter/constant:**

~~~sql
WHERE ma_don = CAST(:text_id AS BIGINT)
~~~

**C — Casting the column:**

~~~sql
WHERE CAST(ma_don AS VARCHAR(30)) = :text_id
~~~

With an index on BIGINT `ma_don`, A is clearest, B preserves base-key lookup when the input is valid, and C hurts base-index usage because the expression runs on every column value.

### 19.1. When Data Modeling Forces Casting a Column

If legacy data stores numbers inside `VARCHAR` and the app must filter numerically, options include:

- Cleaning data and migrating to a real numeric type.
- Adding a validated numeric column with an index.
- Using a computed/generated expression index per DBMS.
- Temporarily using `TRY_CAST`/`TRY_CONVERT` where supported, knowing it may scan and defines specific behavior for unconvertible values.

Never CAST a `VARCHAR` identifier column to a number if leading zeros carry business meaning.

### 19.2. TRY_CAST Does Not Make a Condition SARGable

SQL Server supports `TRY_CONVERT`/`TRY_CAST`, returning NULL instead of failing on invalid conversions. Yet:

~~~sql
WHERE TRY_CONVERT(BIGINT, ma_the) = 123
~~~

is still an **expression on the column** comparing numerically—not matching exact `'00123'`. Optimizing it may require an appropriately defined indexed computed column alongside a clean data policy.

## 20. Data Types in JOINs Matter Just as Much as WHERE

Suppose:

~~~sql
SELECT *
FROM don_hang d
JOIN khach_hang k
  ON d.ma_khach = k.ma_khach;
~~~

If both columns are `VARCHAR` with compatible collations and indexes, the optimizer has full join options.

If one table stores `ma_khach` as `BIGINT` and the other as `VARCHAR`, the DBMS must bridge mismatched types or error out:

~~~sql
ON d.ma_khach_so = k.ma_khach_text
~~~

Type conversion on one side makes join-key index seeks harder and risks conversion errors on dirty rows.

### 20.1. The Design Fix Is Schema Consistency

**Primary keys and referencing foreign keys should share compatible types, domains, and comparison rules.** Joining `BIGINT` against `VARCHAR` for the same logical ID usually signals unnormalized schema or import pipelines.

### 20.2. Multi-Row JOINs and Estimates

Type conversions can also distort **cardinality estimates**, pushing the optimizer toward nested loops instead of hash joins or vice versa. Still, not every conversion breaks join plans; inspect estimated/actual rows and plan operators.

### 20.3. Do Not Tune Only the Join Predicate

If `SELECT` pulls excessive columns or a join multiplies rows millions of times due to missing keys, fixing `CAST` will not fix correctness. Check relationships and uniqueness first.

## 21. Composite Indexes and Column Order

Suppose:

~~~sql
CREATE INDEX idx_dh_tenant_status_date
ON don_hang (tenant_id, trang_thai, ngay_dat);
~~~

A matching query:

~~~sql
SELECT ma_don, ngay_dat
FROM don_hang
WHERE tenant_id = :tenant
  AND trang_thai = 'MOI'
  AND ngay_dat >= :start_time
  AND ngay_dat < :end_time;
~~~

has two **equality** conditions on the leading two columns, followed by a **range** on the third. This pattern suits composite B-tree indexes well.

### 21.1. Equality Prefix Then Range

Common heuristic:

- With `(A,B,C)`, filtering **`A=... AND B=... AND C BETWEEN ...`** typically scans a narrow contiguous key range.
- Filtering **`A=... AND C BETWEEN ...`** while omitting `B` cannot narrow a single contiguous range using `C` the same way.
- Filtering only **`C=...`** rarely aligns well with `(A,B,C)`, though some DBMSs support skip scan or other optimizations.

### 21.2. Not Every WHERE Column Becomes a Seek Predicate

A query using a composite index may still evaluate `trang_thai` as a residual filter if the prefix is broken or type conversion intervenes. Compare **Index Cond / Seek Predicates** against **Filter / Predicate** in the plan.

### 21.3. Textual Order of ANDs in WHERE Matters Less Than Index Column Order

~~~sql
WHERE ngay_dat >= :start_time
  AND trang_thai = 'MOI'
  AND tenant_id = :tenant
~~~

is logically equivalent to the earlier order. Textual order of `AND` predicates rarely dictates index key placement; **index definition and optimizer plans** are what matter.

### 21.4. Consider ORDER BY

If you want:

~~~sql
WHERE tenant_id = :tenant
  AND trang_thai = 'MOI'
ORDER BY ngay_dat;
~~~

`(tenant_id,trang_thai,ngay_dat)` can provide `ngay_dat` order once the leading two columns are pinned, reducing sort work—subject to collation, sort direction, returned columns, and plan choice.

## 22. Selectivity and Statistics: Even SARGable Queries Can Scan

Suppose 99.9% of orders have `trang_thai='DA_GIAO'`. The predicate:

~~~sql
WHERE trang_thai = 'DA_GIAO'
~~~

is bare and technically index-friendly. Yet if it returns nearly the whole table, index lookups plus heap fetches cost more than a scan.

Conversely:

~~~sql
WHERE trang_thai = 'HUY'
~~~

if only 0.1% of rows match, an index on `trang_thai` can help greatly.

### 22.1. Statistics Guide Optimization

The optimizer relies on:

- Total row count.
- Number of distinct values (NDV).
- Histograms / frequency distributions.
- Multi-column correlations.
- Table/index size stats.
- Estimated rows surviving each predicate.

If statistics are stale or data is severely skewed, plans can go wrong even when `WHERE` is completely SARGable.

### 22.2. Do Not Create an Index for Every Condition

Every index costs:

- Storage space.
- `INSERT`/`UPDATE`/`DELETE` overhead.
- Maintenance and statistics overhead.
- Risk of confusing optimizer choices among overlapping indexes.

Base index creation on **critical queries and measurements**, not "one index per WHERE column".

## 23. Covering Indexes and Index-Only Scans

An index can satisfy both filtering and returned columns if it contains all needed data.

Example:

~~~sql
SELECT ma_khach, ngay_dat
FROM don_hang
WHERE ma_khach = :ma
  AND ngay_dat >= :start_time
  AND ngay_dat < :end_time;
~~~

With `(ma_khach,ngay_dat)`, both selected columns sit in the key, making it a candidate for index-only/covering execution.

Actual behavior differs by DBMS:

- PostgreSQL index-only scans still depend on **visibility map / MVCC**.
- SQL Server offers **`INCLUDE` columns** alongside clustered-key/lookup semantics.
- MySQL/InnoDB secondary indexes embed the primary key automatically, yet `Using index` requires covering all columns.
- Oracle uses index access and table access by rowid.
- SQLite reports **`COVERING INDEX`** in plans.

Selecting only indexed columns **does not guarantee** zero base-table reads across every DBMS.

## 24. Function-Based / Expression Indexes: When Expressions Are Truly Needed

If business logic consistently queries by **`LOWER(email)`** or **`DATE(ngay_dat)`**, you can index **the expression itself** rather than forcing queries to alter semantics.

### 24.1. PostgreSQL Expression Index

~~~sql
CREATE INDEX idx_kh_lower_email_pg
ON khach_hang ((LOWER(email)));
~~~

Query:

~~~sql
SELECT ma_khach
FROM khach_hang
WHERE LOWER(email) = LOWER(:email);
~~~

can use the expression index if the optimizer judges it beneficial.

### 24.2. Oracle Function-Based Index

~~~sql
CREATE INDEX idx_kh_lower_email_ora
ON khach_hang (LOWER(email));
~~~

Oracle supports function-based indexes under appropriate function determinism and configuration rules.

### 24.3. SQLite Expression Index

~~~sql
CREATE INDEX idx_kh_lower_email_sqlite
ON khach_hang (LOWER(email));
~~~

SQLite requires **structural expression matching** between `WHERE` and the index definition, plus deterministic functions.

### 24.4. MySQL Functional Index or Generated Column

MySQL 8.0.13+ supports functional key parts under specific conditions:

~~~sql
CREATE INDEX idx_kh_lower_email_mysql
ON khach_hang ((LOWER(email)));
~~~

Alternatively, define and index a generated column. Check version restrictions, expression result types, collations, and key length limits.

### 24.5. SQL Server Computed Column Index

SQL Server commonly uses a **computed column** (with an index) meeting determinism, precision, SET options, and indexability requirements:

~~~sql
ALTER TABLE dbo.khach_hang
ADD email_lower AS LOWER(email);

CREATE INDEX idx_kh_email_lower
ON dbo.khach_hang (email_lower);
~~~

Not every computed column expression is indexable. When queries write `LOWER(email)`, whether the optimizer matches it to the computed column index depends on rules, version, and configuration; querying `email_lower` directly is often easier to control when needed.

### 24.6. The Cost

Expression/function indexes must be maintained on writes. They consume storage, CPU, and memory, and carry collation/timezone/function semantics. Do not add expression indexes solely to patch poorly written queries.

## 25. Generated Columns for Storing Normalized Forms

Another option is maintaining a **normalized column**:

~~~text
email            = 'Sales@Example.com'
email_search_key = 'sales@example.com'
~~~

Then:

~~~sql
WHERE email_search_key = :normalized_email
~~~

and index `email_search_key`.

Pros:
- Queries filter directly on a bare column.
- Constraints/indexes apply cleanly to the canonical form.
- Centralizes canonicalization policy out of every query.

Cons:
- Must stay synchronized with source data.
- Generated/computed syntax and determinism rules vary by DBMS.
- Case/Unicode normalization must match business rules.
- If maintained as a regular column by app code, `email` and `email_search_key` risk drifting out of sync.

**A normalized column is a data modeling decision**, not just a tuning trick.

## 26. LIKE, Indexes, and Multilingual Text Normalization

In Vietnamese text, case folding, diacritics, and Unicode normalization can be subtle:

~~~text
Hoa
Hòa
HOA
Hoà
~~~

Do not assume `LOWER` or a case-insensitive collation automatically handles diacritic sensitivity, Unicode composition forms (NFC/NFD), and language rules.

### 26.1. Performance Consequences

If a query writes:

~~~sql
WHERE LOWER(ten_hien_thi) LIKE 'hoa%'
~~~

a B-tree index on `ten_hien_thi` does not directly match `LOWER(ten_hien_thi)`.

You may need:
- An expression index on `LOWER(ten_hien_thi)`.
- A suitable collation.
- A pattern operator class.
- Full-text / trigram / ngram indexing depending on needs.

### 26.2. Correctness Consequences

If requirements demand exact case-sensitive code matching, applying `LOWER` across the column is **a business bug**. Define **case-sensitive vs. insensitive**, **accent-sensitive vs. insensitive**, normalization, and comparison rules before optimizing.

## 27. Implicit Conversion Can Also Appear in ORDER BY and GROUP BY

Type conversions do not happen only in `WHERE` and `JOIN`.

Suppose a `VARCHAR` version column holds:

~~~text
2
9
10
100
~~~

Sorting it as text:

~~~sql
ORDER BY version_text DESC
~~~

produces lexicographic order, not numeric order. Using `CAST` in `ORDER BY`:

~~~sql
ORDER BY CAST(version_text AS INTEGER) DESC
~~~

yields numeric order when all strings are valid integers, yet an index on `version_text` cannot satisfy that numeric order.

Long-term fix: store numeric versions as **`INTEGER`/`BIGINT`** or maintain an indexed numeric column.

### 27.1. Do Not Assume CAST Fixes Dirty Data

Values like `'v10'`, `'unknown'`, empty strings, or overflowing numbers make `CAST` fail. Validate/reject or parse cleanly on write rather than casting at `ORDER BY` time.

### 27.2. GROUP BY on Expressions

~~~sql
GROUP BY DATE(ngay_dat)
~~~

may match business reporting needs, yet grouping millions of timestamps by `DATE` demands computation/sorting/hashing. Expression indexes or derived date columns can help certain plans, though not every `GROUP BY` turns into a seek/range.

## 28. OR and IN: OR Does Not Automatically Disable Indexes

Suppose:

~~~sql
WHERE trang_thai = 'MOI'
   OR trang_thai = 'HUY'
~~~

is logically equivalent to:

~~~sql
WHERE trang_thai IN ('MOI', 'HUY')
~~~

For non-NULL values, both select the same two statuses. For NULLs, both reject NULLs under standard SQL logic.

DBMSs can optimize `OR` via **multiple index probes, bitmaps, index unions, or scans**; `IN` expresses value sets more concisely. Never claim `OR` always forces a full table scan.

### 28.1. OR Across Two Different Columns

~~~sql
WHERE ma_khach = :ma
   OR trang_thai = 'HUY'
~~~

may require two indexes or a multi-branch union plan. If either branch is unselective, the optimizer may pick a scan.

### 28.2. Rewriting with UNION ALL Risks Duplicates

Splitting an `OR` into two `UNION ALL` queries **can emit duplicate rows** if a row satisfies both conditions. `UNION` removes duplicates at extra cost. Only rewrite after proving **semantic equivalence** and measuring real gains.

## 29. NOT EQUAL, NOT LIKE, and Negated Predicates

~~~sql
WHERE trang_thai <> 'HUY'
~~~

often matches most of the table; even though the column is bare, an index seek is unlikely to beat a scan.

~~~sql
WHERE email NOT LIKE 'test%'
~~~

likewise touches most rows since "does not start with `test`" is typically very broad.

If the business only cares about specific statuses, enumerate them explicitly:

~~~sql
WHERE trang_thai IN ('MOI', 'DA_GIAO')
~~~

**only when** semantically identical; never replace `<> 'HUY'` with an incomplete list if new statuses may appear.

### 29.1. NOT IN and NULLs

~~~sql
WHERE ma_khach NOT IN (SELECT ma_khach FROM danh_sach_cam)
~~~

can return zero rows unexpectedly if the subquery contains any `NULL`. Use correlated `NOT EXISTS` when meaning "no matching record exists". That is a **data logic** issue before any index question.

## 30. BETWEEN, Interval Bounds, and NULLs

`BETWEEN` includes both endpoints:

~~~sql
WHERE tong_tien BETWEEN 100000 AND 200000
~~~

is logically equivalent to:

~~~sql
WHERE tong_tien >= 100000
  AND tong_tien <= 200000
~~~

under compatible types and NULL handling.

For timestamps partitioned by day, use an **exclusive upper bound** to avoid dropping fractional seconds or double-counting midnight.

### 30.1. Boundary Width Affects Plans

If a range spans almost the entire table, an index range scan may be rejected in favor of a scan. Narrow ranges benefit more. Compare **estimated rows** vs. **actual rows** after modifying predicates.

### 30.2. Do Not Cast Columns to DATE Just to Strip Time

~~~sql
WHERE CAST(ngay_dat AS DATE) = :d
~~~

may match intent in some dialects, yet is less portable and risks hurting index usage. Use two timezone-accurate timestamp bounds when that matches the intent.

## 31. Numeric-Looking Strings, Phone Numbers, and Leading Zeros

Postal codes, phone numbers, account numbers, and employee codes contain digits yet are **identifiers**, not arithmetic quantities.

Examples:

~~~text
00001234
01234
+84123456789
AB0123
~~~

Storing these as `INTEGER`/`BIGINT` strips leading zeros or fails on symbols/letters. Comparing them against numeric parameters triggers bad implicit conversions.

When stored as `VARCHAR`:

~~~sql
WHERE so_dien_thoai = :phone_text
~~~

bind a string with controlled normalization.

For prefix searches:

~~~sql
WHERE so_dien_thoai LIKE :prefix_pattern
~~~

with properly built/escaped patterns. Never use **`CAST(so_dien_thoai AS BIGINT)`** "to make the index faster"—that corrupts data semantics.

## 32. Parameterization from Java/JDBC

Example querying by BIGINT key and timestamp range:

~~~java
String sql = """
    SELECT ma_don, ngay_dat, tong_tien
    FROM don_hang
    WHERE ma_don = ?
      AND ngay_dat >= ?
      AND ngay_dat < ?
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setLong(1, 1001L);
    ps.setTimestamp(2, Timestamp.valueOf(
        "2026-10-03 00:00:00"
    ));
    ps.setTimestamp(3, Timestamp.valueOf(
        "2026-10-04 00:00:00"
    ));

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("ma_don"));
        }
    }
}
~~~

This example targets timezone-naive `TIMESTAMP` columns with fixed boundary rules. Production apps should use driver- and schema-appropriate **`LocalDate`/`LocalDateTime`/`Instant`/`OffsetDateTime`** types with explicit business timezones instead of parsing strings.

### 32.1. Bind the Matching Type

| DB Column | Recommended Bind/JDBC Type | Avoid |
|---|---|---|
| `BIGINT ma_don` | `setLong` | `setString` for numeric IDs unnecessarily |
| `VARCHAR ma_khach` | `setString` | `setLong` since codes can have leading zeros |
| `DECIMAL tong_tien` | `setBigDecimal` | `setDouble` for exact currency |
| `DATE` | `setDate` / `LocalDate` per driver | locale-dependent date strings |
| `TIMESTAMP` | `setTimestamp` / matching temporal type | string-concatenated datetimes |
| `BOOLEAN`/bit | `setBoolean` per DBMS | uncontrolled `'true'` text |

### 32.2. PreparedStatement Does Not Guarantee Index Usage

Parameterization:
- Prevents SQL injection.
- Clarifies data types.
- Eliminates escaping/formatting bugs.
- Supports plan reuse.

Yet you still need suitable indexes, statistics, selectivity, and SARGable predicates. JDBC drivers can map Java types to SQL types differently than expected; verify actual bound types in your real environment.

### 32.3. A Wrong-Type Code Example

~~~java
String sql = "SELECT * FROM ma_thanh_vien WHERE ma_the = ?";
ps.setLong(1, 123L);
~~~

If the user wanted code **`00123`**, this strips leading zeros before the SQL even runs. No index can rescue that semantic bug. You must use:

~~~java
ps.setString(1, "00123");
~~~

## 33. Execution Plans: Evaluation Methodology

Never conclude merely from how "clean" SQL looks. Inspect systematically:

1. **Capture the real query** and representative parameters.
2. **Verify schema, column types, index definitions**, collations, and constraints.
3. **Inspect EXPLAIN / actual plan** before making changes.
4. Locate **seek/range predicates**, residual filters, implicit casts, and access paths.
5. Measure **rows read/returned, logical reads, CPU, and elapsed time** under comparable conditions.
6. Rewrite predicates or fix bind types without altering business logic.
7. Re-run plans after changes with identical data and parameters.
8. Verify output results and edge cases, not just speed.
9. Test impact across parameters with differing selectivities.
10. Only then consider adding or modifying indexes.

### 33.1. Common Signals by DBMS

**PostgreSQL:**
- `Index Cond` vs. `Filter`.
- `Index Scan`, `Index Only Scan`, `Bitmap Index Scan`, `Seq Scan`.
- Estimated vs. Actual Rows.
- `Buffers`, planning/execution time.

**MySQL:**
- `type`: `const`, `ref`, `range`, `index`, `ALL`.
- `possible_keys`, `key`, `rows`, `filtered`.
- `EXPLAIN ANALYZE` on supporting versions.

**SQL Server:**
- `Index Seek`, `Index Scan`, `Clustered Index Scan`.
- `Seek Predicates` vs. `Predicate`.
- `CONVERT_IMPLICIT`, `PlanAffectingConvert` warnings.
- Estimated/Actual Row Count, logical reads, CPU.

**Oracle:**
- `INDEX RANGE SCAN`, `INDEX UNIQUE SCAN`, `TABLE ACCESS FULL`.
- Predicate Information showing functions/conversions.
- `DBMS_XPLAN` and runtime stats where tools/privileges permit.

**SQLite:**
- `EXPLAIN QUERY PLAN` with `SEARCH`/`SCAN`/`USING INDEX`/`COVERING INDEX`.

### 33.2. Never Measure Only One Run

Caching makes the second run faster, plan caching and parameter sniffing skew results, concurrent workloads shift latency, and data/stats vary. Compare across multiple runs using representative workload queries.

### 33.3. EXPLAIN ANALYZE Executes the Statement

Especially with `UPDATE`/`DELETE`/`INSERT`, `ANALYZE` forms execute the statement and modify data. Never run recklessly on production; if DML measurement is required, use staging or controlled rolled-back transactions with awareness of non-transactional side effects.

## 34. Tricky Cases: Index Exists Yet Optimizer Skips It

### 34.1. Table Is Too Small

A 100-row table: reading the whole table is cheaper than seeking and looking up.

### 34.2. Result Fraction Is Too Large

Condition matches 80% of rows: a sequential scan beats index lookups.

### 34.3. Stale Statistics

Estimating 10 rows when 1 million actually match can push the optimizer into poor nested loops or wrong scan choices.

### 34.4. Mismatched Composite Index Order

`WHERE` filters only `ngay_dat` while the index leads with `(tenant_id, trang_thai)`.

### 34.5. Too Many Returned Columns

~~~sql
SELECT *
~~~

fetches non-indexed columns, adding lookup overhead. Still, never drop columns the application genuinely needs.

### 34.6. Type Conversions or Collation Mismatches

Implicit `CAST` on the column or incompatible collation comparisons undermine index seekability.

### 34.7. Functions or Leading Wildcards

`YEAR(ngay_dat)`, `LOWER(email)`, and `LIKE '%abc%'` do not align directly with raw base indexes.

### 34.8. Parallelism and Memory

The optimizer may pick a parallel scan / hash join because total cost is lower than thousands of random index seeks.

**Always separate "non-SARGable" from "the optimizer deliberately chose not to use an eligible index".**

## 35. Partial / Filtered Indexes and Matching Predicates

In many applications, tables have `deleted_at` or `trang_thai`, and queries target only active rows.

PostgreSQL offers **partial indexes**:

~~~sql
CREATE INDEX idx_dh_moi_pg
ON don_hang (tenant_id, ngay_dat)
WHERE trang_thai = 'MOI';
~~~

Query:

~~~sql
WHERE tenant_id = :tenant
  AND trang_thai = 'MOI'
  AND ngay_dat >= :start_time
  AND ngay_dat < :end_time
~~~

can use the partial index when the planner proves the query predicate implies the index predicate—noting that proof depends on predicate form and parameterization.

SQL Server offers **filtered indexes** with its own rules. SQLite also supports partial indexes. MySQL lacks a direct equivalent general partial-index syntax. Oracle uses function-based designs or alternative patterns depending on goals.

### 35.1. SQL Conditions Must Align

If the index holds only `trang_thai='MOI'` while the query binds an unknown status parameter at plan compile time, the optimizer cannot prove the parameter is always `'MOI'`. This explains why literals and parameters can produce different plans even when `'MOI'` is passed at runtime.

### 35.2. Do Not Sacrifice Portability Unintentionally

Each DBMS differs. If an app must support multiple databases, rely on standard portable indexes and tune per environment rather than forcing unsupported partial-index syntax.

## 36. Partition Pruning and Conversions

If `don_hang` is partitioned by `ngay_dat`, the predicate:

~~~sql
WHERE ngay_dat >= :start_time
  AND ngay_dat < :end_time
~~~

lets the optimizer prune irrelevant partitions, depending on partition design and DBMS.

Whereas:

~~~sql
WHERE DATE(ngay_dat) = :day
~~~

or implicit conversions on the partition key can hinder partition pruning, much like index seeks.

Some DBMSs handle specific partition-bound expressions specially, so check the plan. **Partition pruning does not equal index seek**: remaining partitions can still be scanned.

## 37. Sorting Numbers Stored as Strings: A Wrong-Result Example

Suppose:

~~~text
order_id_text
1
2
10
20
100
~~~

Sorting ascending as text:

~~~sql
ORDER BY order_id_text
~~~

yields:

~~~text
1, 10, 100, 2, 20
~~~

While numerically it should be:

~~~text
1, 2, 10, 20, 100
~~~

Do not patch every query forever with `CAST` when the field is genuinely a numeric ID. Migrate/normalize the data type and index properly.

Conversely, if `order_id_text` is a **code with fixed length and meaningful leading zeros**, lexicographic ordering may be right. **Data types and business rules govern**, not merely whether characters look like digits.

## 38. Comparing DECIMAL, FLOAT, and Monetary Values

Column:

~~~sql
tong_tien DECIMAL(14, 2)
~~~

should compare against a matching decimal parameter:

~~~sql
WHERE tong_tien >= :threshold_decimal
~~~

If the parameter is `DOUBLE`/`FLOAT`, type coercion and binary rounding errors can occur. Some DBMSs promote the `DECIMAL` column to approximate floating point inside expressions, altering boundary results and optimization.

**Never pass monetary values from Java as `double` when exact precision is required.** Use `BigDecimal` and `setBigDecimal` with agreed scale and rounding rules.

### 38.1. 100.00 Differs from 99.995

If input carries more fractional digits than the column, DBMSs may round or cast differently, shifting exact boundary matches. Validate input and enforce explicit types/scale.

### 38.2. Compare Results, Not Just Plans

After switching binds from `FLOAT` to `DECIMAL`, the plan may improve or shift, yet what matters most is that orders right on the boundary behave consistently under business rules.

## 39. Data and Indexes for Low-Cardinality Boolean/Status Columns

If `trang_thai` has five values and most orders are `DA_GIAO`, a standalone index on `trang_thai` is rarely helpful by itself.

Yet in a composite index:

~~~sql
(tenant_id, trang_thai, ngay_dat)
~~~

`trang_thai` works well paired with tenant and date range. A partial index targeting a rare status also works on supporting DBMSs.

### 39.1. Low Cardinality Does Not Mean Never Index

If queries frequently fetch the 0.01% of rows in status `'MOI'` for a specific tenant, an appropriate index is very valuable. Conversely, if filtering a rare status returns wide rows across scattered pages, inspect real execution plans.

## 40. Remediation Reference for Common Situations

| Situation | Pattern to Watch | Typical Fix to Test |
|---|---|---|
| Extract date from timestamp | `DATE(ngay_dat)=:d` | Range `[start,next_day)` |
| Extract year | `YEAR(ngay_dat)=2026` | Range `[2026-01-01,2027-01-01)` |
| VARCHAR code vs. number | `ma_the=123` | Bind exact text `'00123'` |
| BIGINT vs. text | `ma_don=:text_id` | Bind BIGINT or cast parameter |
| Case folding | `LOWER(email)=LOWER(:email)` | Case-insensitive collation / expression index |
| Addition on column | `tong_tien+10000>500000` | `tong_tien>490000` when equivalent |
| Defaulting NULL | `COALESCE(x,0)>=0` | `x>=0 OR x IS NULL` when semantically equal |
| Substring match | `LIKE '%abc%'` | Full-text / trigram / search index |
| Mismatched JOIN key types | `bigint_key=text_key` | Standardize schema / typed staging |
| Sorting numeric text | `ORDER BY CAST(version AS INT)` | Numeric version column + index |
| Timezone conversion on column | `DATE(convert_tz(ts,...))=:d` | Precompute instant bounds in application |
| Composite index prefix mismatch | `WHERE C=:c` with `index(A,B,C)` | Design index around workload |
| Too many rows returned | `WHERE status='DONE'` on 99% of table | Accept scan or narrow filter if valid |
| VARCHAR/NVARCHAR mismatch | Indexed VARCHAR vs. NVARCHAR | Align column/bind types, check collation/plan |
| Implicit decimal→float | DECIMAL vs. FLOAT | Bind exact Decimal/BigDecimal |
| Frequent query function | `LOWER(col)=...` | Expression / generated / computed index |
| Nullable single-column index in Oracle | `col IS NULL` | Understand B-tree NULL omission; composite/expression |
| Function on partition key | `CAST(partition_key AS ...)` | Direct predicate in matching type |

These are **hypotheses to verify**, never a promise of which plan will appear.

## 41. Common Myths About SARGability

1. **"If an index exists, the DBMS must use it."** False: the optimizer chooses by cost.
2. **"Seeing Index Scan means it's slow."** False: scans can be optimal for large fractions or covering access.
3. **"Every function on a column guarantees a full scan."** Overly absolute: expression indexes and special optimizer rewrites exist.
4. **"Implicit conversion always converts the column."** False: it may convert the literal/parameter, or fail without a valid cast.
5. **"A column on the left side of `=` never gets CAST."** False: type precedence ignores simple textual left/right placement.
6. **"Any number can safely be sent as a String."** Bad practice: semantics and plans can change.
7. **"Codes made only of digits should be stored as INT."** False when leading zeros or identifier semantics matter.
8. **"LIKE 'abc%' always seeks."** Depends on collation, operator class, pattern, and plan.
9. **"IS NULL can never use an index."** False on many systems; Oracle has an important exception for all-null B-tree entries.
10. **"LOWER behaves identically across every language."** False: Unicode, collation, and case folding have subtleties.
11. **"Rewriting `x + 1 = 5` to `x = 4` is always valid."** Only when data types, overflow, NULLs, and arithmetic rules preserve equivalence.
12. **"EXPLAIN is only for spotting the word INDEX."** Inspect seek predicates, residual filters, and row counts.
13. **"Add an index to every WHERE column."** Adds heavy write and maintenance overhead.
14. **"Only optimize WHERE; ignore `SELECT *`."** Returned columns and lookups can dominate cost.
15. **"YEAR(timestamp) and UTC bounds mean the exact same thing."** They can differ across local timezones.
16. **"Changing bind type cannot change query results."** It can, via leading zeros, FLOAT/DECIMAL rounding, and collations.
17. **"Tuning for one typical parameter is enough."** Data skew and plan caching can break other parameter values.
18. **"Type conversion in JOIN only affects speed."** It also risks conversion errors, wrong matches, and bad cardinality estimates.
19. **"EXPLAIN ANALYZE DML only simulates execution."** Many DBMSs actually execute DML statements.
20. **"SARGable guarantees fast execution."** It is only a helpful property, not a benchmark result.

## 42. Test Case Suite for Predicates and Type Conversions

| Case | What to Verify |
|---|---|
| Numeric ID with BIGINT bind | Returns right row, appropriate access path |
| Numeric ID with String bind | Check for conversion, errors, or plan changes |
| VARCHAR code `'00123'` | Does not collide with `'123'` |
| VARCHAR code with letters | Does not trigger unwanted numeric cast errors |
| Timestamp at exact start of day | Included by `>=` bound |
| Timestamp at exact start of next day | Excluded by `<` bound |
| Timestamp with micro/nanoseconds | Not missed near end of day |
| Non-UTC timezone | Local calendar boundaries align properly |
| DST transition day | Two calendar-day boundaries, not hardcoded +24 hours |
| NULL in predicate | Proper three-valued UNKNOWN logic |
| COALESCE with NULLs | Rewrite preserves exact result set |
| DECIMAL right on threshold | No FLOAT precision drift |
| LIKE prefix | Suitable collation and index |
| LIKE with user-entered wildcards | Literal `%`/`_` properly escaped |
| LOWER with Vietnamese text | No unwanted diacritic merging/stripping |
| JOIN on mismatched column types | Compares cleanly without data errors |
| ORDER BY numeric-as-text | Sorts in intended order |
| Composite index with leading keys | Seek/range capability |
| Omitted leading key | Inspect plan changes |
| Status covering 99% of rows | Scan may be sensible |
| Very rare status | Index can be helpful |
| Index-only query | Avoids base-table reads when DBMS conditions hold |
| Function-based index | Query expression matches index |
| Partial index with parameters | Can planner prove the predicate? |
| Partition pruning | Reads only target partitions |
| Different drivers/accounts | Consistent bind types and plans |
| Large vs. small data | Never conclude from a handful of test rows |
| Stale vs. fresh stats | Observe plan shifts |
| Prepared plan with skewed parameters | Do not rely on one single value |
| DML `EXPLAIN ANALYZE` | Never alter production accidentally |

## 43. Practice Exercises with Answers

Exercises use the tables and indexes from Section 2 or hypothetical tables described in each question. Each exercise is independent; do not run destructive tests on production.

### Exercise 1 — Defining SARGable

Explain why `WHERE ngay_dat >= :a AND ngay_dat < :b` is usually more favorable than `WHERE DATE(ngay_dat)=:d` when a B-tree index exists on `ngay_dat`.

<details>
<summary>Answer</summary>

The range condition compares directly against the column's timestamp values, allowing the optimizer to bound a contiguous key range in the B-tree. `DATE(ngay_dat)` wraps a function around the column, and a timestamp-ordered index does not directly organize keys by `DATE` output. Expression indexes or special optimizations might apply, so always verify the plan.

</details>

### Exercise 2 — Filtering a Single Day

Write a `WHERE` clause for orders on 2026-10-03 using a half-open interval.

<details>
<summary>Answer</summary>

~~~sql
WHERE ngay_dat >= :start_of_oct_03
  AND ngay_dat < :start_of_oct_04
~~~

Both parameters must be midnight timestamps in the target timezone and column data type.

</details>

### Exercise 3 — End-of-Day Boundary

Why can `BETWEEN '2026-10-03 00:00:00' AND '2026-10-03 23:59:59'` miss orders?

<details>
<summary>Answer</summary>

Because timestamps can contain fractional seconds after `23:59:59`. Use an exclusive upper bound at the start of Oct 04.

</details>

### Exercise 4 — Filtering a Year

Rewrite `YEAR(ngay_dat)=2026` as a time interval.

<details>
<summary>Answer</summary>

~~~sql
WHERE ngay_dat >= :start_2026
  AND ngay_dat < :start_2027
~~~

Compute year boundaries in the business timezone if timestamps are stored in UTC.

</details>

### Exercise 5 — Addition on a Column

Rewrite `tong_tien + 10000 > 500000` directly on the column within normal DECIMAL bounds.

<details>
<summary>Answer</summary>

~~~sql
WHERE tong_tien > 490000
~~~

Verify type equivalence, overflow limits, and NULL handling in the actual application.

</details>

### Exercise 6 — Preserving Code Semantics

`VARCHAR` column `ma_the` contains `'00123'` and `'123'`. Why is `WHERE ma_the = 123` dangerous?

<details>
<summary>Answer</summary>

Some DBMSs convert the string codes to numbers, treating both as `123`, losing leading-zero distinction and hurting string index usage. Use `WHERE ma_the = '00123'` and bind text properly.

</details>

### Exercise 7 — Conversion Side

Given an indexed `BIGINT` column and String input `'1001'`, how do these two forms differ?

~~~sql
WHERE ma_don = CAST(:id AS BIGINT)
WHERE CAST(ma_don AS VARCHAR(30)) = :id
~~~

<details>
<summary>Answer</summary>

The first leaves the `BIGINT` column bare and converts the input to a number. The second wraps `CAST` around the column, hurting `BIGINT` index usage and altering comparison rules to string semantics. Binding `BIGINT` directly is best for numeric IDs.

</details>

### Exercise 8 — JDBC Binding

Should a `BIGINT` column `ma_don` use `setLong` or `setString`?

<details>
<summary>Answer</summary>

Usually **`setLong`** for `BIGINT` numeric IDs. `setString` can trigger unintended implicit conversions or type resolution issues.

</details>

### Exercise 9 — String Identifiers

Should a `VARCHAR` column `ma_the` holding `'00123'` use `ps.setLong(123)` or `ps.setString("00123")`?

<details>
<summary>Answer</summary>

**`setString("00123")`**, because it is a string identifier whose leading zeros carry meaning.

</details>

### Exercise 10 — SQL Server CONVERT_IMPLICIT

What should you notice if an execution plan shows `CONVERT_IMPLICIT(int, ma_the, ...)` on an indexed `VARCHAR` column?

<details>
<summary>Answer</summary>

The column may be converted to `INT` row-by-row, risking conversion failures on non-numeric codes, altering semantics, and harming seeks/estimates. Compare bind types against column definitions, inspect seek vs. residual predicates, and measure the actual plan. Never jump to conclusions from a warning alone.

</details>

### Exercise 11 — SQL Server Unicode Parameters

Why should an indexed `VARCHAR` column compared against an `NVARCHAR` parameter have its plan inspected?

<details>
<summary>Answer</summary>

Type precedence and collation rules can trigger implicit conversion, affecting index usage. In some cases SQL Server can still seek; inspect `CONVERT_IMPLICIT` and the actual plan rather than assuming a full scan automatically.

</details>

### Exercise 12 — PostgreSQL Text Bind vs. BIGINT

Why can't a typed `TEXT` parameter always compare directly against `BIGINT` like an untyped literal?

<details>
<summary>Answer</summary>

PostgreSQL resolves operators and infers types for untyped literals, yet does not provide implicit casts between every pair of explicitly typed values. Bind `BIGINT` directly or `CAST` the parameter to `BIGINT`—never `CAST` the `BIGINT` column to `TEXT` casually.

</details>

### Exercise 13 — MySQL String vs. Number

Why can `WHERE ma_the = 123` on a `VARCHAR` column return multiple distinct codes?

<details>
<summary>Answer</summary>

MySQL can apply numeric comparison rules, making `'00123'` and `'123'` both match `123`. Never rely on numeric comparison to look up unique string identifiers.

</details>

### Exercise 14 — Oracle Text Codes

If a `VARCHAR2` column holds `'AB123'` and is compared against a `NUMBER` bind, what is the risk?

<details>
<summary>Answer</summary>

Oracle can apply `TO_NUMBER` on the `VARCHAR2` column side and raise **`ORA-01722: invalid number`**. Bind text for code columns; if values are truly numeric, use a proper numeric schema column with validation.

</details>

### Exercise 15 — Oracle Dates

Why can `WHERE ngay_dat = '03/10/2026'` be unsafe in Oracle?

<details>
<summary>Answer</summary>

Implicit date parsing depends on `NLS_DATE_FORMAT`, and equality against a `DATE` with non-zero time components misses part of the day. Use typed binds/date literals and `[start, next_day)` intervals.

</details>

### Exercise 16 — SQLite EXPLAIN

What command checks whether SQLite uses an index for a `SELECT`?

<details>
<summary>Answer</summary>

~~~sql
EXPLAIN QUERY PLAN
SELECT *
FROM khach_hang
WHERE email = ?;
~~~

Inspect `SEARCH`/`SCAN` and which index is referenced.

</details>

### Exercise 17 — LIKE Prefix

Compare B-tree usability for `LIKE 'sale%'` vs. `LIKE '%sale%'`.

<details>
<summary>Answer</summary>

`LIKE 'sale%'` can bound a prefix range under compatible DBMS collation/index rules. `LIKE '%sale%'` has no fixed prefix so standard B-trees cannot seek directly. Not every DBMS/collation optimizes prefix LIKE automatically.

</details>

### Exercise 18 — LIKE and User-Entered Wildcards

If a user wants to search for a literal `'_'` in an email, should you concatenate `'_'` directly into `LIKE`?

<details>
<summary>Answer</summary>

No. `'_'` is a single-character wildcard. Escape wildcards per DBMS syntax and bind parameters to avoid SQL injection.

</details>

### Exercise 19 — LOWER(email)

Is an index on `email` automatically equivalent to an index on `LOWER(email)`?

<details>
<summary>Answer</summary>

**No.** You may need an expression/function-based index, a computed/generated column, or a suitable case-insensitive collation.

</details>

### Exercise 20 — Vietnamese Collation

Does `LOWER` guarantee `"Hòa"` and `"Hoa"` compare equal?

<details>
<summary>Answer</summary>

**No.** `LOWER` only folds case per system rules; accent sensitivity, Unicode normalization, and collation are separate concerns. Define business semantics before designing indexes.

</details>

### Exercise 21 — COALESCE with NULLs

Is `COALESCE(so_luong,0)>=0` equivalent to `so_luong>=0`?

<details>
<summary>Answer</summary>

**No.** When `so_luong` is NULL, `COALESCE` returns 0 so the predicate is `TRUE`, whereas `so_luong>=0` yields `UNKNOWN`. The equivalent rewrite is:

~~~sql
WHERE so_luong >= 0
   OR so_luong IS NULL
~~~

matching the intent where NULL counts as 0.

</details>

### Exercise 22 — Oracle IS NULL

Why can't you assume a single-column B-tree index on a nullable column in Oracle always supports `WHERE col IS NULL`?

<details>
<summary>Answer</summary>

Oracle B-trees normally omit index entries when **all key columns are NULL**. In a single-column nullable index, NULL rows are absent; composite or function-based indexes can behave differently.

</details>

### Exercise 23 — Mismatched JOIN Types

One table stores `customer_id` as `BIGINT`, another as `VARCHAR`. What can happen on `JOIN`?

<details>
<summary>Answer</summary>

Implicit conversions or operator errors can occur, hurting index efficiency, cardinality estimates, and even match accuracy. Standardize foreign-key types in schema/staging.

</details>

### Exercise 24 — Composite Index

Given `(tenant_id,trang_thai,ngay_dat)`, which query fits better?

A. Only `WHERE ngay_dat BETWEEN :a AND :b`.  
B. `WHERE tenant_id=:tenant AND trang_thai='MOI' AND ngay_dat>=:a AND ngay_dat<:b`.

<details>
<summary>Answer</summary>

**B** fits the B-tree prefix much better: two leading equality conditions followed by a range on the third column. Actual plans still depend on statistics, data, and DBMS.

</details>

### Exercise 25 — Index Prefix

With `index(A,B,C)`, does `WHERE A=:a AND C=:c` definitely use `C` to bound a narrow seek range?

<details>
<summary>Answer</summary>

**Not guaranteed.** Omitting `B` may leave `C` as a residual filter or require special optimizations like skip scan. Inspect the DBMS access path.

</details>

### Exercise 26 — AND Order

Is rearranging `AND` predicates in `WHERE` text the primary way to optimize a composite index?

<details>
<summary>Answer</summary>

**No.** Index column order, optimizer predicate matching, data types, selectivity, and statistics matter far more than textual `AND` order.

</details>

### Exercise 27 — Selectivity

If `WHERE trang_thai='DA_GIAO'` returns 99% of the table, is an index seek/scan guaranteed faster than a table scan?

<details>
<summary>Answer</summary>

**No.** Reading most of a table via index + lookups can cost more than a sequential scan. The optimizer may rightly pick a scan.

</details>

### Exercise 28 — Index Covering

Why can selecting only columns contained in an index be cheaper than `SELECT *`?

<details>
<summary>Answer</summary>

It can avoid or reduce base-table lookups via a covering/index-only path, though details depend on MVCC, index layout, and DBMS. Never omit columns the application genuinely needs just to cut cost.

</details>

### Exercise 29 — Function-Based Index

Write a PostgreSQL expression index to optimize `LOWER(email)=LOWER(:email)`.

<details>
<summary>Answer</summary>

~~~sql
CREATE INDEX idx_kh_lower_email
ON khach_hang ((LOWER(email)));
~~~

Queries still need the matching expression and compatible types/collation, and the optimizer must judge it worthwhile.

</details>

### Exercise 30 — SQL Server Computed Column

What mechanism does SQL Server normally use to index `LOWER(email)` without PostgreSQL-style direct expression indexes?

<details>
<summary>Answer</summary>

Create an indexable **computed column** and index that column, for example:

~~~sql
ALTER TABLE dbo.khach_hang
ADD email_lower AS LOWER(email);

CREATE INDEX idx_lower_email
ON dbo.khach_hang (email_lower);
~~~

Verify determinism, precision, SET options, and version compatibility.

</details>

### Exercise 31 — Partial Index

Given PostgreSQL partial index `WHERE trang_thai='MOI'`, will a query using `trang_thai=:param` always use the index if runtime `:param='MOI'`?

<details>
<summary>Answer</summary>

**Not guaranteed.** The planner must prove at plan time that the query predicate implies the partial index predicate; unknown parameters and generic plans can prevent that proof.

</details>

### Exercise 32 — Partition Pruning

Column `ngay_dat` is the partition key. Why can `DATE(ngay_dat)=:d` be less favorable than timestamp range predicates?

<details>
<summary>Answer</summary>

Wrapping the partition key in an expression hinders deriving partition bounds; direct ranges enable clearer partition pruning. Some DBMSs recognize special conversions, so inspect the plan.

</details>

### Exercise 33 — Plan Skips the Index

`WHERE ma_don=:id` is already SARGable yet the optimizer picks a scan. Is the SQL definitely wrong?

<details>
<summary>Answer</summary>

**No.** Small tables, large result fractions, statistics, lookup costs, or parallel scan plans can make scans cheaper. Inspect actual rows/reads and measure before changing anything.

</details>

### Exercise 34 — EXPLAIN ANALYZE

Why should you never run `EXPLAIN ANALYZE UPDATE` casually on production?

<details>
<summary>Answer</summary>

In many DBMSs, `ANALYZE` **actually executes the DML**, modifying data. Test only in safe environments or controlled transactions with awareness of side effects.

</details>

### Exercise 35 — Money Types

Should a `DECIMAL(14,2)` column be bound from Java with `BigDecimal` or `double` when exact currency precision is needed?

<details>
<summary>Answer</summary>

**`BigDecimal` / `setBigDecimal`** is appropriate. `double` introduces binary representation error and can cause unwanted type coercions in comparisons.

</details>

### Exercise 36 — Putting Optimization Together

A query fetches orders for tenant `T1` on `2026-10-03` with status `MOI`. Index `(tenant_id,trang_thai,ngay_dat)` exists. Write an index-friendly `WHERE` clause and explain why.

<details>
<summary>Answer</summary>

~~~sql
SELECT ma_don, ngay_dat
FROM don_hang
WHERE tenant_id = :tenant_id
  AND trang_thai = 'MOI'
  AND ngay_dat >= :start_of_oct_03
  AND ngay_dat < :start_of_oct_04;
~~~

Two equality predicates match the leading index columns, followed by a bare range on `ngay_dat` without `DATE(ngay_dat)`, letting the optimizer seek the B-tree by prefix. Time boundaries and bind types must match timezone/schema; verify actual plans with `EXPLAIN`.

</details>

### Exercise 37 — Distinguishing Semantic Bugs from Plan Bugs

`VARCHAR` column `ma_the` contains `'00123'` and `'123'`. When `WHERE ma_the=123` accidentally returns two rows, is this purely a performance issue or also a correctness issue?

<details>
<summary>Answer</summary>

It is **both**: coercing codes to numbers makes two distinct codes both equal `123` and prevents efficient string index seeks. The proper fix starts by respecting that the code is `VARCHAR` and binding `'00123'` explicitly.

</details>

### Exercise 38 — A Design Decision

An app frequently searches employees by `UPPER(ten_hien_thi)`. Should you immediately create a function index?

<details>
<summary>Answer</summary>

Not necessarily. First confirm case/accent/Unicode/collation rules and selectivity. Then inspect `EXPLAIN`; if needed, create an expression index, generated/computed column, or suitable collation/search index while weighing write overhead.

</details>

## 44. Real-World Scenario: From Slow Query to Sound Design

Suppose an application has a `don_hang` table with tens of millions of rows and this SQL:

~~~sql
SELECT ma_don, ma_khach, ngay_dat, tong_tien
FROM don_hang
WHERE tenant_id = :tenant
  AND trang_thai = :status
  AND DATE(ngay_dat) = :day;
~~~

The app also binds `:tenant` as String, `:status` as String, and `:day` as a custom-formatted String.

### 44.1. Step-by-Step Analysis

**Semantic layer**

- Does `tenant` come from an authenticated security context?
- Are statuses normalized?
- Which timezone defines the user's calendar day?
- Are start/end-of-day boundaries computed accurately?

**Data layer**

- Are `tenant_id`/`trang_thai` `VARCHAR` or another type?
- Is `ngay_dat` `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, `DATETIME`, or another type?
- Are join keys, tenant keys, and collations consistent?

**Index layer**

- Does index `(tenant_id,trang_thai,ngay_dat)` exist?
- Are statistics up to date?
- What fraction of rows match that tenant/status/day?

**Query layer**

- `DATE(ngay_dat)` wraps an expression around the column.
- Binding `:day` as text risks DBMS/NLS/locale-dependent conversions.
- Selecting multiple columns may require heap/table lookups.

### 44.2. Rewriting

~~~sql
SELECT ma_don, ma_khach, ngay_dat, tong_tien
FROM don_hang
WHERE tenant_id = :tenant
  AND trang_thai = :status
  AND ngay_dat >= :start_time
  AND ngay_dat < :end_time;
~~~

In Java, compute `start_time`/`end_time` for the local calendar day, convert to the column's temporal type, and bind typed parameters instead of date strings.

### 44.3. Inspecting the Plan

Compare before/after plans for:
- Chosen index.
- `Index Cond` / `Seek Predicates`.
- Whether residual `DATE` conversion disappeared.
- Rows read vs. rows returned.
- Logical reads / CPU / time.
- Composite index prefix utilization.

### 44.4. Verifying Results

- Orders at exact `00:00` of the target day are included.
- Late-night orders with fractional seconds are included.
- Orders at exact `00:00` of the next day are excluded.
- Other tenants are never returned.
- Other statuses are never returned.
- Behavior across DST/timezone shifts holds.
- NULLs and invalid inputs follow policy.

**Never claim a query is "X times faster" without actually measuring.** A clean rewrite creates the opportunity for optimization—it is not a guarantee across every environment.

## 45. Core Summary

1. **SARGable** means a predicate allows the DBMS to use a search argument for index lookups; it does not guarantee the optimizer will pick an index.
2. For standard B-trees, prefer **direct comparisons between bare columns and compatible constants/parameters**, especially equalities and `[start,end)` ranges.
3. Functions like **`DATE`/`YEAR`/`LOWER`/`UPPER`/`COALESCE`/`CAST`** on columns can block base-index lookups unless the optimizer rewrites them or an expression index exists.
4. **Implicit conversion does not always hit the column side**. Consider column types, literals, binds, type precedence / operator resolution, collations, and DBMS rules.
5. Conversions on **indexed columns** are generally riskier than parameter conversions because they can transform many rows and break index key order.
6. **Identifiers** such as `00123`, phone numbers, and postal codes are not numbers; mismatched binds cause **wrong data**, not merely slowness.
7. **`BIGINT`** columns should receive typed numeric binds; **`VARCHAR`** code columns should receive text; **`DECIMAL`** money should use `BigDecimal`.
8. **SQL Server `CONVERT_IMPLICIT`**, **MySQL numeric-string coercion**, **Oracle `TO_NUMBER`/NLS**, **PostgreSQL operator typing**, and **SQLite affinity** obey distinct rules—never copy assumptions blindly across engines.
9. Filtering timestamps via **half-open intervals** is clearer semantically and index-friendly; handle timezones and DST properly.
10. **`LIKE 'abc%'`** can leverage prefix indexes under compatible rules; **`LIKE '%abc%'`** usually needs alternative search tools on large data.
11. **Composite** indexes depend heavily on column order: equality on the prefix followed by range is a strong pattern to test.
12. **Statistics, selectivity, covering indexes, lookup costs, partition pruning, and plan caching** also decide outcomes; even SARGable queries can scan.
13. When column expressions are genuinely required, consider **function-based / expression indexes** or **generated / computed columns** rather than fragile query tricks.
14. **`EXPLAIN` / actual plans** and logical read/row metrics are the basis for evaluation—never treat imagined plans as benchmarks.
15. Every rewrite must preserve **correctness on NULLs, boundary values, timezones, collations, scale, overflow, and leading-zero IDs**.
16. The right mental checklist asks: **is the indexed column transformed before comparison; what key range does the predicate bound; do bind types match columns; and did the actual plan confirm it?**

### Official References to Consult

Verify against your **exact DBMS and version** during implementation:

- **PostgreSQL Documentation:** Indexes, Indexes on Expressions, Index Types, Operator Classes, Collation, EXPLAIN, Statistics Used by the Planner, Type Conversion.
- **Microsoft Learn — SQL Server:** Data Type Precedence, CAST and CONVERT, Implicit Conversions, Execution Plans, Seek Predicates, Index Architecture, Computed Column Indexes, Parameter Sniffing.
- **MySQL Reference Manual:** Type Conversion in Expression Evaluation, EXPLAIN, Range Optimization, Functional Key Parts, Generated Column Indexes, Comparison Functions and Operators.
- **Oracle Database SQL Language Reference / Performance Tuning Guide:** Data Type Comparison Rules, Implicit Conversion, Function-Based Indexes, SQL Tuning, EXPLAIN PLAN and DBMS_XPLAN.
- **SQLite Documentation:** Datatypes In SQLite, Comparison Expressions, EXPLAIN QUERY PLAN, Indexes On Expressions, Query Planner, LIKE Optimization.
- **Java JDBC:** PreparedStatement, typed setters, temporal types and BigDecimal.

**Final message:** An index only pays off when **how keys are stored**, **how predicates are written**, **parameter data types**, and **the optimizer's chosen plan** work in harmony. Tune using clear queries, avoid unnecessary implicit conversions, and verify with execution plans—while always safeguarding business correctness.
