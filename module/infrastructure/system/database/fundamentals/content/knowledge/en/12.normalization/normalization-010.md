# Multivalued Dependencies and Introduction to Fourth Normal Form (4NF)

A **Basic SQL** course has two qualified instructors and three recommended books. The instructor list and book list are **independent**: assigning an instructor to the course does not determine which books are recommended; conversely, recommended books do not depend on who teaches.

If the system stores all three pieces of info in a table `(course_id, instructor_id, book_id)`, that course needs **6 rows** to represent both lists completely: 2 instructors × 3 books. Adding a fourth book requires inserting two rows; adding a third instructor requires inserting three rows. These duplicate rows appear even though **no ordinary functional dependency forces a descriptive column to repeat**.

This scenario introduces **multivalued dependencies (MVDs)** and **Fourth Normal Form (4NF)**. 4NF broadens normalization thinking: instead of asking only "which attributes determine which attributes," also ask **"are we combining two independent sets of values into the same relation?"**.

This lesson belongs to the **Data Normalization** chapter of the **DATABASE_FUNDAMENTALS** module. Knowledge of keys, relations, functional dependencies, SQL, transactions, integrity constraints, and queries helps perform proper decomposition, avoid row multiplication, and preserve business meaning.

After this lesson, you can:

- Distinguish a functional dependency `X → Y` from a multivalued dependency `X ↠ Y`.
- Recognize situations where two multi-valued attributes are **conditionally independent given the same object**.
- Explain why a relation can be in **BCNF yet not in 4NF**.
- State the 4NF condition and distinguish trivial from non-trivial MVDs.
- Decompose a 4NF-violating relation into separate tables and explain the **lossless join** condition.
- Recognize cases where you **must not decompose** because the relationship among values carries real business meaning.
- Write PostgreSQL DDL and queries, verify insertion–update–deletion anomalies, and avoid miscounting after `JOIN`.

## 1. The problem: one course with two independent lists

Suppose a training center has these entities:

- **Course:** `C01` — Basic SQL.
- **Qualified instructors:** `T01` — An, `T02` — Bình.
- **Recommended books:** `B01` — Intro to SQL, `B02` — Relational Model, `B03` — Practical SQL.

**Confirmed business rule for the example:** instructors are assigned to a course **independently** of the book list. Every instructor in the qualified set can use the **entire list** of recommended books; there is no "instructor-specific book."

An initial design might be:

| course_id | instructor_id | book_id |
| --- | --- | --- |
| C01 | T01 | B01 |
| C01 | T01 | B02 |
| C01 | T01 | B03 |
| C01 | T02 | B01 |
| C01 | T02 | B02 |
| C01 | T02 | B03 |

Suppose `(course_id, instructor_id, book_id)` is the primary key. No two rows are completely identical. Yet the data actually describes **two independent link sets**:

```text
C01 → instructor set: {T01, T02}
C01 → book set:       {B01, B02, B03}

Stored triples:
{C01} × {T01, T02} × {B01, B02, B03}
```

Row count is:

\[
2 \times 3 = 6
\]

If a course has \(m\) instructors and \(n\) books, the merged table needs \(m \times n\) rows when **every combination is valid and represented**. With 10 instructors and 20 books, that is 200 rows instead of 10 + 20 link rows in two separate tables.

**Key point:** the problem is not repeating instructor names or book titles. We already used **IDs** instead of names; redundancy still exists because **two independent lists are stored as a Cartesian product**.

## 2. Insertion, update, and deletion anomalies from merging value sets

Treat the three-column table in section 1 as the **sole source of truth**.

### 2.1. Insertion anomaly when adding an instructor

The center adds instructor `T03` to course C01. To keep the table representing all instructor–book combinations completely, you must insert:

```text
(C01, T03, B01)
(C01, T03, B02)
(C01, T03, B03)
```

We want to record **one fact**: "T03 is qualified to teach C01," yet must create **three rows**. Forgetting `(C01, T03, B03)` leaves the table incomplete under the confirmed independence rule.

### 2.2. Insertion anomaly when adding a book

When adding book `B04`, the system must insert `(C01, T01, B04)` and `(C01, T02, B04)` — plus the combination with T03 if T03 was added earlier.

If a course **has instructors but no books selected yet**, a three-column table with all three IDs `NOT NULL` **cannot store the instructor list at all**. You are forced to have a book just to record a fact independent of books.

### 2.3. Deletion anomaly

Suppose we want to drop book B01 from the recommended list. You must delete **every row of C01 with B01**; deleting only `(C01, T01, B01)` leaves `(C01, T02, B01)` and creates an incomplete combination inconsistent with the independence semantics.

Conversely, deleting all rows of one instructor can wipe out book info if that was the last instructor. **The lifecycle of one list unnecessarily depends on the other list.**

### 2.4. What form does the "update" anomaly take?

In this design, changing one fact about an instructor–course link typically forces **bulk** edits across combinations. Reassigning instructor T01 to T04 requires updating multiple rows for C01. Incomplete updates leave missing or spurious combinations. This is a consistency maintenance issue even though the table stores only IDs and copies no descriptive attributes.

## 3. Recap of functional dependencies: `X → Y`

A **functional dependency (FD)** `X → Y` means: for any two valid rows, **if they have the same X value, they must have the same Y value**.

For example, table `courses(course_id, title)` has the rule:

```text
course_id → title
```

Each course ID determines one current title.

In the merged relation `CourseInstructorBook(course_id, instructor_id, book_id)`, there is **no** dependency:

