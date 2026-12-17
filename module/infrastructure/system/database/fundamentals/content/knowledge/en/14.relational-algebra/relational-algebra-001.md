# Relational Algebra and Its Foundational Role in Querying

When writing a `SELECT` statement, users typically express *what data they want to receive*; meanwhile, the database management system (DBMS) needs to turn that request into concrete operations on sets of rows. For example: "Find the names of students in Hanoi who enrolled in the SQL course" can be broken down into **filtering students by city**, **combining with enrollments and courses**, and **taking only the names**. These operations have their own mathematical language: **relational algebra**.

Relational algebra is a system of **operators on relations**, where the result of an operation is itself a relation. It provides a foundation for expressing queries, reasoning about results, and transforming expressions into equivalent ways of executing them. Modern SQL is not an exact copy of classical relational algebra; however, many parts of SQL and the query optimization process are explained very clearly through algebraic thinking.

This lesson belongs to the **Relational Algebra** chapter of the **DATABASE_FUNDAMENTALS** module, where learners build foundations in DBMS, relational and non-relational models, tables, keys, constraints, normalization, basic SQL, transactions, indexes, and data operations. Understanding the operators helps learners read queries and execution plans systematically rather than merely memorizing syntax.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **relation**, **tuple**, **attribute**, **relation schema**, and the **closure** property of relational algebra.
2. Read and write expressions using **selection** `σ`, **projection** `π`, **union** `∪`, **difference** `−`, **Cartesian product** `×`, and **rename** `ρ`.
3. Use derived/common operators such as **intersection** `∩`, **join** `⋈`, **semijoin**, **antijoin**, and **division** `÷`.
4. Combine multiple operators to answer business questions and translate basic expressions into SQL.
5. Distinguish the **set semantics** of classical relational algebra from the **bag/multiset semantics**, `NULL`, and ordering of SQL.
6. Understand the role of equivalence transformations in **query optimization** and recognize limitations when applying them.

## 2. The Relational Model: Foundations Before Computation

### 2.1. Relations and Schemas

A relation schema can be written as `Students(student_id, student_name, city)`. Each row is a **tuple**; each column is an **attribute** with a corresponding domain of values. At any point in time, a relation is a **set of tuples** conforming to the schema.

In classical relational algebra:

- **A set does not contain duplicate tuples**: a tuple either appears or does not appear.
- The order of tuples **carries no meaning**; there is no concept of "first row" unless sorting is added outside the classical model.
- Attributes have domains and clear names; the foundational mathematical concept is usually presented **without SQL's `NULL`**.
- When an operation returns a new relation, another expression can continue using that relation as input: this is **closure**.

The **degree** of a relation is the number of attributes; the **cardinality** (in the relational context) is the number of tuples/rows. This differs from the cardinality of a relationship in ER modeling, where one refers to 1:1, 1:N, or N:M.

### 2.2. Running Dataset

Consider a learning platform with three relations:

**Students**

| student_id | student_name | city |
|---:|---|---|
| 1 | An | Hà Nội |
| 2 | Bình | TP. Hồ Chí Minh |
| 3 | Chi | Hà Nội |
| 4 | Dũng | Đà Nẵng |

**Courses**

| course_id | course_title | credits |
|---|---|---:|
| C01 | SQL cơ bản | 3 |
| C02 | Mạng máy tính | 2 |
| C03 | Hệ điều hành | 3 |

**Enrollments**

| student_id | course_id |
|---:|---|
| 1 | C01 |
| 1 | C02 |
| 2 | C01 |
| 3 | C01 |
| 3 | C02 |
| 3 | C03 |

Assumptions:

- `Students.student_id` and `Courses.course_id` are **primary keys**.
- `Enrollments(student_id, course_id)` has a **composite primary key**; each student enrolls in a course at most once.
- Both columns of `Enrollments` are simultaneously **foreign keys** to the respective tables.
- Student Dũng has not enrolled in any course.

This is an **illustrative** dataset. We will use the same set of rows to verify the results of operations instead of constantly changing data between examples.

### 2.3. Operators and Notation Conventions

We denote `σ_condition(R)` as row selection and `π_attribute_list(R)` as column projection. The symbol `⋈` is join; a condition can be placed below the join symbol: `R ⋈_(R.a = S.a) S`. Parentheses clarify evaluation order. In text-based formulas, we use readable subscripts without tying ourselves to a specific relational algebra notation tool.

## 3. Basic Operators

