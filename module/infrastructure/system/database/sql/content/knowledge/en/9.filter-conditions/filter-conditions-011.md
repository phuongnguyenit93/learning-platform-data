# Testing Conditions on Boundary Values and Edge-Case Data in SQL

> **Module:** Database SQL  
> **Chapter:** Filter Conditions  
> **Lesson:** Testing Conditions on Boundary Values and Edge-Case Data

A SQL statement can be syntactically valid and produce reasonable results on ordinary data, yet still fail on the exact rows near boundaries: values equal to a threshold, end-of-day instants, empty strings, `NULL` values, tiny decimals, accented characters, or records violating business rules. This lesson shows how to **design test data and determine expected outcomes** for filter conditions, especially `WHERE`, `JOIN ... ON`, and `HAVING` clauses.

## 1. Objectives

After this lesson, you can:

- Identify **boundaries** in a SQL condition: equal to the threshold, just below it, just above it, and start/end of a range.
- Distinguish **inclusive bounds** from **exclusive bounds** when using `=`, `<`, `<=`, `>`, `>=`, and `BETWEEN`.
- Propose intentional test data instead of randomly picking a few "normal" rows.
- Predict accurately how `WHERE` handles **`TRUE`, `FALSE`, and `UNKNOWN`**, especially when columns contain `NULL`.
- Spot edge cases in numbers, text, Unicode, dates/times, data types, and relationships between tables.
- Test `AND`, `OR`, `NOT`, `IN`, `NOT IN`, `LIKE`, `EXISTS`, and `JOIN` conditions at boundary cases.
- Write independent test queries with **specific expected outcomes**, distinguishing data bugs from SQL bugs.
- Apply boundary-value thinking to search-filter design, integration testing, and DBMS version upgrades.

## 2. Why test boundary data?

Suppose a store wants orders with total amount **from 100,000 VND and up**. The natural SQL is:

~~~sql
SELECT ma_don_hang, tong_tien
FROM don_hang
WHERE tong_tien >= 100000;
~~~

If you only test with **200000**, the query returns the order as expected. Yet a very common mistake is accidentally writing:

~~~sql
WHERE tong_tien > 100000
~~~

Both queries select 200000, so an ordinary-value test misses the bug. Only when testing **exactly 100000** does the difference show up:

- **tong_tien = 99999.99:** fails the threshold in both queries.
- **tong_tien = 100000.00:** passes `>=` but fails `>`.
- **tong_tien = 100000.01:** passes both queries.

That is the idea behind **boundary value analysis**: focusing on the points where a condition's outcome **can flip from included to excluded**.

Testing **edge cases / exceptional data** adds cases such as `NULL`, empty strings, leading/trailing spaces, negative prices, malformed types, orphaned relationship records, or timestamps landing right on day boundaries. Boundary values are not necessarily invalid; for example, a price of exactly 100000 is completely valid yet frequently filtered wrongly.

## 3. A running illustrative dataset

Suppose the **don_hang** table has these columns:

| Column | Intended data type | Meaning |
|---|---|---|
| **ma_don_hang** | INTEGER, primary key | Unique order ID, NOT NULL |
| **trang_thai** | VARCHAR(20) | PAID, PENDING, CANCELLED... |
| **tong_tien** | DECIMAL(12,2), nullable | Total amount in VND |
| **email** | VARCHAR(120), nullable | Customer email |
| **tao_luc** | TIMESTAMP, nullable | Order creation timestamp |

Test dataset:

| ID | Status | Total Amount | Email | Created At |
|---:|---|---:|---|---|
| 1 | PAID | 0.00 | an@example.com | 2026-03-01 00:00:00 |
| 2 | PAID | 99999.99 | binh@example.com | 2026-03-31 23:59:59 |
| 3 | PAID | 100000.00 | NULL | 2026-04-01 00:00:00 |
| 4 | PAID | 100000.01 | empty string | 2026-03-15 12:00:00 |
| 5 | CANCELLED | NULL | chi@example.com | NULL |
| 6 | PAID | -1.00 | dung@example.com | 2026-02-28 23:59:59 |
| 7 | PAID | 500000.00 | hoa@example.com | 2026-04-05 10:00:00 |
| 8 | PENDING | 100000.00 | em@example.com | 2026-03-20 09:00:00 |
| 9 | PAID | 100000.00 | lan@example.com | 2026-03-21 09:00:00 |
| 10 | PAID | 100000.00 | has leading/trailing spaces | 2026-03-30 14:00:00 |

This is **intentionally designed test data**, not a claim that a real system should allow negative order amounts or missing creation times. Values like **-1.00** and **NULL** are included to observe behavior when data deviates from expectations.

In the examples, **tao_luc** is assumed to store timestamps under a single consistent time zone convention. If a system uses timezone-aware types or stores UTC instants, time-boundary conversions must follow the corresponding rules.

**Portability note:** some DBMSs (notably traditional Oracle Database) treat empty strings as `NULL`. Therefore, tests that must **distinguish empty strings from `NULL`** should be run on the target DBMS; do not assume identical outcomes everywhere.

### 3.1. Creating the table for a test environment

You can start from this illustrative schema and adjust type syntax per DBMS:

~~~sql
CREATE TABLE don_hang (
    ma_don_hang INTEGER PRIMARY KEY,
    trang_thai VARCHAR(20) NOT NULL,
    tong_tien DECIMAL(12, 2),
    email VARCHAR(120),
    tao_luc TIMESTAMP
);
~~~

`TIMESTAMP` types, constraints, and date/time literal syntax differ across DBMSs. The data tables above describe **the logical values to load**, avoiding dependence on a date literal syntax valid in only one dialect.

When building real test suites, create data in a **dedicated test database**, using appropriate transactions or setup/teardown mechanisms. Never run sample seed/edit/delete operations against a production database.

## 4. The three-point technique around a threshold

For a condition **x >= B**, test at least:

1. The valid value immediately **below** B.
2. The value **equal to** B.
3. The valid value immediately **above** B.

Suppose `x` is **DECIMAL(12,2)**, threshold `B = 100000.00`, and the smallest data increment is `0.01`:

| Value of x | x >= 100000 | x > 100000 |
|---:|---|---|
| 99999.99 | FALSE | FALSE |
| 100000.00 | TRUE | FALSE |
| 100000.01 | TRUE | TRUE |

A query filtering "at least 100000":

~~~sql
SELECT ma_don_hang, tong_tien
FROM don_hang
WHERE tong_tien >= 100000
ORDER BY ma_don_hang;
~~~

On the sample data, the selected IDs are **3, 4, 7, 8, 9, 10**. Order 2 is below the threshold by `0.01`; IDs 3, 8, 9, 10 equal the threshold; ID 4 is `0.01` above.

**Not every data type has a simple adjacent step.** For `INTEGER`, points around the threshold are `B−1`, `B`, `B+1`. For `DECIMAL` with two decimal places, the step is usually `0.01`. For `FLOAT`/`DOUBLE`, representable binary values are not evenly spaced and carry rounding error, so never pick an arbitrary "epsilon" and assume it acts as the next adjacent value in all cases.

### 4.1. Comparisons right at the boundary

| Condition | 99999.99 | 100000.00 | 100000.01 |
|---|---|---|---|
| x > 100000 | Exclude | Exclude | Select |
| x >= 100000 | Exclude | Select | Select |
| x < 100000 | Select | Exclude | Exclude |
| x <= 100000 | Select | Select | Exclude |
| x = 100000 | Exclude | Select | Exclude |
| x <> 100000 | Select | Exclude | Select |

In this table, **Select** means the condition is TRUE and `WHERE` keeps the row; **Exclude** means FALSE. If **x = NULL**, those standard comparisons yield **UNKNOWN** and the row is also excluded by `WHERE`.

## 5. Testing both ends of an interval

