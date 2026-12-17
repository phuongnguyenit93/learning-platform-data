# Integers: Representation Ranges and Overflow Risks

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **integers** in databases, the concepts of **bit width**, **signed/unsigned**, and how representation bounds are calculated.
2. Identify the ranges of 8-, 16-, 32-, and 64-bit integer types and distinguish type names across database management systems (DBMS).
3. Distinguish **storage overflow** from **arithmetic overflow**, including cases where the mathematical result is valid but exceeds the range of the type in use.
4. Apply timely casting, integrity constraints, type selection, and boundary testing to prevent incidents.
5. Evaluate how integer types affect primary keys, counters, applications, and data warehouse operations planning.

In the `DATABASE_FUNDAMENTALS` module, integers are a foundational component of the **Data Types** chapter. Choosing the right type directly impacts table structure, keys, `CHECK` constraints, SQL, performance, and the scalability of a data system.

## 1. What Is an Integer and Why Does It Have Limits?

An **integer** is a number without a fractional part: `-10`, `0`, `25`, `1000000`, etc. In relational databases, integer types are commonly used for:

- **Identifiers**: customer IDs, order IDs, primary keys, foreign keys.
- **Quantities**: inventory stock, visit counts, seat counts, total processed records.
- **Countable values**: data versions, ordering positions, numerically encoded statuses.
- **Encoded time values**: Unix timestamps in seconds/milliseconds, if truly required by the design (usually dedicated date-time types are preferred).

Mathematically, the set of integers has no upper or lower bound. However, an integer type stored in a **finite number of bits** can only represent finitely many values. For example, the common **signed** 32-bit `INTEGER` type cannot hold every integer, even though those values have "no fractional part."

Example sales system with auto-incrementing order IDs:

```text
1, 2, 3, ..., 2147483646, 2147483647, ?
```

If the ID column uses a signed 32-bit integer, the next value `2147483648` exceeds the limit. The application may still be running, yet the next order-creation statement will fail when the DBMS cannot store the value. This is a **data-lifecycle** risk, not merely an issue within an isolated calculation.

## 2. Bits, Sign, and Range Formulas

A **bit** takes only one of two values: `0` or `1`. With `n` bits, there are in total:

\[
2^n
\]

distinct bit combinations.

### 2.1. Unsigned Types

If all combinations represent non-negative numbers, the value domain is:

\[
0 \le x \le 2^n-1
\]

For example, 8 unsigned bits have `2^8 = 256` values, from `0` to `255`.

### 2.2. Signed Types

Modern systems typically represent signed integers using **two's complement**. With `n` bits, the value domain is:

\[
-2^{n-1} \le x \le 2^{n-1}-1
\]

For example, 8 signed bits range from `-128` to `127`. The largest positive number is `127`, **not `128`**, because the negative range holds one extra value.

| Bit Width | Signed: Minimum | Signed: Maximum | Unsigned: Minimum | Unsigned: Maximum |
| ---: | ---: | ---: | ---: | ---: |
| 8 | -128 | 127 | 0 | 255 |
| 16 | -32,768 | 32,767 | 0 | 65,535 |
| 32 | -2,147,483,648 | 2,147,483,647 | 0 | 4,294,967,295 |
| 64 | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 | 0 | 18,446,744,073,709,551,615 |

**Table reading note:** Commas (in Vietnamese: dots) in these numbers serve as **thousands separators**, not decimal points. The "Unsigned" columns describe the theoretical bounds of unsigned integers for the corresponding bit width; **not every DBMS offers an `UNSIGNED` type for every width**.

Example with 8 bits:

```text
Unsigned:
  00000000 =   0
  01111111 = 127
  11111111 = 255

Signed, two's complement:
  00000000 =    0
  01111111 =  127
  10000000 = -128
  11111111 =   -1
```

Two identical bit strings can be interpreted as different values depending on the encoding. That is why you must know the **data type of the column or expression**, rather than only looking at the digits a user enters.

