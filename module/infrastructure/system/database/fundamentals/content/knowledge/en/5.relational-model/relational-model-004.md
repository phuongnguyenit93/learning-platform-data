# Degree and Cardinality of a Relation

> **Chapter:** Relational Model  
> **Scope:** `DATABASE_FUNDAMENTALS` — foundations of database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, basic SQL, transactions, concurrent access, indexes, and data operations principles.

## 1. Looking at a Data Table Through Two Different Questions

A training center uses a relational database to manage students. The `students` table contains:

| student_id | full_name | cohort_year |
|---|---|---:|
| S001 | An | 2025 |
| S002 | Bình | 2025 |
| S003 | Chi | 2026 |
| S004 | Dũng | 2026 |

Looking at this table, we can ask two questions:

- **How many attributes describe each student?** There are three attributes: `student_id`, `full_name`, `cohort_year`. That is the **degree** (also called *arity*) of the relation.
- **How many students are currently represented as data tuples?** There are four tuples. That is the number of tuples, or the **cardinality** of the relation.

Thus, at the observed point in time, the `Students` relation has **degree 3** and **cardinality 4**. These two numbers answer completely different questions: **how many attributes the structure has** and **how many tuples the data state holds**.

### Learning Objectives

After this lesson, you will be able to:

1. Correctly determine the degree and cardinality of a relation from a schema and sample data.
2. Distinguish a relation schema, data tuple, attribute, and an attribute's value set.
3. Predict degree and tuple counts after selection, projection, Cartesian product, and join operations.
4. Use SQL to count rows, count non-`NULL` values, count distinct values, and recognize row multiplication in joins.
5. Distinguish set-theoretic relations from tables/query results under SQL semantics, while avoiding confusion with cardinality in entity relationships.

## 2. Relation, Schema, Attribute, and Tuple

In the relational model, a **relation** is a set of **tuples** sharing the same set of attributes. Each attribute has a name and a corresponding **domain**. In the theoretical model, a tuple specifies a value for each attribute; every tuple in the same relation conforms to the same schema.

We can write the schema:

```text
Students(student_id, full_name, cohort_year)
```

Where:

| Component | In the `Students` example | Meaning |
|---|---|---|
| Relation name | `Students` | Identifies the set of tuples |
| Attributes | `student_id`, `full_name`, `cohort_year` | Characteristics being described |
| Domains | Student ID, name string, integer year | Valid values per type/constraints |
| A tuple | `(S001, An, 2025)` | A combination of values matching the schema |
| Relation instance | The four existing tuples | Actual data at a point in time |
| Relation schema | List of attributes and types/constraints | Relatively stable structural description |

If we denote the domains as `D₁`, `D₂`, `D₃`, the `Students` relation is modeled as a subset of the Cartesian product:

\[
Students \subseteq D_{student\_id}\times D_{full\_name}\times D_{cohort\_year}.
\]

This means each tuple has one value corresponding to each attribute; **it does not mean** every possible combination of values is a valid student. Only tuples that actually belong to the relation and satisfy constraints appear.

In pure relational theory:

- No two tuples are **completely identical** in the same relation because a relation is a **set**.
- Row display order carries no meaning. To get a display order in SQL, `ORDER BY` must be used.
- Attributes have names; presenting tuples in column order is a convenient convention, not an intrinsic row ordering.
- Each attribute has a domain. The number of possible values in that domain **differs** from the number of tuples currently in the relation.

In a relational DBMS using SQL, tables typically embody the idea of relations but add practical details such as `NULL`, storage mechanisms, access permissions, and **multiset (bag)** semantics for query results. We will distinguish these later.

## 3. Degree of a Relation (*degree/arity*)

The **degree** is the number of **attributes** in a relation schema. If:

\[
R(A_1,A_2,\ldots,A_n)
\]

then:

\[
\operatorname{degree}(R)=n.
\]

Example:

| Relation | Schema | Degree |
|---|---|---:|
| `Students` | `(student_id, full_name, cohort_year)` | 3 |
| `Courses` | `(course_id, course_title)` | 2 |
| `Enrollments` | `(student_id, course_id)` | 2 |
| `AcademicYears` | `(year)` | 1 |

A relation of degree 1 is called a **unary relation**; degree 2 is a **binary relation**; degree 3 is a **ternary relation**. In this context, those terms describe **the number of attributes of the relation**.

