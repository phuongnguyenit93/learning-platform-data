# Row Selection and Attribute Projection

A training system stores a list of students in a table containing **student ID**, **full name**, **city**, **age**, and **active status**. A manager asks two questions:

- "Find **active students**." This is a request to **filter rows** by a condition.
- "Tell me **which cities** the system has students in." This is a request to **retrieve one attribute** and, under set semantics, keep only distinct values.

In **relational algebra**, the two foundational operations corresponding to these are **selection (denoted σ)** and **projection (denoted π)**. Selection decides **which rows are kept**; projection decides **which attributes are present in the result**. Combining them allows expressing most basic query needs before translating to SQL.

This lesson belongs to the **Relational Algebra** chapter of the **DATABASE_FUNDAMENTALS** module. These concepts connect the relational model with `SELECT`, `WHERE`, `DISTINCT`, indexes, query optimization, keys, and duplicate-data semantics.

After this lesson, you can:

- State selection σ and projection π using **mathematical notation** along with their meaning on relations.
- Predict the **schema, row count, and values** after each operation.
- Distinguish projection under **set semantics** from SQL's default `SELECT` under **bag/multiset semantics**.
- Write equivalent SQL using `WHERE`, a column list, and `DISTINCT` when needed.
- Combine multiple selection–projection operations, determine valid orderings, and explain several equivalence transformations.
- Identify pitfalls related to `NULL`, duplicate data, keys, indexes, and result ordering.

## 1. Foundations Review: Relations, Tuples, and Attributes

In the relational model, a **relation** is a set of **tuples** sharing the same attribute structure. We typically present a relation as a table for readability:

- **Relation:** a set of tuples sharing the same schema, e.g., `Students`.
- **Tuple:** an element/row of a relation, e.g., the student with `student_id = 1`.
- **Attribute:** the named component of each tuple, e.g., `city`.
- **Schema:** the set of attributes together with value domains/constraints, e.g., `Students(student_id, full_name, city, age, is_active)`.
- **Cardinality:** the number of tuples in the relation, denoted \(|R|\).
- **Degree/arity:** the number of attributes in the relation.

In classical relational algebra:

1. A relation is a **set**: no two tuples are completely identical.
2. There is no **guaranteed row order**.
3. Basic algebra assumes values belong to well-defined domains; SQL's `NULL` and three-valued logic are extensions/implementation realities that must be handled separately.
4. Operators take relations as input and produce a **new relation** as output; thus **operations can be nested**.

An SQL table can allow duplicate rows if appropriate constraints are absent, and default `SELECT` usually preserves duplicate rows in the output. This is an important difference to keep in mind when translating algebraic notation into SQL statements.

## 2. Running Dataset

Consider the following `Students` relation:

| student_id | full_name | city | age | is_active |
| ---: | --- | --- | ---: | --- |
| 1 | An | Hà Nội | 20 | true |
| 2 | Bình | Đà Nẵng | 22 | true |
| 3 | Chi | Hà Nội | 20 | false |
| 4 | Dung | Huế | 25 | true |
| 5 | Hà | Hà Nội | 22 | true |
| 6 | Lan | Huế | 20 | false |

In this lesson, `student_id` is the **primary key**, so the six rows are six distinct tuples. `city` can repeat because multiple students live in the same city. Indeed, "repeating a value of one attribute" is **not** "duplicating an entire tuple".

To practice in PostgreSQL, create the table and load the data:

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    city VARCHAR(100) NOT NULL,
    age SMALLINT NOT NULL CHECK (age >= 0),
    is_active BOOLEAN NOT NULL
);

INSERT INTO students (student_id, full_name, city, age, is_active)
VALUES
    (1, 'An',   'Hà Nội', 20, TRUE),
    (2, 'Bình', 'Đà Nẵng', 22, TRUE),
    (3, 'Chi',  'Hà Nội', 20, FALSE),
    (4, 'Dung', 'Huế', 25, TRUE),
    (5, 'Hà',   'Hà Nội', 22, TRUE),
    (6, 'Lan',  'Huế', 20, FALSE);