An interval has four ways to be defined:

| Interval | SQL expression | Includes lower end? | Includes upper end? |
|---|---|---|---|
| [A, B] | x >= A AND x <= B | Yes | Yes |
| [A, B) | x >= A AND x < B | Yes | No |
| (A, B] | x > A AND x <= B | No | Yes |
| (A, B) | x > A AND x < B | No | No |

Square brackets and parentheses in the table are **mathematical interval notation**, not SQL syntax to type directly into `WHERE`.

Suppose the requirement is "orders with total amount **from 100000 and less than 500000**":

~~~sql
SELECT ma_don_hang, tong_tien
FROM don_hang
WHERE tong_tien >= 100000
  AND tong_tien < 500000
ORDER BY ma_don_hang;
~~~

Result: **3, 4, 8, 9, 10**.

Boundary points worth testing:

| Value | Selected? | Reason |
|---:|---|---|
| 99999.99 | No | Below lower bound |
| 100000.00 | Yes | Lower bound is inclusive |
| 100000.01 | Yes | Lies inside |
| 499999.99 | Yes | Just inside upper bound |
| 500000.00 | No | Upper bound is excluded |
| 500000.01 | No | Exceeds upper bound |
| NULL | No | Comparison is not TRUE |

The sample dataset includes ID 7 at **500000.00**, catching the bug of writing **`<= 500000`** instead of **`< 500000`**.

### 5.1. BETWEEN includes both ends

~~~sql
SELECT ma_don_hang, tong_tien
FROM don_hang
WHERE tong_tien BETWEEN 100000 AND 500000
ORDER BY ma_don_hang;
~~~

In standard range-condition semantics, this is equivalent to:

~~~sql
WHERE tong_tien >= 100000
  AND tong_tien <= 500000
~~~

The result adds **ID 7** compared to the half-open interval. Therefore, **`BETWEEN` is unsuitable when the upper bound must be exclusive**.

### 5.2. When interval endpoints are reversed

Suppose a filter receives **min = 500000** and **max = 100000**. The query:

~~~sql
WHERE tong_tien BETWEEN 500000 AND 100000
~~~

does not automatically swap the two endpoints. For ordinary numeric values, no row satisfies it. At the application layer, decide explicitly: reject the invalid filter, ask the user to fix it, or intentionally swap the bounds if product rules call for that. Returning an empty set should not be treated as clear enough error handling for every application.

### 5.3. Empty intervals and single-point intervals

For numeric `x`:

~~~sql
WHERE x >= 100000 AND x < 100000
~~~

is an empty interval: no non-`NULL` value satisfies it. Meanwhile:

~~~sql
WHERE x >= 100000 AND x <= 100000
~~~

selects only `x` equal to exactly `100000`.

These two cases matter when users enter **min = max**. "Exactly equal to 100000" needs inclusive bounds, whereas "from 100000 to before 100000" forms an empty interval.

## 6. NULL data: a boundary not on the number line

`NULL` is not a tiny number, a huge number, 0, or an empty string. It is a marker indicating **no value** exists at that position.

With **tong_tien = NULL**:

~~~sql
tong_tien >= 0       -- UNKNOWN
tong_tien < 0        -- UNKNOWN
tong_tien = NULL     -- UNKNOWN
tong_tien <> 0       -- UNKNOWN
NOT (tong_tien > 0)  -- UNKNOWN
~~~

The **`WHERE` clause retains only rows where the condition is TRUE**. Both FALSE and UNKNOWN are discarded. Thus:

~~~sql
-- Fails to find rows missing an amount as intended.
SELECT ma_don_hang
FROM don_hang
WHERE tong_tien = NULL;
~~~

The right form is:

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE tong_tien IS NULL;
~~~

On the sample data, the result contains **ID 5**.

To retrieve rows that have a total amount:

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE tong_tien IS NOT NULL
ORDER BY ma_don_hang;
~~~

The result includes all IDs except **5**.

### 6.1. Compact truth table

| P | Q | P AND Q | P OR Q |
|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

And **NOT UNKNOWN = UNKNOWN**.

Example with ID 5:

~~~sql
WHERE tong_tien < 100000
   OR trang_thai = 'CANCELLED'
~~~

For ID 5, the left side is UNKNOWN and the right side is TRUE, so **UNKNOWN OR TRUE = TRUE**: ID 5 is kept.

If you change `OR` to `AND`, the result is **UNKNOWN AND TRUE = UNKNOWN**: ID 5 is dropped.

### 6.2. Negation does not bring NULL back automatically

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE NOT (tong_tien >= 100000)
ORDER BY ma_don_hang;
~~~

This selects **known** amounts under 100000: **IDs 1, 2, 6**. ID 5 with `NULL` total is still excluded.

If the business requirement is "not yet confirmed to have a total of 100000 or more", including missing amounts:

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE tong_tien < 100000
   OR tong_tien IS NULL
ORDER BY ma_don_hang;
~~~

Result: **1, 2, 5, 6**.

The two sets—"definitely below threshold" and "not confirmed to meet threshold"—differ in how missing data is treated.

### 6.3. Be careful with COALESCE

~~~sql
WHERE COALESCE(tong_tien, 0) < 100000
~~~

This selects **1, 2, 5, 6** because it explicitly replaces `NULL` with `0`. That fits if the business rule says "when total is missing, treat it provisionally as 0", yet if `NULL` means unconfirmed data, this approach **masks missing data**.

When testing, include at least one **genuine 0** row (ID 1) and one **NULL** row (ID 5) to catch accidental merging of the two cases.

## 7. Exceptional numeric data: negative, zero, huge, and precision errors

### 7.1. Negative values and zero

Suppose an order's total amount may be 0 but must never be negative. Business boundaries are:

| Value | Expected state | Testing hint |
|---:|---|---|
| -0.01 | Invalid | Blocked on insert, or caught by audit query? |
| 0.00 | Valid | Condition `>= 0` must keep the row |
| 0.01 | Valid | Condition `> 0` must keep the row |
| NULL | Depends on rules | `NOT NULL` or missing-data handling |

Query to detect negative amounts:

~~~sql
SELECT ma_don_hang, tong_tien
FROM don_hang
WHERE tong_tien < 0;
~~~

The result has **ID 6** with **-1.00**.

This query does not catch `NULL`, because `NULL < 0` is UNKNOWN. If you need all records **needing review because total is negative or missing**:

~~~sql
SELECT ma_don_hang, tong_tien
FROM don_hang
WHERE tong_tien < 0
   OR tong_tien IS NULL
ORDER BY ma_don_hang;
~~~

Result: **5, 6**.

To prevent negative totals at write time, declare a constraint:

~~~sql
ALTER TABLE don_hang
ADD CONSTRAINT ck_tong_tien_khong_am
CHECK (tong_tien >= 0);
~~~

This is illustrative syntax; adapt it to the specific DBMS. A standard **`CHECK` rejects only FALSE and can accept UNKNOWN**, so if a total is mandatory, add **`NOT NULL`**. In the current test dataset, ID 6 violates this constraint; it cannot be applied directly until invalid data is cleaned up.

### 7.2. Precision and scale of DECIMAL

`DECIMAL(12,2)` specifies up to 12 total digits with 2 digits after the decimal point in engines using standard `DECIMAL` semantics. For example, the largest positive value in that range is **9999999999.99**; verify exact limits against your column type and DBMS.

When testing boundary values of a **stored column**, distinguish:

- **Type domain boundaries:** can huge or tiny amounts be stored?
- **Business-rule boundaries:** e.g. total must be non-negative and not exceed 500 million.
- **Filter boundaries:** e.g. select only orders from 100000 to under 500000.
- **Arithmetic boundaries:** multiplying quantity by unit price can overflow, round, or alter scale.

