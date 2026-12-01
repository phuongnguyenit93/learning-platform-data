# CROSS JOIN and Intentional Cartesian Products in SQL

When learning table joins (*JOIN*), we are usually taught to connect rows that have a relationship, such as joining orders with customers via a foreign key. However, some problems require **combining every row of the first set with every row of the second set**, even when the two sets have no direct linking key.

For example:

- A store has **2 products**, **3 colors**, and **2 sizes**. To list *all possible product–color–size combinations* that could be sold, we need to generate `2 × 3 × 2 = 12` rows.
- A shift schedule has **5 workdays** and **3 shifts per day**, so there are `5 × 3 = 15` schedule slots to assign.
- A report list needs **every branch × every month**, including branch–month pairs that have not yet recorded any transactions.

In those situations, **`CROSS JOIN`** is not a bug; it is the right tool to create an intentional **Cartesian product**. Conversely, if you accidentally combine large tables without a join condition, row counts can grow dramatically, making reports wrong or queries resource-intensive.

This lesson belongs to the **Table Joins** chapter of the **Database SQL** module. Examples run primarily on **PostgreSQL**, using temporary tables and sample data so you clearly understand row counts, processing order, limits, and how to combine CROSS JOIN with other JOIN types.

## 1. What Is CROSS JOIN?

Suppose there are two sets:

~~~text
Set A:  Products P1, P2
Set B:  Colors Red, Green, Black
~~~

The Cartesian product of the two sets is every pair that can be formed:

~~~text
(P1, Red)    (P1, Green)    (P1, Black)
(P2, Red)    (P2, Green)    (P2, Black)
~~~

One way to write it in SQL:

~~~sql
SELECT
    p.ten AS san_pham,
    m.ten AS mau
FROM san_pham AS p
CROSS JOIN mau AS m;
~~~

Here `san_pham` and `mau` are just illustrative names; Section 3 will create sample tables prefixed with `xj_`.

**Semantics:** combine **each row of the left table** with **every row of the right table**. No foreign key or `ON` condition is needed.

### 1.1. Row Count Formula

If set A has \(n\) rows and set B has \(m\) rows, then:

\[
|A \times B| = n \times m
\]

Examples:

| Rows in A | Rows in B | CROSS JOIN result |
|---:|---:|---:|
| 2 | 3 | 6 |
| 5 | 3 | 15 |
| 1 | 100 | 100 |
| 0 | 100 | 0 |
| 1,000 | 2,000 | 2,000,000 |

When combining three independent sources:

\[
|A \times B \times C| = |A| \times |B| \times |C|
\]

With 2 products × 3 colors × 2 sizes, the result has **12 rows**. If any source has 0 rows, the CROSS JOIN result also has **0 rows**.

This formula counts rows in the result set **before applying subsequent filter conditions** and before operations such as `DISTINCT`, `GROUP BY`, or `LIMIT` change the number of returned rows.

### 1.2. CROSS JOIN Has No ON Condition

Standard syntax:

~~~sql
SELECT ...
FROM table_a AS a
CROSS JOIN table_b AS b;
~~~

Do not write:

~~~sql
-- Syntax not appropriate for a standard CROSS JOIN:
SELECT ...
FROM table_a AS a
CROSS JOIN table_b AS b ON a.id = b.a_id;
~~~

If you need a join condition specifying which rows are related, normally use `INNER JOIN ... ON ...` or `LEFT JOIN ... ON ...`. If you genuinely want to generate all combinations first and then filter in `WHERE`, that is semantically possible; just understand the result and cost rather than trying to put `ON` after `CROSS JOIN`.

### 1.3. Cartesian Product Is a Logical Operation

CROSS JOIN defines a **logical result set** containing all combinations. It does not necessarily force the DBMS to physically build and store an intermediate table of all pairs before continuing. The optimizer can reorder execution plans, push down filter predicates, and avoid materializing unnecessary parts when semantics allow.

However, **the risk of row explosion is real**. Do not rely on the optimizer to justify CROSS JOINing huge tables without a clear purpose.

## 2. How Does CROSS JOIN Differ from INNER JOIN and LEFT JOIN?

| JOIN type | Row-matching criteria | When no row matches | Example purpose |
|---|---|---|---|
| `CROSS JOIN` | No condition needed: all combinations | If one source is empty, no combinations | Product × color × size |
| `INNER JOIN ... ON` | Only pairs satisfying the condition | Rows without a match are dropped | Orders with valid customers |
| `LEFT JOIN ... ON` | Keep all left rows, attach right rows if matched | Right side has NULL columns | Show customers with no orders yet |
| `FULL OUTER JOIN ... ON` | Keep unmatched rows on both sides (where DBMS supports it) | Missing side is NULL | Reconcile two datasets |

For instance, if a product is currently sold only in Red, an `INNER JOIN` into the existing variants table may return only Red. A `CROSS JOIN` with the colors catalog returns **every color** in the catalog, including colors not yet sold.

Thus, these are two different questions:

1. **"Which combinations have already been declared?"** → typically JOIN the actual variants table.
2. **"Which combinations can be considered from the catalog sets?"** → CROSS JOIN the catalog sets, then compare against actual variants if needed.

### 2.1. INNER JOIN ON TRUE and Comma Syntax

In terms of combination semantics:

~~~sql
FROM table_a AS a
CROSS JOIN table_b AS b
~~~

is typically equivalent to:

~~~sql
FROM table_a AS a
INNER JOIN table_b AS b
    ON TRUE
~~~

And the legacy SQL syntax:

~~~sql
FROM table_a AS a, table_b AS b
~~~

also produces a Cartesian product. However, **explicit `CROSS JOIN` is more readable** because it communicates that you genuinely want every pair of rows. Comma syntax also has different precedence and name-resolution rules when mixed with `JOIN ... ON`; in modern code, avoid commas for expressing complex table relationships.

## 3. Creating Self-Contained Practice Data

Practice in a **test PostgreSQL database**. The tables below are all `TEMP TABLE`s, scoped only to the current connection session. If your SQL client opens a new connection, recreate the sample data in that connection.

### 3.1. Creating Three Independent Catalogs

~~~sql
CREATE TEMP TABLE xj_san_pham (
    id INTEGER PRIMARY KEY,
    ten VARCHAR(100) NOT NULL
);

CREATE TEMP TABLE xj_mau (
    id INTEGER PRIMARY KEY,
    ten VARCHAR(30) NOT NULL
);

CREATE TEMP TABLE xj_co (
    ma_co VARCHAR(5) PRIMARY KEY,
    thu_tu INTEGER NOT NULL
);

INSERT INTO xj_san_pham (id, ten) VALUES
    (1, 'Áo thun'),
    (2, 'Áo khoác');

INSERT INTO xj_mau (id, ten) VALUES
    (10, 'Đỏ'),
    (20, 'Xanh'),
    (30, 'Đen');

INSERT INTO xj_co (ma_co, thu_tu) VALUES
    ('S', 1),
    ('M', 2);
~~~

The three tables have:

| Table | Row count | Values |
|---|---:|---|
| `xj_san_pham` | 2 | Áo thun, Áo khoác |
| `xj_mau` | 3 | Đỏ, Xanh, Đen |
| `xj_co` | 2 | S, M |