### 2.3. The Range Does Not Change Just Because Data "Looks Small"

Suppose a column has a signed 16-bit type. Today `so_luong` is only between `0` and `500`, but cumulative additions could push it to `40,000`. The value `40,000` is a mathematically valid integer, yet it **cannot be stored in a signed 16-bit type**.

Conversely, using overly wide types for every column also carries a cost: storage, indexes, memory, and data transfer bandwidth can grow. Choices must weigh **business range** and **future growth**.

## 3. Integer Type Names Across DBMS Engines

Naming conventions, ranges, and unsigned support depend on the DBMS. Never assume an SQL type name shares identical characteristics across all products.

| DBMS | Common Types | Key Takeaways |
| --- | --- | --- |
| **PostgreSQL** | `SMALLINT` (16-bit), `INTEGER`/`INT` (32-bit), `BIGINT` (64-bit). | These types are **signed**; there are no corresponding native `UNSIGNED` variants. |
| **MySQL** | `TINYINT` (8-bit), `SMALLINT` (16), `MEDIUMINT` (24), `INT` (32), `BIGINT` (64). | Supports `UNSIGNED` for integer types. |
| **SQL Server** | `TINYINT` (0–255), `SMALLINT` (16-bit signed), `INT` (32-bit signed), `BIGINT` (64-bit signed). | SQL Server's `TINYINT` is **unsigned**, differing from similarly named types in some other DBMSs. |
| **SQLite** | `INTEGER` with SQLite's dynamic typing/affinity mechanism. | Integer values store up to **signed 64-bit**; on-disk storage space varies dynamically with value magnitude. |

In PostgreSQL, the standard view is:

| Type | Value Representation Size | Range |
| --- | ---: | --- |
| `SMALLINT` | 2 bytes | -32,768 to 32,767 |
| `INTEGER` | 4 bytes | -2,147,483,648 to 2,147,483,647 |
| `BIGINT` | 8 bytes | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

The sizes above refer to the **data type's value representation** in PostgreSQL; total row size also depends on metadata, alignment, `NULL`s, table layout, indexes, and other components.

> **Remember:** PostgreSQL does not offer `INTEGER UNSIGNED` like MySQL. If you only want to prohibit negative numbers in PostgreSQL, use `CHECK (gia_tri >= 0)`; this constraint **does not raise** the positive ceiling of `INTEGER` from `2,147,483,647` to `4,294,967,295`.

## 4. What Is Integer Overflow?

**Integer overflow** occurs when a value or the result of an operation exceeds the representable range of the type in use.

For signed 32-bit integers:

\[
2\,147\,483\,647 + 1 = 2\,147\,483\,648
\]

The right-hand side is a valid mathematical integer, but larger than the maximum signed 32-bit integer. Similarly:

\[
-2\,147\,483\,648 - 1 = -2\,147\,483\,649
\]

exceeds the lower bound.

Visualized:

```text
Signed INT32:
  -2,147,483,648  ...  -1, 0, 1  ...  2,147,483,647
        ^                                  ^
     lower bound                       upper bound

  2,147,483,647 + 1 = 2,147,483,648  -> out of range
  -2,147,483,648 - 1 = -2,147,483,649 -> out of range
```

Software systems handle out-of-range conditions in various ways: **raising an error**, **issuing a warning and converting by policy**, or **bit wraparound** in some languages/environments. **Never assume SQL automatically wraps around to negative numbers.** Exact behavior depends on the DBMS, data type, version, and operating mode.

### 4.1. Overflow When Assigning/Writing to a Column

A signed `SMALLINT` column cannot hold `32768`:

```sql
-- PostgreSQL example
CREATE TABLE thong_ke (
    ma_thong_ke BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_thiet_bi SMALLINT NOT NULL CHECK (so_thiet_bi >= 0),
    tong_su_kien BIGINT NOT NULL CHECK (tong_su_kien >= 0)
);

-- Valid against type range and constraints:
INSERT INTO thong_ke (so_thiet_bi, tong_su_kien)
VALUES (30000, 1000000);

-- Fails: 32768 exceeds signed SMALLINT limit.
-- Run this statement separately to observe the error:
INSERT INTO thong_ke (so_thiet_bi, tong_su_kien)
VALUES (32768, 1000000);
```

This example has **two layers of control**: `SMALLINT` bounds the representation range, while `CHECK (so_thiet_bi >= 0)` enforces the non-negative business rule. A value like `-1` fits inside `SMALLINT` yet is still rejected for violating `CHECK`.

### 4.2. Overflow During Computation, Even When the Target Column Is Wide Enough

This is a subtler trap. Suppose multiplication executes in 32-bit `INTEGER`:

```sql
-- PostgreSQL: error because result 2,500,000,000 exceeds INTEGER.
SELECT 50000::integer * 50000::integer;

-- Safe for this specific calculation: widen the type before multiplying.
SELECT 50000::bigint * 50000::bigint;
-- Result: 2500000000
```

A `BIGINT` target column will not necessarily save an expression if an **intermediate operation has already overflowed in a narrower type**. What matters is the type of the **operands and expression at the moment of computation**.

Another memorable example:

```sql
-- PostgreSQL: INTEGER addition overflows before the outer CAST.
SELECT (2147483647::integer + 1::integer)::bigint;

-- PostgreSQL: widen first, then add.
SELECT 2147483647::bigint + 1::bigint;
-- Result: 2147483648
```

In these PostgreSQL examples, `::integer` and `::bigint` are type-cast syntax. The equivalent standard SQL syntax in many cases is `CAST(gia_tri AS BIGINT)`. General rule: **cast before the overflow-prone operation**, not after the operation has already run.

### 4.3. Overflow When Accumulating or Multiplying by Unit Price

Suppose there are 100,000 orders, each with 50,000 units of goods; the total unit count is:

\[
100\,000 \times 50\,000 = 5\,000\,000\,000
\]

The result exceeds the 32-bit `INTEGER` limit. Fields such as `tong_so_luong`, `luot_xem`, and `tong_su_kien` may require `BIGINT` even when **individual row values** only need `SMALLINT` or `INTEGER`.

In PostgreSQL, the return types of aggregate functions must also be understood correctly:

- `SUM(smallint)` and `SUM(integer)` return `bigint`.
- `SUM(bigint)` returns `numeric`.
- `COUNT(*)` returns `bigint`.

This is a **PostgreSQL** characteristic, not a guarantee that every DBMS returns the same types. Furthermore, a query that computes before calling `SUM` can still overflow at the row level:

```sql
-- Risk: INTEGER multiplication may overflow before SUM adds the results.
SELECT SUM(so_luong * don_gia_nguyen)
FROM chi_tiet_don;

-- In PostgreSQL, if the columns are INTEGER, widen before multiplying:
SELECT SUM(so_luong::bigint * don_gia_nguyen::bigint)
FROM chi_tiet_don;
```

This is an **illustrative query pattern** using a hypothetical `chi_tiet_don` table. Widening to `BIGINT` is only safe when **each product** also fits within `BIGINT`. When sums or products can exceed 64 bits, compute with a wider exact numeric type such as `NUMERIC` in PostgreSQL.

> If `don_gia` is money with fractional parts, do not arbitrarily switch to a floating-point type to "solve overflow." Choose an exact type like `NUMERIC(p, s)`/`DECIMAL(p, s)` or define a minor-unit convention with sufficient range, while accounting for business rounding rules.

## 5. `BIGINT` Also Has Limits

Signed 64-bit `BIGINT` has a maximum value of `9,223,372,036,854,775,807`. That number is huge, yet **not infinite**.