```

The data intentionally includes multiple students with the same city, age, and status to clearly distinguish **row selection** from **attribute projection**.

The notations below use `R = Students` for brevity.

## 3. Selection σ: Keeping Tuples That Satisfy a Condition

Selection is denoted:

\[
\sigma_{p}(R)
\]

Where:

- \(R\) is the input relation.
- \(p\) is the **predicate/filter condition** that can be evaluated on each tuple.
- The result consists of **those tuples of \(R\) for which \(p\) is true**.

Set-builder definition:

\[
\sigma_{p}(R)=\{\,t\in R\mid p(t)=\mathrm{true}\,\}.
\]

Selection **does not automatically drop columns**: output tuples retain all attributes just like the input relation.

### Example A — Active Students

```text
σ_{is_active = true}(Students)
```

Result:

| student_id | full_name | city | age | is_active |
| ---: | --- | --- | ---: | --- |
| 1 | An | Hà Nội | 20 | true |
| 2 | Bình | Đà Nẵng | 22 | true |
| 4 | Dung | Huế | 25 | true |
| 5 | Hà | Hà Nội | 22 | true |

From 6 tuples, **4 tuples** remain, while the schema **still consists of five attributes**.

Corresponding SQL:

```sql
SELECT student_id, full_name, city, age, is_active
FROM students
WHERE is_active = TRUE;
```

In PostgreSQL one can write `WHERE is_active` because the column is of type `BOOLEAN`. To make this lesson easy to compare with algebraic notation, we write the condition `is_active = TRUE` explicitly.

### Example B — Students Living in Hà Nội

```text
σ_{city = 'Hà Nội'}(Students)
```

The result includes students **An (1)**, **Chi (3)**, and **Hà (5)**. The schema remains `(student_id, full_name, city, age, is_active)`.

```sql
SELECT student_id, full_name, city, age, is_active
FROM students
WHERE city = 'Hà Nội';
```

The condition `city = 'Hà Nội'` only determines **whether to keep a row**; it does not make `city` disappear from the result.

## 4. Condition Expressions in Selection

The predicate \(p\) can be a comparison or a combination of multiple conditions.

| Algebraic Symbol | Example | Meaning |
| --- | --- | --- |
| `=` | `city = 'Huế'` | Equal to the given value. |
| `≠` | `city ≠ 'Huế'` | Not equal to the given value. |
| `<`, `≤` | `age ≤ 20` | Less than / not greater than. |
| `>`, `≥` | `age ≥ 21` | Greater than / not less than. |
| `∧` | `is_active = true ∧ age ≥ 21` | Both conditions **simultaneously true**. |
| `∨` | `city = 'Huế' ∨ city = 'Đà Nẵng'` | At least one condition is true. |
| `¬` | `¬(is_active = true)` | Negation of the condition. |

In SQL, these symbols are typically written using `<>`, `<=`, `>=`, `AND`, `OR`, and `NOT`.

### Example C — Active and Aged 21 or Older

```text
σ_{is_active = true ∧ age ≥ 21}(Students)
```

The result includes **Bình (22)**, **Dung (25)**, and **Hà (22)**:

```sql
SELECT student_id, full_name, city, age, is_active
FROM students
WHERE is_active = TRUE AND age >= 21;
```

Filtering for "active **or** in Huế" is different:

```sql
SELECT student_id, full_name, city, age, is_active
FROM students
WHERE is_active = TRUE OR city = 'Huế';
```

The result includes **An, Bình, Dung, Hà, Lan** (5 rows): Lan is inactive but in Huế.

### Using Parentheses to Preserve Intended Meaning

```sql
-- Active and (in Hà Nội or Huế).
WHERE is_active = TRUE
  AND (city = 'Hà Nội' OR city = 'Huế')
```

Unlike:

```sql
-- (Active and in Hà Nội) or in Huế.
WHERE is_active = TRUE
  AND city = 'Hà Nội'
  OR city = 'Huế'