These three tables are **independent catalog sets**. They have no foreign keys between one another, because they do not store a relationship like "a color belongs to a product" or "a size belongs to a color".

### 3.2. A Declared Variants Table

We also need actual data so we can later find **combinations not yet created**:

~~~sql
CREATE TEMP TABLE xj_bien_the (
    san_pham_id INTEGER NOT NULL
        REFERENCES xj_san_pham(id),
    mau_id INTEGER NOT NULL
        REFERENCES xj_mau(id),
    ma_co VARCHAR(5) NOT NULL
        REFERENCES xj_co(ma_co),
    ton_kho INTEGER NOT NULL CHECK (ton_kho >= 0),
    PRIMARY KEY (san_pham_id, mau_id, ma_co)
);

INSERT INTO xj_bien_the
    (san_pham_id, mau_id, ma_co, ton_kho)
VALUES
    (1, 10, 'S', 5),
    (1, 10, 'M', 2),
    (1, 20, 'M', 0),
    (2, 20, 'S', 3),
    (2, 30, 'M', 7);
~~~

The variants table has **5 rows** out of **12 theoretical combinations**. Among them:

- **4 combinations are declared with positive stock**.
- **1 combination is declared with 0 stock**: Áo thun, Xanh, M.
- **7 combinations are not yet declared**.

The three states—"not yet created", "created but out of stock", and "created and in stock"—**are not the same**. We will combine CROSS JOIN with LEFT JOIN to distinguish them in Section 7.

## 4. CROSS JOIN Two Catalogs: Product × Color

~~~sql
SELECT
    sp.id AS san_pham_id,
    sp.ten AS san_pham,
    m.id AS mau_id,
    m.ten AS mau
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
ORDER BY sp.id, m.id;
~~~

Result:

| san_pham_id | san_pham | mau_id | mau |
|---:|---|---:|---|
| 1 | Áo thun | 10 | Đỏ |
| 1 | Áo thun | 20 | Xanh |
| 1 | Áo thun | 30 | Đen |
| 2 | Áo khoác | 10 | Đỏ |
| 2 | Áo khoác | 20 | Xanh |
| 2 | Áo khoác | 30 | Đen |

Because there are 2 products and 3 colors:

\[
2 \times 3 = 6
\]

**Each product appears three times**, each time paired with a different color. This is expected behavior, not erroneously duplicated data, as long as your goal really is to produce every product–color pair.

### 4.1. CROSS JOIN Does Not Guarantee Row Order

If you omit `ORDER BY`, the SQL database **makes no guarantee** that results appear ordered by product and then color, even if you happen to see that in a few test runs.

To inspect each pair easily, always sort explicitly:

~~~sql
ORDER BY sp.id, m.id
~~~

CROSS JOIN determines **which row pairs appear**; ORDER BY determines **presentation order**.

### 4.2. Row Count Does Not Depend on Whether Values Look Alike

Suppose two different colors accidentally share the display name "Xanh" while having two different IDs. CROSS JOIN still generates a pair for **each catalog row**. SQL processes tables using *bag semantics* (multiset semantics), so rows with duplicate display values do not automatically vanish.

If the output has identical rows across the selected columns, `DISTINCT` can deduplicate the output, yet that is a separate operation and should not be used to hide flawed catalog data or a missing join condition.

## 5. CROSS JOIN Multiple Catalogs: Product × Color × Size

~~~sql
SELECT
    sp.id AS san_pham_id,
    sp.ten AS san_pham,
    m.id AS mau_id,
    m.ten AS mau,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
ORDER BY sp.id, m.id, c.thu_tu;
~~~

The full result consists of **12 rows**:

| # | Product | Color | Size |
|---:|---|---|---|
| 1 | Áo thun | Đỏ | S |
| 2 | Áo thun | Đỏ | M |
| 3 | Áo thun | Xanh | S |
| 4 | Áo thun | Xanh | M |
| 5 | Áo thun | Đen | S |
| 6 | Áo thun | Đen | M |
| 7 | Áo khoác | Đỏ | S |
| 8 | Áo khoác | Đỏ | M |
| 9 | Áo khoác | Xanh | S |
| 10 | Áo khoác | Xanh | M |
| 11 | Áo khoác | Đen | S |
| 12 | Áo khoác | Đen | M |

The row count is:

\[
2\ \text{products} \times 3\ \text{colors} \times 2\ \text{sizes} = 12
\]

You can verify with a count query:

~~~sql
SELECT COUNT(*) AS so_to_hop
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c;
~~~

Result: `12`.

### 5.1. When Does Generating All Combinations Make Sense?

This CROSS JOIN fits when the goal is:

- Designing a **matrix of possibilities** for managers to select which variants to sell.
- Identifying **undeclared variants** relative to the catalogs.
- Generating a checklist to see which combinations need inventory, pricing, or images configured.
- Preparing a candidate dataset before applying specific business rules.

Yet in reality, not every product comes in every color and size. If one result row means "a variant permitted for sale", you also need to check **availability constraints** between products and colors/sizes, rather than treating every pair as actual sellable merchandise.

**A Cartesian product only generates candidate combinations; it does not prove those combinations are business-valid.**

## 6. Filtering CROSS JOIN Results When Only a Subset Is Needed

Suppose you only want combinations of **Áo thun** and size **M**:

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
WHERE sp.id = 1
  AND c.ma_co = 'M'
ORDER BY m.id;
~~~

Result:

| san_pham | mau | ma_co |
|---|---|---|
| Áo thun | Đỏ | M |
| Áo thun | Xanh | M |
| Áo thun | Đen | M |

There is 1 product × 3 colors × 1 size = **3 rows** after filtering.

### 6.1. WHERE Filters Logically Defined Combinations

Logical mental model:

1. Determine the source of combinations from the catalogs.
2. Keep only combinations satisfying `sp.id = 1` and `c.ma_co = 'M'`.
3. Return selected columns and sort by color.

The optimizer can push filter predicates close to the sources, so it does not necessarily materialize all 12 combinations before discarding 9 of them. Still, the result is **semantically equivalent** to evaluating the full combination set and applying the filter.

### 6.2. Pre-Filtering Sources When Scope Is Known

To express the smaller subset explicitly from the start, you can also use derived tables:

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    c.ma_co
FROM (
    SELECT id, ten
    FROM xj_san_pham
    WHERE id = 1
) AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN (
    SELECT ma_co, thu_tu
    FROM xj_co
    WHERE ma_co = 'M'
) AS c
ORDER BY m.id;
~~~

In this small example, both queries return the same data. With large sets and complex rules, explicitly showing the **input scope** helps readers keep track of expected combination counts.

Do not conclude that derived tables are always faster than a direct WHERE clause; performance depends on the optimizer and execution plan.

## 7. CROSS JOIN + LEFT JOIN to Find Missing Combinations

This is a highly practical application of intentional Cartesian products:

> Generate **all expected combinations**, then compare them against **the combinations already declared**.

We have:

- 12 expected combinations from product × color × size.
- 5 variant rows already declared in `xj_bien_the`.

