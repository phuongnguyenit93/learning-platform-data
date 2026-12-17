# Cartesian Product and the Risk of Combination Explosion

Suppose a learning platform has **4 students** and **3 workshop sessions**. If we pair every student with every workshop, we generate **4 × 3 = 12 pairs**. Yet if the system only recorded **4 registrations**, the remaining eight pairs are not real registration events. A query joining tables without proper conditions can cause a report to falsely record that students attended sessions they never registered for.

In **relational algebra**, the operation that creates all combinations from two relations is called the **Cartesian product**, denoted **`×`**. SQL expresses this operation explicitly with `CROSS JOIN`. It is a valid and sometimes very useful operator, but as record counts grow, the number of generated pairs can explode; when used improperly, it also causes **semantic data errors**.

This lesson belongs to the **Relational Algebra** chapter in the **DATABASE_FUNDAMENTALS** module. It connects knowledge of tables, keys, referential constraints, basic SQL, indexes, query optimization, and database operations. Practice examples use PostgreSQL; the tuple multiplication principle applies broadly to relational systems, while specific execution plans depend on the DBMS and data.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. State the definition of `R × S` and calculate the number of tuples produced from two or more relations.
2. Distinguish **possible combinations** from **actual business relationships**.
3. Write and read `CROSS JOIN`, comma-separated tables in `FROM`, and `INNER JOIN ... ON ...`.
4. Recognize **missing join condition** errors, partial composite-key join errors, and their impact on row counts and statistical results.
5. Evaluate the risk of combination explosion, data transfer, processing, and intermediate storage costs; avoid confusing logical results with physical execution plans.
6. Know when Cartesian product is a valid intention, such as generating schedule grids, test configurations, or finding **unlinked** pairs.
7. Use SQL, `COUNT(*)`, `NOT EXISTS`, and `EXPLAIN` to verify correctness and query scope before running on large datasets.

## 2. Definition of Cartesian Product in Relational Algebra

Given two relations:

- `R(A, B)` containing `m` tuples.
- `S(C, D)` containing `n` tuples.

The **Cartesian product** `R × S` is the relation containing every tuple formed by pairing **one tuple from R** with **one tuple from S**. Every row of R is combined with **every row** of S, without requiring any matching key or compatibility condition.

When attribute names of the two relations are clearly distinguished (renamed if duplicated), the resulting schema is the combination of R's and S's attributes:

```text
R(A, B) × S(C, D)  →  T(A, B, C, D)
```

If R has three tuples `r1, r2, r3` and S has two tuples `s1, s2`, the result consists of six tuples:

| Tuple from R | Tuple from S | Combined Tuple |
|---|---|---|
| r1 | s1 | (r1, s1) |
| r1 | s2 | (r1, s2) |
| r2 | s1 | (r2, s1) |
| r2 | s2 | (r2, s2) |
| r3 | s1 | (r3, s1) |
| r3 | s2 | (r3, s2) |

### 2.1. Tuple Count Formula

If `|R| = m` and `|S| = n`:

```text
|R × S| = |R| × |S| = m × n
```

For example, if `|R|=4` and `|S|=3`, then `|R × S|=12`. With three relations:

```text
|R × S × T| = |R| × |S| × |T|
```

In general, for `k` relations with tuple counts `n₁, n₂, …, nₖ`, the Cartesian product contains `n₁ × n₂ × … × nₖ` combinations. If each relation has `n` tuples, the number is `nᵏ`: growing very rapidly as dimensions are added.

**Boundary cases:**

- If one input is empty (**0 tuples**), the Cartesian product is also **empty**.
- If one input has only **1 tuple**, the other side is paired exactly once with that tuple.
- The product does not sort tuples; even though examples are written in order, **relational algebra guarantees no result order**.
- Cartesian product does not automatically discard "business-nonsensical" combinations: the operator only knows how to pair tuples.

### 2.2. Attribute Names Must Be Distinguished

If both relations have `id` or `status`, the result must distinguish left-side and right-side attributes. In algebra, use **rename** `ρ`; in SQL, use table aliases and qualified column names:

```sql
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;
```