For a value with **more than two decimal places** such as `100000.005`, the DBMS may round, error, or convert under its own rules when writing to `DECIMAL(12,2)`. Never compare query results before confirming **the exact stored value**.

### 7.3. FLOAT and DOUBLE: nearly equal is not necessarily equal

If a column uses binary floating-point types **FLOAT/REAL/DOUBLE**, calculations like **0.1 + 0.2** may not produce a value represented identically to **0.3**.

Illustrative risky condition:

~~~sql
WHERE diem_tinh_toan = 0.3
~~~

Rows whose score was computed in binary floating-point may fail equality even though rounded display output looks like `0.3`.

Identify the nature of your data:

- For currency and values requiring exact fixed decimal fractions, prefer `DECIMAL`/`NUMERIC` with defined rounding rules.
- For `FLOAT`/`DOUBLE` measurements, if the domain permits tolerance, design a principled tolerance range such as **`ABS(x - B) <= epsilon`**, choosing `epsilon` based on magnitude and required precision.
- Never assume one `epsilon` works for every scale or calculation.
- Arithmetic expressions on columns in `WHERE` can affect index usage; optimize only after confirming equivalent semantics.

### 7.4. Overflow, casting, and malformed source data

In ingestion pipelines, prices may initially arrive in a text column like **`gia_nhap = '100,000'`**, **`'100000đ'`**, **`'N/A'`**, or **`'1e20'`**. Such strings are not valid `DECIMAL` values in every DBMS.

Do not expect SQL to convert types safely on its own:

~~~sql
-- Illustrating the risk if tong_tien_text contains a non-numeric string.
SELECT *
FROM du_lieu_nhap
WHERE CAST(tong_tien_text AS DECIMAL(12, 2)) >= 100000;
~~~

Depending on DBMS and configuration, casting may throw an error, truncate, round, or produce unpredictable results. Validate format **before casting**, define rules for invalid rows, and test with the exact driver/version. Some engines offer **`TRY_CAST`/`SAFE_CAST`** or equivalents, though naming and behavior vary.

**Do not rely on the written order of two `AND` conditions as a guarantee against cast errors**, because the optimizer can change physical evaluation order.

## 8. Time: start of day, end of day, and month boundaries

Time filtering is especially error-prone because a column can store **dates** or **dates with time**, with precision to seconds, milliseconds, microseconds, or finer.

### 8.1. Common mistake with end of day

Requirement: "Find orders created in March 2026."

A risky way to write it if **tao_luc** is `TIMESTAMP`:

~~~sql
-- Does not cover all of Mar 31 if the upper bound is start of day.
WHERE tao_luc BETWEEN :dau_thang AND :cuoi_ngay_31
~~~

If **`:cuoi_ngay_31`** is bound to **`2026-03-31 00:00:00`**, then the order at **`2026-03-31 23:59:59`** (ID 2) is missed.

A clearer and generally safer pattern is a **half-open interval**:

~~~sql
SELECT ma_don_hang, tao_luc
FROM don_hang
WHERE tao_luc >= ?
  AND tao_luc < ?
ORDER BY tao_luc, ma_don_hang;
~~~

In JDBC, bind the two parameters as:

- Lower bound: **2026-03-01 00:00:00**.
- Upper bound: **2026-04-01 00:00:00**.

On the sample data, the result is IDs **1, 2, 4, 8, 9, 10**.

### 8.2. Time-boundary test table

| Timestamp | Belongs to `[2026-03-01 00:00:00, 2026-04-01 00:00:00)`? |
|---|---|
| 2026-02-28 23:59:59 | No |
| 2026-03-01 00:00:00 | Yes |
| 2026-03-31 23:59:59 | Yes |
| 2026-03-31 23:59:59.999 | Yes, if storage type supports fractional seconds |
| 2026-04-01 00:00:00 | No |
| 2026-04-01 00:00:00.001 | No |
| NULL | No |

The goal is testing boundaries **right at the month transition**, without guessing "the last second of the day" for every engine. Using **`<= '2026-03-31 23:59:59'`** still misses records with fractional seconds after `23:59:59`.

### 8.3. DATE vs. TIMESTAMP

With a **`DATE`** column storing only calendar dates, all of March can be expressed as **2026-03-01 to 2026-03-31**. With a **`TIMESTAMP`** column, the safe approach is usually `[start of month, start of next month)` because multiple timestamps occur on the same date.

Never pass untyped date strings and depend on the DBMS guessing under locale/date-format settings. In applications, bind properly typed date/time parameters through the data-access API.

### 8.4. Time zones, local dates, and Daylight Saving Time

A timestamp **`2026-03-01 00:00:00`** does not always designate a single absolute instant: it can represent local time in Hanoi, New York, or UTC. The same event can fall on different calendar dates when displayed in different time zones.

If business rules ask for "orders created on the **user's local date**":

1. Identify the **IANA time zone** of the user or business unit, e.g. **Asia/Ho_Chi_Minh**.
2. Compute the start of the local day and the start of **the next day** in that time zone.
3. Convert both instants to the unified timestamp type used for storage/querying.
4. Filter using **`>= start of day`** and **`< start of next day`**.

Not every local day is exactly 24 hours long in regions observing Daylight Saving Time (DST). Therefore, never assume adding 24 hours in UTC always yields the start of the next local day.

### 8.5. System clocks, future timestamps, and missing data

Besides month/day boundaries, also test:

- **tao_luc = NULL** (ID 5).
- Timestamps **before the system was supposed to be live**.
- Timestamps **in the future** relative to test execution time (requires fixing the test clock).
- Records created **at the exact expiration instant**.
- Multiple records sharing the same timestamp with different IDs.
- Skew between **application send time** and **DBMS write time**.

A test depending directly on **`CURRENT_TIMESTAMP`** can produce different results when run at different times. For repeatable test suites, pass "now" as a fixed value or use the application's clock abstraction/mocking.

## 9. Strings and edge-case text data

Text filters are commonly affected by **collation**, Unicode, whitespace, letter case, diacritics, and wildcards.

### 9.1. NULL, empty strings, and whitespace-padded strings

Different cases to test:

| `email` column value | Possible meaning |
|---|---|
| NULL | No email data yet |
| '' | Empty string (if DBMS distinguishes it) |
| ' ' | Single space |
| '  mai@example.com  ' | Leading/trailing spaces |
| 'an@example.com' | Ordinary string |

The query:

~~~sql
SELECT ma_don_hang, email
FROM don_hang
WHERE email IS NULL;
~~~

finds **ID 3** on engines that distinguish `NULL` from empty strings. On some engines (such as traditional Oracle), empty strings are treated as `NULL`, so behavior for ID 4 can differ.

If the requirement is "email must not be blank after stripping spaces", state the rule clearly. One query pattern:

~~~sql
SELECT ma_don_hang, email
FROM don_hang
WHERE email IS NULL
   OR TRIM(email) = '';
~~~

On DBMSs distinguishing `NULL` from empty strings, this detects **IDs 3 and 4**. It does not select ID 10 because that string still has content after `TRIM`. Still, test `TRIM` behavior and which whitespace characters are stripped on your DBMS; tabs, newlines, non-breaking spaces, and other Unicode whitespace may not be trimmed like ASCII spaces.

If you want to catch strings containing **only Unicode whitespace**, the application may need to normalize text under business rules before storage rather than relying on default `TRIM`.

### 9.2. Case sensitivity and Vietnamese diacritics

Look at the condition:

~~~sql
WHERE ten_san_pham = 'Cà phê'
~~~

Whether **`'Cà phê'`**, **`'cà phê'`**, and **`'Ca phe'`** count as equal depends on the DBMS's **collation** or text-comparison settings. Many databases have options for **case sensitivity** and **accent sensitivity**; defaults are not uniform.

Test data should include at least:

- Same word in different letter cases.
- With and without diacritics.
- Strings with accented characters at the start/end.
- Visually identical Unicode forms encoded with different code-point sequences.
- Characters outside basic Latin if the app supports multiple languages.

For instance, an accented letter may be encoded as a **precomposed character** or a **base character plus combining mark**, and comparison depends on Unicode normalization and collation. Two strings that look identical on screen do not always share the same byte representation.

**Testing rule:** never assert "it must match" from intuition alone; first determine whether search requires case sensitivity, accent sensitivity, and Unicode normalization.

### 9.3. String length and trailing whitespace

Some DBMSs or `CHAR` types apply space-padding rules; equality on strings with trailing spaces can differ from byte-level comparison. Tests should distinguish:

- `VARCHAR` storing **`'abc'`**.
- `VARCHAR` storing **`'abc '`**.
- Fixed-length `CHAR` storing **`'abc'`**.
- Strings with multiple leading/trailing spaces.
- Strings exceeding the column limit by one character (if truncated or rejected).

Avoid fuzzy string comparison on values acting as **identifiers**, such as verification tokens, product codes, or hashes. Such values often require strict byte matching or an explicit binary collation.

## 10. LIKE: testing %, _, escape characters, and user input

**LIKE** supports string patterns where:

- **`%`** matches zero or more characters.
- **`_`** matches one character according to DBMS rules.

Example:

~~~sql
SELECT ma_don_hang, email
FROM don_hang
WHERE email LIKE '%@example.com'
ORDER BY ma_don_hang;
~~~

This illustrates finding emails ending with **`@example.com`**, yet for `NULL` emails `LIKE` yields UNKNOWN and excludes the row. The email with trailing whitespace after **`.com`** (ID 10) fails the suffix match as expected; space comparison and collation still depend on the DBMS, so base expectations on the actual engine.

### 10.1. Boundary data for LIKE

For the pattern **`'AB%'`**, test:

| Data | Test purpose |
|---|---|
| 'AB' | `%` matches 0-length suffix |
| 'ABC' | `%` matches one character |
| 'ABCD' | `%` matches multiple characters |
| 'A' | Missing one required character |
| 'XAB' | Right substring, wrong prefix position |
| '' | Empty string |
| NULL | `LIKE` does not return TRUE |
| 'ab' | Depends on case-sensitivity rules |
| 'AB%' | Literal `%` character in data |

For the pattern **`'AB_'`**, `'AB'` fails because `_` requires one character; `'ABC'` matches; `'ABCD'` fails due to one extra character.

### 10.2. When users want to search for literal % or _

Suppose a user enters **`'20%'`** and wants to find a **literal** percent sign rather than using it as a wildcard. The application must escape special characters when constructing the `LIKE` pattern.

Illustrative SQL:

~~~sql
SELECT ten_san_pham
FROM san_pham
WHERE ten_san_pham LIKE '%!%%' ESCAPE '!';
~~~

Here **`!%`** is a literal percent sign, while the two outer `%` signs are wildcards. Escape rules and driver parameter passing must be tested for your dialect.

**Note:** `PreparedStatement` prevents SQL injection for parameter values, yet it does not automatically turn `%` or `_` inside a `LIKE` parameter into ordinary characters. **SQL parameterization** and **escaping wildcards per search intent** solve two different problems.

## 11. AND, OR, NOT: boundary cases in combined logic

Common bugs lie not in a single comparison operator, but in how conditions are combined.

Requirement: "Select **PAID** orders with total amount **from 100000 to under 500000**."

~~~sql
SELECT ma_don_hang, trang_thai, tong_tien
FROM don_hang
WHERE trang_thai = 'PAID'
  AND tong_tien >= 100000
  AND tong_tien < 500000
ORDER BY ma_don_hang;
~~~

Result: **3, 4, 9, 10**.

The sample dataset intentionally includes:

- **ID 8:** amount equals `100000` yet status is **PENDING**—must be excluded.
- **ID 7:** status is **PAID** yet amount equals `500000`—must be excluded.
- **IDs 3, 9, 10:** PAID and amount equals `100000`—must be kept.
- **ID 4:** PAID and amount just above threshold—must be kept.
- **ID 5:** total is `NULL` and status is CANCELLED—must not be kept.
- **ID 6:** PAID yet negative amount—must not be kept.

### 11.1. Testing parentheses when mixing AND and OR

Consider the requirement: "Select PAID orders totaling 100000 or more **or** PENDING orders requiring monitoring regardless of price."

Intended form:

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE (trang_thai = 'PAID' AND tong_tien >= 100000)
   OR trang_thai = 'PENDING'
ORDER BY ma_don_hang;
~~~

Result: **3, 4, 7, 8, 9, 10**.

Yet if written as:

~~~sql
WHERE trang_thai = 'PAID'
  AND (tong_tien >= 100000 OR trang_thai = 'PENDING')
~~~

it **fails to select ID 8**, because the outer condition forces `trang_thai` to be PAID. Shifting parentheses can turn one business rule into something completely different.

### 11.2. Condition coverage across multiple branches

Given conditions A, B, and C, a strong test suite includes rows where:

1. **Only A holds**, B/C fail.
2. **Only B holds**, A/C fail.
3. **Only C holds**, A/B fail.
4. **Both A and B hold**.
5. **None hold**.
6. **One branch is UNKNOWN** due to `NULL`, while others are TRUE/FALSE.
7. **Right on a boundary** of a comparison inside a branch.

You do not need every combination when there are many conditions. Use **equivalence partitioning**, **boundary value analysis**, and isolating one key condition at a time to build a compact bug-catching suite.

### 11.3. Do not rely on AND/OR to guarantee evaluation order

Look at a division-by-zero risk:

~~~sql
-- Do not treat written order as a guarantee that division is always safe.
WHERE so_luong <> 0
  AND tong_tien / so_luong > 1000
~~~

The SQL optimizer can rewrite expressions; error handling and evaluation safety should not rely on "left side runs first" as a universal guarantee.

One way to avoid a zero divisor is:

~~~sql
WHERE tong_tien / NULLIF(so_luong, 0) > 1000
~~~

When `so_luong = 0`, **`NULLIF(so_luong, 0)`** returns `NULL`, division typically yields `NULL`, and the comparison yields UNKNOWN, filtering the row out. Still verify quantity validity, types, and other errors on your actual DBMS.

## 12. IN and NOT IN with empty sets, duplicates, and NULL

### 12.1. IN does not require each value to appear only once

~~~sql
WHERE trang_thai IN ('PAID', 'PAID', 'PENDING')
~~~

Semantically, repeating **PAID** in the list does not duplicate any order in the output. A row can match multiple elements, yet `WHERE` simply decides whether to keep that row.

Test data should include rows that:

- Match the first element.
- Match the last element.
- Match no element.
- Have a `NULL` column value.
- Differ in case or contain spaces.
- Come from an empty input list at the application layer.

### 12.2. Empty lists

~~~sql
WHERE ma_don_hang IN ()
~~~

is not uniformly supported SQL syntax and is usually rejected. If the application receives an empty ID list, define a clear **contract**:

- "Return only IDs in the list" with an empty list → return zero rows.
- "If no IDs are selected, disable the ID filter" → omit the ID condition.

Two different meanings yield two different queries. Application code must never blindly emit `IN ()`.

### 12.3. NOT IN encountering NULL

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE ma_don_hang NOT IN (2, NULL);
~~~

For any ID other than 2, comparing against `NULL` produces UNKNOWN; **`NOT IN`** yields UNKNOWN, so `WHERE` drops the row. ID 2 makes `IN` TRUE and `NOT IN` FALSE, so it is also dropped. The result is **empty**.

This is a critical pitfall when a list comes from a subquery over a nullable column:

~~~sql
-- Risky if s.ma_don_hang contains NULL.
SELECT d.ma_don_hang
FROM don_hang d
WHERE d.ma_don_hang NOT IN (
    SELECT s.ma_don_hang
    FROM don_bi_chan s
);
~~~

