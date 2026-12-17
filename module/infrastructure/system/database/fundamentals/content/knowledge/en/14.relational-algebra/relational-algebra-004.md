# Union, Intersection, Difference, and Schema Compatibility Conditions

## Learning Objectives

After this lesson, learners can:

1. Explain the three set operations in **relational algebra**: **union** (`UNION`, denoted \(\cup\)), **intersection** (`INTERSECTION`, denoted \(\cap\)), and **difference** (`DIFFERENCE`, denoted \(-\)).
2. Accurately compute the result of each operation from two relations with concrete data, especially recognizing that **difference is directional**: \(R-S\) generally differs from \(S-R\).
3. Determine **schema compatibility conditions for set operations** (*union compatibility*): same number of attributes, compatible domains/types for corresponding attributes, and how attribute names are aligned according to the notation used.
4. Use **projection** (\(\pi\)) and **rename** (\(\rho\)) to prepare relations for union, intersection, and difference.
5. Write corresponding SQL using `UNION`, `INTERSECT`, and `EXCEPT`; distinguish **set** semantics from SQL's `UNION ALL`, `INTERSECT ALL`, and `EXCEPT ALL`.
6. Recognize pitfalls when using `SELECT *`, column ordering, `NULL`, duplicate records, and compare `EXCEPT` with `NOT EXISTS` queries.

This lesson belongs to the **Relational Algebra** chapter of the `DATABASE_FUNDAMENTALS` module. These operations form the foundation for understanding SQL, designing queries across multiple structurally compatible data sources, checking identifier sets, and reconciling data during joins, normalization, and database operations.

## 1. What Does Relational Algebra Operate On?

**Relational algebra** is a system of operations on **relations**: taking one or more relations as input and producing a resulting relation. A relation is described by:

- **Schema**: relation name, attributes, and their domains, e.g., `HOC_VIEN(ma_sv, ho_ten)`.
- **Tuples**: data rows conforming to the schema.

In the classical relational model, a relation is a **set of tuples**. Therefore:

- **No two identical tuples exist** in the same relation.
- **There is no fixed row order**; which row a table displays first carries no set-theoretic meaning.
- Union, intersection, and difference return **a set of tuples**, without automatically summing occurrence counts.

Practical SQL has an important difference: default `SELECT` results can contain multiple identical rows (*bag/multiset semantics*) and SQL uses `NULL`. When learning relational algebra, grasp **standard set semantics** first, then compare with SQL variants.

### 1.1. The Three Operations Through Business Questions

Suppose a school wants to know:

- **Union:** Students enrolled in **at least one of the two** courses.
- **Intersection:** Students enrolled in **both** courses.
- **Difference:** Students enrolled in the first course **but not** the second course.

These are questions about **sets of student identifiers**. Crucially, one must first produce **two relations with the same structure** before applying set operations.

## 2. Sample Data and Two Input Relations

Suppose an enrollment relation:

```text
DANG_KY(ma_sv, ma_hp, hoc_ky)
```

| ma_sv | ma_hp | hoc_ky |
| --- | --- | --- |
| SV01 | DB101 | 2026-1 |
| SV01 | NET102 | 2026-1 |
| SV02 | DB101 | 2026-1 |
| SV03 | NET102 | 2026-1 |
| SV04 | DB101 | 2026-1 |
| SV04 | NET102 | 2026-1 |
| SV05 | DB101 | 2026-2 |
| SV05 | NET102 | 2026-2 |

We care about **semester 2026-1**. Define:

- `A`: set of student IDs taking `DB101` in this semester.
- `B`: set of student IDs taking `NET102` in the same semester.

In relational algebra:

\[
A=\pi_{\text{ma\_sv}}
\bigl(\sigma_{\text{ma\_hp}='DB101'\ \land\ \text{hoc\_ky}='2026-1'}
(\text{DANG\_KY})\bigr)
\]

\[
B=\pi_{\text{ma\_sv}}
\bigl(\sigma_{\text{ma\_hp}='NET102'\ \land\ \text{hoc\_ky}='2026-1'}
(\text{DANG\_KY})\bigr).
\]

Here:

- \(\sigma\) (**selection**) filters tuples by condition.
- \(\pi\) (**projection**) takes only the `ma_sv` attribute. In set-based relational algebra, projection eliminates duplicate tuples.

Two input relations:

**Relation A(ma_sv)**

| ma_sv |
| --- |
| SV01 |
| SV02 |
| SV04 |

**Relation B(ma_sv)**

| ma_sv |
| --- |
| SV01 |
| SV03 |
| SV04 |