### 7.1. Pairing Every Combination with Actual Data

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    c.ma_co,
    bt.ton_kho
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
LEFT JOIN xj_bien_the AS bt
    ON bt.san_pham_id = sp.id
   AND bt.mau_id = m.id
   AND bt.ma_co = c.ma_co
ORDER BY sp.id, m.id, c.thu_tu;
~~~

The left side of the LEFT JOIN is **all 12 combinations**. The right side supplies stock quantity if a matching variant already exists. Combinations not yet in `xj_bien_the` show `ton_kho = NULL` because there is no matching row.

Sample rows:

| san_pham | mau | ma_co | ton_kho |
|---|---|---|---:|
| Áo thun | Đỏ | S | 5 |
| Áo thun | Đỏ | M | 2 |
| Áo thun | Xanh | S | NULL |
| Áo thun | Xanh | M | 0 |
| Áo thun | Đen | S | NULL |
| Áo khoác | Xanh | S | 3 |
| Áo khoác | Đen | M | 7 |

Here, **NULL and 0 mean completely different things**:

- `ton_kho = NULL` after the JOIN: **no matching variant row exists yet**.
- `ton_kho = 0`: **variant is declared**, with stock equal to 0.

Do not write `COALESCE(bt.ton_kho, 0)` and conclude every 0 means "created but out of stock", because that merges two distinct states.

### 7.2. Labeling Each Combination's Status

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    c.ma_co,
    CASE
        WHEN bt.san_pham_id IS NULL
            THEN 'CHUA_TAO'
        WHEN bt.ton_kho = 0
            THEN 'HET_HANG'
        ELSE 'CON_HANG'
    END AS tinh_trang,
    bt.ton_kho
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
LEFT JOIN xj_bien_the AS bt
    ON bt.san_pham_id = sp.id
   AND bt.mau_id = m.id
   AND bt.ma_co = c.ma_co
ORDER BY sp.id, m.id, c.thu_tu;
~~~

By checking a **non-nullable key of the right-side table** such as `bt.san_pham_id`, we distinguish the **no row found** case. `xj_bien_the` has `PRIMARY KEY (san_pham_id, mau_id, ma_co)`, so each combination matches at most one row; therefore LEFT JOIN does not multiply combinations due to duplicate variant keys.

### 7.3. Listing Only Undeclared Combinations

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
LEFT JOIN xj_bien_the AS bt
    ON bt.san_pham_id = sp.id
   AND bt.mau_id = m.id
   AND bt.ma_co = c.ma_co
WHERE bt.san_pham_id IS NULL
ORDER BY sp.id, m.id, c.thu_tu;
~~~

The result has **7 combinations**:

| Product | Color | Size |
|---|---|---|
| Áo thun | Xanh | S |
| Áo thun | Đen | S |
| Áo thun | Đen | M |
| Áo khoác | Đỏ | S |
| Áo khoác | Đỏ | M |
| Áo khoác | Xanh | M |
| Áo khoác | Đen | S |

This is the **anti-join** pattern via `LEFT JOIN ... WHERE right_key IS NULL`. It is useful for finding pairs **expected by design** that **do not yet appear in the actual data table**.

### 7.4. Counting Combinations in Each Status

~~~sql
SELECT
    COUNT(*) AS tong_to_hop,
    COUNT(bt.san_pham_id) AS da_khai_bao,
    COUNT(*) - COUNT(bt.san_pham_id) AS chua_khai_bao,
    COUNT(*) FILTER (
        WHERE bt.san_pham_id IS NOT NULL AND bt.ton_kho = 0
    ) AS het_hang,
    COUNT(*) FILTER (
        WHERE bt.san_pham_id IS NOT NULL AND bt.ton_kho > 0
    ) AS con_hang
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
LEFT JOIN xj_bien_the AS bt
    ON bt.san_pham_id = sp.id
   AND bt.mau_id = m.id
   AND bt.ma_co = c.ma_co;
~~~

Result:

| tong_to_hop | da_khai_bao | chua_khai_bao | het_hang | con_hang |
|---:|---:|---:|---:|---:|
| 12 | 5 | 7 | 1 | 4 |

`FILTER (WHERE ...)` is syntax supported by PostgreSQL. On DBMSs that do not support FILTER, you can use `SUM(CASE WHEN condition THEN 1 ELSE 0 END)` on non-empty input sets, or `COUNT(CASE WHEN condition THEN 1 END)` depending on the case.

## 8. CROSS JOIN to Build a Date × Shift Schedule

Another problem: a team needs to generate **all work shift slots** across the days of a week. First, create the set of dates and the set of shifts, then CROSS JOIN to get all date–shift pairs.

### 8.1. Creating the Shifts Catalog

~~~sql
CREATE TEMP TABLE xj_ca (
    ma_ca VARCHAR(10) PRIMARY KEY,
    ten_ca VARCHAR(30) NOT NULL,
    thu_tu INTEGER NOT NULL
);

INSERT INTO xj_ca (ma_ca, ten_ca, thu_tu) VALUES
    ('SANG', 'Buổi sáng', 1),
    ('CHIEU', 'Buổi chiều', 2),
    ('TOI', 'Buổi tối', 3);
~~~

There are **3 shifts** in the catalog.

### 8.2. PostgreSQL: Generating Dates with generate_series

PostgreSQL provides `generate_series` to generate numeric or timestamp sequences. Take the week from Monday **2026-11-16** to Sunday **2026-11-22**:

~~~sql
SELECT g.ngay::DATE AS ngay
FROM generate_series(
    TIMESTAMP '2026-11-16 00:00:00',
    TIMESTAMP '2026-11-22 00:00:00',
    INTERVAL '1 day'
) AS g(ngay)
ORDER BY g.ngay;
~~~

The query returns **7 days**. Both endpoints are included when the step aligns.

### 8.3. Generating All Date × Shift Pairs

~~~sql
WITH cac_ngay AS (
    SELECT g.ngay::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-11-16 00:00:00',
        TIMESTAMP '2026-11-22 00:00:00',
        INTERVAL '1 day'
    ) AS g(ngay)
)
SELECT
    d.ngay,
    ca.ma_ca,
    ca.ten_ca
FROM cac_ngay AS d
CROSS JOIN xj_ca AS ca
ORDER BY d.ngay, ca.thu_tu;
~~~

Row count:

\[
7\ \text{days} \times 3\ \text{shifts} = 21\ \text{schedule slots}
\]

This CROSS JOIN **does not assign employees**; it only produces the list of slots needing assignment, from which the application can join existing assignments or shift statuses.

### 8.4. Generating Only Workdays

In PostgreSQL, `EXTRACT(ISODOW FROM timestamp)` returns the day of week where Monday = 1 and Sunday = 7.

~~~sql
WITH ngay_lam AS (
    SELECT g.ngay::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-11-16 00:00:00',
        TIMESTAMP '2026-11-22 00:00:00',
        INTERVAL '1 day'
    ) AS g(ngay)
    WHERE EXTRACT(ISODOW FROM g.ngay) BETWEEN 1 AND 5
)
SELECT
    d.ngay,
    ca.ma_ca
FROM ngay_lam AS d
CROSS JOIN xj_ca AS ca
ORDER BY d.ngay, ca.thu_tu;
~~~