### 3.1. Degree Belongs to Structure, Independent of Student Count

The schema `Students(student_id, full_name, cohort_year)` has degree 3 whether:

- No students have been entered yet.
- 4 students have been entered.
- 40,000 students have been entered.

Adding or deleting **tuples** does not change the degree. The degree changes only when the designed attribute set of the relation changes—such as adding `email` to the schema:

```text
Before: Students(student_id, full_name, cohort_year)         -> degree 3
After:  Students(student_id, full_name, cohort_year, email)  -> degree 4
```

In SQL, a schema-altering operation like `ALTER TABLE ... ADD COLUMN` can add a column; adding a column does not by itself increase the row count.

### 3.2. Same Degree Does Not Mean Same Meaning

`Courses(course_id, course_title)` and `Enrollments(student_id, course_id)` both have degree 2, yet differ in attribute names, domains, and business meaning.

You cannot conclude two relations can be combined with `UNION` merely because they have the same degree. Operands of union in relational algebra must also be **compatible in attributes and domains** according to the rules of the model in use; in SQL, corresponding columns must be type-compatible according to the DBMS rules.

### 3.3. Table Degree vs. Query Result Degree

A query can return **fewer or more columns** than a source table:

```sql
-- 1 column in result: degree 1
SELECT cohort_year FROM students;

-- 2 columns in result: degree 2
SELECT student_id, full_name FROM students;

-- 3 columns in result: degree 3
SELECT student_id, full_name, cohort_year FROM students;

-- 1 result column, even with aggregation: degree 1
SELECT COUNT(*) AS total_students FROM students;
```

Count the **output expressions in the `SELECT` list** to determine the actual column count of a result, after accounting for `*` expansion rules, joins, and duplicate column names. Do not apply the source table's column count to every query.

## 4. Cardinality of a Relation: Number of Tuples at a Point in Time

The **cardinality** of a relation is the number of tuples currently belonging to that relation. Notation:

\[
|R| = \text{number of tuples in }R.
\]

With the initial `Students` data:

\[
|Students|=4,\qquad \operatorname{degree}(Students)=3.
\]

If `(S005, Hà, 2026)` is added, cardinality increases to **5** while degree remains **3**. If `S003` is deleted, cardinality decreases by one. If the table is empty, cardinality is **0**, while the schema's degree remains **3**.

### 4.1. Cardinality Is Not Maximum Capacity

The value `|Students| = 4` only states there are **four current tuples**. It does not mean the database can only store four tuples or that the `student_id` domain has only four values.

A table can grow in tuple count as users insert data. Actual storage consumption also depends on individual tuple sizes, data types, indexes, management structures, and system limits, not just tuple count.

### 4.2. Different Times or Transactions May Observe Different Cardinalities

DBMSs have transactions and concurrency control mechanisms. For example, while one transaction is inserting a student without having run `COMMIT` yet, another connection may not see the new tuple, depending on isolation level and the query's data snapshot. Thus, when asking "how many rows exist right now?", you must specify **the data state observed by that transaction/query**.

This is a direct application of cardinality in the transactions and concurrency topics of `DATABASE_FUNDAMENTALS`.

### 4.3. Degree and Cardinality Are Independent

| Operation | Degree of `Students` | Cardinality of `Students` |
|---|---:|---:|
| Newly created table, no tuples yet | 3 | 0 |
| Insert 4 valid tuples | 3 | 4 |
| Insert 1 more valid tuple | 3 | 5 |
| Delete 2 tuples | 3 | 3 |
| Add attribute `email` | 4 | 3 |
| Update one student's name | 4 | 3 |

The example assumes each operation succeeds without other concurrent operations changing the tuple count.

## 5. Preparing Hands-On Data with SQL

The following three tables form a small model: students, courses, and enrollments between students and courses. The syntax fits PostgreSQL and many SQL DBMSs with corresponding support; some products may need minor adjustments.