```text
course_id → instructor_id   -- FALSE: C01 has multiple instructors.
course_id → book_id         -- FALSE: C01 has multiple books.
```

Course C01 has multiple `instructor_id` values and multiple `book_id` values, so FDs cannot describe these multi-valued sets.

In the **example model**, absent additional business rules, a unique triple is identified only by **all three columns**:

```text
(course_id, instructor_id, book_id) is the candidate key.
```

There is no non-trivial FD with a non-superkey left-hand side. Thus the table **satisfies BCNF** under the assumed FDs, yet still stores many redundant combinations. That motivates learning a new kind of dependency.

## 4. What is a multivalued dependency `X ↠ Y`?

A **multivalued dependency** `X ↠ Y` in relation \(R\) states that, **for each value of X**, the set of related Y values **does not depend** on the remaining attributes of the relation (outside X and Y).

Let:

- `X = course_id`
- `Y = instructor_id`
- `Z = book_id`

We assume:

```text
course_id ↠ instructor_id
course_id ↠ book_id
```

Interpretation:

> For a specific course, the course's instructor set is independent of its book set. If an instructor belongs to the course and a book belongs to the course, **their combination must appear** in the three-column relation, because this table merely combines two independent lists.

### Comparing FDs and MVDs

| Criterion | Functional dependency `X → Y` | Multivalued dependency `X ↠ Y` |
| --- | --- | --- |
| Meaning | One X value determines **one Y value**. | One X value determines **a set of Y values**, independent of the remaining attributes. |
| Example | `course_id → course_title`. | `course_id ↠ instructor_id` when instructors and books are independent. |
| Count of Y per X | At most one (under FD relation). | Can be many. |
| Nature | Constraint on **equality** of values. | Constraint on **swapping / full combination** across value sets. |
| Primary normal forms | 2NF, 3NF, BCNF. | Especially 4NF. |

**An FD `X → Y` implies the MVD `X ↠ Y`**, yet the converse is **false**. For course C01 with T01 and T02, `course_id ↠ instructor_id` holds while `course_id → instructor_id` is false.

### An MVD does not merely mean "one-to-many"

Saying "each course has many instructors" only describes a **1:N** link. To assert a **non-trivial MVD in a table with multiple attribute groups**, extra information is required: the instructor set is **independent of the rest** of the row, such as recommended books.

A two-column table `course_instructors(course_id, instructor_id)` with a 1:N or M:N link is completely normal. In a relation with only those two attributes, `course_id ↠ instructor_id` is **trivial** by formal definition and **not a 4NF violation**.

## 5. Formal definition via tuple swapping

Consider relation \(R(X,Y,Z)\), where \(X\), \(Y\), \(Z\) are **disjoint** attribute groups whose union is all attributes of \(R\). The MVD \(X \twoheadrightarrow Y\) can be stated as follows:

Whenever two tuples exist:

```text
t1 = (x, y1, z1)
t2 = (x, y2, z2)
```

the relation must also contain the two swapped tuples:

```text
t3 = (x, y1, z2)
t4 = (x, y2, z1)
```

This condition applies across **all valid relation states**, not just a finite sample table.

Example:

```text
Present: (C01, T01, B01)
Present: (C01, T02, B02)

If course_id ↠ instructor_id:
Must have: (C01, T01, B02)
Must have: (C01, T02, B01)
```

Because within C01's scope, instructor choice does not restrict book choice, and vice versa.

### Set-of-pairs view

For each value `x`, let:

- \(Y_x\) be the set of instructors corresponding to `x`.
- \(Z_x\) be the set of books corresponding to `x`.

If both sets are independent under the MVD, the triples for `x` equal the Cartesian product:

\[
R_x = \{x\} \times Y_x \times Z_x.
\]

Thus if \(Y_x\) has \(m\) values and \(Z_x\) has \(n\) values, the merged table must have \(m n\) tuples for `x`, provided neither set is empty.

**Semantic note:** never conclude an MVD simply because sample test data happens to contain all combinations. Independence must be a **business rule** confirmed by an authoritative stakeholder. Current data might happen to be "complete" today while tomorrow a book restricted to one instructor appears.

## 6. Trivial and non-trivial MVDs

In relation `R`, MVD `X ↠ Y` is called **trivial** if:

1. `Y` is a subset of `X`; **or**
2. `X ∪ Y` covers **all attributes of R**.

For example, in `R(course_id, instructor_id)`, the dependency:

```text
course_id ↠ instructor_id
```

is trivial because the two attribute groups already cover the whole relation. This explains why a two-column junction table, with an appropriate composite PK, satisfies 4NF even though each course has multiple instructors.

In `R(course_id, instructor_id, book_id)`:

```text
course_id ↠ instructor_id
```

is **non-trivial**:

- `instructor_id` is not inside `course_id`.
- `course_id + instructor_id` does not cover `book_id`.

Likewise, `course_id ↠ book_id` is non-trivial. When such an MVD exists, we must check **whether the left-hand side is a superkey** to evaluate 4NF.

### Complementation rule

If attribute groups partition \(R = X \cup Y \cup Z\) with \(Z = R - (X \cup Y)\), then:

\[
X \twoheadrightarrow Y
\quad \Longleftrightarrow \quad
X \twoheadrightarrow Z.
\]

In the three-column table, `course_id ↠ instructor_id` implies the complement dependency `course_id ↠ book_id`. This makes sense: both sets are described as mutually independent.

## 7. Why can BCNF still be insufficient?