Names prefixed with `s.` and `w.` indicate which table a column belongs to. Simply having columns with the same name in two tables **does not** mean `CROSS JOIN` automatically uses that name as a join condition.

## 3. Running Example: Students, Workshops, and Registrations

Consider three relations in a training system.

**Students**

| student_id | student_name | city |
|---:|---|---|
| 1 | An | Hà Nội |
| 2 | Bình | TP. Hồ Chí Minh |
| 3 | Chi | Hà Nội |
| 4 | Dũng | Đà Nẵng |

**Workshops**

| workshop_id | workshop_title |
|---|---|
| W01 | SQL nhập môn |
| W02 | Chỉ mục |
| W03 | Giám sát DB |

**Registrations**

| student_id | workshop_id |
|---:|---|
| 1 | W01 |
| 1 | W02 |
| 2 | W01 |
| 3 | W03 |

Thus, An registered for W01 and W02; Bình registered for W01; Chi registered for W03; Dũng has no registrations yet.

### 3.1. All Possible Pairs: 4 × 3 = 12

`Students × Workshops` creates all 12 combinations:

| Student | W01: SQL nhập môn | W02: Chỉ mục | W03: Giám sát DB |
|---|---|---|---|
| An | **Registered** | **Registered** | Not registered |
| Bình | **Registered** | Not registered | Not registered |
| Chi | Not registered | Not registered | **Registered** |
| Dũng | Not registered | Not registered | Not registered |

The label "Registered" comes from the **Registrations table**; the Cartesian product itself **does not distinguish** marked cells from the rest. If all 12 pairs are treated as "number of registrations", the result is inflated **3 times** compared to the actual 4 registrations.

### 3.2. Two Different Types of Questions

| Question | Data Source Needed | Result |
|---|---|---|
| **How many student–workshop pairs can be formed?** | `Students × Workshops` | 12 |
| **How many actual registrations exist?** | `Registrations` | 4 |
| **Which workshops did An register for?** | `Registrations` joined with `Workshops` and filtered for An | W01, W02 |
| **Which pairs are unregistered?** | Cartesian product **minus** pairs in Registrations | 8 |
| **Can each student receive suggested schedules for all workshops?** | Cartesian product, then apply other validity conditions | Up to 12 initial pairs |

Only use the right operator once **the meaning of one row in the result** has been determined.

## 4. Creating Practice Data with PostgreSQL

To run the SQL statements in this lesson, use a test database where you have schema creation privileges. The separate name `training_cartesian` avoids confusion with production tables; assume the schema does not exist yet.

### 4.1. Tables, Primary Keys, and Foreign Keys

```sql
CREATE SCHEMA training_cartesian;

CREATE TABLE training_cartesian.students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE training_cartesian.workshops (
    workshop_id TEXT PRIMARY KEY,
    workshop_title TEXT NOT NULL
);

CREATE TABLE training_cartesian.registrations (
    student_id BIGINT NOT NULL
        REFERENCES training_cartesian.students(student_id),
    workshop_id TEXT NOT NULL
        REFERENCES training_cartesian.workshops(workshop_id),
    PRIMARY KEY (student_id, workshop_id)
);
```

The composite primary key of `registrations` ensures each student has at most one registration for **the same workshop** in this example model. FKs ensure both student and workshop actually exist. These constraints **do not turn a CROSS JOIN into a key-based JOIN**; the query itself must still express the linking condition.

### 4.2. Insert Data

```sql
INSERT INTO training_cartesian.students
    (student_id, student_name, city)
VALUES
    (1, 'An', 'Hà Nội'),
    (2, 'Bình', 'TP. Hồ Chí Minh'),
    (3, 'Chi', 'Hà Nội'),
    (4, 'Dũng', 'Đà Nẵng');

INSERT INTO training_cartesian.workshops
    (workshop_id, workshop_title)
VALUES
    ('W01', 'SQL nhập môn'),
    ('W02', 'Chỉ mục'),
    ('W03', 'Giám sát DB');

INSERT INTO training_cartesian.registrations
    (student_id, workshop_id)
VALUES
    (1, 'W01'),
    (1, 'W02'),
    (2, 'W01'),
    (3, 'W03');
```

