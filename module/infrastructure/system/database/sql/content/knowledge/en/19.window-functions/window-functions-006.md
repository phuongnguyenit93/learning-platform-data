# FIRST_VALUE, LAST_VALUE, and NTH_VALUE Across SQL DBMSs

> **Module:** Database SQL  
> **Chapter:** Window Functions  
> **Lesson:** FIRST_VALUE, LAST_VALUE, and NTH_VALUE by DBMS

Analytical reports frequently need the **first value**, **last value**, or **Nth value** within an ordered group of rows. Examples include each customer's first and last transaction amount, salary at the start of a period, latest closing price, or third payment. These problems are well suited to the window functions **FIRST_VALUE**, **LAST_VALUE**, and **NTH_VALUE**.

The hardest part is rarely the function name; it is defining **ordering (ORDER BY)**, **partitioning (PARTITION BY)**, and especially the **window frame**. Omitting a single frame clause can cause **LAST_VALUE** to return the value of the *current row*, even when the author intended the last value of the *entire group*. In addition, SQL database engines do not uniformly support Nth-value functions or NULL-skipping mechanisms.

---

## 1. Learning objectives

After this lesson, you will be able to:

- Understand how window functions differ from aggregate functions with `GROUP BY`.
- Read and write **FIRST_VALUE(expr)**, **LAST_VALUE(expr)**, and **NTH_VALUE(expr, n)** with **OVER(...)**.
- Accurately determine the **partition**, row ordering, and **frame** visible to the function at each output row.
- Explain why **FIRST_VALUE** often "looks right" with the default frame while **LAST_VALUE** frequently surprises authors.
- Distinguish **ROWS**, **RANGE**, **CURRENT ROW**, **UNBOUNDED PRECEDING**, and **UNBOUNDED FOLLOWING**.
- Predict the impact of **ORDER BY ties (peers)** and write deterministic tiebreakers.
- Distinguish Nth from the **start** vs Nth from the **end**, and Nth frame position vs Nth **non-NULL** value.
- Understand **RESPECT NULLS** and **IGNORE NULLS** across SQL dialects and how to emulate skipping NULLs when a DBMS lacks support.
- Know the main differences across PostgreSQL, MySQL, SQL Server, Oracle, SQLite, and analytical engines.
- Apply these functions in reporting, data validation, point-in-time queries, and Java/JDBC applications.
- Avoid common pitfalls when combining them with **WHERE**, **GROUP BY**, **ROW_NUMBER**, **MIN/MAX**, or temporal data types.

## 2. How do window functions differ from GROUP BY?

Suppose the **giao_dich** table stores multiple transactions per customer. Writing:

~~~sql
SELECT
    ma_khach,
    MIN(so_tien) AS so_tien_nho_nhat,
    MAX(so_tien) AS so_tien_lon_nhat
FROM giao_dich
GROUP BY ma_khach;
~~~

produces **one row per customer**, yet `MIN`/`MAX` return the **smallest/largest value**, not the amount of the chronologically first or last transaction.

In contrast:

~~~sql
SELECT
    ma_khach,
    ngay_giao_dich,
    so_tien,
    FIRST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_giao_dich_dau
FROM giao_dich;
~~~

preserves **one row per transaction**, while attaching **the value of that customer's first transaction** to every row.

That is the crucial difference:

| Construct | Output granularity | Question answered |
|---|---|---|
| GROUP BY + MIN(so_tien) | One row/customer | Customer's minimum amount |
| GROUP BY + MAX(so_tien) | One row/customer | Customer's maximum amount |
| FIRST_VALUE(so_tien) OVER(...) | Keeps each transaction | Amount on the first row in the chosen order |
| LAST_VALUE(so_tien) OVER(...) | Keeps each transaction | Amount on the last row of the chosen frame |
| NTH_VALUE(so_tien, 3) OVER(...) | Keeps each transaction | Amount on the third row of the chosen frame |

A window function **never collapses transactions into one row on its own**. If you want one row per customer, you need an outer row-selection filter or an appropriate aggregation step.

## 3. Dataset used throughout this lesson

Assume the table structure:

~~~sql
CREATE TABLE giao_dich (
    ma_giao_dich INTEGER PRIMARY KEY,
    ma_khach VARCHAR(20) NOT NULL,
    ngay_giao_dich DATE NOT NULL,
    so_tien DECIMAL(12, 2)
);
~~~

Data:

| ma_giao_dich | ma_khach | ngay_giao_dich | so_tien |
|---:|---|---|---:|
| 101 | A | 2026-01-01 | 100 |
| 102 | A | 2026-01-05 | NULL |
| 103 | A | 2026-01-05 | 300 |
| 104 | A | 2026-01-09 | 400 |
| 201 | B | 2026-02-01 | NULL |
| 202 | B | 2026-02-03 | 200 |
| 203 | B | 2026-02-10 | 300 |
| 301 | C | 2026-03-01 | 500 |

The dataset intentionally includes key test cases:

- Customer **A** has four transactions, where 102 and 103 share the **same date** but have different IDs.
- Customer A's transaction 102 has a **NULL so_tien**.
- Customer **B** has a **NULL first transaction**.
- Customer **C** has only **one transaction**, so no second or third row exists.

The illustrative queries use the ordering:

~~~sql
ORDER BY ngay_giao_dich ASC, ma_giao_dich ASC
~~~

Because **ma_giao_dich** is the primary key, `(date, ID)` establishes a deterministic order within each customer. This is the example's business rule: "before/after" means **earlier date, and on equal dates, smaller ID first**.

### 3.1. Loading data in engines supporting multi-row VALUES inserts

~~~sql
INSERT INTO giao_dich
    (ma_giao_dich, ma_khach, ngay_giao_dich, so_tien)
VALUES
    (101, 'A', '2026-01-01', 100),
    (102, 'A', '2026-01-05', NULL),
    (103, 'A', '2026-01-05', 300),
    (104, 'A', '2026-01-09', 400),
    (201, 'B', '2026-02-01', NULL),
    (202, 'B', '2026-02-03', 200),
    (203, 'B', '2026-02-10', 300),
    (301, 'C', '2026-03-01', 500);
~~~

This is a conceptual dataset. Multi-row `INSERT` syntax and string-to-`DATE` conversion differ across DBMSs; Oracle 19c may require `INSERT ALL` or separate `INSERT` statements. When running on a specific server, insert dates using the appropriate `DATE` literal or conversion.

## 4. Three components determining the result: partition, order, and frame

A call typically has the form:

~~~sql
HAM_GIA_TRI(bieu_thuc) OVER (
    PARTITION BY khoa_nhom
    ORDER BY tieu_chi_thu_tu
    ROWS BETWEEN ... AND ...
)
~~~

### 4.1. PARTITION BY splits rows into analytical groups

~~~sql
PARTITION BY ma_khach
~~~

means customer A's transactions are evaluated separately from B and C. Within the same `SELECT` output, **partition** does not drop rows the way `GROUP BY` does.

If `PARTITION BY` is omitted, all rows belong to **a single partition**. In that case `FIRST_VALUE` would return A's transaction 101 even on customer B's rows, violating the "per customer" requirement.

If you need analysis per **(ma_khach, year)** pair, include both expressions in `PARTITION BY` using your DBMS's year extraction syntax.

### 4.2. ORDER BY defines "first", "last", and "Nth"

~~~sql
ORDER BY ngay_giao_dich, ma_giao_dich
~~~

defines the sequence of a customer's transactions.

For customer A, the order is:

~~~text
Position 1: transaction 101, amount 100
Position 2: transaction 102, amount NULL
Position 3: transaction 103, amount 300
Position 4: transaction 104, amount 400
~~~

If reversed:

~~~sql
ORDER BY ngay_giao_dich DESC, ma_giao_dich DESC
~~~

then position 1 becomes 104 and the last position becomes 101. There is no meaningful "first transaction" without specifying the **sort criteria**.

### 4.3. Window frame determines which rows are visible

Within a partition, a frame is the subset of rows defined by boundary rules relative to **each current row**.

For example:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING
         AND UNBOUNDED FOLLOWING
~~~

means **all rows in the partition**, from start to end, on every current row.

Whereas:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING
         AND CURRENT ROW
~~~

means from the first row up to the **current row**, so the frame **grows progressively** as it steps through rows.

**Crucial distinction:** a partition is the outer group boundary; a frame is the inner subset evaluated by `FIRST_VALUE`/`LAST_VALUE`/`NTH_VALUE` at the **current row**.

## 5. FIRST_VALUE: value of the first row in the frame

Conceptual syntax:

~~~sql
FIRST_VALUE(bieu_thuc) OVER (
    PARTITION BY ...
    ORDER BY ...
    ROWS BETWEEN ...
)
~~~

The function returns **the expression value at the first row of the frame** after sorting. It does **not** return the minimum value unless the chosen ordering happens to put the minimum value first.

### 5.1. First transaction of each customer

~~~sql
SELECT
    ma_giao_dich,
    ma_khach,
    ngay_giao_dich,
    so_tien,
    FIRST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS so_tien_dau
FROM giao_dich
ORDER BY ma_khach, ngay_giao_dich, ma_giao_dich;
~~~

Result:

| ma_giao_dich | ma_khach | so_tien | so_tien_dau |
|---:|---|---:|---:|
| 101 | A | 100 | 100 |
| 102 | A | NULL | 100 |
| 103 | A | 300 | 100 |
| 104 | A | 400 | 100 |
| 201 | B | NULL | NULL |
| 202 | B | 200 | NULL |
| 203 | B | 300 | NULL |
| 301 | C | 500 | 500 |

**B gets `so_tien_dau = NULL`** because B's **first row** is transaction 201 with a `NULL` amount. By default in most DBMSs, `FIRST_VALUE` **respects NULLs (RESPECT NULLS)**; it does not skip ahead to the first non-NULL row.