**BCNF (Boyce–Codd Normal Form)** focuses on **functional dependencies**. A relation is in BCNF if for every non-trivial FD `X → Y`, `X` is a **superkey**.

**4NF** extends the analogous condition to **multivalued dependencies**:

> A relation is in **Fourth Normal Form (4NF)** when for **every non-trivial MVD `X ↠ Y`** holding on the relation, **`X` must be a superkey**.

In `CourseInstructorBook`:

- The candidate key is `(course_id, instructor_id, book_id)` in the example.
- `course_id` is **not a superkey**: multiple rows share `course_id = 'C01'`.
- There is a non-trivial MVD `course_id ↠ instructor_id` by the independence assumption.
- Because the left-hand side is not a superkey, the table **violates 4NF**.

Even so, since there are no non-trivial FDs with a non-superkey LHS, the table **still satisfies BCNF**. This is a classic illustration:

```text
No FD violations to fix under BCNF
≠
No redundancy left from independent value sets
```

### How is 4NF stronger than BCNF?

Because an FD is a special case of an MVD, 4NF also satisfies all conditions BCNF imposes on FDs. Therefore **reaching 4NF implies reaching BCNF**, whereas **reaching BCNF does not guarantee reaching 4NF**.

| Normal form | Focus of the lesson | Typical redundancy |
| --- | --- | --- |
| 1NF | Attribute values represented in proper relational structure. | Lists of multiple independent values stuffed into one cell. |
| 2NF | Partial functional dependencies on candidate keys. | Course attributes copied into every enrollment with a composite key. |
| 3NF | Functional dependencies and candidate keys per 3NF condition. | Department name repeating by department ID in employees table. |
| BCNF | Every LHS of a non-trivial FD is a superkey. | FD-driven redundancy still allowed by 3NF in some models. |
| **4NF** | Every LHS of a non-trivial MVD is a superkey. | Two independent multi-valued sets stored as all combinations. |

Higher normal forms have their own formal criteria; never use the table above as a mechanical splitting recipe while ignoring business meaning.

## 8. Decomposing to 4NF: separating two independent relations

From relation:

```text
CourseInstructorBook(course_id, instructor_id, book_id)
```

we decompose into:

```text
CourseInstructors(course_id, instructor_id)
CourseBooks(course_id, book_id)
```

Each row in `CourseInstructors` represents **one instructor in a course's qualified list**. Each row in `CourseBooks` represents **one book in a course's recommended list**.

| course_id | instructor_id |
| --- | --- |
| C01 | T01 |
| C01 | T02 |

| course_id | book_id |
| --- | --- |
| C01 | B01 |
| C01 | B02 |
| C01 | B03 |

Now only:

\[
2 + 3 = 5
\]

link rows are needed instead of 6 combinations. With 10 instructors and 20 books, 30 rows are needed instead of 200 rows, aside from instructor/book entity rows stored in their own tables under both designs.

### Essence of the split

```mermaid
flowchart TD
    A["Merged relation<br/>CourseInstructorBook<br/>(course_id, instructor_id, book_id)"]
    A -->|"Project course_id, instructor_id"| B["CourseInstructors<br/>PK (course_id, instructor_id)"]
    A -->|"Project course_id, book_id"| C["CourseBooks<br/>PK (course_id, book_id)"]
    B --> D["Each instructor recorded once / course"]
    C --> E["Each book recorded once / course"]
```

In the new design:

- Adding T03 to C01: **one row** in `CourseInstructors`.
- Adding B04 to C01: **one row** in `CourseBooks`.
- Dropping B01 from C01: **one row** deleted from `CourseBooks`.
- Having instructors before selecting books: still able to represent the instructor list.
- Having books before assigning instructors: still able to represent the book list.

This decomposition frees the **separate lifecycles of the two sets**, matching the business independence assumption.

## 9. When is the decomposition a lossless join?

In relational theory, decomposing \(R(X,Y,Z)\) into \(R_1(X,Y)\) and \(R_2(X,Z)\) is a **lossless-join decomposition** under the assumed constraints if `R` can be reconstructed exactly via natural join:

\[
R = \pi_{X,Y}(R) \bowtie \pi_{X,Z}(R).
\]

In the example:

```text
R1 = {(C01,T01), (C01,T02)}
R2 = {(C01,B01), (C01,B02), (C01,B03)}

R1 JOIN R2 on course_id
= the six triples of the original R.
```

**Why the join is exact:** the MVD guarantees that **every combination of the two sets** for a given `course_id` is a valid tuple in the original relation. Therefore, joining the two projections creates no spurious combinations.

If **no** MVD holds, joining can generate **spurious tuples**. That is why independence must be confirmed prior to decomposition, not merely inferred from seeing two attributes both have multiple values.

### Subtlety when one set is empty

If course C01 has instructors yet **no books selected yet**, the three-column relation cannot store any triple for C01 while keeping all three IDs `NOT NULL`. After splitting tables, `CourseInstructors` can store instructors while `CourseBooks` stays empty.

Then an `INNER JOIN` of the two tables returns **zero rows** for C01. This is not a decomposition bug: the new design **can represent an additional valid business state** that the merged table could not represent. When displaying both lists, you should normally read them **independently** instead of always joining them into triples.

## 10. PostgreSQL example: creating tables and migrating data

This section uses **PostgreSQL** syntax, runnable in an empty test database. First create the independent entities.