```

In SQL, `AND` generally has higher precedence than `OR`, but **parentheses** should be used rather than relying on readers remembering the rule. The latter includes **Lan in Huế, inactive**, whereas the former excludes Lan.

## 5. Properties of Selection: Preserves Schema, Filters Rows Only

For a relation \(R\) and a condition \(p\) on the attributes of \(R\):

\[
\operatorname{schema}(\sigma_p(R))=\operatorname{schema}(R)
\]

and:

\[
0\le|\sigma_p(R)|\le|R|.
\]

Explanation:

- **Unchanged degree:** if the relation has 5 attributes, the result after selection still has 5.
- **Tuple count does not increase:** only keeps or drops existing tuples.
- **Creates no new values:** selection does not compute an additional new column.
- **Does not modify source data:** this is a query operation, not a `DELETE` or `UPDATE` statement.
- **Guarantees no order:** the result is a relation; SQL also does not automatically guarantee order without `ORDER BY`.

A condition that is always true returns the entire relation. A condition satisfied by no tuples returns an **empty relation that still retains the input schema**.

Example:

```sql
SELECT *
FROM students
WHERE age > 100;
```

No student in the sample data satisfies the condition, so the result has **0 rows**, yet the column structure of the result still exists.

## 6. Projection π: Extracting a Set of Attributes

Projection is denoted:

\[
\pi_{A_1,A_2,\ldots,A_k}(R).
\]

Where \(A_1,\ldots,A_k\) are **the attributes to keep** from relation \(R\).

In relational algebra under set semantics, the definition can be written as:

\[
\pi_A(R)=\{\,t[A]\mid t\in R\,\},
\]

where \(t[A]\) is the tuple obtained by keeping only attributes belonging to set \(A\).

**Key point:** after dropping some attributes, tuples that used to be different may become **identical**. Because the result of relational algebra is a **set**, completely identical tuples in projection appear **only once**.

### Example D — Cities with Students

```text
π_{city}(Students)
```

In the source table, `city` has the values:

```text
Hà Nội
Đà Nẵng
Hà Nội
Huế
Hà Nội
Huế
```

The result of set-based projection has only:

| city |
| --- |
| Hà Nội |
| Đà Nẵng |
| Huế |

The resulting tuple count is **3**, not 6.

SQL closely expressing set semantics:

```sql
SELECT DISTINCT city
FROM students;
```

If `DISTINCT` is omitted:

```sql
SELECT city
FROM students;
```

Default SQL returns **6 rows** (unless another query construct changes the row count), including repeated city values. This is a particularly important distinction between **classical π** and SQL's default `SELECT`.

## 7. Multi-Attribute Projection: Duplicates Are Checked Across the Whole Column Tuple

Consider:

```text
π_{city, is_active}(Students)
```

Each result tuple has **two** attributes. From the six source rows:

```text
(Hà Nội, true)    -- An
(Đà Nẵng, true)   -- Bình
(Hà Nội, false)   -- Chi
(Huế, true)       -- Dung
(Hà Nội, true)    -- Hà
(Huế, false)      -- Lan
```

Both An's and Hà's tuples become `(Hà Nội, true)`, so only **one** copy of that tuple is kept.

The result has **5 tuples**:

| city | is_active |
| --- | --- |
| Hà Nội | true |
| Đà Nẵng | true |
| Hà Nội | false |
| Huế | true |
| Huế | false |

SQL:

```sql
SELECT DISTINCT city, is_active
FROM students;
```

**`DISTINCT` applies across the entire set of selected columns**, not "each column must have individually unique values".

For example, there are two tuples `(Hà Nội, true)` and `(Hà Nội, false)`: although they share `city`, they are **not duplicates** because `is_active` differs.

### What If the Primary Key Is Also Projected?

```text
π_{student_id, city}(Students)
```

The result still has **6 tuples**, because `student_id` distinguishes each student.

This does not mean projection always preserves row count. **Whether a row-distinguishing key is kept** is the crucial factor determining whether tuples can become duplicates after projection.

## 8. Properties of Projection: Changes Schema, May Reduce Tuple Count

For a valid attribute set \(A\) of \(R\):

\[
\operatorname{schema}(\pi_A(R))=A
\]

and:

\[
0\le|\pi_A(R)|\le|R|.
\]

Under the set model, projection can reduce the tuple count due to **deduplication after dropping attributes**.

| Operation | Result Attributes | Tuple Count on Sample Data |
| --- | --- | ---: |
| `Students` | `student_id, full_name, city, age, is_active` | 6 |
| `π_city(Students)` | `city` | 3 |
| `π_city,is_active(Students)` | `city, is_active` | 5 |
| `π_student_id,city(Students)` | `student_id, city` | 6 |
| `π_is_active(Students)` | `is_active` | 2 |

To perform projection under set semantics, SQL usually requires `SELECT DISTINCT ...`.

**Important:** A relation has no column order in the sense of a mandatory display list like an SQL interface; π notation specifies **which attributes are in the result schema**. When writing SQL, however, the order of columns in the `SELECT` list determines the display order of columns in the tabular result returned by the driver. This is a difference between the mathematical model and accessing data via SQL.

## 9. Quick Comparison Between Selection and Projection

| Criterion | Selection σ | Projection π |
| --- | --- | --- |
| Purpose | Filters **rows**. | Retrieves **attributes/columns**. |
| Notation | `σ_p(R)` | `π_A(R)` |
| Based on | True/false predicate on each tuple. | List of attributes to retain. |
| Result schema | **Preserves** the input schema. | Consists only of projected attributes. |
| Tuple count | No greater than input tuple count. | No greater than input tuple count under set semantics. |
| Deduplication? | Introduces no separate deduplication mechanism. | Tuples becoming identical after dropping attributes **are removed** in classical relational algebra. |
| Rough SQL equivalent | `WHERE` | Column list in `SELECT`, adding `DISTINCT` when exact set semantics are needed. |

This can be remembered visually:

```text
Input relation R:    6 rows × 5 attributes

σ_(is_active = true):
  ↓ Reduces rows
  4 rows × 5 attributes

π_(city):
  → Reduces attributes
  3 rows × 1 attribute (under set semantics)
```

Both operations produce a new relation, so they can be **combined** to answer more complex questions.

## 10. Combining Operations: Select Rows Then Project Attributes

Request: **"List the cities that have active students."**

We need to:

1. Keep active students using selection.
2. Keep the city attribute using projection.
3. Eliminate duplicate cities under set semantics.

Expression:

\[
\pi_{\mathrm{city}}\bigl(\sigma_{\mathrm{is\_active=true}}(\mathrm{Students})\bigr).
\]

Read **from the inside out**:

```text
Students
  ↓ σ_(is_active = true)
  {An, Bình, Dung, Hà}
  ↓ π_(city)
  {Hà Nội, Đà Nẵng, Huế}
```

SQL:

```sql
SELECT DISTINCT city
FROM students
WHERE is_active = TRUE;
```

With the sample data, the intermediate row count after selection is **4**, and the projection result is **3** cities.

### Example E — Names of Active Students in Hà Nội

```text
π_{full_name}(
    σ_{city = 'Hà Nội' ∧ is_active = true}(Students)
)
```

The set result is:

| full_name |
| --- |
| An |
| Hà |

SQL:

```sql
SELECT DISTINCT full_name
FROM students
WHERE city = 'Hà Nội'
  AND is_active = TRUE;