```sql
-- PostgreSQL: BIGINT addition exceeds limit.
SELECT 9223372036854775807::bigint + 1::bigint;

-- PostgreSQL: widen both operands to NUMERIC before adding.
SELECT 9223372036854775807::numeric + 1::numeric;
-- Result: 9223372036854775808
```

PostgreSQL's `NUMERIC` type supports **exact** decimal numbers with configurable or unspecified precision; however, it still has implementation limits and storage/compute overhead. Do not treat `NUMERIC` as an "infinite integer" in every scenario.

When only non-negative integers exceeding signed 64-bit are needed, **MySQL `BIGINT UNSIGNED`** offers a wider positive range. However, choosing an unsigned type is only suitable when the DBMS supports it and the business genuinely never needs negative numbers. You cannot simply port a PostgreSQL schema to `UNSIGNED` because PostgreSQL has no native equivalent.

## 6. Where Does Overflow Occur?

| Scenario | Risk | Design Mitigation |
| --- | --- | --- |
| **Auto-increment IDs** as `INTEGER` | Exhausts maximum value after many ID allocations. | Estimate ID generation volume; consider `BIGINT` and monitor sequences. |
| **Event counters** | Accumulation exceeds 32-bit or 64-bit bounds. | Choose type based on growth rate and data retention period. |
| **Quantity × factor/unit price** | Intermediate product overflows even if result column is wide. | Widen operands prior to multiplication; bound result scale. |
| **Aggregating millions of rows** | Sum exceeds row type; expression prior to `SUM` overflows. | Verify `SUM`/`COUNT` return types and intermediate operands. |
| **Unix timestamps in milliseconds** | Modern values exceed 32 bits. | Prefer DBMS temporal types, or `BIGINT` if storing numeric time is needed. |
| **Data import / ETL** | Source data lies outside target type domain. | Validate range before casting; log and handle invalid records. |
| **DBMS-to-application transfer** | Large integer values get rounded/converted in drivers or JSON. | Verify end-to-end type mapping and transmit large values losslessly. |

### 6.1. Estimating the Lifespan of an `INTEGER` Key

Suppose an ID starts at `1` and increments at an average rate of **1,000 IDs per second**:

\[
\frac{2\,147\,483\,647\ \text{IDs}}{1\,000\ \text{IDs/second}}
\approx 2\,147\,484\ \text{seconds}
\approx 24.9\ \text{days}
\]

In this hypothetical scenario, the signed 32-bit ID space could run out in **about 25 days**. That calculation illustrates a constant allocation rate; reality depends on start value, already-allocated IDs, growth velocity, and key-generation mechanisms.

**Important:** Sequences/identities can create **gaps** due to rollbacks, caching, or other causes. You cannot just inspect `COUNT(*)` and conclude how many IDs remain unused; you must check the **actual sequence/ID allocation value**.

### 6.2. Application and Protocol Risks

A `BIGINT` column in the DBMS can still become corrupted when passed to an application if the language or intermediate format cannot accurately represent the value.

For example, **JavaScript `Number`** only represents every integer accurately within:

\[
-(2^{53}-1) \le x \le 2^{53}-1
\]

The maximum safe positive integer is `9,007,199,254,740,991`, which is **much smaller** than signed 64-bit `BIGINT`. The value `9,007,199,254,740,993` fits in PostgreSQL `BIGINT` yet cannot be accurately represented by a standard JavaScript `Number`.

```javascript
// JavaScript illustration
const id = 9007199254740993n; // BigInt: exact
const saiSo = Number(id);      // 9007199254740992: precision lost

console.log(id.toString());    // "9007199254740993"
console.log(saiSo);           // 9007199254740992
```

With JSON, `BigInt` is not directly supported by `JSON.stringify` by default; one option is transmitting large IDs as **decimal strings** and parsing them with a big-integer mechanism on the receiving side. API contracts, drivers, and ORMs must align; changing only the database column type is not enough.