The selected week has **5 days from Monday to Friday**, 3 shifts per day, so it returns **15 rows**.

This is a clean structural pattern: **filter the required date set first, then take its Cartesian product with the shift set**. Semantically, a full 21-slot week and a 15-slot workweek are two different scopes.

Note: "workday" here is defined simply as Monday through Friday. Public holidays and organization-specific days off are not handled automatically; a real system needs a holiday calendar table.

### 8.5. Creating a Dense Grid for Reporting Missing Data

A similar example is **branch × month**, ensuring every branch has a row for every month, even months with no revenue yet.

Logical pattern:

~~~sql
SELECT
    cn.ma_chi_nhanh,
    th.thang,
    COALESCE(dt.doanh_thu, 0) AS doanh_thu_hien_thi
FROM chi_nhanh AS cn
CROSS JOIN danh_muc_thang AS th
LEFT JOIN doanh_thu_thang AS dt
    ON dt.ma_chi_nhanh = cn.ma_chi_nhanh
   AND dt.thang = th.thang;
~~~

The tables in this snippet are **illustrative names**, not created in the `xj_` dataset. The pattern fits when you want a **complete combination grid** and then join actual events onto it.

Distinguish between:

- No monthly revenue row: `dt` does not match and right-side columns are NULL.
- An existing revenue row equal to 0: a real record with value 0.

`COALESCE` helps display 0 if the business wants it, but do not use it to erase missing-data signals in reports requiring data-quality audits.

## 9. CROSS JOIN to Generate Pairs Within the Same Set

Another use case is listing all possible pairs among members, such as generating a list of member pairs for buddy/pair assignments.

### 9.1. Creating the Members Set

~~~sql
CREATE TEMP TABLE xj_thanh_vien (
    id INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL
);

INSERT INTO xj_thanh_vien (id, ho_ten) VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi');
~~~

Self-CROSS JOIN the table with itself:

~~~sql
SELECT
    a.id AS id_a,
    b.id AS id_b
FROM xj_thanh_vien AS a
CROSS JOIN xj_thanh_vien AS b
ORDER BY a.id, b.id;
~~~

Because there are 3 members, the result has:

\[
3 \times 3 = 9\ \text{ordered pairs}
\]

This includes `(1,1)`, `(2,2)`, `(3,3)` — pairing each person with themselves — as well as both `(1,2)` and `(2,1)`.

### 9.2. Excluding Self-Pairs

~~~sql
SELECT
    a.ho_ten AS nguoi_a,
    b.ho_ten AS nguoi_b
FROM xj_thanh_vien AS a
CROSS JOIN xj_thanh_vien AS b
WHERE a.id <> b.id
ORDER BY a.id, b.id;
~~~

The result has **6 directed pairs**. For example, `(An, Bình)` and `(Bình, An)` are two distinct rows.

If pairs are unordered (two-person teams), you only want **each pair once**:

~~~sql
SELECT
    a.ho_ten AS nguoi_1,
    b.ho_ten AS nguoi_2
FROM xj_thanh_vien AS a
CROSS JOIN xj_thanh_vien AS b
WHERE a.id < b.id
ORDER BY a.id, b.id;
~~~

Result:

| nguoi_1 | nguoi_2 |
|---|---|
| An | Bình |
| An | Chi |
| Bình | Chi |

There are **3 unordered pairs**. General formula for \(n\) members:

\[
\frac{n(n-1)}{2}
\]

For \(n=3\), the result is \(3\).

### 9.3. When to Use JOIN ... ON Instead of CROSS JOIN ... WHERE?

The following query has the same meaning for the member-pairs problem:

~~~sql
SELECT
    a.ho_ten,
    b.ho_ten
FROM xj_thanh_vien AS a
JOIN xj_thanh_vien AS b
    ON a.id < b.id
ORDER BY a.id, b.id;
~~~

If the goal is **enumerating all candidates and then filtering the pairing condition**, `CROSS JOIN ... WHERE` expresses the combinatorial idea. If the main goal is **linking pairs that satisfy a condition**, `INNER JOIN ... ON` can convey intent more concisely.

There is no rule that CROSS JOIN must always be preferred in every pair-generation problem; choose the syntax that helps readers clearly see the condition and result grain.

## 10. CROSS JOIN with a Single-Row Parameter Table

Sometimes you want to apply **one configuration value** to every source row; you can CROSS JOIN with a derived table containing exactly **one row**.

Example illustrating a 10% rate calculation:

~~~sql
SELECT
    sp.id,
    sp.ten,
    cfg.ty_le AS ty_le_minh_hoa
FROM xj_san_pham AS sp
CROSS JOIN (
    SELECT 0.10::NUMERIC AS ty_le
) AS cfg
ORDER BY sp.id;
~~~

The derived table `cfg` has **one row**, so:

\[
2\ \text{products} \times 1\ \text{config row} = 2\ \text{rows}
\]

A practical application might combine real prices with a configuration rate:

~~~sql
-- Pattern with a products table that has a real don_gia (unit price) column.
SELECT
    sp.id,
    sp.don_gia,
    sp.don_gia * (1 + cfg.ty_le) AS gia_sau_ty_le
FROM bang_san_pham_co_gia AS sp
CROSS JOIN (
    SELECT 0.10::NUMERIC AS ty_le
) AS cfg;
~~~

The table `bang_san_pham_co_gia` is just an **illustrative source**, not part of the created dataset. The 10% in the example is a hypothetical rate for learning SQL, not a real-world tax or pricing policy.

**Warning:** if the parameter query unexpectedly returns **2 rows** instead of 1, every product gets doubled. If it returns **0 rows**, the entire result becomes 0 rows. When using CROSS JOIN for configuration, guarantee by design that the config source has exactly one row.

### 10.1. VALUES as a Small Inline Source

You can create a tiny catalog right inside the SQL query using `VALUES`:

~~~sql
SELECT
    sp.ten,
    co.ma_co
FROM xj_san_pham AS sp
CROSS JOIN (
    VALUES ('S'), ('M')
) AS co(ma_co)
ORDER BY sp.id, co.ma_co;
~~~

The result has **2 × 2 = 4 rows**. This works well when the value set is short and belongs to the query logic, without needing long-term catalog table management. If the value set is reused frequently, a dedicated catalog table is easier to govern.

## 11. CROSS JOIN LATERAL: When the Second Source Depends on the First

**Standard CROSS JOIN** works best when two sets are independent. Occasionally, though, you need to generate a dependent list for **each row of the first set**, such as each employee having a different business-trip date range. PostgreSQL supports `LATERAL` so the right source can reference columns from the left source.

### 11.1. Generating a Separate Date List per Row

~~~sql
WITH cong_tac AS (
    SELECT *
    FROM (
        VALUES
            (1, DATE '2026-11-16', DATE '2026-11-18'),
            (2, DATE '2026-11-17', DATE '2026-11-17')
    ) AS v(id, tu_ngay, den_ngay)
)
SELECT
    ct.id,
    g.ngay::DATE AS ngay_cong_tac
FROM cong_tac AS ct
CROSS JOIN LATERAL generate_series(
    ct.tu_ngay::TIMESTAMP,
    ct.den_ngay::TIMESTAMP,
    INTERVAL '1 day'
) AS g(ngay)
ORDER BY ct.id, g.ngay;
~~~