```

If **identifying individual students** is needed, `student_id` should also be projected:

```sql
SELECT student_id, full_name
FROM students
WHERE city = 'Hà Nội'
  AND is_active = TRUE;
```

This avoids conflating two people with the **same name** into one entity if the result only kept names. One must decide whether the output is meant to **list distinct names** or **list each actual person**.

## 11. Operation Order Can Make an Expression Invalid

Suppose we want to find students with `age >= 21` while displaying only `full_name`.

Correct way:

```text
π_{full_name}(σ_{age ≥ 21}(Students))
```

Selection needs the `age` attribute to check the condition, and only afterward do we project `full_name`.

If the order is reversed:

```text
σ_{age ≥ 21}(π_{full_name}(Students))
```

it is **invalid**: the intermediate result of `π_full_name` **no longer has the `age` attribute**, so the outer selection cannot evaluate the condition.

In SQL, we can write:

```sql
SELECT full_name
FROM students
WHERE age >= 21;
```

This SQL is valid because the `WHERE` condition is evaluated on the input data before determining the output column list in `SELECT` according to query semantics. Do not interpret the syntax `SELECT full_name FROM ... WHERE age ...` as "SQL deletes all other columns first and then runs `WHERE`".

### What Does Selecting Then Projecting Produce?

With the sample data:

```text
σ_{age ≥ 21}(Students)  → Bình (22), Dung (25), Hà (22)
π_{full_name}(...)      → {Bình, Dung, Hà}
```

Set-based SQL:

```sql
SELECT DISTINCT full_name
FROM students
WHERE age >= 21;
```

Takeaway: **a selection must have available all attributes referenced in its predicate** at the moment it is applied.

## 12. Equivalence Transformations for Selection

In classical relational algebra, many operations can be **rewritten** without changing the result. These transformations help explain the ideas behind query optimization.

### 12.1. Splitting an AND Condition into Two Consecutive Selections

\[
\sigma_{p\land q}(R)
=
\sigma_p\bigl(\sigma_q(R)\bigr).
\]

Example:

```text
σ_{city = 'Hà Nội' ∧ is_active = true}(Students)

=

σ_{city = 'Hà Nội'}(
    σ_{is_active = true}(Students)
)
```

Both receive students **An** and **Hà**, along with all attributes.

### 12.2. Two Selections Can Commute in Set Algebra

\[
\sigma_p(\sigma_q(R))
=
\sigma_q(\sigma_p(R)).
\]

For example, filtering `age >= 21` first and then filtering `city = 'Hà Nội'` gives the same result set as doing it in the reverse order: **Hà (5)**.

In SQL, the optimizer may reorder how predicates are executed, but **one should not rely on the written order of `WHERE` conditions to guarantee evaluation order for expressions with errors or side effects**. For safe operations like column comparisons, the two formulations are usually equivalent in resulting values.

### 12.3. Collapsing Nested Projections

If \(A\subseteq B\subseteq \operatorname{schema}(R)\):

\[
\pi_A(\pi_B(R))=\pi_A(R).
\]

Example:

```text
π_{city}(
    π_{student_id, city, age}(Students)
)

=

π_{city}(Students)
```

The result is the set `{Hà Nội, Đà Nẵng, Huế}`. The outer projection needs only `city`, so intermediately projecting `student_id` and `age` as well does not change the final result.

**Limitation:** if the intermediate projection **does not keep** an attribute needed by the outer projection, the expression is invalid. For example, `π_age(π_city(Students))` makes no sense because `age` has already been dropped.

## 13. When Can Selection and Projection Be Swapped?

A useful transformation is pushing selection past projection. However, a very clear condition is required:

> **All attributes used in the selection predicate must still be present after the projection.**

If \(p\) uses only attributes in \(A\):

\[
\sigma_p(\pi_A(R))
=
\pi_A(\sigma_p(R)).
\]

Example:

```text
σ_{city = 'Hà Nội'}(
    π_{city, age}(Students)
)

=