```sql
CREATE TABLE courses (
    course_id VARCHAR(12) PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE instructors (
    instructor_id VARCHAR(12) PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE books (
    book_id VARCHAR(12) PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

INSERT INTO courses (course_id, title)
VALUES ('C01', 'Basic SQL');

INSERT INTO instructors (instructor_id, full_name)
VALUES ('T01', 'An'), ('T02', 'Bình');

INSERT INTO books (book_id, title)
VALUES
    ('B01', 'Intro to SQL'),
    ('B02', 'Relational Model'),
    ('B03', 'Practical SQL');
```

Create the **merged table to illustrate the problem**, with a three-column PK and FKs to prevent non-existent IDs:

```sql
CREATE TABLE course_instructor_book_flat (
    course_id VARCHAR(12) NOT NULL REFERENCES courses(course_id),
    instructor_id VARCHAR(12) NOT NULL
        REFERENCES instructors(instructor_id),
    book_id VARCHAR(12) NOT NULL REFERENCES books(book_id),
    PRIMARY KEY (course_id, instructor_id, book_id)
);

INSERT INTO course_instructor_book_flat
    (course_id, instructor_id, book_id)
VALUES
    ('C01', 'T01', 'B01'),
    ('C01', 'T01', 'B02'),
    ('C01', 'T01', 'B03'),
    ('C01', 'T02', 'B01'),
    ('C01', 'T02', 'B02'),
    ('C01', 'T02', 'B03');
```

The primary key blocks duplicate rows, yet **does not enforce completeness of all combinations**: the DBMS still lets you delete one triple without violating the PK, even though the MVD semantics break.

### Create the two tables after decomposition

```sql
CREATE TABLE course_instructors (
    course_id VARCHAR(12) NOT NULL
        REFERENCES courses(course_id),
    instructor_id VARCHAR(12) NOT NULL
        REFERENCES instructors(instructor_id),
    PRIMARY KEY (course_id, instructor_id)
);

CREATE TABLE course_books (
    course_id VARCHAR(12) NOT NULL
        REFERENCES courses(course_id),
    book_id VARCHAR(12) NOT NULL REFERENCES books(book_id),
    PRIMARY KEY (course_id, book_id)
);
```

Use `SELECT DISTINCT` to extract link pairs from the validated merged table:

```sql
INSERT INTO course_instructors (course_id, instructor_id)
SELECT DISTINCT course_id, instructor_id
FROM course_instructor_book_flat;

INSERT INTO course_books (course_id, book_id)
SELECT DISTINCT course_id, book_id
FROM course_instructor_book_flat;
```

The junction tables have **composite keys** and FKs, so:

- One course can have multiple instructors/books.
- One instructor or book can relate to multiple courses.
- The same `(course_id, instructor_id)` pair cannot appear twice.
- The same `(course_id, book_id)` pair cannot appear twice.
- Non-existent instructor/book/course IDs cannot be inserted while FKs are enforced.

**In a real application, do not keep both the merged table and the two new tables as three concurrently updated sources of data.** The merged table here is solely for migration practice. After reconciling and switching read/write paths, designate the authoritative source of truth clearly.

## 11. Testing operations on the 4NF design

With two independent tables, adding an instructor or book requires no cross-product combinations.

### Add a new instructor

```sql
INSERT INTO instructors (instructor_id, full_name)
VALUES ('T03', 'Chi');

INSERT INTO course_instructors (course_id, instructor_id)
VALUES ('C01', 'T03');
```

Inserting **one link row** suffices, even though C01 already has three books.

### Add a new book

```sql
INSERT INTO books (book_id, title)
VALUES ('B04', 'Advanced SQL');

INSERT INTO course_books (course_id, book_id)
VALUES ('C01', 'B04');
```

C01's book count increases by one, rather than inserting a row for **every instructor**.

### Remove a book from the course list

```sql
DELETE FROM course_books
WHERE course_id = 'C01'
  AND book_id = 'B01';
```

This operation **does not delete book entity B01 from `books`** and does not affect the instructor set. B01 can still be recommended for another course.

### Query each set separately

```sql
SELECT ci.course_id, i.instructor_id, i.full_name
FROM course_instructors AS ci
JOIN instructors AS i
  ON i.instructor_id = ci.instructor_id
WHERE ci.course_id = 'C01'
ORDER BY i.instructor_id;

SELECT cb.course_id, b.book_id, b.title
FROM course_books AS cb
JOIN books AS b
  ON b.book_id = cb.book_id
WHERE cb.course_id = 'C01'
ORDER BY b.book_id;
```

These are two queries matching the two questions **"Who can teach?"** and **"Which books exist?"**. There is no need to `JOIN` both lists together if the UI simply displays them independently.

## 12. When does `JOIN`ing the two 4NF tables reproduce triples?

If you genuinely want to reconstruct combinations of the two **independent** sets, use:

```sql
SELECT ci.course_id,
       ci.instructor_id,
       cb.book_id
FROM course_instructors AS ci
JOIN course_books AS cb
  ON cb.course_id = ci.course_id
WHERE ci.course_id = 'C01'
ORDER BY ci.instructor_id, cb.book_id;
```

**Before the `INSERT`/`DELETE` operations in section 11**, when C01 had 2 instructors and 3 books, the query returned 6 triples like the original data. **After** adding T03 and B04 and deleting B01, the sets changed so the result is 3 instructors × 3 books = **9 rows**, no longer the original six.

The benefit of normalization is **not having to store** nine triples persistently. They are generated on demand when **combining the two sets** is requested.

### `JOIN` does not mean each triple is a "book assignment to an instructor"