Result:

| id | ngay_cong_tac |
|---:|---|
| 1 | 2026-11-16 |
| 1 | 2026-11-17 |
| 1 | 2026-11-18 |
| 2 | 2026-11-17 |

Person/trip 1 has three days; person/trip 2 has one day. This is **not** \(2 \times 3\) days of a shared set, because each date range is generated per row.

### 11.2. What Happens If a Row Produces Zero Dates?

With `CROSS JOIN LATERAL`, if the right source returns 0 rows for a given left row, that left row **does not appear** in the result. If you need to keep the left row even when the dependent source produces no rows, PostgreSQL supports:

~~~sql
LEFT JOIN LATERAL (
    SELECT g.ngay::DATE AS ngay
    FROM generate_series(
        ct.tu_ngay::TIMESTAMP,
        ct.den_ngay::TIMESTAMP,
        INTERVAL '1 day'
    ) AS g(ngay)
) AS ds_ngay ON TRUE
~~~

This is a **clause to place inside a FROM where alias `ct` is already declared**, not a standalone SQL statement. `LEFT JOIN LATERAL ... ON TRUE` preserves the left row and sets the dependent source's columns to NULL when no rows match.

`LATERAL` is an advanced feature and is not needed to understand the product × color × size examples. SQL Server provides a similar mechanism via `CROSS APPLY` and `OUTER APPLY`; implementation and syntax vary by DBMS.

## 12. NULLs, Empty Sets, and Duplicate Rows in Cartesian Products

### 12.1. NULL Does Not Automatically Prevent a Row from Participating

CROSS JOIN **has no key comparison condition**. Thus, if a row in set A has a nullable column, it still pairs with every row in set B; the NULL value is simply carried along in the result column.

Standalone PostgreSQL example:

~~~sql
SELECT a.ma, b.nhom
FROM (
    VALUES
        (1),
        (NULL::INTEGER)
) AS a(ma)
CROSS JOIN (
    VALUES ('X'), ('Y')
) AS b(nhom)
ORDER BY a.ma NULLS LAST, b.nhom;
~~~

The result has **4 rows**:

| ma | nhom |
|---|---|
| 1 | X |
| 1 | Y |
| NULL | X |
| NULL | Y |

If this were `INNER JOIN ... ON a.ma = b.ma`, comparing NULLs would affect matching; CROSS JOIN **performs no such comparison**, so NULL does not reduce the number of combinations.

### 12.2. One Side Has Zero Rows → Empty Result

~~~sql
SELECT
    a.id,
    b.ma
FROM xj_san_pham AS a
CROSS JOIN (
    SELECT 'X'::TEXT AS ma
    WHERE FALSE
) AS b;
~~~

The derived table on the right returns 0 rows. The combination count is:

\[
2 \times 0 = 0
\]

CROSS JOIN does not keep left rows when the right side is empty. This is a major difference compared to an appropriate `LEFT JOIN`.

### 12.3. Duplicate Rows Multiply According to Their Occurrences

~~~sql
SELECT a.x, b.y
FROM (
    VALUES (1), (1)
) AS a(x)
CROSS JOIN (
    VALUES ('A'), ('B')
) AS b(y);
~~~

There are 2 rows in A (even with the same value x = 1) and 2 rows in B, so the result has **4 rows**, in which the value pairs (1, A) and (1, B) each appear twice.

If you want to remove duplicate rows by value, `SELECT DISTINCT` changes the output row count; first, however, determine whether those identical rows in A actually represent **two distinct business records**.

### 12.4. COUNT(*) with CROSS JOIN

`COUNT(*)` on a CROSS JOIN counts all returned combinations. With filtered sources, the row count equals the product of **post-filter row counts** when there are no extra join conditions.

To check each source's size beforehand:

~~~sql
SELECT
    (SELECT COUNT(*) FROM xj_san_pham) AS so_san_pham,
    (SELECT COUNT(*) FROM xj_mau) AS so_mau,
    (SELECT COUNT(*) FROM xj_co) AS so_co;
~~~

Result: `2, 3, 2`. You can compute \(2 \times 3 \times 2 = 12\) to estimate combination size without printing the full list.

## 13. Accidental CROSS JOIN: Missing Join Condition Bug

This is the most dangerous case when learning JOINs. A developer intends to join orders with customers by ID but accidentally forgets the condition:

~~~sql
-- Example WRONG FOR INTENT: every order is paired with every customer.
SELECT dh.id, kh.ho_ten
FROM don_hang AS dh
CROSS JOIN khach_hang AS kh;
~~~

Suppose there are **10,000 orders** and **2,000 customers**:

\[
10000 \times 2000 = 20,000,000\ \text{rows}
\]

Every order gets attached to **2,000 customers**, completely violating the meaning of "the customer who placed the order".

The right query is normally:

~~~sql
SELECT dh.id, kh.ho_ten
FROM don_hang AS dh
JOIN khach_hang AS kh
    ON kh.id = dh.khach_hang_id;
~~~

The tables `don_hang` and `khach_hang` are **example names**, not created in the `xj_` dataset. What matters is that `ON kh.id = dh.khach_hang_id` defines the relationship between the two entities.

### 13.1. Comma Syntax Easily Hides Cartesian Products

~~~sql
-- Error-prone when forgetting WHERE:
SELECT dh.id, kh.ho_ten
FROM don_hang AS dh, khach_hang AS kh;
~~~

This statement has Cartesian product semantics. In legacy SQL, you may see:

~~~sql
SELECT dh.id, kh.ho_ten
FROM don_hang AS dh, khach_hang AS kh
WHERE kh.id = dh.khach_hang_id;
~~~

It can return the same result as an INNER JOIN for this condition, yet the relationship intent is **less explicit**. Prefer `JOIN ... ON ...` for key relationships and `CROSS JOIN` for intentional Cartesian products.

### 13.2. INNER JOIN Missing ON Is a Syntax Error in Some DBMSs

In PostgreSQL, writing `JOIN table_b` without `ON`/`USING` in standard INNER JOIN syntax raises a syntax error. That differs from commas in `FROM`, which silently produce a Cartesian product when a filter condition is omitted.

Some DBMSs permit conditionless JOIN forms in certain contexts. Therefore, what matters most is reading the **data goal** and **expected row count**, not merely whether the SQL query executes without error.

### 13.3. How to Spot Unintentional Row Multiplication in a JOIN

Common warning signs:

- Row count spikes sharply after adding a table.
- Total revenue jumps abnormally.
- Each order appears multiple times alongside many different customers.
- `COUNT(*)` is far larger than the expected number of entities.
- The primary key of the entity you want to display repeats many times, even though you wanted one row per entity.

When in doubt, inspect each source, the join conditions, and the grain:

~~~sql
SELECT
    COUNT(*) AS so_to_hop
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c;
~~~

In our practice example, `12` is right. But if you expected **only the 5 declared variants**, read directly from `xj_bien_the` or JOIN the catalogs to the variants table by key, rather than CROSS JOINing and assuming every combination is real stock.

## 14. Controlling Row Counts and Performance

### 14.1. Multiplicative Effect Across Multiple Tables