A base set of operators often used to construct other operations consists of **selection (σ)**, **projection (π)**, **union (∪)**, **difference (−)**, **Cartesian product (×)**, and **rename (ρ)**. Some textbooks call the first **five operators** (excluding rename) the basic set, but rename is very important for expressing self-joins and avoiding attribute ambiguity. Operators such as intersection and join can be defined from the basic operations.

| Operator | Notation | Effect | Roughly Corresponding SQL Form |
|---|---|---|---|
| **Selection** | `σ_p(R)` | Keeps tuples satisfying condition `p` | `WHERE` |
| **Projection** | `π_A,B(R)` | Selects attributes A, B; removes duplicates under set semantics | `SELECT DISTINCT A, B` |
| **Union** | `R ∪ S` | Tuples belonging to R or S | `UNION` |
| **Difference** | `R − S` | Tuples belonging to R but not S | `EXCEPT` in PostgreSQL |
| **Cartesian product** | `R × S` | Pairs each tuple of R with each tuple of S | `CROSS JOIN` |
| **Rename** | `ρ_T(R)` | Renames a relation or attributes in an expression | Alias `AS`, column alias list |

These pairings are **conceptual approximations**: SQL adds `NULL`, duplicate rows, computed expressions, and data types. Therefore, Section 11 should be reviewed carefully before converting formulas mechanically.

## 4. Selection: Keeping Tuples That Satisfy a Condition

Notation:

```text
σ_(city = 'Hà Nội')(Students)
```

Result:

| student_id | student_name | city |
|---:|---|---|
| 1 | An | Hà Nội |
| 3 | Chi | Hà Nội |

Selection:

- Preserves the **attribute set** of the input relation.
- Keeps only tuples that satisfy the condition.
- Can use `AND`, `OR`, `NOT`, and comparisons according to the logic rules of the model.

Corresponding SQL:

```sql
SELECT student_id, student_name, city
FROM training_ra.students
WHERE city = 'Hà Nội';
```

To select courses with at least 3 credits:

```text
σ_(credits >= 3)(Courses)
```

The result includes `C01` and `C03`. **A selection condition is not a join condition**: it can be applied directly on a single relation.

## 5. Projection: Keeping Only Necessary Attributes

To retrieve the list of cities where students are located:

```text
π_city(Students)
```

Result under **set** semantics:

| city |
|---|
| Hà Nội |
| TP. Hồ Chí Minh |
| Đà Nẵng |

Even though `Students` has **two** people in Hà Nội, projection returns only **one** tuple `('Hà Nội')`.

SQL needs `DISTINCT` if exact equivalence is desired:

```sql
SELECT DISTINCT city
FROM training_ra.students;
```

Conversely:

```sql
SELECT city
FROM training_ra.students;
```

in default SQL returns **four rows**, in which "Hà Nội" repeats twice. This is an important difference between mathematical relations and SQL's **bag/multiset**.

### 5.1. Combining Selection and Projection

"Names of students in Hà Nội":

```text
π_student_name(σ_(city = 'Hà Nội')(Students))
```

Result: **An**, **Chi**. In SQL:

```sql
SELECT DISTINCT student_name
FROM training_ra.students
WHERE city = 'Hà Nội';
```

The expression is read **from the inside out**: first select tuples by city, then keep only the name column. `π` means **selecting columns**, not "choosing option A/B" in a UI.

## 6. Union, Intersection, and Difference on Sets of Tuples

Set operators require relations that are **union-compatible**: the same number of attributes, with corresponding attributes having compatible domains/types for comparison; depending on the algebraic definition, attributes may need to be aligned or renamed before applying the operator. In SQL, columns are matched by **position** in `UNION`, `INTERSECT`, and `EXCEPT`; the same number of columns and compatible types must be ensured.

Example creating two single-column relations:

```text
HanoiIDs = π_student_id(σ_(city = 'Hà Nội')(Students))
         = {1, 3}

SQLIDs = π_student_id(σ_(course_id = 'C01')(Enrollments))
       = {1, 2, 3}
```

### 6.1. Union

```text
HanoiIDs ∪ SQLIDs = {1, 2, 3}
```

Interpretation: student IDs **in Hà Nội or enrolled in C01 (or both)**.

```sql
SELECT student_id
FROM training_ra.students
WHERE city = 'Hà Nội'
UNION
SELECT student_id
FROM training_ra.enrollments
WHERE course_id = 'C01';
```

`UNION` eliminates duplicate rows by default. `UNION ALL` keeps duplicate rows and is **not directly equivalent** to classical set union.

### 6.2. Intersection

```text
HanoiIDs ∩ SQLIDs = {1, 3}
```