## 7. Safe Table Design and SQL Operations

### 7.1. Choosing Types Aligned with Semantics

Suppose a system records device counts and events:

```sql
-- PostgreSQL
CREATE TABLE thong_ke_ngay (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ngay DATE NOT NULL,
    so_thiet_bi INTEGER NOT NULL CHECK (so_thiet_bi >= 0),
    tong_su_kien BIGINT NOT NULL CHECK (tong_su_kien >= 0),
    UNIQUE (ngay)
);
```

Here:

- `id` uses `BIGINT` because identifiers can keep growing over the system's lifetime.
- `so_thiet_bi` uses `INTEGER` if the expected domain will not exceed 2.1 billion; if the business limit is tighter, add an appropriate `CHECK`.
- `tong_su_kien` uses `BIGINT` because the aggregate count can greatly exceed the device count.
- `CHECK (gia_tri >= 0)` enforces non-negativity; it **does not expand** the type range.
- `NOT NULL` is specified separately to forbid missing values; `CHECK` alone may not block `NULL` due to SQL three-valued logic.

Conversely, if a column stores postal codes or phone numbers, choosing an integer type may be unsuitable: those values can contain leading zeros, `+` signs, specific formatting rules, and are not used for addition/subtraction. **Not every string of digits is an integer in data semantics.**

### 7.2. Testing Boundaries and Error Handling

PostgreSQL example—run test statements **independently**:

```sql
-- At the valid boundaries of SMALLINT:
SELECT 32767::smallint;
SELECT (-32768)::smallint;

-- Out of bounds: raises an error when cast to SMALLINT:
SELECT 32768::smallint;

-- Out of bounds when adding INTEGERs: raises an error:
SELECT 2147483647::integer + 1::integer;

-- Intentionally widen before adding:
SELECT 2147483647::bigint + 1::bigint;
```

When running inside a PostgreSQL transaction, an SQL error marks the transaction as aborted until `ROLLBACK` or savepoint handling. Therefore, run error tests individually or isolate them.

### 7.3. Ensuring Wide-Enough Intermediate Types

Some statements are made safer by widening early:

```sql
-- PostgreSQL: prevent INTEGER overflow in multiplication:
SELECT CAST(50000 AS BIGINT) * CAST(50000 AS BIGINT);

-- When the product itself risks exceeding BIGINT, use NUMERIC:
SELECT CAST(9223372036854775807 AS NUMERIC) * 2;
```

However, a multi-step expression involving multiple columns and rounding rules cannot be fixed by a random `CAST`. You must identify the **maximum bounds of each operand**, **intermediate types**, **result type**, and **how the application handles the output**.

## 8. Overflow Prevention Strategy from Design to Operations

### Step 1. Define the Business Domain and Growth Trajectory

For each integer column, answer:

- What are the current and projected minimum and maximum values?
- Are negative numbers needed? For example, `thay_doi_ton_kho` needs negatives, whereas `ton_kho_hien_tai` typically does not.
- Is the value a **current level**, an **identifier**, or a **monotonically growing counter**?
- What are the write frequency, retention period, and multi-year growth rate?

A `so_luong_mua` column may only need `1..10000`, while `tong_so_luong_da_ban` could reach billions. Do not pick the same type just because both column names involve "quantity."

### Step 2. Choose the Type and Corresponding Constraints

Pick a type based on a **justified upper bound** plus reasonable headroom. Apply `NOT NULL`, `CHECK`, `PRIMARY KEY`, and other constraints to safeguard data. If values exceed the 64-bit range, consider `NUMERIC` or specialized storage appropriate to the requirement.

### Step 3. Inspect Expressions and Aggregate Queries

Audit additions, multiplications, unit conversions, accumulations, `SUM`, `COUNT`, and application-side math. Do not assume a wide result type or destination column makes every intermediate operation safe.