We can write compactly:

\[
A=\{\mathrm{SV01},\mathrm{SV02},\mathrm{SV04}\},
\qquad
B=\{\mathrm{SV01},\mathrm{SV03},\mathrm{SV04}\}.
\]

**Important observation:** `SV05` enrolled in both courses in **semester 2026-2** yet does not appear in `A` or `B`. Filter conditions and compared attribute sets must remain consistent; set operations cannot guess time-scope intent automatically.

## 3. Union: \(A\cup B\)

### 3.1. Definition

**Union** takes **all tuples belonging to `A` or belonging to `B`, including those belonging to both**:

\[
A\cup B=\{t\mid t\in A\ \lor\ t\in B\}.
\]

With the example data:

\[
A\cup B=
\{\mathrm{SV01},\mathrm{SV02},\mathrm{SV03},\mathrm{SV04}\}.
\]

| ma_sv | In A? | In B? | In Union? |
| --- | --- | --- | --- |
| SV01 | Yes | Yes | Yes — appears **once**. |
| SV02 | Yes | No | Yes. |
| SV03 | No | Yes | Yes. |
| SV04 | Yes | Yes | Yes — appears **once**. |
| SV05 | No | No | No. |

`SV01` and `SV04` exist in both sources, but the resulting relation of set union **does not keep two copies**.

### 3.2. Business Interpretation

`A ∪ B` answers:

> Which students enrolled in **DB101 or NET102 or both** in semester 2026-1?

The word "or" here is **inclusive OR**: it does not exclude someone taking both courses.

Union is suited for:

- Combining sets of customers satisfying **at least one** of the criteria.
- Combining product codes appearing in **at least one** warehouse.
- Combining identifier lists from two data sources with **compatible schemas**.

### 3.3. Corresponding SQL

```sql
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'

UNION

SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
ORDER BY ma_sv;
```

`UNION` by default **removes duplicate rows** across all returned columns. `ORDER BY` is added only for ordered **display**; the relation itself and the union operation have no natural order.

## 4. Intersection: \(A\cap B\)

### 4.1. Definition

**Intersection** takes only tuples **simultaneously belonging to both `A` and `B`**:

\[
A\cap B=\{t\mid t\in A\ \land\ t\in B\}.
\]

With the example data:

\[
A\cap B=\{\mathrm{SV01},\mathrm{SV04}\}.
\]

| ma_sv | In A? | In B? | In Intersection? |
| --- | --- | --- | --- |
| SV01 | Yes | Yes | Yes. |
| SV02 | Yes | No | No. |
| SV03 | No | Yes | No. |
| SV04 | Yes | Yes | Yes. |

### 4.2. Business Interpretation

`A ∩ B` answers:

> Which students enrolled in **both DB101 and NET102** in semester 2026-1?

Intersection is useful when needing to find:

- Users present in **both** eligibility lists.
- Products supplied by **both** vendors.
- Identifiers existing in **both source A and source B** during reconciliation.

An **empty intersection** does not mean both source tables are empty. It simply states **there are no common tuples** within the scope of the two compared relations.

### 4.3. Corresponding SQL

```sql
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'

INTERSECT

SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
ORDER BY ma_sv;
```

With default `INTERSECT`, the result contains **each common row at most once**. The expected result is two rows: `SV01` and `SV04`.

## 5. Difference: \(A-B\)

### 5.1. Definition

**Difference** takes tuples belonging to **`A` but not belonging to `B`**:

\[
A-B=\{t\mid t\in A\ \land\ t\notin B\}.
\]

With the example data:

\[
A-B=\{\mathrm{SV02}\}.
\]

Business reading:

> Students who enrolled in **DB101 but have not enrolled in NET102** in semester 2026-1.

Reversing direction yields a different result:

\[
B-A=\{\mathrm{SV03}\}.
\]

Reading:

> Students who enrolled in **NET102 but have not enrolled in DB101** in semester 2026-1.

| Operation | Condition | Result |
| --- | --- | --- |
| `A − B` | In A, not in B. | `{SV02}` |
| `B − A` | In B, not in A. | `{SV03}` |
| `A ∩ B` | In both. | `{SV01, SV04}` |

**Unlike union and intersection, difference is not commutative.** Operand order is part of the query's meaning.

### 5.2. Corresponding SQL

```sql
-- Has DB101 but not NET102 in semester 2026-1.
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'

EXCEPT

SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
ORDER BY ma_sv;
```