Interpretation: students **both in Hà Nội and enrolled in C01**.

```sql
SELECT student_id
FROM training_ra.students
WHERE city = 'Hà Nội'
INTERSECT
SELECT student_id
FROM training_ra.enrollments
WHERE course_id = 'C01';
```

In set theory, intersection can be constructed from difference:

```text
R ∩ S = R − (R − S)
```

### 6.3. Difference

```text
SQLIDs − HanoiIDs = {2}
```

Interpretation: people who enrolled in C01 **but are not in Hà Nội**. Reversing the order of difference gives a different result:

```text
HanoiIDs − SQLIDs = ∅
```

In PostgreSQL:

```sql
SELECT student_id
FROM training_ra.enrollments
WHERE course_id = 'C01'
EXCEPT
SELECT student_id
FROM training_ra.students
WHERE city = 'Hà Nội';
```

`EXCEPT` returns the set of rows from the left query that do not appear in the right query. Do not confuse **difference** with `NOT IN` in SQL: `NULL` in the `NOT IN` list can cause unexpected results under three-valued logic.

## 7. Cartesian Product

`R × S` creates **every pairing combination** of one tuple from R with one tuple from S. If `|R| = m` and `|S| = n`, the number of tuples in the product is `m × n` (considering tuples distinguishable across all explicitly named attributes).

With the sample data:

```text
Students × Courses
4 students × 3 courses = 12 tuples
```

Examples of a few tuples:

| student_id | student_name | course_id | course_title |
|---:|---|---|---|
| 1 | An | C01 | SQL cơ bản |
| 1 | An | C02 | Mạng máy tính |
| 2 | Bình | C03 | Hệ điều hành |

**Not all 12 tuples are actual enrollments**. The Cartesian product only enumerates combinations that can be formed mathematically.

SQL:

```sql
SELECT s.student_id, s.student_name,
       c.course_id, c.course_title
FROM training_ra.students AS s
CROSS JOIN training_ra.courses AS c;
```

A conditional join can be understood via Cartesian product and selection:

```text
R ⋈_θ S = σ_θ(R × S)
```

During execution, the DBMS **is not required** to materialize the entire Cartesian product and then filter it. The optimizer can choose **hash join**, **merge join**, **nested-loop join**, or another plan depending on data and indexes.

## 8. Rename and Querying the Same Table Multiple Times

When two relations have columns with the same name, it is necessary to distinguish which side each column belongs to. The rename operator `ρ` assigns a different name to a relation or its attributes.

Example: find **pairs of distinct students enrolled in the same course**. We need two usages of `Enrollments`:

```text
E1 = ρ_E1(Enrollments)
E2 = ρ_E2(Enrollments)

π_(E1.student_id, E2.student_id, E1.course_id)
(
  σ_(E1.course_id = E2.course_id
     AND E1.student_id < E2.student_id)
  (E1 × E2)
)
```

In SQL, aliases take on the role of distinguishing the two references:

```sql
SELECT DISTINCT
       e1.student_id AS student_a,
       e2.student_id AS student_b,
       e1.course_id
FROM training_ra.enrollments AS e1
JOIN training_ra.enrollments AS e2
  ON e1.course_id = e2.course_id
 AND e1.student_id < e2.student_id
ORDER BY course_id, student_a, student_b;
```

The condition `e1.student_id < e2.student_id` both eliminates pairing a person with themselves and avoids duplicate reversed-order results `(1,2)` and `(2,1)`. Because the same student can take multiple courses together with another person, the result may contain the same pair of students across different `course_id` values.

## 9. Join: Combining Information from Multiple Relations

**Join** returns combined tuples satisfying a condition. It is a central operation in relational databases because normalized models usually place attributes across multiple related tables.

### 9.1. Conditional Join (Theta Join)

To combine enrollments with student names:

```text
Students ⋈_(Students.student_id = Enrollments.student_id) Enrollments
```

The resulting tuples contain student information paired with each enrollment. The `=` condition makes this also an **equi-join**. A general theta join can use other comparison conditions such as `<`, `>`, or compound conditions.

```sql
SELECT s.student_id, s.student_name, e.course_id
FROM training_ra.students AS s
JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.course_id;
```

With an **inner join**, student Dũng who has no enrollments **does not appear**.

### 9.2. Natural Join and Its Risks

A **natural join** `Students ⋈ Enrollments` by definition joins on **all attributes with the same name** and keeps only one copy of each shared attribute. In the example, the two relations share only the `student_id` column, so the operation carries the intended meaning.