π_{city, age}(
    σ_{city = 'Hà Nội'}(Students)
)
```

Both return the set:

```text
(Hà Nội, 20)
(Hà Nội, 22)
```

Since both An and Chi have `(Hà Nội, 20)`, projection under set semantics keeps only one copy of this tuple.

### Counterexample: Condition Using a Dropped Column

```text
σ_{is_active = true}(π_{city}(Students))
```

**Invalid** because `is_active` is not in the result of `π_city`.

Valid expression:

```text
π_{city}(σ_{is_active = true}(Students))
```

However, it **cannot** simply be rewritten as "project `city` first and then select" when the selection still needs `is_active`.

This is one reason the query optimizer must understand **which attributes are needed** before deciding to discard columns at an execution stage.

## 14. Default SQL `SELECT` Is Not Completely Identical to Classical π

The most important difference when applying relational algebra to SQL is **set semantics versus multiset (bag) semantics**.

### 14.1. Mathematical Relations Have No Duplicate Tuples

Classical projection:

```text
π_{city}(Students)
```

returns three distinct cities.

### 14.2. SQL Usually Retains Duplicate Rows

```sql
SELECT city
FROM students;
```

returns six rows, because `SELECT` defaults to semantics similar to **`ALL`**: it can retain multiple identical rows after selecting fewer columns.

In SQL, the explicit form is written as:

```sql
SELECT ALL city
FROM students;
```

In most cases, the result is equivalent to `SELECT city ...` when `DISTINCT` is absent.

### 14.3. `DISTINCT` Roughly Corresponds to Set-Based Projection

```sql
SELECT DISTINCT city
FROM students;
```

returns one row per distinct city value. With multiple columns:

```sql
SELECT DISTINCT city, is_active
FROM students;
```

`DISTINCT` compares the **entire result column tuple**, not just the first column.

**Pitfall to avoid:** `SELECT DISTINCT city, is_active` does not mean "keep only one row per city". It keeps one row for **each distinct pair** `(city, is_active)`.

### 14.4. Why Does SQL Need to Keep Duplicates?

Many business queries need to know **occurrence counts**, not just the set of distinct values. For example, to list the city of **each student** for frequency statistics, the six rows in `SELECT city` are still meaningful. SQL chooses multiset semantics by default to support such needs; when a set of distinct values is needed, use `DISTINCT` deliberately.

## 15. `NULL` and Three-Valued Logic: Limits of the Correspondence

Classical relational algebra does not rely on a missing-data marker like `NULL` in real-world SQL. SQL has three common logical outcomes when comparing:

- **`TRUE`**
- **`FALSE`**
- **`UNKNOWN`**, such as normal comparisons against `NULL`.

`WHERE` keeps only rows where the condition evaluates to **`TRUE`**. Rows where the condition is `FALSE` or `UNKNOWN` are discarded.

PostgreSQL example with a separate illustrative dataset:

```sql
WITH contacts(contact_id, city) AS (
    VALUES
        (1, 'Hà Nội'::TEXT),
        (2, NULL::TEXT),
        (3, 'Huế'::TEXT)
)
SELECT contact_id, city
FROM contacts
WHERE city <> 'Hà Nội';
```

The result has **only contact 3** in Huế. Contact 2 with `city IS NULL` is not kept, because `NULL <> 'Hà Nội'` evaluates to `UNKNOWN` rather than `TRUE`.

If the business requirement wants **unknown** values included as well:

```sql
WITH contacts(contact_id, city) AS (
    VALUES
        (1, 'Hà Nội'::TEXT),
        (2, NULL::TEXT),
        (3, 'Huế'::TEXT)
)
SELECT contact_id, city
FROM contacts
WHERE city <> 'Hà Nội'
   OR city IS NULL;
```

The result includes contacts **2** and **3**.

### Do Not Use `= NULL` to Find Missing Data

```sql
-- Does not find missing values as intended:
WHERE city = NULL

-- Correct:
WHERE city IS NULL
```

### `DISTINCT` and `NULL`

SQL's `SELECT DISTINCT city` typically groups multiple `NULL` rows into **a single `NULL` result group**, even though in ordinary comparison conditions `NULL = NULL` does not yield `TRUE`.

This is a specific rule of SQL deduplication and grouping, and cannot be deduced directly from the two-valued logic of classical relational algebra. When designing real-world queries, one must clearly distinguish:

1. **Filtering by condition:** `WHERE` and three-valued logic.
2. **Removing duplicate rows:** `DISTINCT` and tuple comparison rules.
3. **What missing values mean:** business decisions about unknown, not applicable, or uncollected data.

## 16. Bringing Selection into Multi-Table Scenarios

In practice, a question may use an intermediate relation produced by a **join**, and then continue with selection and projection. This lesson only introduces their combination and does not replace the dedicated lesson on joins.

Suppose an enrollments table is created after `students` already exists:

```sql
CREATE TABLE enrollments (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    course_code VARCHAR(12) NOT NULL,
    PRIMARY KEY (student_id, course_code)
);

INSERT INTO enrollments (student_id, course_code)
VALUES
    (1, 'SQL101'),
    (1, 'DB201'),
    (2, 'SQL101'),
    (4, 'SQL101'),
    (5, 'DB201');
```

Question: **"Which students in Hà Nội have enrolled in at least one course?"**

One way to express this in relational algebra (attributes with identical names are qualified by their source relation):

```text
π_{Students.student_id, Students.full_name}(
    σ_{Students.city = 'Hà Nội'}(
        Students ⋈_{Students.student_id = Enrollments.student_id} Enrollments
    )
)
```

Result under set semantics: **(1, An)** and **(5, Hà)**.

SQL:

```sql
SELECT DISTINCT s.student_id, s.full_name
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
WHERE s.city = 'Hà Nội';
```

Because student An has **two enrollments**, the result after `JOIN` contains **two rows** carrying An's information. Set-based projection or `DISTINCT` removes duplicates so **each student is listed once**.

If we only need to ask **"which students have at least one enrollment?"**, `EXISTS` can be used to express the existence condition without generating duplicate rows from the join:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE s.city = 'Hà Nội'
  AND EXISTS (
      SELECT 1
      FROM enrollments AS e
      WHERE e.student_id = s.student_id
  );
```