Subsequent examples assume the data has not been modified and all `INSERT`s above succeeded.

## 5. Writing Cartesian Product in SQL

### 5.1. Explicit Form: CROSS JOIN

```sql
SELECT
    s.student_id,
    s.student_name,
    w.workshop_id,
    w.workshop_title
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
ORDER BY s.student_id, w.workshop_id;
```

The statement outputs **12 rows**, covering all student–workshop pairs. `ORDER BY` makes checking results easier; the product itself has no row order.

Condensed result:

| student_id | student_name | workshop_id |
|---:|---|---|
| 1 | An | W01 |
| 1 | An | W02 |
| 1 | An | W03 |
| 2 | Bình | W01 |
| 2 | Bình | W02 |
| 2 | Bình | W03 |
| 3 | Chi | W01 |
| 3 | Chi | W02 |
| 3 | Chi | W03 |
| 4 | Dũng | W01 |
| 4 | Dũng | W02 |
| 4 | Dũng | W03 |

The total row count can be confirmed with:

```sql
SELECT COUNT(*) AS combination_count
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;
-- Result: 12
```

### 5.2. Comma-Separated Tables in FROM

In PostgreSQL and many SQL systems, the following comma syntax also produces a Cartesian product if no linking condition is given:

```sql
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s,
     training_cartesian.workshops AS w;
```

It is equivalent in pair set to the `CROSS JOIN` above. However, comma syntax makes it easy to **forget join conditions** as queries involve more tables. Prefer `JOIN ... ON ...` for meaningful relationships and `CROSS JOIN` when intending to generate all combinations.

### 5.3. INNER JOIN with an Always-True Condition

In PostgreSQL, the following syntax also imposes no restriction on pairs:

```sql
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s
INNER JOIN training_cartesian.workshops AS w
    ON TRUE;
```

Since `TRUE` holds for every pair, the result is also 12 combinations. Therefore, **having the JOIN keyword does not mean the query has a real relationship condition**.

## 6. Distinguishing CROSS JOIN from Business-Relationship JOIN

To list **registrations that actually occurred**, we must rely on `Registrations` instead of treating every student–workshop pair as a registration.

### 6.1. JOIN on Proper Keys

```sql
SELECT
    s.student_id,
    s.student_name,
    w.workshop_id,
    w.workshop_title
FROM training_cartesian.registrations AS r
JOIN training_cartesian.students AS s
    ON s.student_id = r.student_id
JOIN training_cartesian.workshops AS w
    ON w.workshop_id = r.workshop_id
ORDER BY s.student_id, w.workshop_id;
```

Result of **4 rows**:

| student_id | student_name | workshop_id |
|---:|---|---|
| 1 | An | W01 |
| 1 | An | W02 |
| 2 | Bình | W01 |
| 3 | Chi | W03 |

In relational algebra, a join under condition `θ` can be defined from Cartesian product and selection:

```text
R ⋈_θ S = σ_θ(R × S)
```

The equation describes **logical semantics**: generate pairs and keep those satisfying the condition. The DBMS **does not necessarily execute physically** in those two exact steps; it may use hash join, merge join, nested-loop join, or another optimized plan.

### 6.2. Forgetting the Condition on a Third Table

Consider an erroneous query that joins `Students` properly with `Registrations` yet pairs **every workshop** with each registration:

```sql
-- WRONG if the goal is the list of real registrations.
SELECT
    s.student_name,
    r.workshop_id AS registered_workshop,
    w.workshop_id AS displayed_workshop
FROM training_cartesian.students AS s
JOIN training_cartesian.registrations AS r
    ON r.student_id = s.student_id
CROSS JOIN training_cartesian.workshops AS w
ORDER BY s.student_id, r.workshop_id, w.workshop_id;
```

After the first JOIN there are **4 registration rows**. CROSS JOIN with three workshops next yields **4 × 3 = 12 rows**, even though only 4 real registrations exist. For example, a row might contain:

```text
student_name = An
registered_workshop = W01
displayed_workshop = W03
```