However, if later both tables add a `status` column with different meanings, natural join will automatically join on `status` as well and may unexpectedly drop rows. Therefore, in production SQL one should generally **write join conditions explicitly via `JOIN ... ON ...`**, especially as schemas evolve.

**Do not confuse FK with JOIN:** a foreign key is a **referential constraint**; JOIN is a **query operation**. One can JOIN without an FK, and having an FK does not mean every query automatically JOINs.

### 9.3. Joining Three Tables: From IDs to Course Titles

"List of students and the courses they enrolled in":

```text
π_(student_name, course_title)
(
  (Students ⋈_(Students.student_id = Enrollments.student_id) Enrollments)
  ⋈_(Enrollments.course_id = Courses.course_id) Courses
)
```

Corresponding SQL:

```sql
SELECT DISTINCT s.student_name, c.course_title
FROM training_ra.students AS s
JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
JOIN training_ra.courses AS c
  ON c.course_id = e.course_id
ORDER BY s.student_name, c.course_title;
```

In the first step, students are matched with enrollments on `student_id`. In the next step, enrollments are matched with course titles on `course_id`. Finally, only the two attributes needed for display are kept.

### 9.4. Semijoin and Antijoin

A **left semijoin** `R ⋉ S` returns **those tuples of R that have at least one tuple in S matching the condition**; the result contains only attributes of R. For example, finding **students who have enrolled in at least one course**.

```text
Students ⋉_(Students.student_id = Enrollments.student_id) Enrollments
```

The result contains An, Bình, Chi; Dũng is absent. SQL expresses this intent clearly with `EXISTS`:

```sql
SELECT s.student_id, s.student_name, s.city
FROM training_ra.students AS s
WHERE EXISTS (
    SELECT 1
    FROM training_ra.enrollments AS e
    WHERE e.student_id = s.student_id
);
```

A **left antijoin** keeps tuples of R **that have no matching tuple in S**. It is very useful for negative questions: "Which students have not enrolled in any course?"

```sql
SELECT s.student_id, s.student_name
FROM training_ra.students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM training_ra.enrollments AS e
    WHERE e.student_id = s.student_id
);
```

Result: **Dũng**. In set-based algebra it can be expressed as:

```text
π_(student_id)(Students)
−
π_(student_id)(Students ⋈_(Students.student_id = Enrollments.student_id) Enrollments)
```

This expression returns **student IDs**; to include names, one can JOIN back to `Students` or use an antijoin expression that returns all attributes. `EXISTS`/`NOT EXISTS` also helps avoid certain `NULL` traps compared to `NOT IN`.

### 9.5. Outer Join as an Extension Over Classical Algebra

`LEFT JOIN` can keep **even students without enrollments**, filling `NULL` for columns on the unmatched side:

```sql
SELECT s.student_id, s.student_name, e.course_id
FROM training_ra.students AS s
LEFT JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.course_id;
```

Dũng's row has `course_id = NULL`. **Outer join does not belong to the classical relational operator set based on NULL-free sets of tuples**; it is a practical extension of SQL / extended relational algebra. Optimization transformations that are safe for inner joins **are not always safe** when applied to outer joins.

## 10. Division: The "All" Question

Relational division `÷` is used for questions of the form **"which objects are related to all objects in a required set?"**.

Suppose:

```text
R(student_id, course_id) = Enrollments
S(course_id) = {C01, C02}
```

We want to find students who enrolled in **all required courses C01 and C02**. According to the sample data, An (1) and Chi (3) enrolled in both courses; Bình only has C01; Dũng has no enrollments.

```text
R ÷ S = {1, 3}
```

For disjoint attribute sets `X` and `Y`, `R(X,Y) ÷ S(Y)` returns those X values such that **for every Y in S, the tuple (X,Y) must belong to R**.

### 10.1. Expressing Division Through Basic Operators

```text
R(X,Y) ÷ S(Y)
  = π_X(R) − π_X( (π_X(R) × S) − R )
```

Idea:

1. Take candidate X values from `π_X(R)`.
2. Generate all pairs (X,Y) that a candidate **must have** for the required Y values.
3. Take the difference to find pairs **still missing** in R.
4. Remove candidate X values that have at least one missing pair.

Thus, division can be expressed from **projection, Cartesian product, and difference**; it is not a mandatory primitive operator in every algebraic system.

### 10.2. SQL with Double NOT EXISTS

Suppose the required list is C01 and C02:

```sql
WITH required_courses(course_id) AS (
    VALUES ('C01'::TEXT), ('C02'::TEXT)
)
SELECT s.student_id, s.student_name
FROM training_ra.students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM required_courses AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM training_ra.enrollments AS e
        WHERE e.student_id = s.student_id
          AND e.course_id = r.course_id
    )
)
ORDER BY s.student_id;
```