Both queries return An and Hà on the sample data. `EXISTS` is not pure σ/π notation, but an SQL expression suited to **existence-filtering intent**.

## 17. Pushing Selection Down and Reducing Columns: Query Optimization Intuition

Because selection can reduce row count and projection can reduce attribute count, applying them **early when valid** can reduce intermediate data.

For example, with `Students` having one million rows and `Enrollments` having many millions of rows:

- If only students in Hà Nội are needed, `Students.city = 'Hà Nội'` can be filtered before joining.
- If only `student_id` and `full_name` are needed, attributes not required for the result or subsequent operations can be dropped from intermediate data.
- **However**, `student_id` must still be retained for the `JOIN` condition and `city` for the filter condition until the operations needing them are complete.

One view of this:

```mermaid
flowchart TD
    A["Students (many tuples, many attributes)"]
    B["Enrollments"]
    A --> C["σ: city = Hà Nội"]
    C --> D["Keep attributes needed for JOIN and result"]
    D --> E["JOIN on student_id"]
    B --> E
    E --> F["π: student_id, full_name"]
    F --> G["Set-based result"]
```

This is **algebraic intuition**, not a promise that the DBMS definitely executes steps strictly in the order drawn in the diagram. The optimizer can change physical order, combine operators, and choose other algorithms to reduce cost.

### Conditions Must Belong to the Right Table When Pushed Below a JOIN

For instance, `s.city = 'Hà Nội'` uses only a column from `Students`, so it can generally be applied to `Students` before an **inner join** without changing semantics.

However, a condition using `Enrollments.course_code` cannot be applied to `Students` alone because `Students` does not have that column.

With **outer joins**, transformations are no longer as simple as with inner joins due to unmatched rows and `NULL`s produced by the join. Do not arbitrarily push conditions across a `LEFT JOIN` without proving the result remains equivalent.

## 18. Indexes and Condition Selectivity

In a real DBMS, a `WHERE` selection can use an **index** to quickly locate matching rows, though this depends on the data and the optimizer.

Example:

```sql
CREATE INDEX idx_students_city
ON students(city);
```

The query:

```sql
SELECT student_id, full_name
FROM students
WHERE city = 'Hà Nội';
```

has the potential to leverage the index on `city` if the optimizer finds it beneficial. With a table of only six rows, a **full table scan** may be cheaper, so one should not assert with certainty that the index will be used.

**Selectivity** describes how strongly a condition eliminates rows. For example, in the sample data:

- `city = 'Hà Nội'` keeps 3/6 rows.
- `is_active = TRUE` keeps 4/6 rows.
- `age > 100` keeps 0/6 rows.

Depending on statistics and distribution, a condition keeping very few rows may make an index lookup attractive; however, selectivity **is not the sole factor** determining the execution plan.

### Avoid Transforming Columns Unnecessarily

For example:

```sql
WHERE city = 'Hà Nội'
```

is usually more favorable for a regular index on `city` than:

```sql
WHERE LOWER(city) = LOWER('Hà Nội')
```

because applying a function to the column may prevent a simple index on `city` from being used directly. If case-insensitive search is required, design **collation/data types/expression indexes** according to the DBMS and language rules.

**Indexes make selection faster in certain cases; they do not change the mathematical meaning of σ.**

## 19. SQL Clauses Often Confused with Selection or Projection

Not every statement containing the word `SELECT` is merely a simple projection.

| SQL | Meaning | Relation to Algebra |
| --- | --- | --- |
| `WHERE city = 'Huế'` | Filters tuples by condition. | Close to **σ**. |
| `SELECT DISTINCT city` | Gets the set of distinct cities. | Close to classical **π_city**. |
| `SELECT city` | Returns city values and keeps duplicates. | SQL **multiset** projection. |
| `SELECT COUNT(*)` | Counts the number of rows. | **Aggregation**, not classical π. |
| `GROUP BY city` | Forms groups by city for aggregation. | Extended algebra/grouping, not just π. |
| `ORDER BY city` | Specifies display order of SQL result. | Not a property of pure relations. |
| `LIMIT 10` | Takes at most ten rows via query mechanism. | Not classical σ/π; needs `ORDER BY` to define ten rows in an intentional order. |
| `SELECT age + 1 AS next_age` | Computes a derived value. | Extended projection/expression evaluation, not merely keeping an existing attribute. |
| `JOIN` | Combines relations by condition. | Different operator; can be combined with σ and π. |

### `ORDER BY` Is Not Selection or Projection by Itself

```sql
SELECT DISTINCT city
FROM students
ORDER BY city;
```

`DISTINCT` helps produce the set of distinct city values; `ORDER BY` serves **presentation order**. Without `ORDER BY`, do not rely on physical order or an order observed in a single run.

### `GROUP BY` Cannot Always Replace `DISTINCT`

```sql
SELECT city, COUNT(*) AS student_count
FROM students
GROUP BY city;
```

This query not only keeps distinct `city` values but also **counts the number of students in each city**. This is aggregation over groups, carrying additional meaning beyond π.