If the model only asserts **each instructor belongs to the course** and **each book belongs to the course**, the combined result does not automatically mean **instructor T01 must teach using book B01**. Those are two different relationships:

- **Instructor belongs to course**: `CourseInstructor`.
- **Book belongs to course**: `CourseBook`.
- **Instructor assigned a specific book in a course**: may require a dedicated **ternary relation** if the business requires it.

Never convert a mathematical combination generated by `JOIN` into a **business event** the system never recorded.

## 13. Crucial warning: are the two sets truly independent?

Change the business rule: each instructor **chooses their own books to teach** in the same course, so not every instructor uses every book.

Suppose the valid data is:

| course_id | instructor_id | book_id |
| --- | --- | --- |
| C02 | T01 | B01 |
| C02 | T02 | B02 |

Meaning:

- T01 is assigned B01 in course C02.
- T02 is assigned B02 in course C02.
- There is **no** assignment T01–B02 or T02–B01.

If decomposed into:

```text
CourseInstructors:
(C02, T01), (C02, T02)

CourseBooks:
(C02, B01), (C02, B02)
```

and `JOIN`ed on `course_id`, the result is:

| course_id | instructor_id | book_id | In original relation? |
| --- | --- | --- | --- |
| C02 | T01 | B01 | Yes |
| C02 | T01 | B02 | **No** |
| C02 | T02 | B01 | **No** |
| C02 | T02 | B02 | Yes |

The two extra rows are **spurious tuples**. The decomposition **lost information about actual instructor–book assignments**.

In this business scenario, **you cannot assert** `course_id ↠ instructor_id` for the three-column relation in the sense used in the independent example. Hence you must not use that 4NF decomposition to replace the ternary assignment table.

A more appropriate design might be:

```sql
-- Illustrates a meaningful ternary relation structure.
CREATE TABLE course_book_assignments (
    course_id VARCHAR(12) NOT NULL REFERENCES courses(course_id),
    instructor_id VARCHAR(12) NOT NULL
        REFERENCES instructors(instructor_id),
    book_id VARCHAR(12) NOT NULL REFERENCES books(book_id),
    PRIMARY KEY (course_id, instructor_id, book_id)
);
```

Here one row represents **a real assignment**, not a product of two independent lists.

**Core conclusion:** an MVD is a **semantic constraint**, not an observation that two columns happen to have multiple values. If the values are mutually related, splitting incorrectly produces spurious data when `JOIN`ed back.

## 14. How do multivalued dependencies differ from many-to-many relationships?

Two concepts often conflated:

1. **Many-to-many (M:N) relationship:** one entity A relates to many Bs and one B relates to many As. We normally represent this with **one junction table**.
2. **Non-trivial MVD:** within a relation containing multiple attribute groups, **set Y for each X is independent of the remaining attributes Z**.

`course_instructors(course_id, instructor_id)` is a completely normal M:N junction table. Those two columns make up the whole relation. No further decomposition is needed simply because one course has multiple instructors.

A 4NF problem only arises when **two independent sets** are merged into one three-column table (or multiple attribute groups), generating **all combinations**.

### Another example: skills and languages

An employee has:

```text
Skills:    {SQL, Python}
Languages: {Vietnamese, English, Japanese}
```

If skills and languages are **independent**, `employee_skills(employee_id, skill_id)` and `employee_languages(employee_id, language_id)` suit better than `employee_skill_language(employee_id, skill_id, language_id)` having 2 × 3 = 6 rows for one person.

Yet if the business rule is **"which skills the employee can apply in which languages,"** a ternary relation may represent a distinct fact and must not be broken apart merely because it resembles a Cartesian product.

## 15. Checking MVDs against data: detecting signals, not proving laws

In a merged three-column table with a three-column primary key, if MVD `course_id ↠ instructor_id` holds, then for every course having at least one instructor and one book:

\[
\operatorname{count}(\text{triples})
=
\operatorname{count}(\text{distinct instructors})
\times
\operatorname{count}(\text{distinct books}).
\]

A PostgreSQL query checking for signs of **missing combinations**:

```sql
SELECT course_id,
       COUNT(*) AS stored_pairs,
       COUNT(DISTINCT instructor_id) AS instructor_count,
       COUNT(DISTINCT book_id) AS book_count,
       COUNT(DISTINCT instructor_id)
         * COUNT(DISTINCT book_id) AS expected_pairs
FROM course_instructor_book_flat
GROUP BY course_id
HAVING COUNT(*) <>
       COUNT(DISTINCT instructor_id)
         * COUNT(DISTINCT book_id);
```

Assuming the table has a three-column PK and all columns `NOT NULL` as in section 10:

- If triple count is **less than** the product of instructor and book counts, current data is **incomplete under the independence assumption**.
- If triple count **equals** the product, that course's data **matches a full combination at inspection time**.

**Never conclude:** "the query returned zero rows ⇒ the MVD is a valid business rule." A table might happen to have all combinations today and tomorrow include an instructor–book pair that is **disallowed**. Data is only supporting evidence; **business definitions** decide whether a dependency is valid.

Verification must include **counterexamples**: ask administrators whether an instructor can have private books, a book can be restricted to certain instructors, or only approved combinations are allowed.

## 16. `JOIN` after decomposition and the risk of miscounting

Even when tables satisfy 4NF, a query with the wrong **grain** can multiply rows. Suppose course C01 has 2 instructors and 3 books. If you join both tables and count:

```sql
-- Counts the wrong target if seeking "instructor count" and "book count".
SELECT c.course_id,
       COUNT(ci.instructor_id) AS counted_instructors,
       COUNT(cb.book_id) AS counted_books
FROM courses AS c
LEFT JOIN course_instructors AS ci
  ON ci.course_id = c.course_id
LEFT JOIN course_books AS cb
  ON cb.course_id = c.course_id
WHERE c.course_id = 'C01'
GROUP BY c.course_id;
```

**Before the data changes in section 11**, this query returns **6** for both columns, instead of 2 instructors and 3 books. Each instructor is counted once per book; each book is counted once per instructor.

One fix is counting distinct keys:

```sql
SELECT c.course_id,
       COUNT(DISTINCT ci.instructor_id) AS instructor_count,
       COUNT(DISTINCT cb.book_id) AS book_count
FROM courses AS c
LEFT JOIN course_instructors AS ci
  ON ci.course_id = c.course_id
LEFT JOIN course_books AS cb
  ON cb.course_id = c.course_id
WHERE c.course_id = 'C01'
GROUP BY c.course_id;
```

However, if only the counts of each set are needed, **aggregate each separately before JOIN** to avoid creating an intermediate product:

```sql
WITH instructor_counts AS (
    SELECT course_id, COUNT(*) AS instructor_count
    FROM course_instructors
    GROUP BY course_id
),
book_counts AS (
    SELECT course_id, COUNT(*) AS book_count
    FROM course_books
    GROUP BY course_id
)
SELECT c.course_id,
       COALESCE(ic.instructor_count, 0) AS instructor_count,
       COALESCE(bc.book_count, 0) AS book_count
FROM courses AS c
LEFT JOIN instructor_counts AS ic
  ON ic.course_id = c.course_id
LEFT JOIN book_counts AS bc
  ON bc.course_id = c.course_id
WHERE c.course_id = 'C01';
```

This directly expresses **two independent metrics**. Using `DISTINCT` in the first query does not substitute for understanding which data represents an instructor, a book, or an assignment triple.

**Distinction:** normalization protects **how facts are stored**; proper aggregation queries protect **how facts are counted**. A 4NF design can still yield wrong reports if SQL authors overlook `JOIN` multiplicity.

## 17. Data types, keys, `NULL`, and tenant scope in 4NF design

Decomposing on MVDs does not bypass standard relational design rules.

### 17.1. Appropriate composite keys

For `course_instructors` and `course_books`, composite keys make sense if:

- A course should not list **the same instructor** twice.
- A course should not list **the same book** twice.
- Multiple **historical add/remove events** do not need to be stored as separate records.

If you need history across repeated instructor assignments, add an `assignment_id` entity and effective timestamps, plus a constraint for **active links**, per business rules. Not every junction table must have an exact two-code-column PK.

### 17.2. `NULL` is not how to store an empty set

In a merged table, avoid setting `book_id = NULL` as an "instructor row with no books" when the true meaning is **no course–book link exists yet**. Creating rows containing `NULL` complicates identification and joins, especially since DBMSs vary in handling `UNIQUE` and `NULL`.

In the split model, **zero rows in `course_books`** is the natural way to represent an empty book list while the instructor list still exists.

### 17.3. Organization scope (*tenant scope*)

If the system serves multiple centers, course code `C01` might be unique only **within each organization**. Then both relations must carry full scope keys:

```text
course_instructors(organization_id, course_id, instructor_id)
course_books(organization_id, course_id, book_id)
```

The MVD may be:

```text
(organization_id, course_id) ↠ instructor_id
```

and the complement dependency for `book_id`.

Composite keys/FKs with proper scope are required to prevent an instructor or course from organization A from being accidentally linked to organization B. Data constraints **do not replace user access authorization**.

### 17.4. Independence can change over time

A course may have **different instructor and book lists by academic term**. If course `C01` uses book set A in 2026 and book set B in 2027, the right dependency scope may be `offering_id` or `(course_id, term_id)`, not simply `course_id`.

To decompose properly, first select the **right granularity at which a fact takes effect**. Using the wrong key lets two split tables look structurally clean while mixing data across different terms.

## 18. Is 4NF the final stop of normalization?

No. 4NF handles one specific dependency class: **non-trivial MVDs**. More complex cases can involve **join dependencies** and **Fifth Normal Form (5NF)**.

Summary of conceptual levels:

- **FD:** one X value determines one Y value.
- **MVD:** one X value determines **a set Y independent** of remaining attributes.
- **Join dependency:** a relation can be reconstructed exactly by joining specific projections; with more than two projections, the structure can go beyond two-way MVD splits.

Non-trivial MVDs in this lesson lead to **decompositions into two projections** with a lossless join. 5NF addresses join dependencies not explained purely by candidate keys and MVD splits.

For **DATABASE_FUNDAMENTALS**, the key skill is recognizing **multiple independent facts stored as a Cartesian product**. You do not need to force every table to "5NF" without identifying the corresponding dependency and verifying business rules.

### Practical benefits and trade-offs of 4NF

| Benefit | Trade-off / point to watch |
| --- | --- |
| Each independent link is stored only once. | Some screens require `JOIN` or multiple queries to display combined data. |
| Adding/removing one set does not force editing the other. | Must clearly confirm relationship type and independence rules from business. |
| Reduces risk of missing combinations in a merged table. | If assignments actually occur per pair, improper splitting loses information. |
| Junction tables typically have clear PK/FKs. | More tables to manage for migrations, indexes, and permissions. |
| Easily stores an empty set while the other still has data. | Reports must watch grain and multiplicity when joining tables. |