Reading from the inside out:

- The innermost query checks whether the student **did** enroll in course r.
- The middle `NOT EXISTS` identifies a required course that **is missing**.
- The outer `NOT EXISTS` keeps students **not missing any required course**.

The result is **An** and **Chi**.

**Empty set S case:** the statement "enrolled in all courses in the empty set" is logically true for every student if the candidate domain is `Students`. The `NOT EXISTS` query above will return all four students. Meanwhile, the classical division definition `R ÷ S` with candidate set `π_X(R)` returns only those X that appeared in R; when S is empty, Dũng is not in `π_X(Enrollments)`. This is a difference due to **choice of candidate domain**, not a paradox. The target set of objects must be clearly defined in business requirements.

## 11. Extended Relational Algebra: Computation, Grouping, and Sorting

Classical relational algebra focuses on operators over relations. Many practical query systems extend it with:

- **Extended projection**: creating computed attributes, e.g., `credits * 2 AS workload`.
- **Grouping and aggregation**: `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, often denoted by `γ` in extended algebra literature.
- **Outer join**, **semijoin**, **antijoin**, **sorting**, and **row limits** depending on the expression system.
- SQL **window functions**, which are not identical to basic set operations.

Example counting the number of courses each student enrolled in, **including those with no enrollments**:

```sql
SELECT s.student_id, s.student_name,
       COUNT(e.course_id) AS enrolled_course_count
FROM training_ra.students AS s
LEFT JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
GROUP BY s.student_id, s.student_name
ORDER BY s.student_id;
```

Result:

| student_id | student_name | enrolled_course_count |
|---:|---|---:|
| 1 | An | 2 |
| 2 | Bình | 1 |
| 3 | Chi | 3 |
| 4 | Dũng | 0 |

`COUNT(e.course_id)` must be used if Dũng should receive 0: with `LEFT JOIN`, `COUNT(*)` would count Dũng's **single NULL-padded row** and return 1, contrary to the actual enrollment count. `GROUP BY`, `ORDER BY`, and `NULL` handling should be viewed as **SQL extensions/semantics**, not pure projection.

## 12. Composing Expressions: From Business Question to Query

Consider the request: **"List the names of students in Hà Nội enrolled in the course SQL cơ bản."**

An algebraic expression can be written as:

```text
π_student_name
(
  (σ_(city = 'Hà Nội')(Students)
    ⋈_(Students.student_id = Enrollments.student_id)
    Enrollments)
    ⋈_(Enrollments.course_id = Courses.course_id)
  σ_(course_title = 'SQL cơ bản')(Courses)
)
```

It can be understood in four steps:

1. Keep only students in Hà Nội: An, Chi.
2. Keep only the course "SQL cơ bản": C01.
3. Join with enrollments on student ID and course ID.
4. Project the name column and eliminate duplicates under set semantics.

Corresponding SQL:

```sql
SELECT DISTINCT s.student_name
FROM training_ra.students AS s
JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
JOIN training_ra.courses AS c
  ON c.course_id = e.course_id
WHERE s.city = 'Hà Nội'
  AND c.course_title = 'SQL cơ bản'
ORDER BY s.student_name;
```

Result: **An**, **Chi**.

```mermaid
flowchart TB
    S["Students"] --> SF["Filter city = Hà Nội"]
    C["Courses"] --> CF["Filter course_title = SQL cơ bản"]
    E["Enrollments"] --> J1["JOIN on student_id"]
    SF --> J1
    J1 --> J2["JOIN on course_id"]
    CF --> J2
    J2 --> P["Project student_name; deduplicate"]
    P --> O["An, Chi"]
```

**Algebra helps decompose a request into meaningful operations.** The DBMS may use a different physical execution order but must preserve the **observable result** of the SQL statement according to language rules.

## 13. Why Is Relational Algebra Important for Query Optimization?

Many expressions have **logically equivalent results**, yet different execution costs. The DBMS optimizer can rely on algebraic transformation rules, key information, statistics, indexes, and estimated costs to choose an execution plan.

### 13.1. Pushing Selection Down Near Data Sources

If condition `p` uses only attributes of R, with an **inner join**:

```text
σ_p(R ⋈_θ S) ≡ (σ_p(R)) ⋈_θ S
```

For example, filtering Hanoi students before JOINing with millions of enrollments usually reduces the number of intermediate tuples to process. However, whether the SQL statement necessarily executes in textual order is up to the optimizer.

### 13.2. Merging and Commuting Selections

```text
σ_p(σ_q(R)) ≡ σ_(p AND q)(R)