## 20. Duplicate Data in Results Does Not Prove Source Data Is Wrong

Suppose we write:

```sql
SELECT full_name
FROM students;
```

If two students share the name "An", SQL can return two rows of `An`. That may be **completely correct** if they are two different people.

Adding `DISTINCT`:

```sql
SELECT DISTINCT full_name
FROM students;
```

will keep the name "An" only once, but **does not mean** the system merged two people into one entity. This is a projection on names, not an identity deduplication process.

We need to distinguish:

1. **Actual duplicate records in source data:** possibly due to duplicate entry or missing business constraints.
2. **Two different entities sharing an attribute value:** e.g., two students having the same `city` or `full_name`.
3. **Duplicate rows after projecting fewer columns:** dropping the ID causes tuples to look identical.
4. **Rows multiplied when `JOIN`ing a 1–N relationship:** one student has two enrollments, so two rows appear in the join result.
5. **A result set required to be unique by a key:** in this case, the exact **key of the unit to be listed** must be identified.

`DISTINCT` is a tool for shaping set semantics on the **query result**. It **does not** replace `PRIMARY KEY`, `UNIQUE`, source data validation, or defining the report grain.

## 21. Typical Mistakes When Using σ and π

| Misconception | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| "σ takes a few columns." | σ filters **rows**, not attributes. | Use π to select columns. |
| "π takes rows meeting a condition." | π selects **attributes**, without evaluating a filter predicate. | Use σ before π when filtering is needed. |
| "`SELECT city` always equals `π_city`." | SQL keeps duplicates by default. | Use `SELECT DISTINCT city` when set semantics are required. |
| "`DISTINCT city, age` guarantees one row per city." | `DISTINCT` checks `(city, age)` pairs. | Identify the combination of columns that must be unique; consider grouping/aggregation if one row per city is wanted. |
| "You can project away `age` and still filter `age >= 21`." | The predicate no longer has the column to read. | Select first, or keep `age` until filtering finishes. |
| "If an index exists, every `WHERE` uses the index." | The optimizer considers cost, statistics, and data size. | Inspect the execution plan, index, and selectivity. |
| "`WHERE city <> 'Hà Nội'` includes `NULL`." | Comparing with `NULL` yields `UNKNOWN`. | If missing values are needed, add `OR city IS NULL`. |
| "Without `ORDER BY`, rows preserve insertion order." | Relations and SQL do not guarantee default order. | Use `ORDER BY` on an appropriate distinguishing attribute/column. |
| "`DISTINCT` fixes duplicate data bugs in the table." | It only affects the **current query result**. | Design keys/constraints and address the root cause of duplicates. |
| "A projection never changes row count." | Dropping attributes can make tuples identical, which are then removed in set algebra. | Count the **distinct tuples** on the projected attribute set. |
| "Pushing any condition across any `JOIN` is safe." | With outer joins and `NULL`, transformations can change results. | Prove equivalence for the join type and predicate before rewriting. |
| "Selection/projection must always execute in the written SQL order." | The optimizer may choose another equivalent plan. | Distinguish query semantics from physical execution order. |

## 22. Workflow for Translating a Request into Algebra and SQL

A seven-step workflow can be applied:

1. **Identify the source relation:** e.g., `Students`.
2. **Write the question in business terms:** "cities of students aged 21 or older".
3. **Find the selection predicate:** `age >= 21`.
4. **Find the output attribute set:** only `city`.
5. **Build the algebra from the inside out:** `π_city(σ_age≥21(Students))`.
6. **Translate to SQL, deciding duplicate requirements:** `SELECT DISTINCT city FROM students WHERE age >= 21`.
7. **Test on small data:** verify filtered rows, column set, tuple count, and `NULL`/duplicate semantics.

Example:

```text
Request:
  "Which cities have active students aged 21 or older?"

Relation:
  Students

Predicate:
  is_active = true ∧ age ≥ 21

Result attribute:
  city

Algebra:
  π_{city}(σ_{is_active = true ∧ age ≥ 21}(Students))
```

SQL:

```sql
SELECT DISTINCT city
FROM students
WHERE is_active = TRUE
  AND age >= 21;
```

With the sample data, intermediate tuples include Bình (Đà Nẵng), Dung (Huế), Hà (Hà Nội); the result is **three cities: Đà Nẵng, Huế, Hà Nội**.

### Self-Assessment Checklist

- [ ] Does the σ predicate use **only attributes that exist** at the time of filtering?
- [ ] Does π keep **enough attributes** to answer the question accurately?
- [ ] Have you determined whether the output is a **set of distinct values** or a **list of individual records/occurrences**?
- [ ] If there is an ID, have you decided clearly whether the ID must be kept to distinguish entities?
- [ ] In SQL, did you use `DISTINCT` if duplicate tuples must be eliminated under set semantics?
- [ ] Did you consider `NULL`, collation, and DBMS comparison semantics where needed?
- [ ] Did you avoid relying on implicit order and add `ORDER BY` if the user needs an ordering?
- [ ] If `JOIN` is present, did you check multiplicity and why rows repeat?
- [ ] When optimizing, did you reorder operations only when **equivalence is justified**?