The number of combinations grows as the product of the source sizes:

| Source A | Source B | Source C | Total |
|---:|---:|---:|---:|
| 2 | 3 | 2 | 12 |
| 100 | 20 | 5 | 10,000 |
| 1,000 | 1,000 | 10 | 10,000,000 |
| 10,000 | 10,000 | 5 | 500,000,000 |

A 500-million-row grid can impose heavy load during joining, sorting, network transfer, or display. Even when the DBMS optimizes execution, never construct a massive CROSS JOIN just to limit a few rows at the end if you can narrow the data upfront.

### 14.2. Estimating Beforehand with COUNT

~~~sql
SELECT
    p.so_san_pham,
    m.so_mau,
    c.so_co,
    p.so_san_pham * m.so_mau * c.so_co AS so_to_hop_du_kien
FROM
    (SELECT COUNT(*) AS so_san_pham FROM xj_san_pham) AS p
CROSS JOIN
    (SELECT COUNT(*) AS so_mau FROM xj_mau) AS m
CROSS JOIN
    (SELECT COUNT(*) AS so_co FROM xj_co) AS c;
~~~

Because each counting derived table returns **one row**, CROSS JOINing the three counts also returns **one row**, showing the expected combination count of 12.

This is a particularly handy use of CROSS JOIN: **combining multiple single-row metrics** without needing a dummy join key.

### 14.3. LIMIT Only Caps Output, Not Proper Design

~~~sql
SELECT
    sp.ten,
    m.ten,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
ORDER BY sp.id, m.id, c.thu_tu
LIMIT 5;
~~~

The query returns **5 rows**, while the underlying logical source has **12 combinations**. On large sets, `LIMIT` reduces rows sent over the wire, yet it does not guarantee the database avoids processing most of the data beforehand, especially with `ORDER BY`, aggregations, or other predicates.

Filter input scopes and apply business criteria before results grow too large.

### 14.4. Using EXPLAIN to Inspect Execution Plans

In PostgreSQL:

~~~sql
EXPLAIN
SELECT
    sp.id,
    m.id,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c;
~~~

`EXPLAIN` shows the estimated plan. Actual steps may use nested loops, materialization, or other optimizer choices. Do not read a logical diagram and assume every CROSS JOIN must materialize as a physical intermediate table.

`EXPLAIN ANALYZE` executes the query to measure timing, so use it only when you understand the impact of the statement under analysis and in an authorized environment.

### 14.5. Do Indexes Speed Up CROSS JOIN?

An index **does not eliminate** the number of combinations that must be returned. In a pure CROSS JOIN producing all pairs, there is no key predicate for an index to prune unmatched pairs.

Indexes can still help in related steps:

- Filtering source sets before combining.
- Matching combinations with an actual data table via `LEFT JOIN ... ON`.
- Sorting or accessing suitably structured sets.
- Enforcing unique keys on the variants table.

In the sample dataset, `xj_bien_the` has a composite primary key that speeds lookups on `(san_pham_id, mau_id, ma_co)`. Still, actual performance should be evaluated against real data and the DBMS's query plan.

## 15. Generating Only Business-Valid Combinations

A product × color × size CROSS JOIN returns **every candidate**, yet not every product supports every color and size.

Suppose one product type is sold only in size M, while another comes in both S and M. You can model valid sizes via a **product–size relationship table**, and then combine with colors when every color applies to each product:

~~~sql
CREATE TEMP TABLE xj_co_hop_le (
    san_pham_id INTEGER NOT NULL
        REFERENCES xj_san_pham(id),
    ma_co VARCHAR(5) NOT NULL
        REFERENCES xj_co(ma_co),
    PRIMARY KEY (san_pham_id, ma_co)
);

INSERT INTO xj_co_hop_le (san_pham_id, ma_co) VALUES
    (1, 'S'),
    (1, 'M'),
    (2, 'M');
~~~

Query:

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    co.ma_co
FROM xj_san_pham AS sp
JOIN xj_co_hop_le AS co
    ON co.san_pham_id = sp.id
CROSS JOIN xj_mau AS m
ORDER BY sp.id, m.id, co.ma_co;
~~~

`xj_co_hop_le` has 3 valid product–size pairs. With 3 colors per pair, the result has **9 combinations**, not 12.

How to read it:

1. `JOIN` determines the **permitted product–size pairs**.
2. `CROSS JOIN xj_mau` generates every color for each valid pair.
3. The result consists of **combinations permitted by the two modeled rules**, before checking actual inventory.

If certain colors are also valid only for specific products, add a corresponding relationship table or predicate. **CROSS JOIN cannot guess these rules on its own.**

## 16. When Should You INSERT from a CROSS JOIN?

You can use CROSS JOIN as the source for `INSERT ... SELECT` to generate many records, such as creating schedule slots or initializing a variant matrix.

However, this is a **write operation**, unlike a SELECT that merely inspects combinations.

PostgreSQL example if you **intentionally** want to initialize all missing variants with 0 stock in a test environment:

~~~sql
-- Use only when business policy truly requires every combination.
INSERT INTO xj_bien_the
    (san_pham_id, mau_id, ma_co, ton_kho)
SELECT
    sp.id,
    m.id,
    c.ma_co,
    0
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
ON CONFLICT (san_pham_id, mau_id, ma_co) DO NOTHING;
~~~

`ON CONFLICT ... DO NOTHING` is PostgreSQL syntax using the unique key to skip already-existing pairs. On the initial dataset, running this command **creates the 7 missing combinations with stock 0**. The queries in Section 7 would then give different results because no "undeclared" pairs remain.

Therefore, **do not run this INSERT before completing the examples that distinguish missing combinations from existing ones**. In a real system, bulk-creating every combination can be a bad business decision if some products are not sold in every color/size.

### 16.1. Why Check Volume Before INSERT?

A SELECT with 500 million combinations might only slow down an application while reading. An `INSERT ... SELECT` on that same source can write **500 million records**, consuming disk space and impacting indexes and transactions.

Before using CROSS JOIN for writes, verify:

- Do all combinations genuinely need to be created?
- Can you restrict catalogs or filter valid combinations first?
- Are unique keys and duplicate-handling policies appropriate?
- Is the expected row count acceptable?
- Is there a transaction, error-handling, and rollback plan for the target environment?

Do not use CROSS JOIN as a way to "fill up the database" just because it generates data fast.

## 17. Common Mistakes and Misconceptions