σ_p(σ_q(R)) ≡ σ_q(σ_p(R))
```

With pure, side-effect-free conditions in the classical model, filtering order can be swapped without changing the result set. SQL cases involving non-deterministic functions, expression errors, or three-valued logic must be evaluated separately, so one should not arbitrarily force evaluation order using assumptions based on classical algebra.

### 13.3. Pushing Projection While Keeping Join Keys

If only `student_name` is needed in the output, many unnecessary columns can be dropped **in intermediate results**, but `student_id` must still be kept to join Students with Enrollments, and `course_id` to join with Courses.

For example, Students cannot be replaced by `π_student_name(Students)` before joining on `student_id`: the join key would be lost. The correct rule is to select **the output columns plus all columns needed for join/filter conditions** in intermediate steps.

Additionally, set projection eliminates duplicate tuples; when optimizing SQL with `DISTINCT`, `GROUP BY`, or row counting, pushing down or removing deduplication must be proven based on **multiset semantics** and keys.

### 13.4. Associativity and Commutativity of Inner Join

In set-based relational algebra, compatible inner joins can be **reordered** by associativity/commutativity, provided join conditions and attribute names are expressed accurately:

```text
(R ⋈ S) ⋈ T  ≡  R ⋈ (S ⋈ T)
```

The DBMS may choose to join small or heavily filtered tables first rather than strictly following the order in which tables are listed. However, **outer joins** do not have all of these equivalences due to unmatched rows and generated `NULL`s.

### 13.5. Logical Algebra Differs from Physical Plans

An expression `R ⋈ S` only specifies the **desired result**. The DBMS still has to decide:

- Use a sequential scan or an index?
- Use hash join, merge join, or nested loop?
- Push filter predicates down into data scanning?
- Sort, create intermediate tables, or use buffers?

In PostgreSQL, `EXPLAIN` shows the **estimated** plan; `EXPLAIN ANALYZE` executes the query to measure actual execution, so it should only be used when the impact of the SQL statement is understood in an appropriate environment.

```sql
EXPLAIN
SELECT s.student_name, c.course_title
FROM training_ra.students AS s
JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
JOIN training_ra.courses AS c
  ON c.course_id = e.course_id
WHERE s.city = 'Hà Nội';
```

With a very small dataset, the optimizer may prefer a **sequential scan** over using an index; one cannot conclude an index was "wrongly ignored" from a small example alone.

## 14. Comparing Classical Relational Algebra with Modern SQL

| Aspect | Classical Relational Algebra | Common SQL |
|---|---|---|
| **Set vs. multiset** | Relations are **sets**; no duplicate tuples | Default `SELECT` may have duplicate rows; `DISTINCT` removes duplicates |
| **Row ordering** | No guaranteed order | Only `ORDER BY` at the appropriate result level defines requested order |
| **NULL** | Classical model generally has no SQL NULL | Has `NULL` and three-valued logic `TRUE/FALSE/UNKNOWN` |
| **Joins** | Joins defined from tuple sets and conditions | `INNER/LEFT/RIGHT/FULL JOIN`, `ON`, `USING`, `NATURAL` |
| **Union/difference/intersection** | Uses sets | `UNION`, `EXCEPT`, `INTERSECT`; `ALL` variants if supported by DBMS |
| **Aggregation** | Not part of the basic operator set | `GROUP BY`, `HAVING`, `COUNT`, `SUM`, window functions |
| **Attribute computations** | Not necessarily in basic algebra | `SELECT` expressions, functions, type casts |
| **Data modification** | Focuses on querying/transforming relations | `INSERT`, `UPDATE`, `DELETE`, `MERGE` (DBMS-dependent) |
| **Keys and constraints** | Belong to model and integrity theory, not query operators | `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK` |

### 14.1. Three-Valued Logic Trap with NULL

In SQL:

```sql
SELECT student_id
FROM training_ra.students
WHERE city <> 'Hà Nội';
```

If there is a student with `city IS NULL`, that row **is not returned** by `WHERE city <> 'Hà Nội'`, because the expression evaluates to `UNKNOWN` rather than `TRUE`. To include unknown values as well, the condition must be stated explicitly:

```sql
WHERE city <> 'Hà Nội' OR city IS NULL
```

This is why every identity of two-valued set logic cannot be applied unconditionally to SQL expressions containing `NULL`.

### 14.2. ORDER BY Is Not a Property of a Relation

The result of `π_city(Students)` is a **set of cities**. Relationally, it has no ordering such as "Hà Nội before Đà Nẵng". When an application requires a sorted list, the SQL query needs `ORDER BY city`. Do not rely on insertion order, indexes, or row order observed in a single run to assume a permanently stable order.

### 14.3. SQL Is Declarative; Algebra Expresses Logical Operations

Relational algebra provides a way to **compose queries from operators**. SQL is generally viewed as a **declarative** language: you state conditions and output data, and the DBMS chooses the execution plan. The fact that an SQL statement can be translated into an algebraic expression **does not mean** the DBMS is forced to execute sequentially from the innermost operator outward like a manual program.

## 15. Practice on PostgreSQL

To make the SQL examples above runnable, create the `training_ra` schema in a **test database** with appropriate object creation privileges. Assume the schema does not exist yet; do not run the script on a production database.

### 15.1. Create Three Tables and Keys

```sql
CREATE SCHEMA training_ra;