**Never decompose for 4NF just to shrink row counts at all costs.** Verify that the two sets are **independent** and that joining the split tables reproduces the exact original relation.

## 19. Workflow to detect and fix 4NF violations

When encountering a table with multiple multi-valued attributes, follow these steps:

1. **Identify one row's grain:** is a triple **a real assignment event** or just a combination of two lists?
2. **List candidate keys:** which value set uniquely identifies a row?
3. **Verify functional dependencies:** are there 2NF, 3NF, or BCNF violations first?
4. **Find multi-valued sets sharing a scope:** e.g., instructors and books per course.
5. **Ask about independence:** does having instructor T01 affect whether book B01 can appear? Are any combinations forbidden?
6. **State the MVD:** if independent, write `course_id ↠ instructor_id` and its complement.
7. **Check non-triviality:** is `Y` inside `X`, or does `X∪Y` cover the whole relation?
8. **Check superkey:** does `X` uniquely identify a row? If not, that signals a 4NF violation.
9. **Propose two projections:** `R1(X,Y)` and `R2(X,Z)` with appropriate keys/FKs.
10. **Prove lossless join under constraints:** test reconstruction and look for spurious tuples; do not rely solely on row counts.
11. **Test independent lifecycles:** add/delete Y without touching Z; can an empty set be represented?
12. **Benchmark queries and migrate:** check reports, indexes, write paths, historical data, and reconciliation plans.

### Business interview questions

- "Can every instructor use every book of the course, or are some books exclusive to one instructor?"
- "When adding an instructor, should they automatically link to the entire book list?"
- "Can books be published before assigning instructors?"
- "Does removing a book change the instructor list?"
- "Does the relationship apply to the general course, each class offering, or each term?"
- "Do specific combinations carry their own data like approval timestamp, approver, or priority?"

If answers show **each combination has its own meaning**, consider keeping a ternary relation or link entity with its own attributes.

## 20. Migrating merged data to two separate tables

When normalizing a running system, do not merely write `CREATE TABLE` and drop the old table. The process must verify **semantics** and **completeness**.

### 20.1. Analyzing existing data

First, confirm with the business that `course_id ↠ instructor_id` truly holds. If not, do not proceed with replacing triples via this split.

Next, check missing combinations using the query in section 15. For incomplete data, ask:

- Were **combinations forgotten** by an earlier data entry system?
- Or is that combination **disallowed** by business rules (meaning the assumed MVD is false)?
- If books or instructors were missing, was that data stored in another source?

**Never auto-"backfill missing combinations" without knowing the rule**, as you might fabricate assignments that never existed.

### 20.2. Creating new tables and copying link pairs

After verification, you can use:

```sql
INSERT INTO course_instructors (course_id, instructor_id)
SELECT DISTINCT course_id, instructor_id
FROM course_instructor_book_flat;

INSERT INTO course_books (course_id, book_id)
SELECT DISTINCT course_id, book_id
FROM course_instructor_book_flat;
```

This illustrates a one-time load into empty target tables. Real systems must account for reruns, duplicate data, transactions, and new records arriving during migration.

### 20.3. Reconciling both link sets

Check that counts of `course_id–instructor_id` and `course_id–book_id` in the new tables match distinct projections of the old table. Then, if the MVD is confirmed and the old table held complete combinations, verify that `JOIN` reconstructs the exact original triples.

You can compare bidirectionally using SQL set operations; in PostgreSQL, one direction looks like:

```sql
-- Triples in original data that fail to reconstruct.
SELECT course_id, instructor_id, book_id
FROM course_instructor_book_flat

EXCEPT

SELECT ci.course_id, ci.instructor_id, cb.book_id
FROM course_instructors AS ci
JOIN course_books AS cb
  ON cb.course_id = ci.course_id;
```

Also check the **reverse direction** to detect **reconstructed triples absent from legacy data**. If the MVD assumption holds and source data was complete, both directions must be empty. However, "new triples" when the legacy source never stored all combinations can indicate a **source anomaly**, rather than proving the split itself is wrong.

### 20.4. Switching write paths and retiring dual sources of truth

After reconciliation:

- Update APIs so adding/removing instructors **updates only `course_instructors`**.
- Adding/removing books **updates only `course_books`**.
- Fix read queries and reports to avoid unnecessary row multiplication.
- Test permissions, FKs, composite keys, and concurrency scenarios.
- Prepare a rollback plan before dropping the legacy merged table.

**Do not operate all three tables as three independent live sources long-term** without an explicit sync mechanism. Doing so recreates the exact redundancy 4NF aims to eliminate.

## 21. Common misconceptions

| Misconception | Truth to remember |
| --- | --- |
| "A course has many instructors ⇒ the table violates 4NF." | A two-column 1:N or M:N link table can fully satisfy 4NF; a **non-trivial** MVD in the relation is needed. |
| "An MVD is an FD with multiple Y values." | An MVD is a condition of **independence and combination swapping**, not just counting multiple values. |
| "If already in BCNF, no redundancy can remain." | A relation can still violate 4NF because MVDs are not captured by FDs. |
| "Seeing all combinations in data guarantees an MVD." | No; that can be coincidence. An MVD must hold in **all valid states** per business rules. |
| "Whenever there are three FKs, split into two tables." | False; a ternary relation may represent **real assignment events** that must not be split. |
| "After splitting, `JOIN` producing many rows means normalization failed." | Not necessarily; `JOIN` can reconstruct **valid product combinations** on demand while storage avoids duplicating them. |
| "A three-column primary key enforces the MVD." | A PK only blocks duplicate triples; it does not force **all valid combinations** to exist. |
| "`NULL` can represent an empty multi-valued set in a merged table." | Normally store link sets in **separate tables**, allowing zero rows for that set. |
| "`COUNT(*)` after two `JOIN`s always counts instructors accurately." | Joining two multi-valued sets multiplies rows \(m\times n\). Count at the right grain or pre-aggregate. |
| "Splitting tables solves all requirements." | Must still design PK/FK, tenant scope, history, statuses, transactions, queries, and access control. |