An registered for W01, but that **does not say An registered for W03**. If only columns `student_name, displayed_workshop` are selected, a report can turn fake combinations into seemingly valid information. This is a **semantic error**, not merely a performance bug.

Fix with the condition:

```sql
JOIN training_cartesian.workshops AS w
    ON w.workshop_id = r.workshop_id
```

The snippet above is the **replacement JOIN clause**, not a standalone query. The condition relies on the **business linking key** between the two tables rather than just picking any pair of identically named columns.

### 6.3. Filtering Two Tables Does Not Prove a Real Relationship

Suppose we only filter students in Hà Nội and workshop W01:

```sql
SELECT s.student_name, w.workshop_title
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
WHERE s.city = 'Hà Nội'
  AND w.workshop_id = 'W01';
```

The result has **2 pairs**: An–W01 and Chi–W01. Yet only **An** actually registered for W01. Filtering reduces combinations to `2 × 1 = 2` and **does not prove** each pair belongs to `Registrations`.

To ensure the relationship, an existence check for a registration must be added:

```sql
SELECT s.student_name, w.workshop_title
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
WHERE s.city = 'Hà Nội'
  AND w.workshop_id = 'W01'
  AND EXISTS (
      SELECT 1
      FROM training_cartesian.registrations AS r
      WHERE r.student_id = s.student_id
        AND r.workshop_id = w.workshop_id
  );
```

The result is **An–SQL nhập môn**. However, if the goal is simply actual registrations, a query JOINing directly from `Registrations` is usually clearer.

## 7. Row Explosion at Scale

The formula `m × n` looks simple yet rapidly generates enormous data volumes.

| Rows in Table R | Rows in Table S | Combinations `R × S` |
|---:|---:|---:|
| 10 | 20 | 200 |
| 100 | 100 | 10,000 |
| 1,000 | 1,000 | 1,000,000 |
| 5,000 | 5,000 | 25,000,000 |
| 10,000 | 10,000 | 100,000,000 |
| 100,000 | 100,000 | **10,000,000,000** |
| 1,000,000 | 1,000,000 | **1,000,000,000,000** |

Rows grow by **multiplication**, not addition. Two tables of 100,000 rows each can create **10 billion combinations**, far exceeding what a typical report can reasonably transmit or process.

### 7.1. Three or More Tables

If a query combines everything:

```text
1,000 customers × 1,000 products × 1,000 locations
= 1,000,000,000 combinations (1 billion)
```

Each new unconstrained table multiplies the result by another huge factor:

```mermaid
flowchart LR
    A["Customers: 1,000"] --> B["× Products: 1,000"]
    B --> C["1,000,000 pairs"]
    C --> D["× Locations: 1,000"]
    D --> E["1,000,000,000 combinations"]
```

If each combination is treated as a "sales transaction", the result is not only huge but completely **fabricates non-existent transactions**. To know real transactions, one must rely on event-recording tables and corresponding linking keys.

### 7.2. Estimating Data Size

Suppose **each result row** of a query has an average transfer/temporary storage size of about **100 bytes**. With 10 billion rows, the rough total data size is:

```text
10,000,000,000 rows × 100 bytes/row
= 1,000,000,000,000 bytes ≈ 1 TB (decimal)
```

This is only a **result-size estimate** assuming 100 bytes/row, **not** a claim that the DBMS necessarily allocates 1 TB of RAM: the engine may stream rows, use temporary disk, optimize, or terminate depending on query structure. Even so, transmitting that much output to an application can still consume massive bandwidth and time.

### 7.3. Explosion Does Not Always Stem from an Explicit CROSS JOIN

Large results can also arise when:

- `FROM A, B` syntax omits the linking condition.
- Writing `JOIN ... ON TRUE` without intending to generate all pairs.
- Joining on a **non-unique** column leading to a many-to-many relationship with huge output.
- Joining on **part of a composite key**, causing records across different tenants/periods/statuses to cross-match.
- Using multiple consecutive JOINs while **one table lacks a join key**.
- Using an overly broad join condition, e.g., based on display name instead of a stable identifier.

Not every many-to-many relationship is wrong: some business cases legitimately require producing many result tuples. What must be verified is **condition correctness** and **expected result size**.