CREATE TABLE training_ra.students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE training_ra.courses (
    course_id TEXT PRIMARY KEY,
    course_title TEXT NOT NULL,
    credits INTEGER NOT NULL CHECK (credits > 0)
);

CREATE TABLE training_ra.enrollments (
    student_id BIGINT NOT NULL
        REFERENCES training_ra.students(student_id),
    course_id TEXT NOT NULL
        REFERENCES training_ra.courses(course_id),
    PRIMARY KEY (student_id, course_id)
);
```

**Note:** The composite primary key ensures a student is not enrolled twice in the same course in the example; foreign keys ensure both student and course exist. Constraints belong to **schema integrity**, not query operators like `σ` and `π`.

### 15.2. Insert Sample Data

```sql
INSERT INTO training_ra.students (student_id, student_name, city)
VALUES
    (1, 'An', 'Hà Nội'),
    (2, 'Bình', 'TP. Hồ Chí Minh'),
    (3, 'Chi', 'Hà Nội'),
    (4, 'Dũng', 'Đà Nẵng');

INSERT INTO training_ra.courses (course_id, course_title, credits)
VALUES
    ('C01', 'SQL cơ bản', 3),
    ('C02', 'Mạng máy tính', 2),
    ('C03', 'Hệ điều hành', 3);

INSERT INTO training_ra.enrollments (student_id, course_id)
VALUES
    (1, 'C01'), (1, 'C02'),
    (2, 'C01'),
    (3, 'C01'), (3, 'C02'), (3, 'C03');