### 5.2. FIRST_VALUE is not MIN

Customer A has values 100, NULL, 300, 400: the first value (ignoring NULL exclusion) also happens to be the smallest in this sample, which is pure coincidence.

Suppose amounts over time were **400, 100, 500**:

- **FIRST_VALUE(so_tien) ORDER BY ngay** → 400.
- **MIN(so_tien)** → 100.

`FIRST_VALUE` returns the value at the first position **in business order**, while `MIN` compares expression values.

### 5.3. FIRST_VALUE without a unique ordering

If two rows share `ngay_giao_dich` while `OVER` states only:

~~~sql
ORDER BY ngay_giao_dich
~~~

there is **no criterion deciding before/after** among same-date rows. `FIRST_VALUE` may look intuitive when the earliest transaction sits on a unique date, yet whenever **two rows share the earliest timestamp**, which value is "first" is **non-deterministic**.

Write:

~~~sql
ORDER BY ngay_giao_dich, ma_giao_dich
~~~

provided transaction ID is unique and acceptable as a tiebreaker. You can use a timestamp, event sequence, or a more suitable business key, but **never rely on accidental physical table order**.

## 6. LAST_VALUE: value of the last row in the frame

Syntax:

~~~sql
LAST_VALUE(bieu_thuc) OVER (
    PARTITION BY ...
    ORDER BY ...
    ROWS BETWEEN ...
)
~~~

**LAST_VALUE does not automatically mean "end of the entire partition".** It returns **the value at the last row of the current frame**. Consequently, it is frequently misused when the frame is left implicit.

### 6.1. To get the last value of the entire customer, specify the full frame

~~~sql
SELECT
    ma_giao_dich,
    ma_khach,
    so_tien,
    LAST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS so_tien_cuoi
FROM giao_dich
ORDER BY ma_khach, ngay_giao_dich, ma_giao_dich;
~~~

Result:

| ma_giao_dich | ma_khach | so_tien | so_tien_cuoi |
|---:|---|---:|---:|
| 101 | A | 100 | 400 |
| 102 | A | NULL | 400 |
| 103 | A | 300 | 400 |
| 104 | A | 400 | 400 |
| 201 | B | NULL | 300 |
| 202 | B | 200 | 300 |
| 203 | B | 300 | 300 |
| 301 | C | 500 | 500 |

Even on customer A's row 101, **LAST_VALUE = 400** because the frame extends all the way to transaction 104 at the end of the partition.

### 6.2. Famous pitfall: LAST_VALUE with the default frame

When `ORDER BY` is present without an explicit frame, mainstream DBMSs commonly apply semantics equivalent to:

~~~sql
RANGE BETWEEN UNBOUNDED PRECEDING
          AND CURRENT ROW
~~~

Under `RANGE` rules, `CURRENT ROW` also encompasses the **peer group sharing equal sort keys**. When the ordering is unique, this frame matches rows from the start up to the current row.

Illustrative example with a unique order:

~~~sql
SELECT
    ma_giao_dich,
    ma_khach,
    so_tien,
    LAST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND CURRENT ROW
    ) AS gia_tri_cuoi_den_hien_tai
FROM giao_dich;
~~~

For customer A:

| ma_giao_dich | so_tien | gia_tri_cuoi_den_hien_tai |
|---:|---:|---:|
| 101 | 100 | 100 |
| 102 | NULL | NULL |
| 103 | 300 | 300 |
| 104 | 400 | 400 |

This is the right answer to **"the latest value up through the current row"**. However, if you wanted **"the last transaction in the customer's entire history"**, this result is **wrong for the requirement**.

**Rule to remember:** whenever you want `LAST_VALUE` across the **entire partition**, write explicitly:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
~~~

Do not assume `PARTITION BY` and `ORDER BY` alone make the function inspect the full partition.

### 6.3. Default frame can also include "tied" peer rows

For customer A, transactions **102** and **103** share the date 2026-01-05. If you write only:

~~~sql
LAST_VALUE(so_tien) OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich
)
~~~

and the DBMS uses the default **`RANGE ... CURRENT ROW`** frame, the frame for both same-date rows includes the **entire 2026-01-05 peer group**, not just rows appearing "before" in display order.

The `LAST_VALUE` of a peer group can depend on how same-date rows happen to be arranged within that group unless a tiebreaker is provided. Therefore:

- **ROWS** defines the frame by row position.
- **RANGE** defines the frame by `ORDER BY` values and peer groups.
- When `ORDER BY` is non-unique, **which row is picked as first/last among peers can still be unstable**.

For deterministic order, add the tiebreaker **ma_giao_dich**; for the end of the whole partition, add the full frame.

## 7. NTH_VALUE: value at the Nth position in the frame

Common syntax in DBMSs that support it:

~~~sql
NTH_VALUE(bieu_thuc, N) OVER (
    PARTITION BY ...
    ORDER BY ...
    ROWS BETWEEN ...
)
~~~

The function returns the expression value at the **Nth row of the frame**, 1-indexed in the chosen order, unless a dialect option counts from the end.

- **N = 1**: first row of the frame, matching `FIRST_VALUE` under the same rules.
- **N = 2**: second row.
- **N = 3**: third row.
- If the frame has **fewer than N rows**: typically returns **NULL**.
- If the Nth row has a **NULL expression value**: also returns **NULL** in `RESPECT NULLS` mode.

**N is not 0-based.** `N = 0` or negative integers are typically invalid; expression checks and parameter binding rules for N vary by DBMS.

### 7.1. Third transaction of each customer

~~~sql
SELECT
    ma_giao_dich,
    ma_khach,
    so_tien,
    NTH_VALUE(so_tien, 3) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS so_tien_giao_dich_thu_ba
FROM giao_dich
ORDER BY ma_khach, ngay_giao_dich, ma_giao_dich;
~~~

Result in DBMSs supporting `NTH_VALUE`:

| ma_giao_dich | ma_khach | so_tien | so_tien_giao_dich_thu_ba |
|---:|---|---:|---:|
| 101 | A | 100 | 300 |
| 102 | A | NULL | 300 |
| 103 | A | 300 | 300 |
| 104 | A | 400 | 300 |
| 201 | B | NULL | 300 |
| 202 | B | 200 | 300 |
| 203 | B | 300 | 300 |
| 301 | C | 500 | NULL |

C has only **one transaction**, so no third row exists. `NTH_VALUE(..., 3)` returns NULL; that indicates **there is no third position**, not necessarily corrupted data.

### 7.2. Expanding window: NTH_VALUE may "not yet appear"

If using the frame:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

then customer A produces:

| Current row | Rows in frame | NTH_VALUE(so_tien, 3) |
|---:|---:|---:|
| 101 | 1 | NULL |
| 102 | 2 | NULL |
| 103 | 3 | 300 |
| 104 | 4 | 300 |

The function does not return the third transaction's amount **before the third row enters the frame**. With a `RANGE` frame containing peers, when "N rows are reached" can differ from this row-by-row behavior.

### 7.3. Why is customer A's NTH_VALUE(so_tien, 2) equal to NULL?

With the full frame and default `RESPECT NULLS`, customer A's second position is transaction **102**, whose **`so_tien = NULL`**. Therefore:

~~~text
NTH_VALUE(so_tien, 2) = NULL
~~~

This is **not** because a second transaction is missing; it exists, yet its amount is missing.

To distinguish "fewer than N rows" from "Nth row has NULL", combine **`COUNT(*) OVER(PARTITION BY ...)`** with row numbering.

## 8. Summary table of all three functions with full frame

With the frame:

~~~sql
PARTITION BY ma_khach
ORDER BY ngay_giao_dich, ma_giao_dich
ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
~~~

every row of the same customer receives the same set of values:

| Customer | FIRST_VALUE(so_tien) | LAST_VALUE(so_tien) | NTH_VALUE(so_tien,2) | NTH_VALUE(so_tien,3) |
|---|---:|---:|---:|---:|
| A | 100 | 400 | NULL | 300 |
| B | NULL | 300 | 200 | 300 |
| C | 500 | 500 | NULL | NULL |

This table assumes default **RESPECT NULLS** behavior, as in most DBMSs. In an engine supporting `IGNORE NULLS`, enabling it changes the results significantly.

Ask these questions to verify every value:

1. **Who is the partition?** Customer A, B, or C.
2. **What is the ordering?** By date, then transaction ID.
3. **Which rows are in the frame?** The whole partition.
4. **Skip NULLs or keep NULLs in position?** Currently `RESPECT`.
5. **Is N counted from 1 or from the end?** `NTH_VALUE` counts from the start, with N = 2 or 3.

## 9. Window frames: how do ROWS and RANGE differ?

### 9.1. ROWS: based on row position

Example:

~~~sql
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
~~~

creates a frame of **at most three rows in the ordering**: two preceding rows and the current row. At the start of a partition, before two preceding rows exist, the frame is smaller than three rows.

Suppose customer A is ordered 101, 102, 103, 104:

| Current row | Frame ROWS 2 PRECEDING ... CURRENT ROW |
|---:|---|
| 101 | {101} |
| 102 | {101, 102} |
| 103 | {101, 102, 103} |
| 104 | {102, 103, 104} |

Within that frame:

- `FIRST_VALUE(so_tien)` on row 104 is **NULL** (row 102's value).
- `LAST_VALUE(so_tien)` on row 104 is **400**.
- `NTH_VALUE(so_tien, 2)` on row 104 is **300**.

This is **sliding window** behavior, not whole-history first/last values.

### 9.2. RANGE: based on sort values and peer groups

A common frame:

~~~sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

Under standard SQL semantics for `ORDER BY`-based frames, `CURRENT ROW` in `RANGE` includes all rows with equal sort values (the peer group) at the current boundary.

For example, two transactions sharing the date 2026-01-05 can fall into each other's frame when `ORDER BY` specifies only **ngay_giao_dich**. This differs from `ROWS`, which operates by individual row position.

### 9.3. GROUPS: by peer group

Some DBMSs also support:

~~~sql
GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
~~~

`GROUPS` steps by **`ORDER BY` peer groups**, rather than individual rows or `RANGE` value intervals. Not all DBMSs support `GROUPS` in the same versions.

When first learning these three value functions, use **ROWS with explicit bounds** for predictability. Only reach for `RANGE`/`GROUPS` when requirements genuinely involve peer groups, and verify your dialect.

### 9.4. Common frame boundaries

| Boundary | Meaning |
|---|---|
| UNBOUNDED PRECEDING | Start of the partition or frame range |
| N PRECEDING | N rows/units before, depending on ROWS/RANGE/GROUPS |
| CURRENT ROW | Current row or peer group, depending on frame mode |
| N FOLLOWING | N rows/units after |
| UNBOUNDED FOLLOWING | End of the partition |

For `FIRST_VALUE`/`LAST_VALUE`/`NTH_VALUE`, changing the frame can change **which row the function is permitted to pick**, even when `PARTITION BY` and `ORDER BY` stay unchanged.

## 10. Two frame patterns worth memorizing

### 10.1. First/last/Nth value of the entire partition

~~~sql
OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

Use when the report needs one fixed value for the entire customer: **first transaction**, **last transaction**, **third transaction**.

### 10.2. First/last value up through the current row

~~~sql
OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND CURRENT ROW
)
~~~

Use when the report tracks progression: **first value from the start until now**, **most recent value up to this point**, or **Nth value once history reaches N rows**.

**Each pattern is right for a different problem.** The bug is never that the default frame is "invalid SQL", but that it **does not match the query author's intent**.

## 11. IGNORE NULLS and RESPECT NULLS

Some DBMSs let you specify how value functions handle NULLs:

- **RESPECT NULLS:** NULLs count as positions in the order/frame. If the selected row holds NULL, the result is NULL.
- **IGNORE NULLS:** skips NULL values of the **target expression** when locating the first/last/Nth element, per DBMS rules and syntax.

Do not mistake **IGNORE NULLS** for deleting entire rows from the `SELECT` output; all rows can still appear, while only the **frame value selection** changes.

### 11.1. FIRST_VALUE example for customer B

B's transactions in order:

~~~text
201: NULL
202: 200
203: 300
~~~

With the full frame:

- **FIRST_VALUE RESPECT NULLS** → NULL.
- **FIRST_VALUE IGNORE NULLS** → 200.

In this case, the **first value** differs from the **first non-NULL value**.

### 11.2. LAST_VALUE example when the partition ends with NULL

Suppose customer D has:

~~~text
Day 1: 100
Day 2: 200
Day 3: NULL
~~~

With the full frame:

- **LAST_VALUE RESPECT NULLS** → NULL.
- **LAST_VALUE IGNORE NULLS** → 200.

When reporting "latest reading", decide whether NULL means **the newest record has no reading yet** or you want "the most recent populated reading". Those are two different requirements.

### 11.3. NTH_VALUE IGNORE NULLS

Customer A:

~~~text
Original positions: 100, NULL, 300, 400
Non-NULL only:      100, 300, 400
~~~

With the full frame:

- **NTH_VALUE(so_tien, 2) RESPECT NULLS** → NULL.
- **NTH_VALUE(so_tien, 2) IGNORE NULLS** → 300.
- **NTH_VALUE(so_tien, 3) IGNORE NULLS** → 400.

When skipping NULLs, **N** counts over the remaining non-NULL sequence, no longer matching the original row position N.

### 11.4. Not every DBMS supports IGNORE NULLS

In mainstream releases:

- **Oracle Database** supports **IGNORE NULLS / RESPECT NULLS** for these functions.
- **SQL Server 2022 and later** support this option on **FIRST_VALUE/LAST_VALUE**; older versions lack that syntax.
- **PostgreSQL** does not implement `IGNORE NULLS` syntax for `FIRST_VALUE`, `LAST_VALUE`, or `NTH_VALUE` in standard releases; behavior matches `RESPECT NULLS`.
- **MySQL 8.0** defines NULL treatment grammar, yet **IGNORE NULLS is unimplemented in common releases**, so using it raises an error; only `RESPECT NULLS`/default works.
- **SQLite** has no `IGNORE NULLS` option for these three functions in its standard window function set.
- **BigQuery** and several analytical engines support `IGNORE NULLS` variants, though **keyword placement in the syntax differs from Oracle and SQL Server**.

Never **copy `IGNORE NULLS` snippets verbatim across DBMSs**. Always check the exact target version's documentation.

## 12. Does NTH_VALUE count from the start or from the end?

Normally, **NTH_VALUE(expr, N)** picks the Nth row **from the start of the frame**. Some dialects also support:

~~~sql
NTH_VALUE(expr, N) FROM LAST ...
~~~

to count backward from the **end of the frame**.

Example for customer A in chronological order:

~~~text
1: 100
2: NULL
3: 300
4: 400
~~~

With the full frame:

- **Second from start** → NULL.
- **Second from end** → 300.
- **Third from end** → NULL.

### 12.1. Oracle: FROM FIRST / FROM LAST

Oracle has syntax along the lines of:

~~~sql
NTH_VALUE(so_tien, 2) FROM LAST
    OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    )
~~~

Actual syntax also accommodates `RESPECT`/`IGNORE NULLS` placement between the function arguments and `OVER`. For customer A, the second value from the end is **300**.

**Important warning:** if you use **FROM LAST** while the default frame stops at `CURRENT ROW`, "last" becomes **the end of the frame at each current row**, not the end of the entire partition. When you want Nth from the end of the full history, **always specify the full frame**.

### 12.2. MySQL: FROM LAST parsed does not mean implemented

In common MySQL 8.0 releases, the `NTH_VALUE` grammar mentions `FROM FIRST`/`FROM LAST`, yet **`FROM LAST` may be accepted by the parser while unimplemented at execution**, raising an error. Do not assume full support merely because a keyword parses.

### 12.3. More portable alternative: reverse ORDER BY

If a DBMS supports `NTH_VALUE` without `FROM LAST`, reverse the ordering:

~~~sql
NTH_VALUE(so_tien, 2) OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich DESC, ma_giao_dich DESC
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

When the original ascending chronological order is completely reversed, the **second row in descending order** equals the **second row from the end** in ascending order.

For true equivalence, ensure:

1. **Reverse every `ORDER BY` key**, including tiebreakers.
2. Specify **`NULLS FIRST`/`LAST`** rules if sort keys can be `NULL`.
3. Use the **same full frame** when evaluating over the entire partition.
4. Confirm whether **`IGNORE NULLS`** is needed; reversing order does not skip NULLs.
5. Do not confuse "second most recent" with "second largest value": those are two different definitions.

## 13. DBMS comparison: overview table

The table below reflects typical support; features evolve across versions, so always verify on your target server.

| DBMS | FIRST_VALUE | LAST_VALUE | NTH_VALUE | IGNORE NULLS | Notes |
|---|---|---|---|---|---|
| **PostgreSQL** | Yes | Yes | Yes | No equivalent `IGNORE NULLS` syntax in common releases | Watch default frame; supports `ROWS`, `RANGE`, `GROUPS` per version |
| **MySQL 8.0+** | Yes | Yes | Yes | `IGNORE NULLS` unimplemented in common releases | `NTH_VALUE FROM LAST` not fully supported; watch `CAST`/types and SQL mode |
| **SQL Server** | Since 2012 | Since 2012 | No direct `NTH_VALUE` in common releases | `FIRST`/`LAST` support `IGNORE NULLS` since 2022 | Use `ROW_NUMBER` to emulate `NTH` |
| **Oracle Database** | Yes | Yes | Yes | Yes | Supports `FROM FIRST`/`FROM LAST` for `NTH_VALUE`; watch frames |
| **SQLite 3.25+** | Yes | Yes | Yes | No equivalent `IGNORE NULLS` option | All three respect frames, unlike `lag`/`lead` |
| **BigQuery** | Yes | Yes | Yes | Yes via GoogleSQL syntax | NULL option name/placement differs from other engines |

**Product name alone cannot substitute for version checks.** Saying "SQL Server" does not tell you whether `IGNORE NULLS` works; "MySQL 5.7" lacks MySQL 8's window functions; other SQL-compatible engines may have their own syntax or limits.

## 14. PostgreSQL: the three functions and the frame trap

PostgreSQL supports all three functions:

~~~sql
SELECT
    ma_khach,
    ma_giao_dich,
    so_tien,
    FIRST_VALUE(so_tien) OVER w AS tien_dau,
    LAST_VALUE(so_tien) OVER w AS tien_cuoi,
    NTH_VALUE(so_tien, 3) OVER w AS tien_thu_ba