```sql
CREATE TABLE students (
    student_id VARCHAR(4) PRIMARY KEY,
    full_name VARCHAR(60) NOT NULL,
    cohort_year INTEGER NOT NULL CHECK (cohort_year >= 2000)
);

CREATE TABLE courses (
    course_id VARCHAR(3) PRIMARY KEY,
    course_title VARCHAR(100) NOT NULL
);

CREATE TABLE enrollments (
    student_id VARCHAR(4) NOT NULL,
    course_id VARCHAR(3) NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);

INSERT INTO students (student_id, full_name, cohort_year) VALUES
    ('S001', 'An',   2025),
    ('S002', 'Bình', 2025),
    ('S003', 'Chi',  2026),
    ('S004', 'Dũng', 2026);

INSERT INTO courses (course_id, course_title) VALUES
    ('C01', 'Cơ sở dữ liệu'),
    ('C02', 'SQL cơ bản');

INSERT INTO enrollments (student_id, course_id) VALUES
    ('S001', 'C01'),
    ('S001', 'C02'),
    ('S002', 'C01'),
    ('S003', 'C01');
```

Primary key constraints ensure student/course IDs do not repeat and each `(student_id, course_id)` pair appears at most once. Foreign keys ensure student/course IDs in enrollments exist in their respective tables. These constraints support integrity as data grows.