```

### 15.3. Four Quick Verification Queries

| Question | Core Operators | Result on Dataset |
|---|---|---|
| Who is in Hà Nội? | `σ`, `π` | An, Chi |
| Who takes C01 but is not in Hà Nội? | `σ`, `π`, `−` | Bình |
| Who has no enrollments at all? | Antijoin / set difference | Dũng |
| Who enrolled in both C01 and C02? | `÷` or nested `NOT EXISTS` | An, Chi |

Note that one SQL goal can have **multiple equivalent algebraic expressions**. For instance, "who took C01" can be written using JOIN then projection, using semijoin, or using `EXISTS`. There is no requirement that each query must be expressed using a single unique operation.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Relational algebra is just another name for SQL." | Algebra is a formal system of operators; SQL has its own semantics and extended features. |
| "Selection `σ` selects columns." | `σ` **filters rows**; `π` **selects columns** and deduplicates under set semantics. |
| "Projecting a single column still keeps all duplicate rows." | In classical algebra, the result is a set; SQL needs `DISTINCT` to simulate this. |
| "JOIN is the same as FK." | JOIN is a query operator; FK is a referential existence constraint. |
| "CROSS JOIN is always wrong." | It has legitimate uses, though it creates many combinations; one must know whether every combination has business meaning. |
| "NATURAL JOIN is always safe because it auto-joins by name." | When columns with the same name are added unintentionally, it can change the query meaning. |
| "UNION and UNION ALL are the same." | `UNION` removes duplicates; `UNION ALL` keeps duplicates. |
| "If LEFT JOIN has NULL rows, the source table originally had NULLs." | NULLs can be added by an outer join to represent missing matching rows. |
| "Reordering JOINs is always valid for all JOINs." | Inner join rules do not apply unconditionally to outer joins and special SQL constructs. |
| "The DBMS executes the expression strictly from inside out." | The optimizer can transform and choose an equivalent physical plan. |
| "NOT IN can always replace NOT EXISTS." | NULLs and correlation conditions can cause the two queries to produce different results. |
| "A relation is ordered by its primary key." | Keys define uniqueness; to have a presentation order, `ORDER BY` must be used. |

## 17. Practice Exercises

Continue using the three tables `Students`, `Courses`, and `Enrollments` with the data from Section 2.

### Exercise 1 — Selection and Projection

Write a relational algebra expression and SQL query to retrieve the **titles of courses with at least 3 credits**. Explain why `SELECT DISTINCT` may be needed if the course title column is not guaranteed unique.

### Exercise 2 — Difference and Antijoin

Write an expression to retrieve **IDs of students who have not enrolled in C02** yet still belong to `Students`, including students who have not taken any course. Then write the SQL using `NOT EXISTS` and state the result on the sample data.

### Exercise 3 — Join and Filter

List **student names and course titles** for enrollments where `credits = 3`. Identify the join conditions and the final projection step.

### Exercise 4 — Division

The required course set is `{C01, C02, C03}`. Which student enrolled in **all three courses**? Write an interpretation using `÷` or nested `NOT EXISTS`.

### Exercise 5 — Optimization Transformation

Explain why:

```text
σ_(city = 'Hà Nội')(Students ⋈ Enrollments)
```

can be transformed into:

```text
(σ_(city = 'Hà Nội')(Students)) ⋈ Enrollments
```

in the corresponding inner join case. Which table can the filter condition be pushed down to, and why must `student_id` not be dropped before the join step?

<details>
<summary>Answer Key</summary>

**Exercise 1.** Expression: `π_course_title(σ_(credits >= 3)(Courses))`. SQL:

```sql
SELECT DISTINCT course_title
FROM training_ra.courses
WHERE credits >= 3;
```

Result: "SQL cơ bản", "Hệ điều hành". `Courses.course_id` is the key, but `course_title` in the illustrative schema **does not declare UNIQUE**, so two courses could share the same title; relational projection deduplicates by title.

**Exercise 2.** Expression:

```text
π_student_id(Students)
− π_student_id(σ_(course_id = 'C02')(Enrollments))
```

SQL:

```sql
SELECT s.student_id, s.student_name
FROM training_ra.students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM training_ra.enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.course_id = 'C02'
);
```

Result: **Bình (2)** and **Dũng (4)**. Starting from `Enrollments` instead of Students would omit Dũng.

**Exercise 3.** Select `σ_(credits=3)(Courses)`, then join `Enrollments` via `course_id` and `Students` via `student_id`, then project `(student_name, course_title)`. SQL:

```sql
SELECT DISTINCT s.student_name, c.course_title
FROM training_ra.enrollments AS e
JOIN training_ra.students AS s
  ON s.student_id = e.student_id
JOIN training_ra.courses AS c
  ON c.course_id = e.course_id
WHERE c.credits = 3;
```

The result includes (An, SQL cơ bản), (Bình, SQL cơ bản), (Chi, SQL cơ bản), (Chi, Hệ điều hành).

**Exercise 4.** Only **Chi (3)** enrolled in C01, C02, and C03. Notation:

```text
Enrollments ÷ {C01, C02, C03} = {3}
```

You can use the nested `NOT EXISTS` query from Section 10 after adding C03 to the `required_courses` CTE.

**Exercise 5.** The condition `city = 'Hà Nội'` depends only on `Students`. Filtering first can reduce the number of rows to JOIN without changing the inner join result on `student_id`. `student_id` must still be kept to match enrollments; `π_student_name(Students)` before the JOIN would discard the required key.

</details>

## 18. Summary

- Relational algebra is a formal system of **operators on relations**, whose result remains a relation; closure enables constructing complex query expressions.
- The foundational set includes **selection (σ), projection (π), union (∪), difference (−), Cartesian product (×), and rename (ρ)**. **Intersection, join, and division** can be derived or added depending on the operator system.
- Operators: **selection filters tuples**, **projection selects attributes**, **JOIN combines data by condition**, **difference expresses absence**, and **division expresses "all" requirements**.
- Classical relational algebra uses **sets without duplicate tuples and without SQL NULL**; therefore, care is needed when translating to SQL's `DISTINCT`, `UNION ALL`, outer joins, and `NULL`.
- Multiple equivalent expressions form the basis for **query transformations**, especially pushing down selection/projection and reordering inner joins. Physical plans remain determined by the DBMS based on statistics, indexes, and cost.

Mastering relational algebra helps learners answer three questions whenever writing a query: **"Which data is filtered?", "Which relations are combined?", and "Which attributes does the final result need?"**. From there, reading SQL, verifying results, and analyzing optimization become grounded in reasoning rather than trial and error.