| Misconception or mistake | Why is it wrong? | Fix |
|---|---|---|
| "CROSS JOIN is always a wrong JOIN" | Some problems need all combinations | Use when the goal is explicitly a Cartesian product |
| "CROSS JOIN finds records with matching keys" | CROSS JOIN uses no join condition | Use INNER/LEFT JOIN with ON when relating rows |
| "CROSS JOIN with an empty table keeps the left table" | No combinations exist if one source is empty | Use an appropriate LEFT JOIN to keep left rows |
| "NULL prevents a row from entering CROSS JOIN" | No key comparison runs, so NULL rows still combine | Distinguish from conditional INNER JOIN |
| "CROSS JOIN removes duplicate rows" | SQL preserves duplicates under bag semantics | Check source data or use DISTINCT when business-valid |
| "Every product × size combination is sellable" | Cartesian product generates candidates only | Add availability tables/rules |
| "CROSS JOIN means stock exists" | Undeclared combinations are not inventory | LEFT JOIN against real variants |
| "NULL stock means out of stock" | NULL after LEFT JOIN may mean no record exists | Check right-side key, distinguish from `ton_kho = 0` |
| "LIMIT 10 means DBMS only computes 10 combinations" | SORT/Filter/Join may still process much more | Narrow sources and inspect EXPLAIN |
| "SELECT * makes verification easier" | Duplicate column names, overly wide output | Select needed columns and assign aliases |
| "Commas in FROM are as clear as explicit JOINs" | Easy to forget conditions and create accidental products | Write CROSS JOIN or JOIN ... ON clearly |
| "SUM after CROSS JOIN stays accurate" | Values multiply by combination count | Aggregate at the right level before joining |
| "Row order is determined by CROSS JOIN" | SQL guarantees no order without ORDER BY | Put ORDER BY at the outermost query |
| "Just adding an index prevents row explosion" | Indexes do not reduce output combinations | Estimate sizes and bound input scope |
| "CROSS JOINing large tables is fine if query is valid" | Syntactically valid output can be enormous | Verify goal and cost before running |

### 17.1. Monetary Totals Multiplied by CROSS JOIN

Suppose a revenue table has 100 rows and a months catalog has 12 rows. If you CROSS JOIN and sum amounts without proper grouping, **each revenue value can be repeated 12 times**:

~~~sql
-- Pattern WRONG FOR INTENT if you want actual total revenue.
SELECT SUM(dt.so_tien)
FROM doanh_thu AS dt
CROSS JOIN danh_muc_thang AS th;
~~~

The table names here are **illustrative**; this example does not run on the `xj_` dataset. Total revenue gets multiplied by the number of rows in the months catalog if every revenue row is paired with every month.

To report by month, join on the matching month condition or aggregate before combining with the branch–month grid. Do not fix an inflated sum with `SUM(DISTINCT so_tien)`: two distinct transactions can have the same amount, so DISTINCT would wrongly drop valid data.

### 17.2. CROSS JOIN and DISTINCT Express Different Intents

CROSS JOIN returns all **row pairs**. DISTINCT removes only rows sharing **the same values across selected columns**. If you only SELECT `sp.ten` from products CROSS JOIN colors, you will see each product name repeated by the number of colors. Adding DISTINCT leaves each product once — yet at that point you are **no longer viewing color combinations**.

When you see repeated rows, first ask **what each row is supposed to represent**.

## 18. Syntax Differences Across Database Management Systems

`CROSS JOIN` is common syntax in relational SQL. Major DBMSs all have ways to express Cartesian products, though **date series generation, derived tables, LATERAL, pagination, and duplicate-key INSERT handling** vary.

| DBMS | CROSS JOIN | Points to watch |
|---|---|---|
| **PostgreSQL** | `FROM a CROSS JOIN b` | Has `generate_series` for many types, `LATERAL`, `FILTER`, `ON CONFLICT` |
| **MySQL/MariaDB** | Supports CROSS JOIN | Date series generation and upsert syntax differ; check version for LATERAL |
| **SQL Server** | Supports CROSS JOIN | Has `CROSS APPLY` and `OUTER APPLY` for dependent sources; use version-appropriate series/date tools |
| **Oracle** | Supports CROSS JOIN | Can use `CONNECT BY` or other sequence generators; watch alias syntax and date functions |
| **SQLite** | Supports CROSS JOIN | Can use `VALUES` or recursive CTEs for small sets; temp tables and date functions differ from PostgreSQL |

### 18.1. Relatively Portable Two-Table Syntax

~~~sql
SELECT
    a.ma,
    b.nhom
FROM bang_a AS a
CROSS JOIN bang_b AS b;
~~~

This structure ports easily across systems, provided the tables and columns exist. Advanced features like `generate_series`, `::DATE`, and `ON CONFLICT` must be adapted per DBMS.

### 18.2. SQL Server: Generating Combinations with VALUES

T-SQL example with short lists:

~~~sql
SELECT
    p.ten_san_pham,
    c.ma_co
FROM (
    VALUES
        (N'Áo thun'),
        (N'Áo khoác')
) AS p(ten_san_pham)
CROSS JOIN (
    VALUES ('S'), ('M')
) AS c(ma_co)
ORDER BY p.ten_san_pham, c.ma_co;
~~~

The result has **4 combinations**. The `N` prefix before Unicode strings is standard T-SQL practice for Vietnamese characters. Temporary table creation and data types differ from PostgreSQL, so the full `CREATE TEMP TABLE` script from this lesson cannot be run verbatim on SQL Server.

### 18.3. MySQL/MariaDB: No Shared Key Required

~~~sql
SELECT
    p.ten_san_pham,
    c.ma_co
FROM san_pham AS p
CROSS JOIN co AS c;
~~~

This creates all pairs from two catalog tables. `san_pham` and `co` here are illustrative names. MySQL and MariaDB support `CROSS JOIN`, though join execution details and other feature limits may depend on version.

### 18.4. Oracle and SQLite

Both Oracle and SQLite support two-source CROSS JOIN syntax. However, PostgreSQL examples using `generate_series`, `FILTER`, or `::DATE` casts do not automatically run unchanged on these systems.

In Oracle, table alias syntax normally omits `AS` before the table alias unlike PostgreSQL. SQLite handles strings/dates and flexible typing differently; date calendar generation usually requires SQLite-appropriate recursive CTEs rather than copying PostgreSQL functions.

### 18.5. Checklist When Porting Between DBMSs

1. Are source sets built with `VALUES`, temp tables, CTEs, or real tables?
2. Does table alias or derived-table syntax differ?
3. Are `LATERAL`, `APPLY`, or correlated sources used?
4. Does date generation via `generate_series` need an alternative?
5. What is the duplicate-handling syntax for `INSERT ... SELECT`?
6. Do date types, numeric types, and NULL behaviors differ?
7. Are large-set JOIN plans and optimizer behavior suitable for the target environment?

Do not equate **the concept of a Cartesian product** — which is universal — with **all of PostgreSQL's specific syntax and helper functions**.

## 19. Practice Exercises with Solutions

Use the `xj_san_pham`, `xj_mau`, `xj_co`, and `xj_bien_the` tables created in Section 3. All exercises are read-only unless noted; finish the exercises before running the `INSERT ... SELECT` example in Section 16, as that changes the count of undeclared variants.

### Exercise 1. Predict CROSS JOIN Row Counts

**Prompt:** There are 2 products, 3 colors, and 2 sizes. What is the row count when CROSS JOINing two sources and then three sources?

**Answer:**

- Product × color: \(2 \times 3 = 6\).
- Product × color × size: \(2 \times 3 \times 2 = 12\).

Verification query:

~~~sql
SELECT COUNT(*) AS so_to_hop
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c;
~~~

Result: `12`.

### Exercise 2. List All Product × Size Combinations

**Requirement:** Ignore color; return product name and size, sorted by product and then size order.

~~~sql
SELECT
    sp.ten,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_co AS c