In standard SQL and PostgreSQL, the keyword used for **difference** is `EXCEPT`. Some DBMSs or texts use the name `MINUS` for the corresponding operation; **do not use `MINUS` as PostgreSQL syntax in this example**.

### 5.3. How Does Difference Differ from Negating the Entire Set?

`A − B` is **not** "all students **not** taking NET102". It searches only within **the scope of A**, i.e., students taking DB101. A student taking neither course **does not belong to the result**.

To compute the complement of `B` across **all students**, a universe set `U` must be defined (for example `π_ma_sv(SINH_VIEN)`), and then `U − B` is used.

Without defining the universe set, a statement like "everyone not in B" is usually ambiguous in scope.

## 6. Schema Compatibility Conditions (*Union Compatibility*)

**Union, intersection, and difference cannot be applied between two arbitrary relations.** All three operations are set operations on the **same kind of tuples**. To compare whether tuples "are equal", two relations must be aligned to **a compatible result structure**.

### 6.1. Two Core Requirements

In standard relational algebra presentations:

1. **Same arity/degree:** Both relations must have the **same number of attributes**.
2. **Suitable corresponding domains:** Attributes in corresponding positions/pairs must have **compatible domains or types** for comparing tuples.

For **relational algebra with named attributes**, an additional modeling step is required:

3. **Aligning attribute names and meanings:** Both operands need the same set of corresponding attribute names, or must be **renamed** (`ρ`) to form a common schema before applying the operation.

In literature using the **positional attribute** model, the condition is often stated briefly as "same number of columns and corresponding domains". In the **named attribute** model, matching/renaming clarifies how each field is identified. Both formulations share the same goal: **do not union or subtract tuples that lack a clearly defined common structure**.

### 6.2. Compatibility Examples

| Schema R | Schema S | Directly Usable? | Explanation |
| --- | --- | --- | --- |
| `R(ma_sv)` | `S(ma_sv)` | Yes, if same student ID domain. | Same attribute and meaning. |
| `R(ma_sv, hoc_ky)` | `S(ma_sv, hoc_ky)` | Yes, if types/domains match. | Two corresponding pairs of attributes. |
| `R(ma_sv, hoc_ky)` | `S(ma_sv)` | **No.** | Different attribute counts (2 vs. 1). |
| `R(ma_sv)` | `S(ma_hoc_vien)` | Needs name alignment in named relational algebra. | Can use rename `ρ` if same identifier domain. |
| `R(ma_sv, hoc_ky)` | `S(hoc_ky, ma_sv)` | Needs order alignment when translating to SQL. | Names may be the same set, but `SELECT` column order must match intent. |
| `R(ma_sv)` | `S(ma_sp)` | May be string-type compatible yet **semantically wrong** if comparing student ID with product ID. | Must ensure meaningful business domain correspondence, not just matching SQL types. |

**Technical type compatibility does not guarantee semantic compatibility.** Two columns both being `VARCHAR(20)` does not mean "employee ID" can be compared with "order ID" with meaningful business results.

### 6.3. Wrong Number of Attributes

Suppose:

```text
R(ma_sv, hoc_ky)
S(ma_sv)
```

The operation `R ∪ S` is **invalid** because a tuple of `R` has two components while a tuple of `S` has one component.

If the question only cares about **student ID**, project `R`:

\[
\pi_{\text{ma\_sv}}(R)\cup S.
\]

If the question cares about **(student, semester) pairs**, another source that also has both attributes must be found; one should not invent an arbitrary semester value just to make column counts match.

### 6.4. Renaming Attributes When the Underlying Data Nature Is the Same

Example:

```text
R(ma_sv)
S(ma_hoc_vien)
```

Suppose `ma_sv` and `ma_hoc_vien` **truly share the same student identifier domain**. We can rename `S`'s attribute so the schema matches `R`.

\[
R\cup \rho_{\text{ma\_sv}\leftarrow\text{ma\_hoc\_vien}}(S).
\]

The notation \(\rho\) expresses **renaming**: the result of `S` after renaming has attribute `ma_sv`. Some textbooks use different parameter orders/notations for `ρ`; read it according to the meaning "rename `ma_hoc_vien` to `ma_sv`".

In SQL, we use column aliases to express intent:

```sql
-- Syntax example; assumes two tables nguon_a and nguon_b exist.
SELECT ma_sv AS ma_hoc_vien_chung
FROM nguon_a
UNION
SELECT ma_hoc_vien AS ma_hoc_vien_chung
FROM nguon_b;
```

The two sources `nguon_a` and `nguon_b` only illustrate name alignment; they **do not belong to the `dang_ky` dataset created in the practice section below**.