## 23. Self-Check Exercises

Use the six-student `Students` table from Section 2. In your answers, treat projection π under **set semantics**.

### Exercise 1 — Single Selection

Compute:

```text
σ_{city = 'Huế'}(Students)
```

**Answer:** **2 tuples**, students **Dung (4)** and **Lan (6)**, keeping all five attributes.

### Exercise 2 — Single-Attribute Projection

Compute:

```text
π_{age}(Students)
```

**Answer:** Set `{20, 22, 25}`, having **3 tuples** even though the source table has 6 rows.

### Exercise 3 — Two-Attribute Projection

Compute the tuple count of:

```text
π_{city, is_active}(Students)
```

**Answer:** **5 tuples**. Both An and Hà have the same pair `(Hà Nội, true)`; this pair appears only once after projection.

### Exercise 4 — Selection and Projection

Write algebra and SQL to retrieve the names of active students in Hà Nội.

**Answer:**

```text
π_{full_name}(σ_{is_active = true ∧ city = 'Hà Nội'}(Students))
```

```sql
SELECT DISTINCT full_name
FROM students
WHERE is_active = TRUE
  AND city = 'Hà Nội';
```

Result: **An** and **Hà**.

### Exercise 5 — Counting Rows from Selection

```text
σ_{age ≥ 21}(Students)
```

How many tuples are there and who are they?

**Answer:** **3 tuples**: Bình, Dung, and Hà.

### Exercise 6 — Order of Operations

Is the following expression valid?

```text
σ_{age > 20}(π_{full_name}(Students))
```

**Answer:** **No**. `π_full_name` already dropped the `age` attribute, so the outer selection cannot check `age > 20`.

### Exercise 7 — How Do Two SQL Queries Differ?

```sql
SELECT city FROM students;
SELECT DISTINCT city FROM students;
```

**Answer:** The first has **6 rows**, including repeated city values. The second has **3 rows** corresponding to the three distinct cities under set semantics.

### Exercise 8 — Testing Equivalence Transformation

Are the following two expressions equivalent on ordinary relational data?

```text
σ_{city = 'Hà Nội' ∧ age ≥ 21}(Students)

σ_{city = 'Hà Nội'}(σ_{age ≥ 21}(Students))
```

**Answer:** **Yes.** Splitting an `AND` condition into two consecutive selections does not change the result set. Both return one student: **Hà (5)**.

### Exercise 9 — Semantics of `DISTINCT` on Multiple Columns

Does this SQL query return exactly three rows?

```sql
SELECT DISTINCT city, age
FROM students;
```

**Answer:** **No.** The distinct pairs are:

```text
(Hà Nội, 20)
(Đà Nẵng, 22)
(Huế, 25)
(Hà Nội, 22)
(Huế, 20)
```

There are **5 rows**, because `DISTINCT` checks the entire `(city, age)` pair.

### Exercise 10 — Missing Values

A table has three `city` values: `'Hà Nội'`, `NULL`, `'Huế'`. Which rows does `WHERE city <> 'Hà Nội'` keep?

**Answer:** Only the `'Huế'` row. `NULL <> 'Hà Nội'` evaluates to `UNKNOWN`, so the `NULL` row is not kept.

### Exercise 11 — Finding Students with at Least One Enrollment

With the `enrollments` table from Section 16, who does `SELECT DISTINCT s.student_id, s.full_name` return after `JOIN` and `WHERE s.city = 'Hà Nội'`?

**Answer:** **An (1)** and **Hà (5)**. An has two enrollments, yet still produces only one result tuple when projecting the ID–name pair and removing duplicates.

### Exercise 12 — Selectivity

Among the six sample rows, how many rows does selecting `is_active = TRUE` keep? How many does selecting `city = 'Hà Nội'` keep?

**Answer:** **4/6** and **3/6**, respectively. These are ratios on the illustrative dataset and are not sufficient to reliably predict the DBMS's index-usage plan on real data.

### Exercise 13 — Identifying the Operation

Can the request "return the **number of students per city**" be completed using only classical σ and π?

**Answer:** **No.** It requires **grouping/aggregation**, such as SQL `SELECT city, COUNT(*) FROM students GROUP BY city`. π only specifies attribute tuples and does not compute counts per group.

### Exercise 14 — Keeping the Right Identifier

The system has two students both named `An` with different `student_id` values. If you must **list each individual student**, should you use `π_full_name` or `π_student_id,full_name`?

**Answer:** Usually choose **`π_student_id,full_name`**. Keeping only the name can merge two distinct entities into one tuple under set semantics.

---

**Takeaway:** **Selection σ** keeps **tuples satisfying a condition** without changing the schema; **projection π** keeps **requested attributes** and, in set-based relational algebra, eliminates duplicate tuples after projecting. In SQL, `WHERE` roughly corresponds to σ, while `SELECT DISTINCT` roughly corresponds to classical π; default `SELECT` typically retains duplicates. When combining the two operations, **keep columns needed for conditions until filtering is complete**, distinguish duplicates caused by `JOIN` from source data errors, and note that `NULL` and display order are key differences between the mathematical model and practical SQL.