### Step 4. Verify Integration Boundaries

Check mappings in drivers, ORMs, ETL pipelines, JSON APIs, and programming languages. An exact `BIGINT` value can be coerced into a float or narrower integer once it leaves the DBMS.

### Step 5. Test Boundaries, Monitor, and Plan Changes

Test **min**, **max**, **min − 1**, **max + 1**, overflowing additions/multiplications, and large values crossing the API. Set up monitoring on counters, sequences, and ID-range utilization ratios.

When upgrading `INTEGER` to `BIGINT` in a live system, account for foreign keys, indexes, sequence values, applications, APIs, table lock duration, and whether the DBMS must rewrite table data. On very large tables, changing types may require a phased migration and rollout plan to minimize disruption.

## 9. Common Misconceptions

| Claim | Why Is It Wrong? |
| --- | --- |
| "Integers can store any number no matter how big." | Fixed-width integer types have finite representation limits. |
| "`BIGINT` is huge so it can never overflow." | Signed 64-bit still caps around ±9.22 × 10¹⁸. |
| "If the target column is `BIGINT`, `INTEGER` multiplication won't overflow." | Multiplication can run in `INTEGER` **before** assignment to the target column. |
| "`CHECK (x >= 0)` turns `INTEGER` into unsigned 32-bit." | `CHECK` only narrows valid values; it does not increase storage bounds. |
| "Checking `COUNT(*)` tells you how many sequence IDs are left." | Sequences can have gaps; inspect the allocated value and sequence configuration. |
| "If the DBMS holds `BIGINT`, JavaScript APIs always receive it accurately." | `Number` has a 53-bit integer precision limit; digits can be lost on conversion. |
| "Using `FLOAT`/`DOUBLE` avoids all issues." | Floating-point numbers have precision issues; currency and IDs usually require exact integers or decimals. |

## 10. Self-Check

**Question 1.** What is the range of a signed 16-bit integer? Can `40,000` be stored in it?

*Hint:* From `-32,768` to `32,767`. `40,000` exceeds the upper limit, even though it is a mathematically valid integer.

**Question 2.** Why is the maximum value of unsigned 8-bit `255`, whereas signed 8-bit is `127`?

*Hint:* Both have `256` bit combinations. Unsigned allocates them to `0..255`; two's complement signed distributes them over `-128..127`.

**Question 3.** In PostgreSQL, is `SELECT (2147483647::integer + 1::integer)::bigint` safe? How do you fix it?

*Hint:* No; the addition overflows before the outer cast. Cast at least one operand to `BIGINT` before adding, e.g., `2147483647::bigint + 1::bigint`.

**Question 4.** Can a column `SMALLINT CHECK (gia_tri >= 0)` hold `40000`? Can it hold `NULL` without `NOT NULL`?

*Hint:* `40000` cannot be stored because it exceeds signed 16-bit bounds. `NULL` may be allowed unless separately forbidden, because `CHECK` does not treat `UNKNOWN` as a violation.

**Question 5.** Why can `9007199254740993` be stored in PostgreSQL `BIGINT` yet face risk when sent as a JavaScript `Number`?

*Hint:* It exceeds `Number.MAX_SAFE_INTEGER` (`9007199254740991`). Use an interchange type/format that preserves large integers, such as string IDs with proper parsing.

## Summary

**Integer bounds come from bit width and sign representation**, not from the word "integer" or the number of digits currently in the data. With `n` bits, unsigned types represent `0..2^n−1`, while two's complement signed types represent `−2^(n−1)..2^(n−1)−1`.

Overflow can happen **on column assignment, in intermediate operations, during aggregation, or when transferring data to applications**. Database designers must define business domains, choose wide-enough types, apply appropriate constraints, widen types **before** risky arithmetic, test boundary values, and monitor long-lived growing counters. That is how data type knowledge connects to SQL, keys, integrity, and reliable DBMS operations.