## 22. Self-check exercises

### Exercise 1 — Counting combinations

Course C10 has **4 instructors** and **5 books**, independent and non-empty. Stored completely in `(course_id, instructor_id, book_id)`, how many rows does C10 need? After splitting into two junction tables, how many rows?

**Hint:** The merged table has \(4\times5=20\) rows. The two junction tables have \(4+5=9\) rows total. Excluding entity records for courses, instructors, and books.

### Exercise 2 — MVD or FD?

C01 has instructors T01 and T02, sharing two books B01 and B02. Under the rule of two independent lists, are `course_id → instructor_id` and `course_id ↠ instructor_id` true or false?

**Hint:** The FD is **false** because C01 has two instructors. The MVD is **true** under the independence and full-combination assumptions.

### Exercise 3 — Identifying a trivial MVD

In table `R(course_id, instructor_id)`, is `course_id ↠ instructor_id` a reason the table violates 4NF?

**Hint:** **No.** This MVD is **trivial** because the two attribute groups cover all of `R`.

### Exercise 4 — BCNF yet not 4NF

Relation `R(Course, Instructor, Book)` has all three columns as PK, no other non-trivial FDs, and `Course ↠ Instructor` holds. `Course` is not a superkey. Is the relation in BCNF and 4NF?

**Hint:** It can be **in BCNF**, yet **not in 4NF** because there is a non-trivial MVD whose left-hand side is not a superkey.

### Exercise 5 — Swapping condition

Given two rows:

```text
(C01, T01, B01)
(C01, T02, B02)
```

If MVD `course_id ↠ instructor_id` holds, which triples are missing?

**Hint:** `(C01, T01, B02)` and `(C01, T02, B01)` must exist.

### Exercise 6 — Decomposition that creates spurious tuples

A class only lets T01 teach with B01 and T02 teach with B02. Should we replace assignment table `(class_id, instructor_id, book_id)` with `class_instructors` and `class_books` and `JOIN` back to find who uses which book?

**Hint:** **No** if **specific assignments** must be preserved; `JOIN` would fabricate unassigned pairs T01–B02 and T02–B01.

### Exercise 7 — One empty set

Course C01 already has instructor T01 yet no books selected. Which design represents this cleanly: a three-column table with all three FKs `NOT NULL`, or two separate junction tables?

**Hint:** Two separate tables. `course_instructors` has `(C01,T01)`, while `course_books` has no C01 row.

### Exercise 8 — Counting after `JOIN`

C01 has 3 instructors and 2 books. How many rows does `JOIN`ing both junction tables on `course_id` yield? Does `COUNT(ci.instructor_id)` directly on the `JOIN` output return 3 instructors?

**Hint:** `JOIN` yields 6 rows. `COUNT(ci.instructor_id)` returns 6, **not** 3. Use `COUNT(DISTINCT ci.instructor_id)` or count inside `course_instructors` before joining.

### Exercise 9 — Why aren't PK constraints enough?

`course_instructor_book_flat` has a three-column PK. If one instructor–book combination is deleted, does the DBMS automatically reject it for breaking the MVD?

**Hint:** **No.** The PK only forbids duplicate triples; the "all valid combinations present" rule is a different constraint not enforced by a PK.

### Exercise 10 — Term-scoped dependency

Book and instructor lists are independent **only within each class offering**, not across the entire course curriculum. Should the MVD's LHS use `course_id` or `offering_id`?

**Hint:** Use **`offering_id`** (or the composite key identifying the class offering). Choosing the wrong scope mixes instructors and books across different offerings.

### Exercise 11 — Skills and languages example

An employee has 2 skills and 3 languages. The company manages only two **independent lists**, not "using which skill in which language." Design the junction tables.

**Hint:** `employee_skills(employee_id, skill_id)` and `employee_languages(employee_id, language_id)` with composite PKs on each pair and FKs to related entities.

### Exercise 12 — Must we always decompose?

Table `teaching_assignments(course_id, instructor_id, book_id, assigned_at)` records **when an instructor was assigned a specific book**. Should it automatically be split into `course_instructors` and `course_books`?

**Hint:** **No.** `assigned_at` and the triple describe **an event with its own identity**; two projections lose who was assigned which book and when. Analyze the real relation before deciding.

---

**Key takeaway:** **Multivalued dependency `X ↠ Y`** expresses that **set Y for each X is independent of the remaining attributes**, via combination swapping. **4NF** requires that for every **non-trivial** MVD, the left-hand side is a **superkey**. When a table merges two independent lists into \(m\times n\) triples, decomposing into **two junction tables** reduces redundancy and insertion–deletion anomalies while allowing a lossless join under the MVD. However, if triples represent **actual correlated assignments**, mechanical decomposition creates **spurious tuples** and loses business information. Always confirm **independence, grain, scope, and lifecycles** before applying 4NF.