FROM giao_dich
WINDOW w AS (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
ORDER BY ma_khach, ngay_giao_dich, ma_giao_dich;
~~~

**`WINDOW w AS (...)`** names a window specification for reuse. Support for the `WINDOW` clause varies across DBMSs; for higher portability, repeat `OVER(...)` or use an intermediate query.

### 14.1. NULL

In common PostgreSQL versions, `FIRST_VALUE`/`LAST_VALUE`/`NTH_VALUE` follow **`RESPECT NULLS`** behavior; there is no Oracle-style `IGNORE NULLS` option.

To retrieve the **first non-NULL value**, you can order non-NULL rows first:

~~~sql
SELECT
    ma_giao_dich,
    ma_khach,
    so_tien,
    FIRST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY
            CASE WHEN so_tien IS NULL THEN 1 ELSE 0 END,
            ngay_giao_dich,
            ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_khong_null_dau
FROM giao_dich;
~~~

Within each customer, non-NULL rows sort ahead of NULLs, then chronologically. Because only one value is picked, this matches the **partition-wide first non-NULL value in chronological order**, provided tiebreakers are deterministic.

**Note:** this trick **changes the window ordering** to select a value. Never use it as-is when computing an original sliding frame or when `NTH_VALUE` must respect a specific row subset. For those problems, redesign the frame or CTE around the true semantics.

### 14.2. Skipping trailing NULLs via reversed order

To get the **latest non-NULL value** for each customer:

~~~sql
FIRST_VALUE(so_tien) OVER (
    PARTITION BY ma_khach
    ORDER BY
        CASE WHEN so_tien IS NULL THEN 1 ELSE 0 END,
        ngay_giao_dich DESC,
        ma_giao_dich DESC
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

Among non-NULL rows, the newest row sits first. This emulates **whole-partition** `IGNORE NULLS` when unavailable, not a general replacement for arbitrary frames.

## 15. MySQL 8: FIRST_VALUE/LAST_VALUE/NTH_VALUE

MySQL 8.0 provides these window functions:

~~~sql
SELECT
    ma_khach,
    ma_giao_dich,
    so_tien,
    FIRST_VALUE(so_tien) OVER w AS tien_dau,
    LAST_VALUE(so_tien) OVER w AS tien_cuoi,
    NTH_VALUE(so_tien, 2) OVER w AS tien_thu_hai
FROM giao_dich
WINDOW w AS (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
ORDER BY ma_khach, ngay_giao_dich, ma_giao_dich;
~~~

MySQL supports named windows via `WINDOW` in the 8.0 series; check syntax restrictions if combining `WINDOW` with other clauses.

### 15.1. RESPECT NULLS is standard behavior

MySQL 8.0 documents `RESPECT NULLS`; `IGNORE NULLS` may be parsed by the grammar yet remains unimplemented for execution. Do not put **`IGNORE NULLS`** into MySQL queries without verifying your exact server version.

### 15.2. NTH_VALUE and FROM LAST

For "second from end", use **descending `ORDER BY` + full frame** instead of expecting `FROM LAST` to execute in MySQL 8.0:

~~~sql
SELECT
    ma_giao_dich,
    ma_khach,
    NTH_VALUE(so_tien, 2) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich DESC, ma_giao_dich DESC
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_thu_hai_tu_cuoi
FROM giao_dich;
~~~

### 15.3. N is a position, not an arbitrary parameter in every version

Some MySQL versions restrict which expressions are valid for **N** and require N to be a non-NULL positive integer. When N is user-selected, pass an appropriately typed parameter and verify version rules rather than concatenating N into SQL strings.

## 16. SQL Server: FIRST_VALUE/LAST_VALUE built-in, NTH_VALUE emulated

SQL Server supports `FIRST_VALUE`/`LAST_VALUE` with `OVER` and explicit frames:

~~~sql
SELECT
    ma_khach,
    ma_giao_dich,
    so_tien,
    FIRST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_dau,
    LAST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_cuoi
FROM giao_dich;
~~~

There is no SQL Server keyword that automatically makes `LAST_VALUE` mean "end of whole partition". **`ROWS ... UNBOUNDED FOLLOWING`** remains the clear, explicit way.

### 16.1. SQL Server 2022+ and IGNORE NULLS

In SQL Server 2022 and later, you can use the NULL treatment option on `FIRST_VALUE`/`LAST_VALUE` in T-SQL syntax:

~~~sql
FIRST_VALUE(so_tien) IGNORE NULLS OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

For B, this selects **200** instead of NULL.

On SQL Server 2019 and earlier, **never assume `IGNORE NULLS` works**. Emulate it with an appropriate window ordering or a CTE filtering populated rows.

### 16.2. Emulating NTH_VALUE with ROW_NUMBER + window aggregate

For a numeric **so_tien** column supporting `MAX`:

~~~sql
WITH xep_hang AS (
    SELECT
        g.*,
        ROW_NUMBER() OVER (
            PARTITION BY ma_khach
            ORDER BY ngay_giao_dich, ma_giao_dich
        ) AS so_thu_tu
    FROM giao_dich g
)
SELECT
    ma_giao_dich,
    ma_khach,
    so_tien,
    MAX(
        CASE
            WHEN so_thu_tu = 3 THEN so_tien
            ELSE NULL
        END
    ) OVER (
        PARTITION BY ma_khach
    ) AS tien_thu_ba
FROM xep_hang
ORDER BY ma_khach, ngay_giao_dich, ma_giao_dich;
~~~

Within each customer, at most **one row** has `so_thu_tu = 3`. `MAX` over the `CASE` expression broadcasts that row's amount across the entire partition.

The result matches **`NTH_VALUE(so_tien, 3)` over the full frame with `RESPECT NULLS`**, provided:

- `ROW_NUMBER`'s ordering is the desired order.
- Each partition uniquely identifies row 3 via a tiebreaker in `ORDER BY`.
- The expression's data type supports `MAX`.
- If row 3 has a NULL `so_tien` or does not exist, the result is NULL, matching the chosen `NTH_VALUE` semantics.

**Do not use plain `MAX(so_tien)`** to replace `NTH_VALUE`: `MAX` picks the largest value, not the third row.

### 16.3. If MAX cannot be used, JOIN back to the numbered row

Alternative pattern:

~~~sql
WITH xep_hang AS (
    SELECT
        g.*,
        ROW_NUMBER() OVER (
            PARTITION BY ma_khach
            ORDER BY ngay_giao_dich, ma_giao_dich
        ) AS so_thu_tu
    FROM giao_dich g
),
dong_thu_ba AS (
    SELECT ma_khach, so_tien
    FROM xep_hang
    WHERE so_thu_tu = 3
)
SELECT
    x.ma_giao_dich,
    x.ma_khach,
    x.so_tien,
    n.so_tien AS tien_thu_ba
FROM xep_hang x
LEFT JOIN dong_thu_ba n
    ON n.ma_khach = x.ma_khach;
~~~

In our sample dataset, **ma_khach is NOT NULL**, so equality `JOIN` on the partition key is safe. If a partition key can be NULL, `GROUP BY` and `PARTITION BY` group NULLs together, whereas **`NULL = NULL` in `JOIN` is not TRUE**; exact emulation requires null-safe join predicates or another DBMS-appropriate mechanism.

## 17. Oracle Database: all three functions and FROM LAST

Oracle supports `FIRST_VALUE`, `LAST_VALUE`, and `NTH_VALUE` as analytic functions.

~~~sql
SELECT
    ma_khach,
    ma_giao_dich,
    so_tien,
    FIRST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_dau,
    LAST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_cuoi,
    NTH_VALUE(so_tien, 3) FROM FIRST OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_thu_ba
FROM giao_dich;
~~~

### 17.1. IGNORE NULLS in Oracle

Conceptual example: first non-NULL amount per customer.

~~~sql
FIRST_VALUE(so_tien) IGNORE NULLS OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

Oracle provides `IGNORE`/`RESPECT NULLS` options on these functions; exact syntax placement for `NTH_VALUE` combining `FROM FIRST`/`FROM LAST` and NULL treatment must follow Oracle's grammar.

### 17.2. NTH_VALUE FROM LAST

To get the amount of the second row from the **end**:

~~~sql
NTH_VALUE(so_tien, 2) FROM LAST OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

Specify the **full frame** so "last" does not shift with each current row.

### 17.3. Oracle also offers KEEP (DENSE_RANK ...)

Oracle also has aggregate constructs like **`MIN/MAX(...) KEEP (DENSE_RANK FIRST/LAST ORDER BY ...)`** to pull values belonging to the first/last rank group. That is semantically distinct, especially when ties occur and one row per group is desired.

Never treat `KEEP`, `FIRST_VALUE`, and `ROW_NUMBER` as interchangeable in all cases: verify tie handling and desired output granularity.

## 18. SQLite: all three value functions respect frames

SQLite starting from window-capable releases (3.25.0+) supports `FIRST_VALUE`, `LAST_VALUE`, and `NTH_VALUE`.

~~~sql
SELECT
    ma_khach,
    ma_giao_dich,
    so_tien,
    first_value(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_dau,
    last_value(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_cuoi,
    nth_value(so_tien, 3) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tien_thu_ba
FROM giao_dich;
~~~

In SQLite, **`lag`/`lead`** and `FIRST_VALUE`/`LAST_VALUE`/`NTH_VALUE` differ regarding frames: **`lag`/`lead`** reference partition rows by relative offset, whereas **these three value functions respect the frame specification**. That is why mastering frames matters even if you already know `LAG`/`LEAD`.

SQLite does not support `IGNORE NULLS` syntax for these three functions in standard SQL. To get the first/last non-NULL value, prioritize non-NULLs in ordering or pre-filter in an earlier step.

### 18.1. NTH_VALUE is not LAG with offset N

- **NTH_VALUE(expr, 3)** picks the **third row of the frame**.
- **LAG(expr, 3)** retrieves the value **three rows before the current row** in the partition per `LAG` rules.
- **LEAD(expr, 3)** retrieves the value **three rows after the current row**.

These answer three different questions, even if on certain rows they happen to yield the same value.

## 19. BigQuery and analytical systems

In BigQuery's GoogleSQL, `FIRST_VALUE`, `LAST_VALUE`, and `NTH_VALUE` belong to navigation functions. BigQuery supports **`RESPECT NULLS / IGNORE NULLS`**, with the keyword placed **inside the argument list**.

Illustrative BigQuery-style example:

~~~sql
FIRST_VALUE(so_tien IGNORE NULLS) OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

With `NTH_VALUE`:

~~~sql
NTH_VALUE(so_tien, 2 IGNORE NULLS) OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

These queries **cannot be copied verbatim** to Oracle or SQL Server because NULL-treatment syntax placement differs.

In other analytical engines like Snowflake, Databricks SQL, Trino, or DuckDB, support varies by product and version. When porting queries, check **function names, NULL-treatment syntax, `FROM LAST`, default frames, and supported data types** rather than just checking whether `OVER` exists.

## 20. Non-deterministic results when ORDER BY has duplicate values

Suppose customer Z's first two transactions share the same date, with amounts 100 and 200:

~~~text
ma_giao_dich | ngay_giao_dich | so_tien
-------------+----------------+--------
1            | 2026-01-01     | 100
2            | 2026-01-01     | 200
~~~

If you write:

~~~sql
FIRST_VALUE(so_tien) OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

both rows share the same `ORDER BY` key. The DBMS has no obligation to place ID 1 ahead of ID 2 when ID is absent from `ORDER BY`; `FIRST_VALUE` can return 100 or 200 depending on unconstrained plan ordering.

Fix with an explicit tiebreaker:

~~~sql
ORDER BY ngay_giao_dich, ma_giao_dich
~~~

Now ID 1 takes precedence.

### 20.1. ORDER BY at the end of SELECT cannot fix an under-specified OVER

~~~sql
SELECT
    FIRST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich
    ) AS tien_dau
FROM giao_dich
ORDER BY ma_giao_dich;
~~~

The outer `ORDER BY` only sorts **result rows**. It does not add `ma_giao_dich` to the ordering used **inside** `FIRST_VALUE`. For deterministic results, add the tiebreaker to **`ORDER BY` inside `OVER(...)`**.

### 20.2. What if timestamps collide?

Using timestamps instead of dates can still yield ties in systems emitting multiple events in the same instant. Include an **`event_id`**, a source-provided sequence, or a clear business tiebreaker. If the business domain itself defines no order between two simultaneous events, acknowledge that a "unique first/last row" is undefined rather than picking arbitrarily.

## 21. Chronological FIRST/LAST vs monetary MIN/MAX

Consider one customer's data:

| Timestamp | so_tien |
|---|---:|
| 01/01 | 500 |
| 03/01 | 100 |
| 05/01 | 300 |

With ascending timestamp order and full frame:

- **FIRST_VALUE(so_tien)** = 500.
- **LAST_VALUE(so_tien)** = 300.
- **MIN(so_tien)** = 100.
- **MAX(so_tien)** = 500.
- **NTH_VALUE(so_tien, 2)** = 100.

Here `MIN` happens to equal the 2nd value and `MAX` happens to equal `FIRST`, yet there is no fixed relationship. Changing chronological order changes positional functions without necessarily changing `MIN`/`MAX`.

### 21.1. Second-largest value is a different question

To get the second-largest value, first decide **whether duplicates count**, then sort by value:

~~~sql
NTH_VALUE(so_tien, 2) OVER (
    PARTITION BY ma_khach
    ORDER BY so_tien DESC, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

This returns the **second row in descending amount order**, not necessarily the **second-largest distinct value**. If two rows both hold 500, the second `NTH_VALUE` is still 500.

If you want the **second-largest distinct value**, deduplicate `DISTINCT` amounts or use `DENSE_RANK` over an appropriate distinct set. Decide how to treat `NULL` amounts as well.

## 22. Fetching first/last transaction while keeping same-row columns aligned

`FIRST_VALUE` can be applied to multiple columns, provided you use the **exact same `ORDER BY` and frame** so all values come from the same row.

~~~sql
SELECT
    ma_khach,
    ma_giao_dich,
    so_tien,
    FIRST_VALUE(ma_giao_dich) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS ma_giao_dich_dau,
    FIRST_VALUE(so_tien) OVER (
        PARTITION BY ma_khach
        ORDER BY ngay_giao_dich, ma_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS so_tien_dau
FROM giao_dich;
~~~

For A, `ma_giao_dich_dau = 101` and `so_tien_dau = 100`, both belonging to transaction 101.

### 22.1. Risk of mismatched rows when each column uses a different ORDER BY

If one `FIRST_VALUE` picks an ID ordered by **date**, while another `FIRST_VALUE` picks an amount ordered by **amount ascending**, the two values can originate from **two different transactions**. You cannot present them as a single representative record.

### 22.2. When you want strictly one first/last transaction row

A clean option:

~~~sql
WITH xep_hang AS (
    SELECT
        g.*,
        ROW_NUMBER() OVER (
            PARTITION BY ma_khach
            ORDER BY ngay_giao_dich DESC, ma_giao_dich DESC
        ) AS rn_moi_nhat
    FROM giao_dich g
)
SELECT
    ma_khach,
    ma_giao_dich,
    ngay_giao_dich,
    so_tien
FROM xep_hang
WHERE rn_moi_nhat = 1;
~~~

The query returns strictly **one newest row per customer** when the tiebreaker is unique. If multiple rows share the exact same timestamp and you want all tied rows, consider `RANK`/`DENSE_RANK` instead of `ROW_NUMBER`.

**`FIRST_VALUE`/`LAST_VALUE`** excel when **repeating analytical values on every row**; **`ROW_NUMBER` + outer filter** excels when **selecting a single specific row**.

## 23. WHERE, GROUP BY, HAVING, and window functions

In SQL's logical processing model, window functions are evaluated after the query block's row set for `SELECT` has been formed. Hence, in most DBMSs:

- Do not place **`FIRST_VALUE`/`LAST_VALUE`/`NTH_VALUE`** directly in same-level `WHERE`.
- Do not place them directly in `HAVING` as row-level conditions before windowing.
- They may be used in `SELECT` and, per DBMS limits, `ORDER BY`.
- To filter on window function results, use a **CTE or derived table**.

### 23.1. Filtering transactions whose amount differs from the customer's first amount

~~~sql
WITH x AS (
    SELECT
        g.*,
        FIRST_VALUE(so_tien) OVER (
            PARTITION BY ma_khach
            ORDER BY ngay_giao_dich, ma_giao_dich
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND UNBOUNDED FOLLOWING
        ) AS tien_dau
    FROM giao_dich g
)
SELECT *
FROM x
WHERE so_tien IS DISTINCT FROM tien_dau;
~~~

**`IS DISTINCT FROM`** performs null-safe comparison in DBMSs that support it, such as PostgreSQL. If your DBMS lacks this operator or uses different syntax, write explicit `NULL` comparison logic. Never substitute **`so_tien <> tien_dau`** when NULL vs non-NULL differences matter.

### 23.2. GROUP BY changes the window's input set

If before calling a window function you `GROUP BY` customer and month, each **row** seen by `FIRST_VALUE` is a **monthly summary row**, no longer an individual raw transaction.

Example intent: "Each customer's first-month and last-month revenue":

1. Aggregate revenue by **customer–month**.
2. Apply `FIRST_VALUE`/`LAST_VALUE` over the **aggregated** result ordered by month.

Do not reuse the same syntax assuming it represents the **first/last transaction's** amount. Always verify the *grain* of the source fed into the window.

## 24. NULL in ORDER BY vs NULL in the value expression

NULLs can appear in two different places:

1. **`ORDER BY` expression** contains NULL: determines whether the row sorts at the start or end.
2. **Value expression** contains NULL: determines what `FIRST`/`LAST`/`NTH` returns.

Example:

~~~sql
FIRST_VALUE(so_tien) OVER (
    PARTITION BY ma_khach
    ORDER BY ngay_giao_dich, ma_giao_dich
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
)
~~~

If **`so_tien` is NULL** on the first row while date is non-NULL, `FIRST_VALUE` returns NULL by default. If **`ngay_giao_dich` is NULL**, ordering itself is affected: some DBMSs put NULLs first under `ASC`, while others put them last.

### 24.1. Explicit NULL ordering rule

A fairly portable pattern:

~~~sql
ORDER BY
    CASE WHEN ngay_giao_dich IS NULL THEN 1 ELSE 0 END,
    ngay_giao_dich,
    ma_giao_dich
~~~

Rows with non-NULL dates come first, and NULL dates come last. If your DBMS supports **`NULLS FIRST / NULLS LAST`** in window `ORDER BY`, you can use that syntax per your version.

**Important:** pushing NULL dates to the end does **not** skip NULL amounts. Those two rules are independent.

## 25. NTH_VALUE and user-selected dynamic N

Suppose a UI allows choosing **N = 1, 2, 3, ...**. On the business side, check:

- Is N a positive integer?
- Can N exceed the partition's row count?
- Do we count NULL rows or only non-NULL values?
- Do we count from the start or from the end?
- Do we need the result repeated on every row or just one row?

In SQL, some DBMSs restrict what expressions are valid for N and reject NULL or `<= 0`. With MySQL and others, verify N parameter rules rather than interpolating user input directly into SQL.

### 25.1. Parameterization via JDBC

Parameterized syntax example for a DBMS supporting `NTH_VALUE`:

~~~java
String sql = """
    SELECT
        ma_giao_dich,
        ma_khach,
        NTH_VALUE(so_tien, ?) OVER (
            PARTITION BY ma_khach
            ORDER BY ngay_giao_dich, ma_giao_dich
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND UNBOUNDED FOLLOWING
        ) AS so_tien_thu_n
    FROM giao_dich
    """;

int n = 3;
if (n < 1) {
    throw new IllegalArgumentException("N must be >= 1");
}

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, n);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read results according to DBMS rules and data types.
        }
    }
}
~~~

**Note:** whether a **`?`** placeholder works in N's position inside `NTH_VALUE` **depends on the DBMS, driver, and version**. This example illustrates implementation when binding is supported there; if a DBMS requires a literal, the application must **strictly validate and allowlist** values rather than concatenating arbitrary user input into SQL.

### 25.2. When N exceeds the transaction count

If C has only one transaction and `N = 3`, `NTH_VALUE` normally returns NULL. To report "insufficient transactions", include a count column:

~~~sql
COUNT(*) OVER (PARTITION BY ma_khach) AS tong_so_giao_dich
~~~

The application can distinguish:

- `tong_so_giao_dich < N` → **fewer than N rows exist**.
- `tong_so_giao_dich >= N` and `NTH_VALUE` returns NULL → **row N exists with a NULL value**, under `RESPECT NULLS`.

When using `IGNORE NULLS`, count **non-NULL expression values**, not just `COUNT(*)`.

## 26. Emulating NTH_VALUE while skipping NULLs

A more portable approach is numbering only rows with **`so_tien IS NOT NULL`**, then joining the Nth value back to all rows of the same customer.

Example finding each customer's **second non-NULL amount**:

~~~sql
WITH so_tien_co_du_lieu AS (
    SELECT
        ma_khach,
        so_tien,
        ROW_NUMBER() OVER (
            PARTITION BY ma_khach
            ORDER BY ngay_giao_dich, ma_giao_dich
        ) AS rn_khong_null
    FROM giao_dich
    WHERE so_tien IS NOT NULL
),
gia_tri_thu_hai AS (
    SELECT
        ma_khach,
        so_tien
    FROM so_tien_co_du_lieu
    WHERE rn_khong_null = 2
)
SELECT
    g.ma_giao_dich,
    g.ma_khach,
    g.so_tien,
    t.so_tien AS tien_khong_null_thu_hai
FROM giao_dich g
LEFT JOIN gia_tri_thu_hai t
    ON t.ma_khach = g.ma_khach
ORDER BY g.ma_khach, g.ngay_giao_dich, g.ma_giao_dich;
~~~

On our data:

- A has non-NULL sequence **100, 300, 400** → 2nd is **300**.
- B has non-NULL sequence **200, 300** → 2nd is **300**.
- C has only **500** → 2nd does not exist, returns NULL.

This emulates **`NTH_VALUE(..., 2 IGNORE NULLS)` over the full partition** given matching partitions and ordering. It is not equivalent to `NTH_VALUE` over a **sliding frame relative to the current row**, because the CTE picked the second value across the **entire partition**.

### 26.1. Nullable partition keys

In this example, **`ma_khach` is NOT NULL**. If `ma_khach` can be NULL and `PARTITION BY` places NULL rows into one group, a `LEFT JOIN` using **`=`** will fail to match the NULL group. In that case, use a null-safe join condition or redesign with a window aggregate.

## 27. FIRST_VALUE IGNORE NULLS on sliding frames: avoid the wrong trick

Suppose you want the **first non-NULL value within the last three transactions**, not the first non-NULL value across the customer's entire history.

Frame:

~~~sql
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
~~~

If you push NULLs to the end of the **entire partition** using `CASE` in `ORDER BY`, you have **altered which rows belong to the sliding frame**. The result is no longer "the last three transactions chronologically".

The proper solution keeps the chronological frame intact and applies **`IGNORE NULLS` directly to that frame** if the DBMS supports it. Otherwise, design an algorithm that preserves each frame's exact scope, such as:

- A CTE numbering rows plus a correlated query scanning only rows numbered `rn - 2` through `rn`.
- A `LATERAL` join / `APPLY` (where supported) fetching the first non-NULL value within that exact slice.
- Another analytical expression verified equivalent in your DBMS.

**Principle:** the "sort NULLs last" trick is handy when picking one value from the **entire partition**, but it does not preserve the semantics of **dynamic sliding frames**.

## 28. Comparison with LAG, LEAD, ROW_NUMBER, and RANK

| Function | Question answered | Depends on frame? |
|---|---|---|
| FIRST_VALUE(expr) | First value of the frame | Yes |
| LAST_VALUE(expr) | Last value of the frame | Yes |
| NTH_VALUE(expr,n) | Nth value of the frame | Yes |
| LAG(expr,k) | Value k rows before the current row in order | Separate behavior; not interpreted like frame FIRST/LAST |
| LEAD(expr,k) | Value k rows after the current row | Separate behavior |
| ROW_NUMBER() | Unique sequential row number within partition | Order-based, does not pick Nth value from frame |
| RANK() | Rank with gaps on ties | Peer-group based |
| DENSE_RANK() | Gapless rank on ties | Peer-group based |

### 28.1. NTH_VALUE is not RANK

Suppose amounts in descending order are:

~~~text
500, 500, 300, 200
~~~

**NTH_VALUE(so_tien, 2)** ordered by amount descending returns **500** because the second row also holds 500.

However, **`DENSE_RANK = 2`** identifies **300** because the second distinct tier is 300.

### 28.2. NTH_VALUE is not LEAD

On customer A:

- `NTH_VALUE(so_tien, 3)` full frame = 300 **on every row**.
- `LEAD(so_tien, 1)` on row 101 returns row 102's NULL; on row 102 returns 300; on row 103 returns 400; on row 104 no next row exists so it returns NULL unless given a default.

`NTH_VALUE` anchors to a **fixed position in the frame**; `LEAD` looks at a **position relative to the current row**.

## 29. Performance and index usability

Window functions typically require sorting or scanning rows by:

~~~sql
PARTITION BY ma_khach
ORDER BY ngay_giao_dich, ma_giao_dich
~~~

A helpful index candidate can be:

~~~sql
CREATE INDEX idx_giao_dich_khach_ngay_ma
ON giao_dich (ma_khach, ngay_giao_dich, ma_giao_dich);
~~~

Whether the index is used depends on the DBMS, row count, `WHERE` predicates, and execution plan. This index **does not guarantee every window query avoids a `SORT`**.

### 29.1. Full-partition frames may require looking ahead

To compute partition-wide `LAST_VALUE` on the first row, the DBMS must know the partition's last row. A plan may buffer rows or perform sorting/partitioning. Resource consumption depends on row width, row count, and the optimizer.

### 29.2. Avoid unnecessary distinct window specifications

If a `SELECT` has multiple functions sharing the same `PARTITION`/`ORDER`/frame, use a **`WINDOW` clause** where supported or identical `OVER` specifications so the optimizer can share execution work. Differing `ASC`/`DESC` orders may force extra sort steps.

### 29.3. Optimize for the actual business need

If you need **only one newest transaction per customer**, a `ROW_NUMBER` query with `rn = 1`, or another top-per-group pattern, can be simpler than evaluating `LAST_VALUE` across **every transaction** followed by `DISTINCT`.

If you need **first/last values repeated on every transaction** to compute variances, `FIRST_VALUE`/`LAST_VALUE` are the natural choice.

### 29.4. Never drop tiebreakers just to make a query faster

Removing **ma_giao_dich** from `ORDER BY` can alter ordering on same-date rows, making `FIRST`/`LAST`/`NTH` results non-deterministic. Improve performance through proper indexing and plans rather than sacrificing determinism when business rules require an unambiguous value.

## 30. Practical scenario: change from first to last transaction

Suppose you want the monetary difference between each customer's first and last transaction, while still displaying every transaction:

~~~sql
WITH x AS (
    SELECT
        ma_giao_dich,
        ma_khach,
        ngay_giao_dich,
        so_tien,
        FIRST_VALUE(so_tien) OVER (
            PARTITION BY ma_khach
            ORDER BY ngay_giao_dich, ma_giao_dich
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND UNBOUNDED FOLLOWING
        ) AS tien_dau,
        LAST_VALUE(so_tien) OVER (
            PARTITION BY ma_khach
            ORDER BY ngay_giao_dich, ma_giao_dich
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND UNBOUNDED FOLLOWING
        ) AS tien_cuoi
    FROM giao_dich
)
SELECT
    ma_giao_dich,
    ma_khach,
    so_tien,
    tien_dau,
    tien_cuoi,
    tien_cuoi - tien_dau AS chenh_lech
FROM x
ORDER BY ma_khach, ma_giao_dich;
~~~

For customer A: **`tien_dau = 100`**, **`tien_cuoi = 400`**, difference **300**. For customer B: **`tien_dau = NULL`**, **`tien_cuoi = 300`**, so **`chenh_lech = NULL`** under SQL NULL subtraction.

Never blindly use `COALESCE(tien_dau, 0)` to turn NULL into 0 when the initial value is **genuinely unknown**. That would make the report show a change of 300 that does not reflect real data.

### 30.1. Difference between first and last populated values

If the business wants to skip transactions with NULL `so_tien`, use **`IGNORE NULLS`** where supported or emulate picking the first/last non-NULL rows. Then B has first populated value = 200, last populated value = 300, and difference = 100.

The two reports mean different things:

- **Amount of the first transaction:** can be NULL.
- **First recorded non-NULL amount:** may come from the second or later transaction.

Do not give both the same report column name without explanation.

## 31. Practical scenario: Nth value in an event history

A status-tracking system needs the **status at each device's third change**.

Suppose table **lich_su_trang_thai**:

~~~text
id_su_kien
ma_thiet_bi
thoi_diem
trang_thai
~~~

If the DBMS supports `NTH_VALUE`, use:

~~~sql
SELECT
    ma_thiet_bi,
    id_su_kien,
    NTH_VALUE(trang_thai, 3) OVER (
        PARTITION BY ma_thiet_bi
        ORDER BY thoi_diem, id_su_kien
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS trang_thai_lan_thu_ba
FROM lich_su_trang_thai;
~~~

Several points must be clarified:

1. Does **"third time"** count NULL statuses?
2. If two events share a timestamp, which came first? Use `id_su_kien` or a true sequence?
3. If a device only has two events, how should insufficient data be represented?
4. If history includes late-arriving events, does **`thoi_diem_su_kien`** differ from **`thoi_diem_nhap`**?
5. If strictly one row per device is needed, should we pick the third row directly via `ROW_NUMBER` and filter, instead of repeating the Nth value across every row?

These questions determine business correctness far more than memorizing syntax.

## 32. Common mistakes

| Misconception or bug | Problem | Fix |
|---|---|---|
| "LAST_VALUE always gets the partition end." | Function returns the end of the **current frame** | Specify full frame if targeting the whole partition |
| "FIRST_VALUE is MIN." | First row in `ORDER BY` is not necessarily the smallest value | Pick the function matching the question |
| "NTH_VALUE is the Nth largest distinct value." | NTH counts frame rows, usually including duplicates | For distinct rank, use an appropriate ranking technique |
| Omitting `PARTITION BY` | Mixes different customers/devices | Partition by the business key |
| Omitting `ORDER BY` or non-unique `ORDER BY` | "First/last/Nth" is non-deterministic | Specify ordering and a tiebreaker |
| Putting `ORDER BY` only in the outer `SELECT` | Does not govern order inside the window | Add `ORDER BY` inside `OVER` |
| Using default frame for `LAST_VALUE` | Returns last value through `CURRENT ROW`/peers | `ROWS UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING` |
| Thinking `ROWS` and `RANGE` are identical | `RANGE` uses peer groups; `ROWS` uses row positions | Specify the frame mode explicitly |
| Using `RANGE` ordered only by date with same-date rows | `LAST_VALUE` may pick an unstable peer | Unique tiebreaker and explicit frame |
| "IGNORE NULLS drops rows from SELECT." | Only changes value selection | Read NULL treatment semantics carefully |
| Assuming every DBMS has `IGNORE NULLS` | PostgreSQL/SQLite/MySQL 8 have limits | Check version documentation |
| Assuming MySQL `FROM LAST` definitely works | Syntax may parse without executing | Reverse `ORDER BY` + full frame |
| Calling `NTH_VALUE` in mainstream SQL Server | No direct built-in function | `ROW_NUMBER` + `CASE`/CTE |
| `N = 0` | NTH is 1-based | Validate positive integer N |
| NTH returning NULL means missing row | Row N may exist with NULL `expr` | `COUNT(*)` + `ROW_NUMBER` to distinguish |
| Using `MAX(so_tien)` instead of NTH | `MAX` picks maximum value, not position N | Rank by position |
| Using `MAX` on unsupported data types | `MAX`-based NTH emulation fails on some types | `JOIN` back to the `rn = N` row |
| Using sort-NULL-last trick on sliding frames | Alters the frame membership | Preserve original frame, use proper NULL-skipping logic |
| Grouping with `GROUP BY` and expecting window to see raw transactions | Window sees aggregated rows | Verify input grain |
| Putting window functions directly in `WHERE` | Window is unavailable at same-level `WHERE` | CTE/derived table |
| NTH from end while reversing only one sort key | Order is not fully reversed | Reverse all sort keys and NULL ordering |
| Ignoring NULLs in `ORDER BY` keys | Rows with NULL dates sort differently across DBMSs | `NULLS FIRST/LAST` or `CASE` |
| Concurrent reads over mutating data | First/last results can vary across snapshots | Choose suitable transaction/snapshot isolation |
| Assuming window automatically returns one row per partition | Windows preserve every row | Outer `ROW_NUMBER` filter or reshape query |

## 33. Recommended test suite

When developing a report using `FIRST`/`LAST`/`NTH`, test at least:

| Case | Test data | What to verify |
|---|---|---|
| One row | Customer C has only 1 transaction | `FIRST=LAST`; `NTH(2/3)=NULL` |
| Two rows | A customer with 2 transactions | `NTH(3)=NULL` |
| Three rows | Three transactions on different dates | `NTH(3)` selects the exact third row |
| First row NULL | Customer B | `FIRST RESPECT=NULL`; `IGNORE=200` |
| Nth row NULL | Customer A, N=2 | Position N exists, yet value is NULL |
| Last row NULL | Append a trailing row missing amount | `LAST RESPECT` differs from `LAST IGNORE` |
| Tied timestamps | Customer A, 102 and 103 same day | Tiebreaker needed |
| N greater than row count | N=10 for customer A | NULL due to missing position |
| N=1 | `NTH` compared to `FIRST` | Identical results given same frame/NULL treatment |
| N from end | N=2 from end for customer A | Returns 300 |
| Default frame | Omit `ROWS ...` | `LAST` may not equal partition end |
| Sliding frame | `ROWS 2 PRECEDING` | Output varies per row |
| Multiple partitions | A, B, C | Customers never mixed |
| `PARTITION BY NULL` | Missing group key | NULL group and re-joins require null-safe logic |
| Tied values | Two rows with same amount | Do not confuse Nth row with distinct rank |
| Time-zone timestamps | Two sources in different zones | Normalize event ordering |
| String types | `FIRST_VALUE(trang_thai)` | Avoid `MAX` emulation when semantics/types mismatch |

### 33.1. Checking expected results on the lesson dataset

With full frame and ordering **`ngay_giao_dich, ma_giao_dich`**:

~~~text
A:
first = 100
last  = 400
nth2  = NULL
nth3  = 300

B:
first = NULL
last  = 300
nth2  = 200
nth3  = 300

C:
first = 500
last  = 500
nth2  = NULL
nth3  = NULL
~~~

Use these values to predict outputs before running SQL. If you observe different numbers, re-check **`ORDER BY`, frame, NULL treatment, and loaded data**, not just the function name.

## 34. Self-practice exercises

### Exercise 1 — Choosing the right function

To retrieve **the amount of each customer's chronologically first transaction** and repeat that amount on every transaction row, should you use `MIN`, `FIRST_VALUE`, or `ROW_NUMBER`?

<details>
<summary>Answer hint</summary>

**FIRST_VALUE(so_tien) OVER(PARTITION BY ma_khach ORDER BY ngay_giao_dich, ma_giao_dich ...)** with the appropriate frame. `MIN` returns the smallest number; `ROW_NUMBER` helps select the first row if needed, yet does not directly repeat the first amount across every row like `FIRST_VALUE`.

</details>

### Exercise 2 — LAST_VALUE and the default frame

For customer A, with deterministic date/ID ordering and a frame from start to `CURRENT ROW`, what is `LAST_VALUE(so_tien)` on transaction 101?

<details>
<summary>Answer hint</summary>

**100**, because transaction 101's frame contains only the first row. To get **400** (end of the full partition), use a full frame through **`UNBOUNDED FOLLOWING`**.

</details>

### Exercise 3 — FIRST_VALUE when first is NULL

Customer B has amounts in order: NULL, 200, 300. What does `FIRST_VALUE RESPECT NULLS` return on the full frame?

<details>
<summary>Answer hint</summary>

**NULL**, because the first row is a transaction with a NULL amount.

</details>

### Exercise 4 — IGNORE NULLS

Still customer B: what does `FIRST_VALUE IGNORE NULLS` full frame return?

<details>
<summary>Answer hint</summary>

**200**, the first non-NULL amount in order.

</details>

### Exercise 5 — Third NTH_VALUE

Customer A has amounts 100, NULL, 300, 400. What does `NTH_VALUE(so_tien, 3) RESPECT NULLS` full frame return?

<details>
<summary>Answer hint</summary>

**300**, at the third row.

</details>

### Exercise 6 — Second NTH is NULL

Customer A has four transactions. Why does `NTH_VALUE(so_tien, 2)` full frame still return NULL?

<details>
<summary>Answer hint</summary>

Because the second row **exists**, yet its `so_tien` value is NULL. You cannot conclude a second row is missing from `NTH_VALUE` alone; use `COUNT`/`ROW_NUMBER`.

</details>

### Exercise 7 — N exceeds row count

Customer C has only one transaction. What does `NTH_VALUE(so_tien, 3)` full frame return?

<details>
<summary>Answer hint</summary>

**NULL**, because the frame has no third row.

</details>

### Exercise 8 — Second from end

Customer A in date/ID order has amounts 100, NULL, 300, 400. What is the second value from the end?

<details>
<summary>Answer hint</summary>

**300**. If the DBMS lacks `FROM LAST`, use `NTH_VALUE(so_tien, 2)` with **`ORDER BY date DESC, id DESC`** and a full frame.

</details>

### Exercise 9 — 0-based or 1-based?

What does `NTH_VALUE(expr, 1)` retrieve?

<details>
<summary>Answer hint</summary>

The value on the **first row of the frame**, matching `FIRST_VALUE` with the same ordering, frame, and NULL policy. Position N starts at 1, not 0.

</details>

### Exercise 10 — Tie-breaking

Two transactions share a timestamp yet have different amounts. Why is `ORDER BY thoi_diem` insufficient to guarantee deterministic `FIRST_VALUE`?

<details>
<summary>Answer hint</summary>

Because the two rows share the **same sort key**, leaving the DBMS with no rule for choosing which comes first in the peer group. Add a unique key/sequence matching business rules to `ORDER BY` inside `OVER`.

</details>

### Exercise 11 — ROWS and RANGE

With two rows sharing the same date, which rows can the frame `RANGE UNBOUNDED PRECEDING TO CURRENT ROW` contain at the `CURRENT ROW` boundary?

<details>
<summary>Answer hint</summary>

It can contain **all peer rows sharing the same `ORDER BY` value** at that boundary, not just the single current physical row. This is how it differs from `ROWS`.

</details>

### Exercise 12 — Full-partition frame

Write the frame clause so `LAST_VALUE` always evaluates from the start to the end of the partition.

<details>
<summary>Answer hint</summary>

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING
         AND UNBOUNDED FOLLOWING
~~~

Paired with the right `PARTITION BY` and `ORDER BY`.

</details>

### Exercise 13 — SQL Server and NTH_VALUE

In mainstream SQL Server without direct `NTH_VALUE`, how can you retrieve each customer's third row?

<details>
<summary>Answer hint</summary>

Use **`ROW_NUMBER() OVER(PARTITION BY ma_khach ORDER BY ngay_giao_dich, ma_giao_dich)`** in a CTE, then filter **`rn=3`** and `JOIN` back, or use **`MAX(CASE WHEN rn=3 THEN so_tien END) OVER(PARTITION BY ma_khach)`** if the data type supports it.

</details>

### Exercise 14 — MySQL FROM LAST

Should you assume `NTH_VALUE(..., 2) FROM LAST` runs in every MySQL 8.0 instance?

<details>
<summary>Answer hint</summary>

**No.** Some MySQL versions parse `FROM LAST` without executing it. Reverse the complete `ORDER BY` and use a full frame to fetch positions from the end.

</details>

### Exercise 15 — PostgreSQL IGNORE NULLS

In standard PostgreSQL, can you write `FIRST_VALUE(so_tien) IGNORE NULLS` like Oracle?

<details>
<summary>Answer hint</summary>

**No**, under standard PostgreSQL support. For a full partition, you can place non-NULL rows first with `ORDER BY CASE WHEN so_tien IS NULL THEN 1 ELSE 0 END`, then sort by time. Do not apply this trick blindly to sliding frames.

</details>

### Exercise 16 — SQL Server 2019 vs 2022

Starting from which SQL Server version was `IGNORE NULLS` added for `FIRST_VALUE`/`LAST_VALUE`?

<details>
<summary>Answer hint</summary>

**SQL Server 2022**. On older versions, use an alternative approach and check exact version/compatibility level.

</details>

### Exercise 17 — LAG vs NTH_VALUE

Why is `LAG(so_tien, 2)` not `NTH_VALUE(so_tien, 2)`?

<details>
<summary>Answer hint</summary>

`LAG` retrieves the **value two rows before the current row**, whereas `NTH_VALUE` retrieves the **value at the second row of the frame**. Their reference points and frame dependence differ.

</details>

### Exercise 18 — Monthly analysis question

If you `GROUP BY` `ma_khach` and month before calling `FIRST_VALUE` over the aggregated rows, what does the function pick?

<details>
<summary>Answer hint</summary>

It picks the value on the **first aggregated month row** in the partition order, not the amount of the very first raw transaction. Verify the window's input grain.

</details>

### Exercise 19 — Nullable partition key

A CTE uses `PARTITION BY ma_khach`, where `ma_khach` can be NULL; then an outer query joins back via **`a.ma_khach = b.ma_khach`**. Which case can be silently dropped?

<details>
<summary>Answer hint</summary>

Rows in the **NULL `ma_khach` partition**, because `PARTITION BY` groups them together whereas **`NULL = NULL`** in a `JOIN` is not TRUE. Handle NULL keys with a null-safe join or another design.

</details>

### Exercise 20 — First/last amounts and missing data

Customer B has amounts NULL, 200, 300. What is the "last − first" variance under `RESPECT NULLS`?

<details>
<summary>Answer hint</summary>

**NULL**, because first is NULL, making the subtraction unknown. If the business wants the difference **between the first and last non-NULL values**, pick 200 and 300 via `IGNORE NULLS`/emulation, yielding a difference of 100.

</details>

### Exercise 21 — Sliding frame

For customer A ordered 101, 102, 103, 104 with frame `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`, which rows are in the frame at row 104? What is `FIRST_VALUE(so_tien)`?

<details>
<summary>Answer hint</summary>

The frame contains **102, 103, 104**; `FIRST_VALUE` takes row 102's amount, which is **NULL** under `RESPECT NULLS`.

</details>

### Exercise 22 — Counting non-NULL transactions

If you want customer A's **third non-NULL amount**, what is the result? Why does it differ from the third `NTH_VALUE RESPECT NULLS`?

<details>
<summary>Answer hint</summary>

A's non-NULL sequence is **100, 300, 400**, so the third non-NULL value is **400**. `NTH_VALUE(..., 3) RESPECT NULLS` returns **300** because it counts NULL row 102 as the second position.

</details>

### Exercise 23 — Outermost ORDER BY

A query has `ORDER BY ma_giao_dich` at the end, while the window only specifies `ORDER BY ngay_giao_dich`. Does that break ties for same-date transactions inside `FIRST_VALUE`?

<details>
<summary>Answer hint</summary>

**No.** The outer `ORDER BY` only sorts the final output. The tiebreaker must appear in `ORDER BY` inside `OVER`.

</details>

### Exercise 24 — One row per customer

To fetch strictly **one newest transaction per customer**, how can `ROW_NUMBER` help?

<details>
<summary>Answer hint</summary>

In a CTE, use **`ROW_NUMBER() OVER(PARTITION BY ma_khach ORDER BY ngay_giao_dich DESC, ma_giao_dich DESC)`**, then filter **`rn=1`** in the outer query. That picks one real row with all its columns intact.

</details>

## 35. Project workflow for selecting and testing value functions

When given a requirement like "get last reading", "first status", or "third value", follow these steps.

### Step 1 — Identify the grouping unit

- By **customer**, **device**, **account**, or **category**?
- If the same customer across multiple years must be separated, partition by **customer–year** or across the customer's whole history?
- Can the partition key be NULL?
- Can multiple source systems/tenants cause identical IDs for different entities?

### Step 2 — Identify the business-meaningful ordering

- By **event date**, **timestamp**, **ingestion order**, **source sequence**, or **priority**?
- When equal, which tiebreaker resolves ties?
- Can dates/timestamps be NULL? Sort NULLs first or last?
- Does late-arriving data alter historical event ordering?

### Step 3 — Define the frame

- **Entire partition:** full frame through `UNBOUNDED FOLLOWING`.
- **Start through current:** `UNBOUNDED PRECEDING TO CURRENT ROW`.
- **Last K rows:** `ROWS K PRECEDING TO CURRENT ROW`.
- **Value/date and peers:** consider `RANGE`/`GROUPS` when appropriate.

### Step 4 — Define NULL policy and N

- Keep NULLs as positions (**RESPECT**) or skip NULL values (**IGNORE**)?
- N is **1**-indexed; how should N exceeding row count be handled?
- Count N from the start or from the end?
- If two rows share a timestamp, do we need one row or all tied rows?

### Step 5 — Check DBMS support

- Does **`NTH_VALUE`** exist or is `ROW_NUMBER` needed?
- Are **`IGNORE NULLS`** or **`FROM LAST`** supported?
- Does NULL treatment go inside or outside the function's parentheses?
- What is the default frame?
- Are the column types and N parameter passing supported?

### Step 6 — Test and inspect the execution plan

Test with **single-row, multi-row, missing-Nth-row, leading/trailing/Nth NULLs, tied timestamps, multiple partitions, and sliding frames**. Then inspect the execution plan, indexes, and intermediate row counts.

A query running without syntax errors does not prove the "first", "last", or "Nth" value is **business-correct**.

## 36. Final takeaways

1. **FIRST_VALUE** returns the expression on the **first row in the frame**, **LAST_VALUE** returns the expression on the **last row in the frame**, and **NTH_VALUE** returns the expression on the **Nth row in the frame**.
2. **PARTITION BY** defines groups; **ORDER BY inside OVER** defines before/after; the **frame** defines which rows the function sees at each row.
3. **LAST_VALUE with the default frame** is usually not the end of the whole partition. When needing a fixed end value for the group, specify **ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING**.
4. **NTH_VALUE is 1-based**. Returning NULL can mean either fewer than N rows in the frame or a NULL value on row N.
5. **ROWS** follows row positions; **RANGE** involves sort values and peer groups. Both modes can diverge when `ORDER BY` has ties.
6. **ORDER BY without a tiebreaker** makes first/last/Nth non-deterministic. An outermost `SELECT` `ORDER BY` cannot fix this.
7. **FIRST_VALUE is not MIN**, **LAST_VALUE is not MAX**, and **NTH_VALUE is not the Nth distinct largest value** without dedicated sorting/deduplication rules.
8. **IGNORE NULLS** and **RESPECT NULLS** change which position's value is picked; syntax support differs across DBMSs.
9. **PostgreSQL, MySQL 8+, Oracle, and SQLite** provide `NTH_VALUE` in mainstream releases; **mainstream SQL Server** emulates it using `ROW_NUMBER` and an appropriate selection/join.
10. **Oracle** supports `NTH_VALUE FROM LAST`; in MySQL 8.0, do not assume `FROM LAST` works even though it appears in grammar docs. Reversing `ORDER BY` with a full frame is a useful alternative where applicable.
11. With **sliding frames**, never replace `IGNORE NULLS` using a partition-wide sort-NULLs-last trick, because that alters which rows fall into the frame.
12. Window functions **preserve detail rows**; getting one row per group typically requires an outer `ROW_NUMBER` filter or reshaping the query.
13. Correct results depend far more on **business order definition, frame, NULL policy, tie stability, and DBMS version** than on memorizing function names.

### Reference documentation by DBMS

When implementing, consult official documentation for the **exact running version**, especially sections on window function syntax, window frames, navigation functions, NULL treatment, and ties:

- **PostgreSQL Documentation:** *Window Functions*, *Window Function Calls*, *SELECT — WINDOW Clause*, *Tutorial on Window Functions*.
- **MySQL Reference Manual:** *Window Function Descriptions*, *NTH_VALUE()*, *Window Function Concepts and Syntax*, *Window Frame Specification*.
- **Microsoft Learn — Transact-SQL:** *FIRST_VALUE*, *LAST_VALUE*, *OVER Clause*, *ROW_NUMBER*, *IGNORE NULLS and RESPECT NULLS (SQL Server 2022+)*.
- **Oracle Database SQL Language Reference:** *FIRST_VALUE*, *LAST_VALUE*, *NTH_VALUE*, *Analytic Functions*, *Windowing Clause*.
- **SQLite Documentation:** *Window Functions*, *Frame Specifications*, *Built-in Window Functions*.
- **Google Cloud BigQuery / GoogleSQL:** *Navigation Functions*, *Window Function Calls*, *Window Frame Clause*.

**The final question to always ask yourself:** **"At the row under evaluation, which rows does the function see, in what order, are NULLs counted, and which position's value should be picked?"** Answering those four points accurately lets you predict `FIRST_VALUE`, `LAST_VALUE`, and `NTH_VALUE` behavior across SQL engines.