### 6.5. SQL Column Order Differs from the Named Principle of the Relational Model

SQL matches columns across two set branches **by position in the `SELECT` list**, without automatically matching by identical names or aliases.

Example:

```sql
-- Intent: both branches return (ma_sv, hoc_ky).
SELECT ma_sv, hoc_ky FROM nguon_a
UNION
SELECT ma_sv, hoc_ky FROM nguon_c;
```

If the second branch accidentally writes `SELECT hoc_ky, ma_sv`, the DBMS:

- May raise an error because the types are incompatible; **or**
- May accept it if types are compatible, yet data **is misaligned into the wrong columns**.

This is especially dangerous when both columns are strings. Therefore, with set operations, **explicitly list columns, align their order, and verify meaning**, avoiding `SELECT *`.

## 7. A Two-Attribute Example: Comparing Whole Tuples, Not a Single Column

Suppose two relations:

```text
R(ma_sv, hoc_ky)
S(ma_sv, hoc_ky)
```

Where:

```text
R = {
  (SV01, 2026-1),
  (SV02, 2026-1),
  (SV01, 2026-2)
}

S = {
  (SV01, 2026-1),
  (SV02, 2026-2),
  (SV01, 2026-2)
}
```

Results:

| Operation | Result Tuples |
| --- | --- |
| `R ∪ S` | `(SV01, 2026-1)`, `(SV01, 2026-2)`, `(SV02, 2026-1)`, `(SV02, 2026-2)` |
| `R ∩ S` | `(SV01, 2026-1)`, `(SV01, 2026-2)` |
| `R − S` | `(SV02, 2026-1)` |
| `S − R` | `(SV02, 2026-2)` |

**Two tuples are equal when all corresponding components are equal.** Student `SV02` appears in both relations yet **in different semesters**, so the two tuples `(SV02, 2026-1)` and `(SV02, 2026-2)` are **not a common tuple**.

If you want to compare **students only**, project first:

\[
\pi_{\text{ma\_sv}}(R)\cap \pi_{\text{ma\_sv}}(S)
=\{\mathrm{SV01},\mathrm{SV02}\}.
\]

This result differs from \(\pi_{\text{ma\_sv}}(R\cap S)=\{\mathrm{SV01}\}\). The order of applying projection and intersection **can change the question**. Never drop the semester column without considering the meaning.

## 8. PostgreSQL Practice: From Data to Three Results

The following SQL statements create an **independent dataset**, runnable in a test database. If a table named `dang_ky` already exists in the current schema, use a separate test schema or adjust the table name; do not run DDL overwriting an active production table.

### 8.1. Create Table and Insert Data

```sql
CREATE TABLE dang_ky (
    ma_sv VARCHAR(20) NOT NULL,
    ma_hp VARCHAR(20) NOT NULL,
    hoc_ky VARCHAR(20) NOT NULL,
    PRIMARY KEY (ma_sv, ma_hp, hoc_ky)
);

INSERT INTO dang_ky (ma_sv, ma_hp, hoc_ky) VALUES
    ('SV01', 'DB101',  '2026-1'),
    ('SV01', 'NET102', '2026-1'),
    ('SV02', 'DB101',  '2026-1'),
    ('SV03', 'NET102', '2026-1'),
    ('SV04', 'DB101',  '2026-1'),
    ('SV04', 'NET102', '2026-1'),
    ('SV05', 'DB101',  '2026-2'),
    ('SV05', 'NET102', '2026-2');
```

`PRIMARY KEY (ma_sv, ma_hp, hoc_ky)` prevents duplicating the same enrollment across the three attributes. This is a **business assumption** to keep the sample dataset simple: if a student can re-register for the same course multiple times in the same semester, the key design must be reconsidered.

### 8.2. Using CTEs to Clearly Inspect Relations A and B

```sql
WITH
a AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
),
b AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
)
SELECT 'A' AS nguon, ma_sv FROM a
UNION ALL
SELECT 'B' AS nguon, ma_sv FROM b
ORDER BY nguon, ma_sv;
```

This query returns IDs in A and B along with a source label for inspection, so `UNION ALL` is used intentionally: the same `SV01` appears as **two distinct rows under the `nguon` label column**. That is a **source presentation table**, not the result of `A ∪ B`.

### 8.3. Computing Union from Two CTEs

```sql
WITH
a AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
),
b AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
)
SELECT ma_sv FROM a
UNION
SELECT ma_sv FROM b
ORDER BY ma_sv;
```

Expected four rows:

```text
SV01
SV02
SV03
SV04
```