## 8. Error of Joining on Partial Composite Keys

In a multi-tenant application, suppose tables `orders` and `order_items` both use keys comprising `tenant_id` and `order_id`. Two different tenants can both use `order_id = 10`.

| tenant_id | order_id | Note |
|---:|---:|---|
| 1 | 10 | Order of tenant 1 |
| 2 | 10 | Order of tenant 2 |

If joining only on `order_id`:

```sql
-- WRONG in a model with per-tenant order identifiers:
SELECT o.tenant_id, o.order_id, i.product_id
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id;
```

An order of tenant 1 can mistakenly match line items of tenant 2. While not necessarily a **full-table** Cartesian product, within each `order_id` group the query creates **invalid cross combinations**.

The right condition must use the **full composite identifier**:

```sql
SELECT o.tenant_id, o.order_id, i.product_id
FROM orders AS o
JOIN order_items AS i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.order_id;
```

The two snippets above illustrate JOIN structure and **do not belong to the created training_cartesian tables**. They can only run when tables `orders` and `order_items` actually exist with matching columns.

**Lesson:** Avoid assuming "having an ON clause" means the JOIN is right. Verify whether the JOIN condition uses **the complete key and identifier scope**.

## 9. Distinguishing Set Semantics and SQL Semantics

In classical relational algebra, a relation is a **set of distinct tuples**; in SQL, queries can return duplicate rows under **bag/multiset semantics**.

### 9.1. Calculating Row Counts

With one SQL table of `m` rows and another of `n` rows (even if identical rows exist), `CROSS JOIN` without `WHERE` generates **m × n result rows by multiplicity**. If key attributes are retained, every record pair is distinct; if keys are omitted from the column list, multiple result rows may look identical.

Example:

```sql
SELECT s.city, w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;
```

Because both An and Chi live in Hà Nội, the tuple `('Hà Nội', 'W01')` appears **twice** in the default SQL result. If `DISTINCT` is added, the total result has **9 (city, workshop) pairs** instead of 12 (student, workshop) pairs—yet **none of those pairs are verified as registrations**.

### 9.2. DISTINCT Is Not a Fix for Wrong JOIN Conditions

`SELECT DISTINCT` can reduce row count by removing **identical tuples after projection**, yet:

- It does not supply a missing business-link condition.
- It can mask bugs when a report observes only row count rather than original identifiers.
- It can eliminate distinct events that happen to share values in the selected columns.
- It does not necessarily avoid processing huge intermediate data volumes.

Correctness must come from **relationships and JOIN conditions**, not a "band-aid" layer of `DISTINCT`.

### 9.3. NULL and the Product

`CROSS JOIN` needs no matching condition, so a `NULL` column in an input **does not automatically drop the row from the product**. When `WHERE a = b` is added, pairs with `NULL` on either side may be excluded under SQL three-valued logic because the comparison returns `UNKNOWN`.

Thus, separate clearly: **generating pairs** via CROSS JOIN and **filtering pairs** via conditions are two distinct logical steps. Examples in this lesson use `NOT NULL` PKs and FKs to focus on the nature of combination counts.

## 10. What Happens Inside the Query Optimizer?

The algebraic expression:

```text
σ_(R.key = S.key)(R × S)
```

is logically equivalent to an **inner equijoin**:

```text
R ⋈_(R.key = S.key) S
```

However, the DBMS **is not forced to physically generate all of R × S before filtering**. The optimizer can:

- Push filter conditions down to individual tables when possible;
- Find matching rows via indexes;
- Choose hash join or merge join when appropriate;
- Choose nested-loop join when one side is small or has an efficient lookup path;
- Reorder inner joins to minimize intermediate cost;
- Estimate row counts (*estimated rows*) based on statistics and predicates.

Nevertheless, if the query **truly asks to return every combination**, the DBMS must still produce the corresponding result count to satisfy the query. Physical optimization cannot turn 10 billion requested pairs into 10 thousand pairs while preserving the exact result.

### 10.1. Observing with EXPLAIN

On the test data, the following two statements have different meanings:

```sql
-- Wants all pairs: 12 logical rows.
EXPLAIN
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;

-- Wants actual registrations: 4 logical rows.
EXPLAIN
SELECT s.student_id, w.workshop_id
FROM training_cartesian.registrations AS r
JOIN training_cartesian.students AS s
  ON s.student_id = r.student_id
JOIN training_cartesian.workshops AS w
  ON w.workshop_id = r.workshop_id;
```

PostgreSQL returns the estimated plan, showing scans, JOINs, cost estimates, and row estimates. **Do not assume a specific JOIN method in a plan is mandatory**: plans can change with statistics, row counts, indexes, and configuration.

`EXPLAIN (ANALYZE, BUFFERS)` measures actual execution yet **executes the SQL statement**. Use it only when you know the query is safe and data/load are appropriate; be especially careful with data-modifying statements.

### 10.2. Limitations of LIMIT

`LIMIT 10` usually limits only **the number of rows returned** by a query. Sometimes the DBMS can stop early in a physical plan, yet **there is no general guarantee** that all underlying costs shrink down to 10 rows.

In particular:

```sql
SELECT COUNT(*)
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
LIMIT 10;
```

`COUNT(*)` returns **one aggregate row** with value 12 in the example; `LIMIT 10` does not turn counting into "count at most 10 pairs". With `ORDER BY`, `GROUP BY`, aggregates, or other clauses, the DBMS may have to process substantial data before applying the return limit.

Therefore, **fixing JOIN conditions** and narrowing input domains remain the root solutions when combinations grow unexpectedly.

## 11. When Is Cartesian Product the Right Choice?

Not every `CROSS JOIN` is wrong. It is appropriate when the problem **genuinely requires all combinations**, within a well-defined scope.

### 11.1. Creating a Schedule Grid: Days × Shifts

```sql
WITH days(day_name) AS (
    VALUES ('Thứ hai'), ('Thứ ba')
),
shifts(shift_name) AS (
    VALUES ('Sáng'), ('Chiều'), ('Tối')
)
SELECT d.day_name, s.shift_name
FROM days AS d
CROSS JOIN shifts AS s
ORDER BY d.day_name, s.shift_name;
```

Two days × three shifts = **six schedule slots**, matching the requirement to build a grid before assigning staff. If 100 locations are added, the result becomes 600 combinations, so scope limits and filtering infeasible combinations in subsequent steps remain necessary.

### 11.2. Product Option Combinations

Suppose a product has 4 sizes and 5 colors; one can generate **20 combinations** to inspect a list of **potential** variants. However, if the manufacturer only produces 12 variants, those 20 combinations cannot be used to claim 20 SKUs exist in inventory. A table of **approved variants** or valid exclusion rules is needed.

### 11.3. Finding Unrelated Pairs (Gaps)

From all student–workshop pairs, subtract pairs **already registered**. This is an intentional use of Cartesian product to locate **gaps**:

```sql
SELECT
    s.student_id,
    s.student_name,
    w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
WHERE NOT EXISTS (
    SELECT 1
    FROM training_cartesian.registrations AS r
    WHERE r.student_id = s.student_id
      AND r.workshop_id = w.workshop_id
)
ORDER BY s.student_id, w.workshop_id;
```

On the sample data, the query returns **8 unregistered pairs**. One must understand the result means **"no registration yet"**, not **"new registrations were created"**.

Similarly in relational algebra:

```text
π_(student_id, workshop_id)(Students × Workshops)
− Registrations
```

Both sides of the difference must have **compatible schemas**. The formula is valid here because `Registrations` has only the two attributes `student_id, workshop_id` and every referenced value exists in the base tables.

### 11.4. Configuration Combination Testing

In testing, 3 operating systems × 4 browsers × 2 modes can be combined to create **24 possible scenarios**. However, incompatible combinations should be filtered out, and *pairwise testing* or sampling methods should be considered when dimensions grow too large.

The common thread across valid examples: **every combination is the requested output**, not a business fact inferred from two independent sets.

## 12. Process for Detecting and Preventing Combination Explosion

Before running a multi-table query on large datasets:

1. **Name what one result row represents.** Does one row mean "one real registration", "one potential schedule slot", or "one transaction"? Never mix meanings.
2. **List the tables and keys.** Find PKs, FKs, composite keys, and tenant/period scopes. Ask which columns actually identify the relationship.
3. **Check every link.** Every table added to a query must have a purpose. `JOIN` needs an appropriate `ON` condition; `CROSS JOIN` needs a justification for generating all pairs.
4. **Estimate intermediate row counts.** For example, 10,000 × 50,000 = 500 million. If only 1,000 real registrations are needed, clearly a full product should not be generated.
5. **Push meaningful filters down early** in logical design: narrow date ranges, tenants, statuses, or student groups. The optimizer can reorder, yet defining proper scope remains critical.
6. **Start from actual event tables.** To report real purchases, registrations, or shipments, start from the event table and JOIN descriptive details via keys.
7. **Use EXPLAIN and test on representative data.** Compare estimated row counts with business rules; watch for steps with abnormal row growth.
8. **Inspect COUNT and uniqueness.** Check `COUNT(*)`, distinct key counts, and full composite keys. Do not use `DISTINCT` to hide bugs.
9. **Evaluate indexes and statistics.** Indexes on FKs/filter columns can assist JOINs yet cannot fix a wrong condition or eliminate the need to generate all combinations when requested.
10. **Monitor load and limit access.** Production systems should have timeouts, resource limits, and safe testing workflows, avoiding dumping billions of results to an application for manual checking.

### 12.1. Self-Check Questions for a JOIN

When seeing a block like:

```sql
FROM A
JOIN B ON ...
JOIN C ON ...
```

ask: "If the condition between B and C were removed, by what factor could the rows multiply?", "Can one tuple in B legitimately match multiple tuples in C?", "Do the `ON` columns form the complete right key within the same scope?".

Especially with **composite keys** or multi-tenant data, an `ON` condition matching **one column** may still be missing crucial components.

### 12.2. Counting to Verify Sample Data

```sql
-- Theoretical product: 12.
SELECT COUNT(*) AS all_possible_pairs
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;

-- Actual registrations: 4.
SELECT COUNT(*) AS actual_registrations
FROM training_cartesian.registrations;

-- Number of students attending at least one workshop: 3.
SELECT COUNT(DISTINCT student_id) AS registered_students
FROM training_cartesian.registrations;
```

Each number answers a **different question**. Do not take the 12 from the first query as the number of people or actual registrations.

## 13. Common Misconceptions

| Wrong Claim | Correct Understanding |
|---|---|
| "CROSS JOIN is a type of SQL error." | It is a valid operator to generate all pairs, wrong only when it does not match requirements. |
| "With foreign keys, CROSS JOIN automatically pairs only valid FK values." | FKs are constraints; CROSS JOIN **uses no FK conditions**. |
| "Every Cartesian product result is a real relationship." | They are **combinations**, not yet business events. |
| "Two 1,000-row tables yield 2,000 rows when combined." | Without a condition: `1,000 × 1,000 = 1,000,000` rows. |
| "Since JOIN has ON, it cannot generate wrong combinations." | ON can be always-true, missing composite key columns, or joining non-unique columns. |
| "SELECT DISTINCT fixes a forgotten JOIN condition." | DISTINCT only deduplicates displayed columns; **it does not verify links**. |
| "LIMIT 10 always makes the query process only 10 pairs." | The optimizer may stop early in some cases; no guarantee exists when aggregation, sorting, and other steps are present. |
| "The DBMS always builds the entire product in RAM before filtering." | That is a logical description; the physical plan may optimize, stream rows, or use other JOIN algorithms. |
| "A JOIN returning many rows is definitely wrong." | 1:N or N:M relationships can legitimately yield many rows; compare against business cardinality. |
| "Cartesian product cannot help check missing relationships." | Taking possible pairs **minus** actual pairs is a way to find missing pairs. |

## 14. Practice Exercises

### Exercise 1. Computing Combination Size

A system has **2,000 students**, **40 workshops**, and **5 locations**. If all three tables are combined freely, how many combinations exist? If each combination is roughly represented by 80 bytes, what is the estimated output data size in bytes? State why this is not necessarily how much RAM PostgreSQL must allocate.