For "no matching blocked record", you can write:

~~~sql
SELECT d.ma_don_hang
FROM don_hang d
WHERE NOT EXISTS (
    SELECT 1
    FROM don_bi_chan s
    WHERE s.ma_don_hang = d.ma_don_hang
);
~~~

Because **`d.ma_don_hang`** is a non-`NULL` primary key in the illustrative model, this expresses "no matching row exists" cleanly, and `NULL`s in the subquery column do not wipe out all outer rows. If the outer column can be `NULL`, re-verify the business matching rules.

## 13. JOIN conditions: orphaned records and NULL keys

Suppose we add two tables:

**khach_hang**

| ma_khach_hang | ten_khach_hang |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |

**don_hang_khach**

| ma_don_hang | ma_khach_hang | trang_thai |
|---:|---:|---|
| 101 | 1 | PAID |
| 102 | 1 | PENDING |
| 103 | 2 | CANCELLED |
| 104 | NULL | PAID |

Order 104 intentionally has a `NULL` customer ID to test missing-relationship edge cases.

### 13.1. INNER JOIN matches only when ON is TRUE

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
JOIN don_hang_khach d
    ON d.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang, d.ma_don_hang;
~~~

The result includes **(1,101)**, **(1,102)**, and **(2,103)**.

Order **104** matches no customer row because **`NULL = k.ma_khach_hang`** evaluates to UNKNOWN. Customer Chi (3) has no matching order either. Pairs where `ON` is FALSE or UNKNOWN are excluded by `INNER JOIN`.

### 13.2. LEFT JOIN: the boundary of "no matching order exists"

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang, d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang_khach d
    ON d.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang, d.ma_don_hang;
~~~

The query retains customer Chi, with **`d.ma_don_hang = NULL`** due to having no match. That `NULL` is **synthesized by the outer join**, not necessarily a `NULL` stored in the orders table.

To find customers with no orders at all:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang_khach d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

Result: **Chi (3)**.

An important test case distinguishes "customers **with orders, but no PAID order**" from "customers **with no orders at all**." Adjust the `EXISTS`/`NOT EXISTS` condition accordingly.

### 13.3. Moving a condition from ON to WHERE can alter results

Goal: "keep all customers, attaching PAID orders if present."

~~~sql
SELECT k.ten_khach_hang, d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang_khach d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID';
~~~

The logical result is **An — 101**, **Bình — NULL**, **Chi — NULL**.

If you move **`d.trang_thai = 'PAID'`** into `WHERE`, Bình and Chi disappear. For Chi, the order columns are `NULL`, so `WHERE` gets UNKNOWN; for Bình, the CANCELLED order makes the condition FALSE. Test data needs both **no orders** and **orders with another status** to catch this bug.

## 14. Duplicate data, one-to-many relationships, and filters

One left-table row can match multiple right-table rows. Consequently:

~~~sql
SELECT k.ma_khach_hang, d.ma_don_hang
FROM khach_hang k
JOIN don_hang_khach d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE k.ma_khach_hang = 1;
~~~

returns **two rows** for customer An, because of orders 101 and 102.