ORDER BY sp.id, c.thu_tu;
~~~

Result:

| ten | ma_co |
|---|---|
| Áo thun | S |
| Áo thun | M |
| Áo khoác | S |
| Áo khoác | M |

There are \(2 \times 2 = 4\) rows.

### Exercise 3. Filter Only Black (Đen) Combinations

**Requirement:** Get all products and sizes in color Đen.

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
WHERE m.id = 30
ORDER BY sp.id, c.thu_tu;
~~~

There are **4 combinations**: Áo thun–Đen–S/M and Áo khoác–Đen–S/M.

### Exercise 4. Find Undeclared Variants

**Requirement:** From the 12-combination matrix, exclude every combination already present in `xj_bien_the`.

~~~sql
SELECT
    sp.ten,
    m.ten AS mau,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
LEFT JOIN xj_bien_the AS bt
    ON bt.san_pham_id = sp.id
   AND bt.mau_id = m.id
   AND bt.ma_co = c.ma_co
WHERE bt.san_pham_id IS NULL
ORDER BY sp.id, m.id, c.thu_tu;
~~~

**Answer:** **7 undeclared combinations**. If you already ran the full-variant INSERT from Section 16, this exercise returns 0 because the sample data changed.

### Exercise 5. Distinguish Out-of-Stock from Undeclared

**Requirement:** Return only declared variants whose stock equals 0.

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    bt.ma_co,
    bt.ton_kho
FROM xj_bien_the AS bt
JOIN xj_san_pham AS sp
    ON sp.id = bt.san_pham_id
JOIN xj_mau AS m
    ON m.id = bt.mau_id
WHERE bt.ton_kho = 0;
~~~

**Answer:** one row **Áo thun – Xanh – M – 0**. This exercise does not need CROSS JOIN because it asks for **declared real variants**, not all theoretical combinations.

### Exercise 6. Count Combinations per Product

**Requirement:** For each product, count total possible color × size combinations, declared combinations, and undeclared combinations.

~~~sql
SELECT
    sp.id,
    sp.ten,
    COUNT(*) AS tong_to_hop,
    COUNT(bt.san_pham_id) AS da_khai_bao,
    COUNT(*) - COUNT(bt.san_pham_id) AS chua_khai_bao
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c
LEFT JOIN xj_bien_the AS bt
    ON bt.san_pham_id = sp.id
   AND bt.mau_id = m.id
   AND bt.ma_co = c.ma_co
GROUP BY sp.id, sp.ten
ORDER BY sp.id;
~~~

Result:

| san_pham | tong_to_hop | da_khai_bao | chua_khai_bao |
|---|---:|---:|---:|
| Áo thun | 6 | 3 | 3 |
| Áo khoác | 6 | 2 | 4 |

Each product has 3 colors × 2 sizes = 6 combinations. Áo thun has 3 declared variants; Áo khoác has 2.

### Exercise 7. Generate Shifts for Workdays

**Requirement:** From 2026-11-16 to 2026-11-22, take only Monday–Friday, 3 shifts per day from `xj_ca`.

~~~sql
WITH ngay_lam AS (
    SELECT g.ngay::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-11-16 00:00:00',
        TIMESTAMP '2026-11-22 00:00:00',
        INTERVAL '1 day'
    ) AS g(ngay)
    WHERE EXTRACT(ISODOW FROM g.ngay) BETWEEN 1 AND 5
)
SELECT
    d.ngay,
    ca.ma_ca
FROM ngay_lam AS d
CROSS JOIN xj_ca AS ca
ORDER BY d.ngay, ca.thu_tu;
~~~

**Answer:** **15 rows**. Create `xj_ca` as in Section 8 before running.

### Exercise 8. Each Pair of Members Once

**Requirement:** From An, Bình, Chi, do not pair anyone with themselves and do not repeat both directions.

~~~sql
SELECT
    a.ho_ten AS nguoi_1,
    b.ho_ten AS nguoi_2
FROM xj_thanh_vien AS a
CROSS JOIN xj_thanh_vien AS b
WHERE a.id < b.id
ORDER BY a.id, b.id;
~~~

**Answer:** three pairs **An–Bình**, **An–Chi**, **Bình–Chi**. Create `xj_thanh_vien` from Section 9 before running.

### Exercise 9. How Many Combinations Does an Empty Source Produce?

~~~sql
SELECT COUNT(*) AS so_hang
FROM xj_san_pham AS sp
CROSS JOIN (
    SELECT id
    FROM xj_mau
    WHERE id = -1
) AS m;
~~~

Assuming no color has ID -1, the right source has 0 rows, so the result is **0**. A left table with 2 rows cannot form any combinations with a 0-row source.

### Exercise 10. Spot a JOIN That Violates Intent

A developer wants to list the **5 declared variants**, and writes:

~~~sql
SELECT
    sp.ten,
    m.ten,
    c.ma_co
FROM xj_san_pham AS sp
CROSS JOIN xj_mau AS m
CROSS JOIN xj_co AS c;
~~~

Question: does this query match the requirement?

**Answer:** No. It returns **12 theoretical combinations**, including 7 undeclared ones. To get the 5 real variants, read from `xj_bien_the` and JOIN the catalogs by key:

~~~sql
SELECT
    sp.ten AS san_pham,
    m.ten AS mau,
    bt.ma_co,
    bt.ton_kho
FROM xj_bien_the AS bt
JOIN xj_san_pham AS sp
    ON sp.id = bt.san_pham_id
JOIN xj_mau AS m
    ON m.id = bt.mau_id
ORDER BY sp.id, m.id, bt.ma_co;
~~~

CROSS JOIN is not a syntax error, yet it is **semantically wrong when the question only asks for already-declared data**.

## 20. Decision Checklist for Using CROSS JOIN

When considering writing `CROSS JOIN`, ask yourself:

1. **Does the problem genuinely need all combinations?** Or are you trying to link rows with a foreign key?
2. **What set does each source represent?** Color/size/month/shift catalogs, test scenarios, or large business tables?
3. **How many rows does each source have?** Is the product of sizes reasonable for system resources and display requirements?
4. **Could any source be empty?** If so, the CROSS JOIN result will also be empty.
5. **Are there rules that exclude invalid combinations?** Filter or join the relevant relationship catalog in the right place.
6. **Do you need to compare a full grid against existing data?** Typically use CROSS JOIN to build the grid and LEFT JOIN to reconcile.
7. **What do NULL and 0 mean?** Especially when finding missing combinations or aggregating reports.
8. **Could results be multiplied and distort SUM/COUNT?** Check the grain and keys of each source.
9. **Are you using commas in FROM and forgetting a JOIN condition?** Prefer explicit join syntax.
10. **If results will be INSERTed into a real table**, have you verified scope, row count, unique keys, and combination-creation policy?
11. **If display order matters**, did you include an outermost ORDER BY?

**CROSS JOIN is the intentional combination of every row across independent sources.** It is especially useful for building combination matrices, time grids, schedule slots, element pairs, and detecting missing data by reconciling against an actual table. Yet when the goal is simply connecting related records, use an appropriate conditional JOIN. Mastering the row-count formula and the meaning of each output row lets you harness Cartesian products without producing duplicated metrics or overloaded queries.