### Exercise 2. Spotting a JOIN Bug

Given the SQL query:

```sql
SELECT s.student_name, w.workshop_title
FROM training_cartesian.students AS s
JOIN training_cartesian.registrations AS r
  ON r.student_id = s.student_id
JOIN training_cartesian.workshops AS w
  ON TRUE;
```

How many rows does the SQL return on the sample data? Why can it not be used to conclude which workshops a student actually registered for? Fix the last join condition.

### Exercise 3. Finding Unregistered Pairs

With 4 students, 3 workshops, and 4 registrations, how many **unregistered pairs** exist? Write a query using `CROSS JOIN` and `NOT EXISTS`. Explain why the query does not create new records in `Registrations`.

### Exercise 4. Is Filtering Both Sources Enough?

Why does a query taking all Hà Nội students × workshop W01 return **2 pairs**, while the data has **1 W01 registration by a student in Hà Nội**? What condition must be added so the result means "registered"?

### Exercise 5. Composite Keys

Two tables for orders and order lines both have columns `tenant_id` and `order_id`. Why can joining only on `order_id` corrupt data when tenants use separate ID ranges? Write the proper `ON` condition.

<details>
<summary>Answer Key</summary>

**Exercise 1.** Number of combinations is `2,000 × 40 × 5 = 400,000`. Estimated output size is `400,000 × 80 = 32,000,000 bytes ≈ 32 MB` decimal. This is an output data-size assumption, **not a memory measurement**: PostgreSQL can stream rows, choose another plan, or use temporary storage.

**Exercise 2.** The first JOIN returns **4 registration rows**, then `JOIN ... ON TRUE` with 3 workshops creates **12 rows**. The right condition for the final link is:

```sql
JOIN training_cartesian.workshops AS w
  ON w.workshop_id = r.workshop_id
```

This snippet replaces the final JOIN in the original query. After fixing, the result has only **4 rows**, each corresponding to a real registration.

**Exercise 3.** There are `4 × 3 − 4 = 8` unregistered pairs. Reference query:

```sql
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
WHERE NOT EXISTS (
    SELECT 1
    FROM training_cartesian.registrations AS r
    WHERE r.student_id = s.student_id
      AND r.workshop_id = w.workshop_id
);
```

This is a read-only `SELECT`; it **does not execute INSERT**, so it creates no new registrations.

**Exercise 4.** The two students in Hà Nội are An and Chi; each combines with W01 so there are 2 pairs. Yet `Registrations` only contains (An, W01), not (Chi, W01). One must `JOIN` with Registrations on both `student_id` and `workshop_id` or check `EXISTS` on the key pair.

**Exercise 5.** `order_id = 10` can appear in two different tenants. Joining solely on order ID can assign tenant 2's order lines to tenant 1's order. Condition:

```sql
ON i.tenant_id = o.tenant_id
AND i.order_id = o.order_id
```

</details>

## 15. Summary

- **Cartesian product `R × S`** creates **every paired tuple** between two relations, with tuple count `|R| × |S|`; multiple relations yield the product of all input counts.
- In SQL, `CROSS JOIN`, unfiltered `FROM R, S`, and `INNER JOIN ... ON TRUE` can express generating all combinations.
- **Possible combinations do not equate to actual events**. For real registrations, orders, or transactions, event tables and proper key conditions must be used.
- Missing JOIN conditions, joining on partial composite keys, or joining on non-unique columns can **inflate row counts** and produce semantically wrong results.
- `SELECT DISTINCT` and `LIMIT` are not fixes for wrong linking conditions; the optimizer can reduce physical cost yet must not change logical results.
- Cartesian product is useful for **schedule grids, test combinations, potential variants, and sets of unlinked pairs**, provided it is intentional and scope-controlled.
- Estimate cardinality, inspect `EXPLAIN`, use complete keys, and confirm the meaning of each row before running multi-table queries on large datasets.

The question that catches errors early is: **"Does each result row prove a business relationship occurred, or is it merely a combination SQL can generate?"** Answering that helps use Cartesian product in the right place and avoid both wrong results and unexpected query costs.