If the application wants "customers with at least one order" without duplicating customer rows, use `EXISTS`:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE EXISTS (
    SELECT 1
    FROM don_hang_khach d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

Testing cases with **0, 1, and multiple related rows** clearly separates `JOIN` queries from `EXISTS` queries.

If unexpected duplicates appear, determine whether it is a data bug or a model property. **`SELECT DISTINCT`** removes duplicates from output, yet does not fix duplicated source records or missing uniqueness constraints.

## 15. Conditions with aggregates and HAVING

`WHERE` filters **input rows**, whereas `HAVING` filters **groups after `GROUP BY`** in the logical query model.

Suppose we want statuses with at least **two orders**:

~~~sql
SELECT trang_thai, COUNT(*) AS so_don
FROM don_hang
GROUP BY trang_thai
HAVING COUNT(*) >= 2;
~~~

On the sample data:

- PAID has 8 orders (**1, 2, 3, 4, 6, 7, 9, 10**).
- PENDING has 1 order (**8**).
- CANCELLED has 1 order (**5**).

Only **PAID — 8** is returned.

Test count boundaries **0, 1, 2, 3**, especially exact equality at 2. A dataset with only groups of size 8 and 1 cannot directly catch a **`HAVING COUNT(*) > 2`** vs. **`>= 2`** bug: the test suite needs a group of size exactly 2 for that.

### 15.1. COUNT(*) vs. COUNT(column) when NULL is present

~~~sql
SELECT
    COUNT(*) AS so_don,
    COUNT(tong_tien) AS so_don_co_tien
FROM don_hang;
~~~

In the sample data:

- **`COUNT(*) = 10`**.
- **`COUNT(tong_tien) = 9`** because ID 5 has `NULL` total.

A test suite needs at least one `NULL` row to catch mistakenly using `COUNT(column)` when counting all rows is required.

### 15.2. SUM of an all-NULL group

Aggregates such as `SUM` and `AVG` ignore `NULL` values in standard SQL. If a group has rows yet every aggregated value is `NULL`, **`SUM` returns `NULL`** rather than `0`.

Example:

~~~sql
SELECT trang_thai, SUM(tong_tien) AS tong
FROM don_hang
GROUP BY trang_thai
HAVING SUM(tong_tien) >= 0;
~~~

The **CANCELLED** group has a single `NULL` `tong_tien`, so `SUM` returns `NULL`; **`NULL >= 0`** is UNKNOWN, and `HAVING` drops the group.

If the business wants a missing sum treated as 0, express it as:

~~~sql
HAVING COALESCE(SUM(tong_tien), 0) >= 0
~~~

Remember that this is a **domain rule for missing data**, not an always-safe substitution. When testing, distinguish a group with **genuine 0**, an **all-NULL** group, and **no input rows**.

## 16. Data rules: filter conditions vs. constraints

A filter can detect bad data:

~~~sql
SELECT ma_don_hang, tong_tien
FROM don_hang
WHERE tong_tien < 0
   OR tong_tien IS NULL;
~~~

However, spotting bad rows after storage is no substitute for **preventing bad data at write time**.

If business rules require:

- Unique, non-`NULL` order ID.
- Status limited to allowed values.
- Total amount always non-negative.
- Creation timestamp mandatory.

then the schema can use **`PRIMARY KEY`**, **`NOT NULL`**, **`CHECK`**, **`FOREIGN KEY`**, plus application-layer validation.

### 16.1. CHECK differs from WHERE on UNKNOWN

Suppose:

~~~sql
CREATE TABLE so_lieu (
    ma INTEGER PRIMARY KEY,
    so_luong INTEGER,
    CHECK (so_luong > 0)
);
~~~

If **`so_luong = NULL`**, the `CHECK` expression evaluates to UNKNOWN. Standard SQL **`CHECK` constraints do not reject UNKNOWN**—they reject only FALSE. Meanwhile:

~~~sql
SELECT *
FROM so_lieu
WHERE so_luong > 0;
~~~

will not select the `NULL` row.

Therefore, to enforce that quantity must be present and positive:

~~~sql
CREATE TABLE so_lieu (
    ma INTEGER PRIMARY KEY,
    so_luong INTEGER NOT NULL,
    CHECK (so_luong > 0)
);
~~~

A test suite should test **`NULL`, `0`, `1`, and `-1`** to distinguish `NOT NULL` from `CHECK`. Verify `CHECK` enforcement on your DBMS version.

### 16.2. Do not use filters to "silently hide" bad data

If data contains negative amounts, a clause:

~~~sql
WHERE tong_tien >= 0
~~~

omits anomalous rows from reports without fixing data quality. For auditable reporting, consider filtering valid rows for business totals while reporting invalid records separately, or adding alerts at ingestion time.

## 17. New records, changing order, and pagination filters

Filters often pair with `ORDER BY` and pagination. Example:

~~~sql
SELECT ma_don_hang, tong_tien
FROM don_hang
WHERE tong_tien >= 100000
ORDER BY tong_tien DESC, ma_don_hang ASC;
~~~

A common testing mistake is assuming a query without `ORDER BY` will always return rows in insertion order. **SQL makes no ordering guarantee without a top-level `ORDER BY`**.

When multiple rows share `tong_tien = 100000` (IDs 3, 8, 9, 10), sorting solely by `tong_tien` leaves tied rows' order undefined. Add a unique key such as `ma_don_hang` as a tie-breaker.

With `OFFSET` pagination, inserts or deletes between page requests can cause rows to reappear or be skipped, even with a deterministic `ORDER BY` per call. For consistent reading over changing data, consider:

- Appropriate transaction/snapshot isolation levels.
- **Keyset pagination** where appropriate.
- How to handle rows whose filter or sort values change mid-read.

This is a boundary case involving **system state changes over time**, not just a single column's value.

## 18. Testing search features: from requirements to decision tables

Example requirement:

> "Show only **PAID** orders with total amount **from 100000 to under 500000**, created in **March 2026**."

Query:

~~~sql
SELECT
    ma_don_hang,
    trang_thai,
    tong_tien,
    tao_luc
FROM don_hang
WHERE trang_thai = 'PAID'
  AND tong_tien >= 100000
  AND tong_tien < 500000
  AND tao_luc >= ?
  AND tao_luc < ?
ORDER BY ma_don_hang;
~~~

Bind the two temporal parameters:

- Start: **2026-03-01 00:00:00**.
- Exclusive end: **2026-04-01 00:00:00**.

On the sample data, the expected IDs are **4, 9, 10**.

### 18.1. Row-by-row decision table

| ID | PAID? | 100000 ≤ amount < 500000? | In March? | Selected? |
|---:|---|---|---|---|
| 1 | Yes | No | Yes | No |
| 2 | Yes | No | Yes | No |
| 3 | Yes | Yes | No | No |
| 4 | Yes | Yes | Yes | **Yes** |
| 5 | No | UNKNOWN (NULL) | UNKNOWN (NULL) | No |
| 6 | Yes | No | No | No |
| 7 | Yes | No (equals upper bound) | No | No |
| 8 | No | Yes | Yes | No |
| 9 | Yes | Yes | Yes | **Yes** |
| 10 | Yes | Yes | Yes | **Yes** |

This table acts as an **oracle** for the test: before running the query, we state exactly which IDs must appear. If actual output differs, inspect each predicate, stored data, and DBMS configuration.

### 18.2. Expected outcomes when flipping a single boundary

Suppose the requirement changes from **`tong_tien < 500000`** to **`tong_tien <= 500000`**. In the current dataset, **ID 7** would satisfy the amount filter yet still **not** appear because its timestamp is outside March. Therefore, checking only the **final output** of the combined test **fails to detect** the `500000` boundary bug.

This is a key data-design principle: to test the upper price bound specifically, you need a **PAID** row priced at **500000** **inside March**. Add such a row to the dataset, or write a separate unit test focused on the amount filter. Never assume having a row equal to an upper bound anywhere in the table tests that bound when other `AND` conditions filter it out.

### 18.3. Designing tests that isolate each factor

An effective test suite includes:

1. **Individual condition tests:** amount, status, timestamp.
2. **Combined condition tests:** rows passing all, failing exactly one condition, and failing multiple conditions.
3. **`NULL` tests:** each nullable column individually `NULL` and multiple `NULL`s together.
4. **Invariance tests:** changing insertion order, adding unrelated rows, varying tied-row counts.
5. **Target-DBMS tests:** collation, date/time types, numeric precision, casting modes.

A multi-condition test validates every clause only when test rows make **each condition independently affect the outcome**.

## 19. Diagnostic queries with CASE to observe all three states

When a predicate is confusing, write a diagnostic query that **labels every row**:

~~~sql
SELECT
    ma_don_hang,
    tong_tien,
    CASE
        WHEN tong_tien >= 100000 THEN 'TRUE'
        WHEN NOT (tong_tien >= 100000) THEN 'FALSE'
        ELSE 'UNKNOWN'
    END AS ket_qua_kiem_tra
FROM don_hang
ORDER BY ma_don_hang;
~~~

Results at key boundaries:

| ID | Total Amount | Label |
|---:|---:|---|
| 1 | 0.00 | FALSE |
| 2 | 99999.99 | FALSE |
| 3 | 100000.00 | TRUE |
| 4 | 100000.01 | TRUE |
| 5 | NULL | UNKNOWN |
| 6 | -1.00 | FALSE |
| 7 | 500000.00 | TRUE |

The labels **`'TRUE'`**, **`'FALSE'`**, and **`'UNKNOWN'`** here are merely **text strings returned by `CASE`** for illustration; they do not require the DBMS to expose a printable three-valued boolean type.

Using `CASE` as a diagnostic query lets learners see directly whether a row was excluded by `WHERE` because of **`FALSE`** or **`UNKNOWN`**. That is especially helpful when expressions involve multiple `NULL` columns.

## 20. Testing with a tiny self-contained dataset

When you do not want to create a real table yet, build a small set of test values in a CTE or temporary table. Constant-row syntax varies across DBMSs; the example below uses `SELECT` with typed expressions, which works in versions of PostgreSQL, SQL Server, SQLite, and MySQL that support this form.

~~~sql
WITH gia_tri_thu AS (
    SELECT 1 AS stt, CAST(99999.99 AS DECIMAL(12, 2)) AS x
    UNION ALL
    SELECT 2, CAST(100000.00 AS DECIMAL(12, 2))
    UNION ALL
    SELECT 3, CAST(100000.01 AS DECIMAL(12, 2))
    UNION ALL
    SELECT 4, CAST(NULL AS DECIMAL(12, 2))
)
SELECT
    stt,
    x,
    CASE
        WHEN x >= 100000 THEN 'CHON'
        WHEN x < 100000 THEN 'LOAI'
        ELSE 'KHONG_XAC_DINH'
    END AS danh_gia
FROM gia_tri_thu
ORDER BY stt;
~~~

Expected result:

| stt | x | danh_gia |
|---:|---:|---|
| 1 | 99999.99 | LOAI |
| 2 | 100000.00 | CHON |
| 3 | 100000.01 | CHON |
| 4 | NULL | KHONG_XAC_DINH |

**Note:** Older Oracle Database versions may require **`FROM DUAL`** in each constant `SELECT`; SQLite does not enforce `DECIMAL` types as strictly as some other engines. When testing across multiple DBMSs, adapt the test-row construction syntax while keeping **the value table and expected results** intact.

## 21. Parameterizing so test results remain meaningful

When taking search inputs from users, never concatenate strings directly into SQL:

~~~java
// Avoid:
String sql = "SELECT * FROM don_hang WHERE tong_tien >= " + rawInput;
~~~

That risks SQL injection, number-format errors, or locale-specific separator issues. With JDBC:

~~~java
String sql = """
    SELECT ma_don_hang, tong_tien
    FROM don_hang
    WHERE tong_tien >= ?
      AND tong_tien < ?
    ORDER BY ma_don_hang
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new java.math.BigDecimal("100000.00"));
    ps.setBigDecimal(2, new java.math.BigDecimal("500000.00"));

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(
                rs.getInt("ma_don_hang") + " : "
                + rs.getBigDecimal("tong_tien")
            );
        }
    }
}
~~~

On the sample data, the result is **3, 4, 8, 9, 10**. Specifically, **`BigDecimal("100000.00")`** represents an exact decimal value, avoiding inputs derived from unnecessary binary floating-point arithmetic.

### 21.1. Binding time boundaries

~~~java
String sql = """
    SELECT ma_don_hang
    FROM don_hang
    WHERE tao_luc >= ?
      AND tao_luc < ?
    ORDER BY ma_don_hang
    """;

java.time.LocalDateTime start =
    java.time.LocalDateTime.of(2026, 3, 1, 0, 0);
java.time.LocalDateTime end =
    java.time.LocalDateTime.of(2026, 4, 1, 0, 0);

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setObject(1, start);
    ps.setObject(2, end);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("ma_don_hang"));
        }
    }
}
~~~

This example assumes **tao_luc** is a timezone-less `TIMESTAMP` and the driver supports mapping **`LocalDateTime`**. If the column stores absolute instants, the application must convert boundaries from the business time zone into **`Instant`/`OffsetDateTime`** or the driver's supported instant type, rather than binding a `LocalDateTime` stripped of time zone context.

### 21.2. Parameter placeholders do not change NULL semantics

If you bind a Java `NULL` to:

~~~sql
WHERE email = ?
~~~

the SQL comparison is still not equivalent to **`email IS NULL`**. Optional filters must separate three intents:

- **No email filter supplied** → skip the filter.
- **Explicitly requesting missing email** → use `email IS NULL`.
- **Specific email supplied** → use `email = ?` and bind the value.

Test suites should cover all three cases instead of collapsing them into one ambiguous `NULL` branch.

## 22. Testing behavior when data changes between queries

In concurrent systems, edge cases also appear when an order's status or total changes mid-flight.

Example:

1. First read sees order 9 as PAID with total `100000`.
2. Another transaction changes total to `99999.99` or changes status to CANCELLED.
3. Second read runs the same `WHERE` and gets a different result.

That is not necessarily a `WHERE` bug; it can be valid behavior under the active **transaction isolation level** and read timing. When testing filter correctness:

- Pin input data or use an appropriate transaction/snapshot.
- Clarify whether you are testing **point-in-time accuracy** or **cross-read consistency**.
- Do not assert two queries must match if concurrent modifications are permitted.
- If testing concurrency, define which outcomes are valid under your transaction design.

For "recently created orders" filters, avoid depending on the real wall clock; fix the reference time for test scenarios.

## 23. Organizing a test suite for filter conditions

A maintainable test suite documents **the verbal requirement**, **input dataset**, **SQL or API query call**, **expected ID list**, and **target DBMS/version**.

Example specification:

| Field | Value |
|---|---|
| Case name | Filter orders priced from threshold |
| Source | `don_hang` (section 3 dataset) |
| Condition | `tong_tien >= 100000` |
| Boundary cases | 99999.99, 100000.00, 100000.01, NULL |
| Expected IDs | 3, 4, 7, 8, 9, 10 |
| Comparison order | Sorted by `ma_don_hang` |
| Environment | DBMS/version/driver configured for test |
| Faults targeted | Using `>` instead of `>=`; treating `NULL` as 0 |

### 23.1. Data categories to include

| Category | Typical test rows | Target faults |
|---|---|---|
| **Lower boundary** | `B−ε`, `B`, `B+ε` | Wrong `<` / `<=` / `>` / `>=` |
| **Upper boundary** | `U−ε`, `U`, `U+ε` | Wrong inclusive/exclusive upper bound |
| **NULL** | `NULL` in each relevant column | Confusing UNKNOWN with FALSE or 0 |
| **Empty/whitespace strings** | `''`, `' '`, `'  abc  '` | Missing-data or trim mistakes |
| **Unicode/collation** | Case, diacritics, differing normalization forms | Unexpected text matching |
| **Invalid values** | Negative numbers, out-of-domain, extreme amounts | Missing constraints, bad casts |
| **Varying statuses** | PAID, PENDING, CANCELLED | `AND`/`OR` precedence bugs |
| **Relationships** | 0, 1, multiple matching rows | `JOIN` row multiplication, `EXISTS`/`NOT EXISTS` |
| **Date/time** | Just before, right at, just after boundary | Wrong end-of-day/month or time zone |
| **Result set shape** | 0, 1, many rows, tied sort keys | Empty output, unstable pagination |
| **Concurrency** | Price/status updated during read | Confusing snapshot differences with filter bugs |

### 23.2. Automated tests need explicit expected results

Illustrative pseudocode:

~~~text
seedDatabaseWithKnownRows()

actualIds = queryIds(
    "SELECT ma_don_hang FROM don_hang " +
    "WHERE trang_thai = ? " +
    "AND tong_tien >= ? " +
    "AND tong_tien < ? " +
    "ORDER BY ma_don_hang",
    ["PAID", 100000.00, 500000.00]
)

expectedIds = [3, 4, 9, 10]

assert actualIds == expectedIds
~~~

Seed data into an isolated test environment. **Never** assert only "the query returned at least one row" or "no SQL error occurred"; such assertions miss wrong rows near boundaries.

When ordering is not part of the requirement, compare **sets of IDs** rather than lists. When `ORDER BY` is required, verify both ordering and tied sort-key cases.

### 23.3. Re-testing after DBMS or schema changes

A SQL filter's results can change if:

- A column type changes from `INTEGER` to `DECIMAL` or `TIMESTAMP` to `DATE`.
- Collation changes case/accent sensitivity rules.
- Temporal column precision changes.
- A previously `NOT NULL` column becomes nullable.
- A driver changes how it binds dates, times, or numbers.
- A DBMS changes casting behavior, literal rules, or SQL mode.
- An index/migration changes the execution plan, exposing false ordering assumptions when `ORDER BY` was omitted.

Always re-run boundary-value test suites after changes affecting data types, queries, migrations, or database configuration.

## 24. Common mistakes

| Mistake | Why is it hard to notice with "happy-path" data? | How to handle |
|---|---|---|
| Using **`>`** instead of **`>=`** | Values far from threshold behave identically | Test right at the exact threshold |
| Using **`BETWEEN`** for an exclusive upper bound | Values inside the range still match | Test right at the upper bound |
| Using **`23:59:59`** as end of day | Drops records with fractional seconds | Filter `[day start, next day start)` |
| Comparing **`= NULL`** | Fails to select missing-data rows | Use `IS NULL` |
| Treating **`NULL`** as 0 | Normal non-zero cases look the same | Test `NULL` and 0 separately |
| Negating with **`NOT`** expecting `NULL` inclusion | `NOT UNKNOWN` remains UNKNOWN | State explicit policy for `NULL` |
| **`NOT IN`** with `NULL` in the subset | Can unexpectedly yield zero rows | Filter `NULL` or use `NOT EXISTS` appropriately |
| Putting `LEFT JOIN` right-table filters in `WHERE` | Drops customers with no matching row | Distinguish `ON` vs. `WHERE` |
| Comparing strings without knowing collation | Case, accents, and spaces skew output | Specify matching rules and test |
| Using `FLOAT` for money thresholds | Binary representation error | Use `DECIMAL`/`BigDecimal` with clear rules |
| Casting malformed strings directly in `WHERE` | DBMS may error or cast unpredictably | Validate and convert data safely |
| Using `COUNT(col)` to count all rows | Skips `NULL` values | Use `COUNT(*)` to count rows |
| Using the same row to test multiple `AND` bounds | Another failing condition hides a boundary bug | Make other conditions pass when testing each bound |
| Checking row order without `ORDER BY` | Ordering is never guaranteed | Sort explicitly or compare sets |
| Testing only that the query "runs without error" | Wrong row counts slip through | Compare output against a precomputed oracle |
| Tests relying on wall-clock or mutable data | Non-reproducible failures | Pin test time and seed data |

## 25. Practice exercises

### Exercise 1 — Lower boundary

Requirement: "Find orders with `tong_tien` **at least 100000**."

**Question:** Among **99999.99**, **100000.00**, and **100000.01**, which values must be selected? Write the SQL condition.

<details>
<summary>Answer hint</summary>

Select **100000.00** and **100000.01**; exclude **99999.99**.

~~~sql
WHERE tong_tien >= 100000
~~~

</details>

### Exercise 2 — Upper boundary

Requirement: "Total amount less than 500000, excluding 500000."

**Question:** Are **499999.99**, **500000.00**, and **500000.01** selected?

<details>
<summary>Answer hint</summary>

Only **499999.99** is selected.

~~~sql
WHERE tong_tien < 500000
~~~

</details>

### Exercise 3 — NULL inside a negated condition

Given a row with **tong_tien = NULL**:

~~~sql
WHERE NOT (tong_tien >= 100000)
~~~

Is the row kept? If you also want to keep rows missing a total amount, how do you rewrite it?

<details>
<summary>Answer hint</summary>

No. The comparison yields UNKNOWN, negation stays UNKNOWN, and `WHERE` drops the row.

~~~sql
WHERE tong_tien < 100000
   OR tong_tien IS NULL
~~~

</details>

### Exercise 4 — Time boundaries

Requirement: "Find orders in March 2026" where **tao_luc** is `TIMESTAMP`.

**Question:** Should you use `<= 2026-03-31 23:59:59` as the upper bound? Write a less error-prone condition.

<details>
<summary>Answer hint</summary>

No, because **`23:59:59.500`** still belongs to March yet is greater than `23:59:59`.

~~~sql
WHERE tao_luc >= ?
  AND tao_luc < ?
~~~

Bind start to **2026-03-01 00:00:00** and exclusive end to **2026-04-01 00:00:00**, after confirming time zone and temporal type semantics.

</details>

### Exercise 5 — Invalid data

In the sample table, which order IDs are returned by:

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE tong_tien < 0 OR tong_tien IS NULL
ORDER BY ma_don_hang;
~~~

<details>
<summary>Answer hint</summary>

**IDs 5 and 6.** ID 5 has `NULL`, and ID 6 has total `-1.00`.

</details>

### Exercise 6 — Parentheses

Requirement: "PAID orders totaling 100000 or more **or** PENDING orders."

**Question:** Write the parenthesized condition and explain why ID 8 must be selected.

<details>
<summary>Answer hint</summary>

~~~sql
WHERE (trang_thai = 'PAID' AND tong_tien >= 100000)
   OR trang_thai = 'PENDING'
~~~

ID 8 has status PENDING, so the right branch is TRUE regardless of total amount. If both groups must total at least 100000, the condition must instead be **`(trang_thai IN (...)) AND tong_tien >= 100000`**.

</details>

### Exercise 7 — Combined filter

On the section 3 dataset, which IDs must this query return?

~~~sql
SELECT ma_don_hang
FROM don_hang
WHERE trang_thai = 'PAID'
  AND tong_tien >= 100000
  AND tong_tien < 500000
ORDER BY ma_don_hang;
~~~

<details>
<summary>Answer hint</summary>

**3, 4, 9, 10**. ID 7 equals the exclusive upper bound and is excluded; ID 8 meets the price threshold yet has status PENDING.

</details>

### Exercise 8 — Designing bug-detecting test data

In the combined filter from section 18, do we need to add a PAID row priced at **500000** in March? Why?

<details>
<summary>Answer hint</summary>

**Yes**, if you want the final output to catch changing **`< 500000`** to **`<= 500000`**. Existing ID 7 has price 500000 but is outside March, so it stays excluded even if the price bound is wrong. A row passing all other conditions lets the price boundary alone decide the outcome.

</details>

### Exercise 9 — LEFT JOIN

Why can moving **`d.trang_thai = 'PAID'`** from `ON` to `WHERE` in a `LEFT JOIN` drop customers without PAID orders?

<details>
<summary>Answer hint</summary>

In a `LEFT JOIN`, `ON` decides which orders attach while still preserving left-hand customers without matching orders. Once the status filter moves to `WHERE`, `NULL`-padded rows have **`NULL = 'PAID' = UNKNOWN`** and are dropped; rows with another status evaluate to FALSE and are also dropped.

</details>

### Exercise 10 — LIKE and special characters

A user types **`"50%"`** wanting to find products with a literal percent sign in their name, not a wildcard. Is `PreparedStatement` alone enough to fulfill that search intent?

<details>
<summary>Answer hint</summary>

No. `PreparedStatement` **parameterizes SQL data**, yet **`%`** inside a `LIKE` pattern still acts as a wildcard. You must **escape wildcards** per DBMS syntax and define literal-search rules explicitly.

</details>

### Exercise 11 — Decimal vs. Float

Why can testing **`tong_tien = 0.3`** be risky if `tong_tien` was computed using binary floating-point addition? For monetary data, what is the more common solution?

<details>
<summary>Answer hint</summary>

Binary floating-point may not represent decimal fractions like `0.1`, `0.2`, or `0.3` exactly. A rounded display value may look like `0.3` while exact equality fails. For money, typically use **`DECIMAL`/`NUMERIC`** and Java **`BigDecimal`** with defined scale and rounding rules.

</details>

### Exercise 12 — Testing WHERE vs. testing CHECK

Suppose **`so_luong`** has `CHECK(so_luong > 0)` without `NOT NULL`. If you insert `so_luong = NULL`, does a standard `CHECK` reject or accept it? If you run `SELECT` with `WHERE so_luong > 0`, does the row appear?

<details>
<summary>Answer hint</summary>

Standard `CHECK` **accepts UNKNOWN**, so it can accept `NULL`. `WHERE` retains only TRUE, so it **does not select the `NULL` row**. To require positive and present quantities, pair **`NOT NULL`** with **`CHECK (so_luong > 0)`**.

</details>

## 26. Summary of key takeaways

1. **Boundary values** are points where a condition can flip between included and excluded. For thresholds, test **just below — equal — just above**.
2. For intervals, state clearly whether lower/upper bounds are **inclusive or exclusive**; **`BETWEEN`** includes both ends.
3. For temporal types with time of day, prefer **`[period start, next period start)`** so fractional seconds at the end of a day or month are never missed.
4. **`NULL` is not 0 or FALSE**; `WHERE` keeps only TRUE, so comparisons yielding UNKNOWN drop rows. Use `IS NULL`/`IS NOT NULL` for missing data.
5. Edge-case data includes **negative values, huge numbers, bad formats, empty strings, whitespace, Unicode, collation, time zone mismatches, and missing relations**.
6. With multiple `AND`/`OR` predicates, include rows where **each condition independently decides the outcome**, preventing other conditions from hiding boundary bugs.
7. **`NOT IN`**, **`LEFT JOIN`**, **`COUNT(col)`**, **`SUM`**, and **`CHECK`** follow specific rules with `NULL`; always test against sets containing `NULL` rather than reasoning with two-valued logic.
8. Useful test cases specify **concrete input data, the filter query, expected ID lists, and the exact DBMS environment**.
9. Use properly typed parameters and isolate test data; if concurrent data changes can happen, specify point-in-time semantics and isolation expectations.
10. A query "running without error" never proves correctness: verify **which rows are kept, which are excluded, and why at every boundary**.

### Reference documentation for implementation

To verify exact details for a specific DBMS, consult official documentation on **comparison operators**, **NULL semantics**, **SELECT/WHERE**, **JOIN**, **CHECK**, **date/time types**, **collation**, **numeric types**, and **query plans** in:

- PostgreSQL Documentation.
- MySQL Reference Manual.
- Microsoft Learn — Transact-SQL.
- Oracle Database SQL Language Reference.
- SQLite Documentation.

Filter accuracy also depends on **data types, DBMS version, collation, drivers, and time zones**. Whenever any of these change, re-run boundary-value tests on the target environment.