The relationships can be illustrated as a diagram:

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : registers
    COURSES ||--o{ ENROLLMENTS : contains
    STUDENTS {
        string student_id PK
        string full_name
        int cohort_year
    }
    COURSES {
        string course_id PK
        string course_title
    }
    ENROLLMENTS {
        string student_id PK,FK
        string course_id PK,FK
    }
```

Right after running all statements:

| Table | Degree (columns) | Cardinality (rows) | Meaning of each row |
|---|---:|---:|---|
| `students` | 3 | 4 | One student |
| `courses` | 2 | 2 | One course |
| `enrollments` | 2 | 4 | One student–course pair |

Specifically, `enrollments` has **4 tuples** yet involves only **3 students**: `S001` appears in two enrollment tuples, while `S004` has no enrollment tuples yet. Counting enrollment tuples is not synonymous with counting students.

## 6. How to Count Rows in SQL and Why Confusion Happens

### 6.1. `COUNT(*)`: Counting Rows in the Input Before Aggregation

```sql
SELECT COUNT(*) AS total_students
FROM students;
```

Result:

| total_students |
|---:|
| 4 |

`COUNT(*)` counts every row examined, even if some columns may be `NULL`. In this example, the returned value is **4**, matching the current cardinality of `students` because the table uses a primary key and has no completely duplicate tuples.

**Distinguish the two items being counted:** the source relation `students` has **4 tuples**; meanwhile, the result of the aggregate query itself has **1 row and 1 column**. The value **4 inside the cell** is not the row count of the query result.

If the table is empty, `SELECT COUNT(*) FROM students` (without `GROUP BY`) still returns **one row** containing the value **0**.

### 6.2. `COUNT(column)`: Counting Non-`NULL` Values

```sql
SELECT COUNT(cohort_year) AS years_present
FROM students;
```

The current result is **4** because the schema specifies `cohort_year NOT NULL`.

However, when counting a column in another table that can contain `NULL`, `COUNT(column)` ignores rows where the expression being counted is `NULL`. Therefore:

- `COUNT(*)` counts rows.
- `COUNT(column)` counts rows having a **non-`NULL` value** in that column.
- `COUNT(DISTINCT column)` counts **distinct non-`NULL` values** in that column.

These are three quantities that can differ significantly.

### 6.3. `COUNT(DISTINCT ...)`: Counting Distinct Values

```sql
SELECT COUNT(DISTINCT cohort_year) AS distinct_cohorts
FROM students;
```

The result is **2**, because only years `2025` and `2026` appear. That is the **number of distinct values of an attribute**, not the cardinality of the `students` relation.

```sql
-- Returns 2 rows, one row per year.
SELECT DISTINCT cohort_year
FROM students
ORDER BY cohort_year;
```

| cohort_year |
|---:|
| 2025 |
| 2026 |

In this query, the result has **degree 1** and **2 rows**. By contrast, the query:

```sql
SELECT cohort_year
FROM students
ORDER BY cohort_year;
```

returns **4 rows**: `2025`, `2025`, `2026`, `2026`. Do not confuse the number of distinct years with the number of students. The `ORDER BY` clause only sorts presentation; it does not change the row count.

### 6.4. `WHERE`: Counting the Subset Satisfying a Condition

```sql
SELECT COUNT(*) AS students_2025
FROM students
WHERE cohort_year = 2025;
```

The returned value is **2**, because only `S001` and `S002` satisfy the condition. This is the row count of the **filtered set**, not the row count of the entire table.

## 7. Set-Theoretic Relations and SQL Results Are Not Identical

In the mathematical relational model, a relation is a **set**, so it contains no two identical tuples. Projection also produces a set, thereby eliminating duplicate tuples after dropping attributes.

For example, the relational algebra projection:

\[
\pi_{cohort\_year}(Students)
\]

has only two tuples `(2025)` and `(2026)`; degree is 1, cardinality is 2.

In SQL, `SELECT cohort_year FROM students` **allows identical rows in the result by default**. SQL is often described as having **bag/multiset semantics** for query results: `2025` can appear twice, and `2026` appears twice. `DISTINCT` is needed to remove duplicate rows in the output.

| Expression | Columns | Rows/tuples | Why? |
|---|---:|---:|---|
| Base relation `Students` | 3 | 4 | Four students |
| Relational algebra `π_cohort_year(Students)` | 1 | 2 | Set projection removes duplicate tuples |
| SQL `SELECT cohort_year FROM students` | 1 | 4 | SQL retains duplicate occurrences |
| SQL `SELECT DISTINCT cohort_year FROM students` | 1 | 2 | SQL explicitly removes duplicate records in the result |

An SQL table with no keys or unique constraints can store completely identical rows, even though that does not match the theoretical definition of a relation as a set. Using primary keys and unique keys protects record identity. However, a primary key **does not eliminate valid duplicate values in another column**: two students can still share `cohort_year = 2025`.

Therefore, when studying relational algebra algorithms, apply set semantics; when counting rows of a real SQL query, evaluate `DISTINCT`, `GROUP BY`, `JOIN`, `WHERE`, and `NULL` strictly according to SQL semantics.

## 8. How Do Degree and Cardinality Change Under Relational Algebra?

Relational algebra operates on relations and produces a result relation. Two questions must be answered after each operation: **how many attributes remain in the result?** and **how many tuples can there be?**

Let:

- `R` have degree `n`, cardinality `|R|`.
- `S` have degree `m`, cardinality `|S|`.

### 8.1. Selection (*selection*, denoted σ)

Selection retains tuples satisfying a condition without removing or adding attributes:

\[
\sigma_{cohort\_year=2025}(Students).
\]

The result contains `S001`, `S002`; thus **degree 3**, **cardinality 2**.

General rule:

\[
\operatorname{degree}(\sigma_p(R))=\operatorname{degree}(R),
\qquad 0\leq |\sigma_p(R)|\leq |R|.
\]

Cardinality may stay unchanged if all tuples match, become 0 if none match, or be smaller than the original cardinality if only a subset matches.

### 8.2. Projection (*projection*, denoted π)

Projection keeps only a subset of attributes:

\[
\pi_{student\_id,full\_name}(Students).
\]

The result keeps 2 attributes and still has 4 tuples because all four student IDs differ.

If projecting only `cohort_year`, the set result has only 2 tuples. For set-theoretic projection, if keeping `k` distinct attributes from a relation of degree `n`:

\[
\operatorname{degree}(\pi_{A_1,\ldots,A_k}(R))=k,
\qquad 0\leq |\pi_{A_1,\ldots,A_k}(R)|\leq |R|.
\]

When `R` is non-empty and projection selects at least one attribute, the result cannot be empty. In SQL without `DISTINCT`, the row count of a simple projection generally equals the input row count, even when projected values repeat.

### 8.3. Cartesian Product (*Cartesian product*, denoted ×)

The product pairs **every tuple of R with every tuple of S**. With `Students` (degree 3, 4 tuples) and `Courses` (degree 2, 2 tuples):

\[
\operatorname{degree}(Students\times Courses)=3+2=5,
\qquad |Students\times Courses|=4\times2=8.
\]

The output example consists of eight **combinable** student–course pairs, which does not mean all eight pairs are actual enrollments:

```sql
SELECT s.student_id, s.full_name, s.cohort_year,
       c.course_id, c.course_title
FROM students AS s
CROSS JOIN courses AS c
ORDER BY s.student_id, c.course_id;
```

The additive degree rule applies when attributes of both relations are clearly named/distinguished to avoid conflicts. The multiplicative cardinality rule applies to the Cartesian product of two finite sets. In SQL, `CROSS JOIN` returns a row count equal to the product of the two sides' row counts, including 0 if either side is empty.

### 8.4. Join (*join*) Has No Fixed Tuple Count

A join combines tuples from two relations according to a join condition. With `Students` and `Enrollments`, we join on `student_id`:

```sql
SELECT s.student_id, s.full_name, e.course_id
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.course_id;
```

Result:

| student_id | full_name | course_id |
|---|---|---|
| S001 | An | C01 |
| S001 | An | C02 |
| S002 | Bình | C01 |
| S003 | Chi | C01 |

The `SELECT` result has **3 columns and 4 rows**. Student `S001` appears twice due to having two enrollments; `S004` does not appear because they have enrolled in no courses.

For a natural join in set theory, if two relations share `k` identically named and compatible attributes, the result keeps only one copy of each common attribute:

\[
\operatorname{degree}(R\bowtie S)=n+m-k.
\]

Since `Students` has degree 3, `Enrollments` has degree 2, and both share `student_id`, their natural join has **degree 4**: `student_id`, `full_name`, `cohort_year`, `course_id`. The SQL query above **selects only 3 columns**, so its result has degree 3; the two results differ in the list of retained attributes.

Regarding **tuple count**, a join depends on the number of pairs satisfying the condition. The result can be 0, equal to one side's tuple count, or larger than either side's tuple count if one key matches multiple tuples. There is no general rule saying "JOIN row count equals the smaller table's row count."

**Syntax note:** `NATURAL JOIN` in SQL automatically uses columns with matching names, which can accidentally join on extra conditions if the schema changes. In applications, `JOIN ... ON` with an explicit condition is usually easier to read and control.

### 8.5. Outer Join Can Produce Rows Containing `NULL`

To keep students who have not enrolled in any course, use `LEFT JOIN`:

```sql
SELECT s.student_id, s.full_name, e.course_id
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.course_id;
```

Result:

| student_id | full_name | course_id |
|---|---|---|
| S001 | An | C01 |
| S001 | An | C02 |
| S002 | Bình | C01 |
| S003 | Chi | C01 |
| S004 | Dũng | `NULL` |

The result has **3 columns and 5 rows**. `S004` is retained, and columns from the right table with no matching tuple receive `NULL`. This is SQL's `LEFT JOIN` semantics, which must be distinguished from set operations without `NULL` in the pure relational model.

A counting query clearly illustrates the difference:

```sql
SELECT
    COUNT(*) AS left_join_rows,
    COUNT(e.course_id) AS enrollment_rows,
    COUNT(DISTINCT s.student_id) AS distinct_students
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id;
```

| left_join_rows | enrollment_rows | distinct_students |
|---:|---:|---:|
| 5 | 4 | 4 |

Explanation:

- `COUNT(*) = 5` because it includes the row for student `S004` without an enrollment.
- `COUNT(e.course_id) = 4` because `S004`'s row has `e.course_id = NULL`.
- `COUNT(DISTINCT s.student_id) = 4` because four distinct student IDs appear in the result.

### 8.6. Summary Table of Rules

| Operation | Result degree | Result cardinality |
|---|---|---|
| Selection `σ_p(R)` | Preserves degree of `R` | Does not exceed `|R|` |
| Projection `π_A(R)` (set) | Number of selected attributes | Does not exceed `|R|`; may shrink as duplicate tuples are removed |
| Product `R × S` | `degree(R) + degree(S)` (attributes distinguished) | `|R| × |S|` |
| Natural join `R ⋈ S` | Sum of degrees minus number of merged common attributes | Depends on data and matching condition |
| Union `R ∪ S` (compatible schemas) | Same degree as each side | At least the larger side's cardinality, at most the sum of both sides |
| Difference `R − S` (compatible schemas) | Same degree as `R` | From 0 to `|R|` |

The rules for `∪` and `−` in the table use **set semantics**. SQL operators such as `UNION ALL` and `EXCEPT ALL` have their own multiplicity-preserving rules.

## 9. Counting the Right Entity with JOIN and GROUP BY

Reports typically want not just "how many rows," but **how many students**, **how many enrollments**, or **how many courses**. These quantities are not the same.

### 9.1. Counting Students per Cohort Year

```sql
SELECT cohort_year, COUNT(*) AS total_students
FROM students
GROUP BY cohort_year
ORDER BY cohort_year;
```

| cohort_year | total_students |
|---:|---:|
| 2025 | 2 |
| 2026 | 2 |

The result has **degree 2** and **cardinality 2** (two year groups). Each `total_students` cell is the number of students in the corresponding group.

### 9.2. JOIN Can Multiply How Many Times a Student Appears

If you `JOIN` with `enrollments` and then `COUNT(*)`:

```sql
SELECT s.cohort_year, COUNT(*) AS enrollment_count
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
GROUP BY s.cohort_year
ORDER BY s.cohort_year;
```

| cohort_year | enrollment_count |
|---:|---:|
| 2025 | 3 |
| 2026 | 1 |

The results **3 and 1 are enrollment counts**, not total students by year. Student `S001` contributes twice because they enrolled in two courses; student `S004` does not appear in `INNER JOIN`.

To count **students who have an enrollment** per year:

```sql
SELECT s.cohort_year,
       COUNT(DISTINCT s.student_id) AS students_with_enrollment
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
GROUP BY s.cohort_year
ORDER BY s.cohort_year;
```

The result is `2025 → 2` and `2026 → 1`. To count **all students including those without enrollments**, query `students` directly as in Section 9.1, or use `LEFT JOIN` and pick the appropriate count expression.

**Rule of thumb:** before writing `COUNT`, explicitly state **which entity** a single row represents after each join. Counting rows is a technical operation; counting students or counting enrollments is a business meaning.

## 10. Same-Named Concepts with Different Meanings

### 10.1. Relation "Cardinality" vs. Attribute "Cardinality"

In this lesson, **cardinality of a relation** is the number of tuples, e.g., `|Students| = 4`.

In data analysis and index optimization, people also talk about **cardinality of a column**, typically referring to the number of **distinct values** in that column. For `cohort_year`, the number of distinct values is 2 while the table has 4 rows.

These two usages appear in different contexts. If you only see "cardinality = 2," ask: is it referring to **the number of tuples in a relation** or **the number of distinct values of an attribute**?

### 10.2. Relation Cardinality vs. Relationship Cardinality in ER Modeling

In the Entity–Relationship (*ER*) model, notations like **1:1**, **1:N**, or **N:M** describe **how many objects can associate with each other** under business rules.

For instance, a student can enroll in many courses and a course can have many students: the `Students`–`Courses` relationship is **N:M** and is typically implemented via the `enrollments` table.

This does **not** mean `enrollments` currently has N or M rows, nor does it mean that table has degree N or M. In the sample data, `enrollments` has **degree 2** and **cardinality 4**, while the business relationship is **N:M**.

Similarly, in ER modeling, the "degree of a relationship" sometimes refers to **how many entity types participate** in a relationship (unary, binary, ternary). Do not use that meaning to replace the definition of **degree of a relation in the relational model**, which is the number of attributes.

### 10.3. Column Count and Tuple Count Do Not Determine Storage Size

Two tables both with degree 3 and cardinality 100,000 can consume vastly different storage space if one stores three integers and the other stores long strings. Indexes, tuple width, encoding, compression, MVCC, and the DBMS's storage architecture also affect disk space and processing time.

Degree and cardinality are important **logical** characteristics, yet insufficient on their own to deduce physical storage cost or performance.

## 11. Application in Query Optimization

A query optimizer needs to estimate how many rows pass through filters and joins to choose an execution plan. For instance, a filter retaining 1% of rows may lead to a different access plan than one retaining 90%.

Some tools use terms like `rows`, `estimated rows`, and `actual rows` in execution plans. Distinguish:

- **Degree:** number of output attributes of a query step.
- **Actual cardinality:** number of rows/tuples actually read or produced at a given point and under execution semantics.
- **Estimated cardinality:** number of rows the optimizer predicts based on statistics and assumptions.
- **Final returned row count:** number of rows after all `WHERE`, `JOIN`, `GROUP BY`, `DISTINCT`, `LIMIT`, and other query steps.

Inaccurate estimates can cause the DBMS to choose inefficient join methods or index usage. Statistics may need to be updated using the DBMS's mechanisms. Even so, **counting every single row of a large table accurately** is not always a free operation; cost depends on the DBMS, data storage layout, and query conditions.

## 12. Common Conceptual Mistakes

**"A table with 3 columns and 4 rows has degree 4."** Wrong. Degree is **3** because there are three attributes; cardinality is **4** because there are four tuples.

**"An empty relation has degree 0."** Wrong. An empty relation still has a schema. An empty `Students` table has cardinality 0, yet its degree is still 3.

**"Any two relations with the same degree can always be UNIONed."** Wrong. Attributes/types and data semantics must also be compatible.

**"SELECT on one column always returns as many rows as there are distinct values."** Wrong under default SQL. `SELECT cohort_year` returns 4 rows; only `SELECT DISTINCT cohort_year` returns 2 rows.

**"JOIN always returns fewer rows than the source table."** Wrong. One tuple on the left can match multiple tuples on the right, making a value appear multiple times; outer joins also include unmatched rows.

**"COUNT(*) equals COUNT(column) in all cases."** Wrong if the column can be `NULL`, especially after a `LEFT JOIN`.

**"Cardinality 1:N is the tuple count of the N table."** Wrong. `1:N` in ER modeling describes a relationship constraint, not a current row count.

**"Degree 3 and cardinality 10,000 are enough to predict storage size."** Wrong. It also depends on row width, data types, indexes, and how the DBMS stores data.

## 13. Self-Practice

### Exercise 1: Identifying Degree and Cardinality

Given the relation:

| item_id | item_name | unit_price | in_stock |
|---|---|---:|---|
| P1 | Bút | 5000 | true |
| P2 | Vở | 12000 | true |
| P3 | Thước | 8000 | false |

**Question:** What are the degree and cardinality of the relation? If all rows are deleted, what is the degree?

*Answer:* Degree **4**, cardinality **3**; when all rows are deleted, degree remains **4**, cardinality becomes **0**.

### Exercise 2: Selection and Projection

From `Students`, consider:

\[
\sigma_{cohort\_year=2026}(Students)
\quad\text{and}\quad
\pi_{cohort\_year}(Students).
\]

**Question:** What are the degree and cardinality of each result in relational algebra?

*Answer:* Selection has **degree 3, cardinality 2** (`S003`, `S004`). Projection has **degree 1, cardinality 2** (tuples `2025`, `2026`).

### Exercise 3: Cartesian Product

`Courses` has degree 2, cardinality 2. `Students` has degree 3, cardinality 4. Assume attribute names are clearly distinguished.

**Question:** What are the degree and cardinality of `Students × Courses`? Is it the table of real enrollments?

*Answer:* Degree **5**, cardinality **8**. This is all possible combinations, not eight real enrollments. Real enrollments are recorded in `Enrollments`.

### Exercise 4: JOIN and COUNT

After running a `LEFT JOIN` from `students` to `enrollments`, there are 5 rows, where `S004` has no enrollment. Explain why:

```sql
COUNT(*)                   -- 5
COUNT(e.course_id)         -- 4
COUNT(DISTINCT s.student_id) -- 4
```

*Answer:* `COUNT(*)` counts the unmatched row as well; `COUNT(e.course_id)` skips the `NULL` value in `S004`'s row; `COUNT(DISTINCT s.student_id)` counts only distinct student IDs.

### Exercise 5: Reading Business Requirements

The center wants a report on "Number of students per cohort year," but the following query gives 3 students in 2025:

```sql
SELECT s.cohort_year, COUNT(*)
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
GROUP BY s.cohort_year;
```

**Question:** Where is the discrepancy, and how can it be fixed?

*Answer:* The query counts **enrollment tuples**, causing `S001` to be counted twice while omitting `S004` who has not enrolled. To count **all students per year**, query the `students` table directly and `GROUP BY cohort_year`. If you only want **students who have enrolled**, use `COUNT(DISTINCT s.student_id)` over the `INNER JOIN`.

## 14. Key Takeaways

- **Degree (*degree/arity*)** = **number of attributes** in the relation schema.
- **Cardinality** = **number of tuples** in the relation at a point in time.
- Adding/deleting **rows** usually changes cardinality; adding/deleting **attributes** changes degree.
- In relational algebra, tuples form a set and projection removes duplicate tuples; in SQL, `SELECT` generally keeps duplicate rows unless `DISTINCT` or another deduplicating operation is used.
- After a `JOIN`, identify what each row represents before applying `COUNT(*)`, `COUNT(column)`, or `COUNT(DISTINCT column)`.
- Attribute *cardinality*, ER relationship *cardinality*, and relation *cardinality* belong to **different contexts**.

These two small concepts form the foundation for reading table schemas, understanding SQL queries, reasoning about data transformations in relational algebra, and analyzing query execution results in a database management system.