### 8.4. Computing Intersection

```sql
WITH
a AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
),
b AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
)
SELECT ma_sv FROM a
INTERSECT
SELECT ma_sv FROM b
ORDER BY ma_sv;
```

Expected two rows: `SV01` and `SV04`.

### 8.5. Computing Difference A − B

```sql
WITH
a AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
),
b AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
)
SELECT ma_sv FROM a
EXCEPT
SELECT ma_sv FROM b
ORDER BY ma_sv;
```

Expected one row: `SV02`. Swapping the two branches produces `SV03`.

### 8.6. Why Cannot JOIN Mechanically Replace Set Operations?

`JOIN` combines tuples by a matching condition, usually to **extend information** from two relations. `UNION` stacks tuples **vertically** over the same schema structure; `INTERSECT` finds common tuples; `EXCEPT` finds tuples present on only one side.

Example:

```sql
SELECT DISTINCT a.ma_sv
FROM (
    SELECT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
) AS a
JOIN (
    SELECT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
) AS b ON b.ma_sv = a.ma_sv;
```

This `JOIN` query can return the same student set as **intersection**, because we only project student ID and match on that ID. However, this is **one specific formulation**, not a rule that `JOIN` and `INTERSECT` are synonymous in all cases. When relations have multiple columns, duplicate rows, or `NULL`, **comparison columns** and **result semantics** must be examined carefully.

## 9. Major Difference: Set-Based Relational Algebra vs. SQL with Duplicate Rows

### 9.1. `UNION` and `UNION ALL`

In SQL:

- `UNION`: returns rows belonging to at least one branch, **removing duplicate rows**.
- `UNION ALL`: **keeps all occurrences** of rows from the branches; usually skips the deduplication step.

If `A` contains `SV01` once and `B` also contains `SV01` once:

| Combination Method | Number of Times `SV01` Appears |
| --- | ---: |
| `A UNION B` | 1 |
| `A UNION ALL B` | 2 |

Because `UNION ALL` can retain duplicate copies, it is **not equivalent** to pure set union.

### 9.2. `INTERSECT ALL` and `EXCEPT ALL` in PostgreSQL

PostgreSQL supports `ALL` variants to preserve **multiset** semantics:

| Operator | Occurrences of Tuple `t` in Result |
| --- | --- |
| `R UNION ALL S` | `count_R(t) + count_S(t)` |
| `R INTERSECT ALL S` | `min(count_R(t), count_S(t))` |
| `R EXCEPT ALL S` | `max(count_R(t) − count_S(t), 0)` |

Where `count_R(t)` is the number of occurrences of tuple `t` in source data `R`. These formulas refer to **occurrences of the entire tuple**, not `COUNT` over an arbitrary single column.

### 9.3. Example with Duplicate Records

Suppose two SQL inputs:

```text
R = [A, A, B, C]
S = [A, B, B, D]
```

| Operation | Result Counted by Copies |
| --- | --- |
| `R UNION S` | `A, B, C, D` |
| `R UNION ALL S` | `A×3, B×3, C×1, D×1` |
| `R INTERSECT S` | `A, B` |
| `R INTERSECT ALL S` | `A×1, B×1` |
| `R EXCEPT S` | `C` |
| `R EXCEPT ALL S` | `A×1, C×1` |
| `S EXCEPT ALL R` | `B×1, D×1` |

In this example, `R EXCEPT ALL S` **still retains one copy of A** because R has two A's while S has only one A. In set difference `R − S`, **no A remains**, because A appeared in S.

Runnable SQL to observe:

```sql
WITH
r(k) AS (
    VALUES ('A'), ('A'), ('B'), ('C')
),
s(k) AS (
    VALUES ('A'), ('B'), ('B'), ('D')
)
SELECT k FROM r
EXCEPT ALL
SELECT k FROM s
ORDER BY k;
-- Result: A, C (one row per value).
```

To observe `INTERSECT ALL` or `UNION ALL`, replace the keyword in the same sample query. Not every DBMS and version fully supports `INTERSECT ALL`/`EXCEPT ALL`; check the target deployment syntax.

### 9.4. An SQL Table Is Not Automatically a Set in the Relational Algebra Sense

SQL allows two identical rows if no appropriate key/unique constraint exists. A statement `SELECT ma_sv FROM dang_ky` can also return the same ID multiple times because a student has multiple courses.

In relational algebra:

\[
\pi_{\text{ma\_sv}}(\text{DANG\_KY})
\]

is a **set of student IDs**. To view that exact set in SQL, one usually writes:

```sql
SELECT DISTINCT ma_sv
FROM dang_ky;
```

`UNION`, `INTERSECT`, and `EXCEPT` deduplicate results by default, yet when combining other expressions (JOIN, COUNT, aggregations), distinguishing **sets** from **multisets** remains crucial.

## 10. `NULL`: An Important Difference When Comparing with SQL

In classical relational algebra, tuple sets are compared by domain values; SQL's `NULL` and three-valued logic **are not part of the pure set model**.

In SQL, `NULL = NULL` **does not return TRUE**; it returns `UNKNOWN`. However, for deduplicating set operations such as `UNION`, `INTERSECT`, and `EXCEPT`, PostgreSQL treats `NULL` values in corresponding positions as **indistinguishable** when determining duplicate or common rows.

PostgreSQL example:

```sql
-- Observing intersection with NULL (only one NULL row after deduplication).
SELECT x
FROM (VALUES (NULL::integer), (1)) AS r(x)
INTERSECT
SELECT x
FROM (VALUES (NULL::integer), (2)) AS s(x);
-- Result: one row with x = NULL.
```

And:

```sql
SELECT x
FROM (VALUES (NULL::integer), (1)) AS r(x)
EXCEPT
SELECT x
FROM (VALUES (NULL::integer), (2)) AS s(x);
-- Result: one row with x = 1.
```

Do not assume `NULL` can **never intersect** simply because the expression `NULL = NULL` is not true in the TRUE sense.

### 10.1. Why Can `NOT IN` Differ from `EXCEPT`?

`NOT IN` is affected by `NULL` and three-valued logic in SQL. If the list/subquery contains `NULL`, many `x NOT IN (...)` checks can yield `UNKNOWN` instead of `TRUE`, causing rows to be filtered out unexpectedly.

Example:

```sql
SELECT 1 AS x
WHERE 1 NOT IN (SELECT y FROM (VALUES (2), (NULL)) AS s(y));
-- Returns no rows because the condition evaluates to UNKNOWN.
```

Whereas:

```sql
SELECT 1 AS x
EXCEPT
SELECT y FROM (VALUES (2), (NULL)) AS s(y);
-- Returns 1.
```

To express set difference using `NOT EXISTS`, one must define **how columns are compared**. With a `NOT NULL` key:

```sql
SELECT DISTINCT a.ma_sv
FROM dang_ky AS a
WHERE a.ma_hp = 'DB101'
  AND a.hoc_ky = '2026-1'
  AND NOT EXISTS (
      SELECT 1
      FROM dang_ky AS b
      WHERE b.ma_sv = a.ma_sv
        AND b.ma_hp = 'NET102'
        AND b.hoc_ky = '2026-1'
  );
```

This query returns `SV02` and is equivalent to `A − B` in the sample dataset thanks to `ma_sv` being non-`NULL` and consistent filter scope. If comparing nullable columns and wanting to emulate set-operation deduplication semantics, use an appropriate `NULL`-aware comparison such as `IS NOT DISTINCT FROM` in PostgreSQL, and verify all involved columns.

## 11. Algebraic Properties to Remember

When `R` and `S` are **two schema-compatible relations**, the following properties hold under **set semantics**:

| Property | Expression | Explanation |
| --- | --- | --- |
| Commutativity of union | \(R\cup S=S\cup R\) | Swapping two inputs does not change the result set. |
| Commutativity of intersection | \(R\cap S=S\cap R\) | Common tuples do not depend on source order. |
| Non-commutativity of difference | \(R-S\ne S-R\) in many cases | Difference returns tuples belonging only to the left side. |
| Idempotence of union | \(R\cup R=R\) | Unioning a set with itself creates no duplicate copies. |
| Idempotence of intersection | \(R\cap R=R\) | Every tuple of R is shared with R. |
| Difference with self | \(R-R=\varnothing\) | No tuples remain. |
| Union with empty set | \(R\cup\varnothing=R\) | Adds no tuples. |
| Intersection with empty set | \(R\cap\varnothing=\varnothing\) | No common tuples. |
| Difference with empty set | \(R-\varnothing=R\) | Removes no tuples. |
| Intersection from difference | \(R\cap S=R-(R-S)\) | Take R and remove elements of R not in S. |
| Difference via intersection | \(R-S=R-(R\cap S)\) | Remove common elements from R. |

These properties are useful for **transforming query expressions** and self-checking results.

### 11.1. Example: Expressing Intersection Using Difference Alone

\[
A\cap B=A-(A-B).
\]

In the example:

```text
A       = {SV01, SV02, SV04}
A - B   = {SV02}
A-(A-B) = {SV01, SV04} = A ∩ B
```

This is an identity **on sets**. If using `ALL` variants with multiplicities, transformations must be re-evaluated under **multiset semantics** rather than swapping keywords and assuming all set rules hold.

### 11.2. How Do Union, Intersection, and Difference Relate to a Universe Set?

If `R` and `S` are both subsets of a defined universe set `U`, the complement of `R` in `U` is `U − R`. Then De Morgan's laws can be applied:

\[
U-(R\cup S)=(U-R)\cap(U-S),
\]

\[
U-(R\cap S)=(U-R)\cup(U-S).
\]

**Scope warning:** `U` must be a **schema-compatible relation** with clear business meaning, such as all active student IDs. There is no default "set of all tuples across all tables" in a database.

## 12. Combining Multiple Operations: Evaluation Order Must Be Specified

The expression:

\[
(A\cup B)-C
\]

means **in A or B, but not in C**.

Whereas:

\[
A\cup(B-C)
\]

means **in A, or in B without being in C**. These two expressions **can differ** if A contains tuples also in C.

Example:

```text
A = {1, 2}
B = {2, 3}
C = {1}

(A ∪ B) − C = {2, 3}
A ∪ (B − C) = {1, 2, 3}
```

**In PostgreSQL**, `INTERSECT` has higher precedence than `UNION` and `EXCEPT`; `UNION` and `EXCEPT` are evaluated left-to-right at the same precedence level. Other DBMSs may have differences or syntactic restrictions.

To ensure correct meaning and readability, use **parentheses** when combining multiple operators. Example:

```sql
-- PostgreSQL: combining three sets defined in CTEs.
WITH
a(x) AS (VALUES (1), (2)),
b(x) AS (VALUES (2), (3)),
c(x) AS (VALUES (1))
SELECT x
FROM (
    (SELECT x FROM a
     UNION
     SELECT x FROM b)
    EXCEPT
    SELECT x FROM c
) AS ket_qua
ORDER BY x;
-- Result: 2, 3.
```

Do not arbitrarily place `ORDER BY` inside individual branches when what matters is the **final result set**. For queries combining set operations, a single final `ORDER BY` is usually sufficient to control display order.

## 13. Common Misconceptions

**Misconception 1 — "Any two tables can be unioned."**  
No. Relations need the same number of attributes, compatible corresponding domains/types, and attributes aligned in meaning. Many examples require `π` or `ρ` first.

**Misconception 2 — "Having the same two columns is enough; position doesn't matter."**  
Not in SQL. `UNION`, `INTERSECT`, and `EXCEPT` match columns **by position** in the two `SELECT` lists, not automatically by name.

**Misconception 3 — "Use `SELECT *` for convenience."**  
Not recommended when combining sources. Schema changes or column order changes can break the set operation or compare the wrong data. List columns explicitly.

**Misconception 4 — "`UNION` means either A or B, but not both."**  
No. Union is **inclusive OR**, so common tuples still appear, just **once** in the set result.

**Misconception 5 — "`A − B` is the same as `B − A`."**  
No. Difference is directional; re-read which side is the set being filtered down and which side is the subtracting set.

**Misconception 6 — "`UNION ALL` is always equivalent to relational algebra union."**  
No. `UNION ALL` retains duplicate copies, whereas pure relational union does not.

**Misconception 7 — "A student appearing in both tables means the entire tuple is identical."**  
Not when relations have multiple attributes: `(SV02, 2026-1)` differs from `(SV02, 2026-2)`.

**Misconception 8 — "`NOT IN` with `NULL` is always safe to replace `EXCEPT`."**  
No. `NOT IN` can filter incorrectly due to `UNKNOWN`. For key-set reconciliation, `EXCEPT` or properly written `NOT EXISTS` is usually clearer.

**Misconception 9 — "`INTERSECT` is like JOIN in every case."**  
No. JOIN combines attributes/rows based on a condition and can produce multiple results; INTERSECT returns **identical complete tuples** shared by two same-structured relations.

**Misconception 10 — "Set operation results have a natural order."**  
No. Use a final `ORDER BY` if a stable presentation order is needed.

## 14. Self-Check Exercises

### Question 1 — Compute the Three Operations by Hand

Given:

```text
R(ma_hv) = {H01, H02, H04, H05}
S(ma_hv) = {H02, H03, H05}
```

Compute `R ∪ S`, `R ∩ S`, `R − S`, `S − R`.

*Suggested answer:*

```text
R ∪ S = {H01, H02, H03, H04, H05}
R ∩ S = {H02, H05}
R − S = {H01, H04}
S − R = {H03}
```

### Question 2 — Schema Check

Can `R(ma_sv, hoc_ky) UNION S(ma_sv)` be used directly? If only the set of student IDs is desired, what should be done?

*Suggested answer:* No, because the number of attributes differs. Use projection `π_ma_sv(R)` to obtain a single-column structure, then union with `S` if student ID domains are compatible.

### Question 3 — Rename

`DANG_KY_MOI(ma_hoc_vien)` and `DANG_KY_CU(ma_sv)` both contain the **same student identifier system**. Write the relational algebra idea to find students present in both sources.

*Suggested answer:* Rename `ma_hoc_vien` to `ma_sv` in the new source and then take the **intersection** with the old source, for example:

\[
\rho_{\text{ma\_sv}\leftarrow\text{ma\_hoc\_vien}}
(\text{DANG\_KY\_MOI})
\cap \text{DANG\_KY\_CU}.
\]

### Question 4 — Two-Column Difference

Suppose:

```text
R(ma_sv, hoc_ky) = {(SV01, 2026-1), (SV01, 2026-2)}
S(ma_sv, hoc_ky) = {(SV01, 2026-2)}
```

What is the result of `R − S`?

*Suggested answer:* Only `(SV01, 2026-1)`. Two tuples with the same student ID yet different semesters are still distinct tuples.

### Question 5 — Duplicates

SQL inputs have `R=[A,A,B]` and `S=[A,B,B]`. Compute:

- `R UNION S`.
- `R UNION ALL S`.
- `R INTERSECT ALL S`.
- `R EXCEPT ALL S`.

*Suggested answer:*

```text
UNION:          A, B
UNION ALL:      A×3, B×3
INTERSECT ALL:  A×1, B×1
EXCEPT ALL:     A×1
```

### Question 6 — Question About `NULL`

In PostgreSQL, both inputs to `INTERSECT` contain a row with `NULL` in the same column. Can that row appear in the result?

*Suggested answer:* Yes. When comparing tuples for set operations, PostgreSQL treats corresponding `NULL` values as indistinguishable to identify common rows, even though `NULL = NULL` does not return `TRUE` in ordinary conditional expressions.

### Question 7 — Choosing the Right Operation

A sales system has two single-column relations sharing the product ID domain:

```text
SP_CO_TON(ma_sp)
SP_DANG_BAN(ma_sp)
```

Choose the operation for three questions:

1. Products in stock **and** currently on sale.
2. Products on sale **but** not in the in-stock set.
3. Products appearing in **at least one** set.

*Suggested answer:* **Intersection**, **`SP_DANG_BAN − SP_CO_TON`**, and **union**, respectively.

### Question 8 — Practice Query

Based on the `dang_ky` table in Section 8, write SQL to find students taking `NET102` but **not** taking `DB101` in semester 2026-1.

*Suggested answer:*

```sql
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
EXCEPT
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1';
-- Result: SV03.
```

### Question 9 — Why Can Projecting First Change the Meaning?

With relations `R(ma_sv, hoc_ky)` and `S(ma_sv, hoc_ky)` from Section 7, why does:

\[
\pi_{\text{ma\_sv}}(R\cap S)
\]

differ from:

\[
\pi_{\text{ma\_sv}}(R)\cap
\pi_{\text{ma\_sv}}(S)?
\]

*Suggested answer:* Intersecting **before projecting** requires **both student ID and semester** to match; projecting first drops the matching-semester requirement and then finds common student IDs. For example, `SV02` belongs to the intersection after projection but not to the full intersection.

## Summary

In relational algebra, **union** \(R\cup S\) keeps tuples present in **at least one** input; **intersection** \(R\cap S\) keeps tuples present in **both**; **difference** \(R-S\) keeps tuples belonging to `R` **but not to `S`**. Difference is directional, whereas union and intersection are commutative.

All three operations require **two schema-compatible relations**: the same number of attributes, compatible corresponding value domains, and attribute names/meanings aligned according to the model used. Projection and rename help prepare two valid operands; in SQL one must pay special attention to **column order**.

In PostgreSQL, `UNION`, `INTERSECT`, and `EXCEPT` express set operations with default results having **no duplicate rows**. The `ALL` variants use **multiset** semantics, while `NULL`, `ORDER BY`, `JOIN`, and `NOT IN` have specific rules that must be understood when moving from theory to practical statements. Mastering these three operations helps write clear-intent queries and reliably reconcile key sets and combine data.
