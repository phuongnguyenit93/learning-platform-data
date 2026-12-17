# Relations, Tuples, and Attributes: Theoretical Foundations of Tables, Rows, and Columns

## Learning Objectives

After this lesson, learners can:

1. Explain **relation**, **tuple**, **attribute**, and **domain** in the relational data model.
2. Read and write relation schema notation; distinguish a **schema** from the **data state** of a relation at a point in time.
3. Accurately distinguish a mathematical relation from how a relational database management system (RDBMS) represents it using **tables, rows, and columns** in SQL.
4. Understand the role of keys, domain constraints, entity constraints, and foreign keys in data integrity.
5. Use basic relational operations to explain how SQL retrieves and combines data.

This is the foundational lesson of the **Relational Model** chapter in `DATABASE_FUNDAMENTALS`. Mastering the three concepts of relation–tuple–attribute enables a systematic approach to subsequent topics: table structure, keys and constraints, normalization, SQL, transactions, and database selection.

## 1. From Real-World Data to the Relational Model

Suppose a university needs to manage students, courses, and student course registrations. We have three groups of information:

- A student has a student ID, full name, and birth year.
- A course has a course ID and course name.
- A registration identifies which student participates in which course, and on what date.

Instead of putting all information into one long list, we describe them using **relations**, where relationships are determined by attribute values:

```mermaid
flowchart LR
    S["SINH_VIEN<br/>ma_sv · ho_ten · nam_sinh"] 
    D["DANG_KY<br/>ma_sv · ma_hp · ngay_dang_ky"]
    H["HOC_PHAN<br/>ma_hp · ten_hp"]
    S -->|"One student can have multiple registrations"| D
    H -->|"One course can have multiple registrations"| D
```

The diagram above helps learners visualize how information is divided into meaningful groups. Next, we define the terms precisely, starting from the theoretical layer rather than looking only at SQL tables.

## 2. Relation: A Set of Data Tuples

In the relational model, a **relation** can be understood as a **set of tuples** sharing the same attribute structure. Attributes have names and defined domains.

For example, the `SINH_VIEN` relation at a point in time:

| ma_sv | ho_ten | nam_sinh |
| ---: | --- | ---: |
| 101 | Nguyễn An | 2004 |
| 102 | Trần Bình | 2003 |
| 103 | Lê Chi | 2004 |

**A relation is not synonymous with "a relationship between two tables"** in everyday speech. In theory, the entire logical table `SINH_VIEN` above represents a *relation*; the referential relationship between `DANG_KY` and `SINH_VIEN` is a different meaning, typically expressed using a **foreign key**.

### 2.1. Mathematical Definition

Suppose a relation `R` has attributes `A₁, A₂, …, Aₙ`, with corresponding domains `D₁, D₂, …, Dₙ`. When represented according to a chosen attribute order, the relation is a subset of the Cartesian product:

\[
R \subseteq D_1 \times D_2 \times \cdots \times D_n
\]

Each element of `R` is a **tuple** consisting of one valid value for each attribute. Cartesian product notation is a mathematical description; when working with **named** attributes, we identify values by attribute name rather than depending on the display position of a column.

Example:

```text
Schema:
  SINH_VIEN(ma_sv: INTEGER, ho_ten: TEXT, nam_sinh: INTEGER)

A state of the relation:
  {
    (ma_sv=101, ho_ten="Nguyễn An",  nam_sinh=2004),
    (ma_sv=102, ho_ten="Trần Bình", nam_sinh=2003),
    (ma_sv=103, ho_ten="Lê Chi",   nam_sinh=2004)
  }
```

In a relation under the classical mathematical model, there are important characteristics:

1. **No two tuples are completely identical.** A relation is a *set*, not a list that allows duplicate elements.
2. **There is no logical row order.** Swapping tuples does not create a new relation.
3. **Column display order creates no new business meaning.** Values are identified by attribute; changing presentation order does not change the relation if the names and corresponding values remain the same.
4. **Each tuple has a value for every attribute in its domain**, as defined in the classical model.

These characteristics must be distinguished from practical SQL, which uses additional mechanisms such as `NULL` and can return duplicate rows.

## 3. Attribute and Domain

An **attribute** describes a characteristic of an object in a relation. On a displayed table, an attribute typically corresponds to a **column**, such as `ma_sv`, `ho_ten`, or `nam_sinh`.

A **domain** is the set of values allowed to be assigned to an attribute. For example:

| Attribute | Intended domain/meaning | Valid example | Invalid example |
| --- | --- | --- | --- |
| `ma_sv` | Positive integer student ID. | `101` | `-5` |
| `ho_ten` | Non-empty full name string per school rules. | `"Nguyễn An"` | Empty string, if prohibited. |
| `nam_sinh` | Birth year within an acceptable range. | `2004` | `-100` |
| `ngay_dang_ky` | Valid calendar date. | `2026-09-01` | `2026-02-30` |

It is necessary to distinguish:

- **Data types** such as `INTEGER`, `VARCHAR`, `DATE` specify the representation type and appropriate operations.
- **Business data domains** can be narrower than data types. For example, `INTEGER` allows negative numbers, but student IDs may need to be greater than 0; `DATE` stores valid dates, but registration rules may only allow dates within the semester.
- **Constraints** such as `NOT NULL`, `CHECK`, `UNIQUE` help the RDBMS enforce part of the declared rules. Some rules still require design at the application layer, transactions, or DBMS-specific mechanisms.

In the traditional relational model, one attribute of a tuple holds one value belonging to its domain. The principle of **atomic values relative to how the system uses them** is commonly associated with First Normal Form (1NF). For instance, you should not cram a list of multiple course IDs into a single text cell and then split the string manually when querying; instead, you can create a `DANG_KY` relation with one tuple per student–course pair. The concept of "atomic" depends on the domain and operational needs; it should not be mechanically equated with "physically indivisible."

## 4. Tuple: An Occurrence of Data in a Relation

A **tuple** is an element of a relation. In an SQL table, a tuple corresponds approximately to a **row**.

For example, suppose we pick a tuple:

```text
(ma_sv=102, ho_ten="Trần Bình", nam_sinh=2003)
```

Read as: there is a student with ID `102`, name `Trần Bình`, born in `2003`. This tuple does not inherently define all information about the student; it only contains the attributes defined in the `SINH_VIEN` relation.

### 4.1. Degree and Cardinality

Two common counts:

| Term | Meaning | Example `SINH_VIEN` in Section 2 |
| --- | --- | ---: |
| **Degree / arity of a relation** | Number of attributes in the relation schema. | `3` attributes. |
| **Cardinality of a relation** | Number of tuples in a specific state of the relation. | `3` tuples. |

The number of attributes typically stays stable while the schema is unchanged, whereas the number of tuples can increase/decrease when inserting or deleting data. Be careful with the term **cardinality**: in Entity–Relationship (ER) modeling, it is also used to describe how many entities participate in a relationship (e.g., 1-to-many); the context here is **the number of tuples in a relation**.

### 4.2. How Does a Tuple Differ from an Object in an Application?

A `SINH_VIEN` row does not implicitly contain that student's course registrations. Related data is stored in `DANG_KY` and looked up by the `ma_sv` value. This is the foundation for organizing data into relations and performing join operations.

In an object-oriented program, a `Student` object might have an `enrollments` field containing the entire list of registrations; mapping from object structures to relations is a design decision, not a requirement that every object correspond to exactly one tuple.

## 5. Relation Schema and Relation State

Two concepts to distinguish:

A **relation schema** describes the relation name, attribute set, and applicable rules. It can be written:

```text
SINH_VIEN(ma_sv: INTEGER, ho_ten: TEXT, nam_sinh: INTEGER)
HOC_PHAN(ma_hp: TEXT, ten_hp: TEXT)
DANG_KY(ma_sv: INTEGER, ma_hp: TEXT, ngay_dang_ky: DATE)
```

A **relation instance/state** is the set of tuples currently present at a point in time:

```text
DANG_KY at time T:
  {(101, "DB101", 2026-09-01),
   (101, "NET102", 2026-09-02),
   (102, "DB101", 2026-09-01)}
```

The next day, if another student registers or a registration is canceled, the **state** changes; the schema can remain unchanged. This is why when stating "the relation has 3 tuples," we are talking about **a state** rather than its invariant structure.

A relational database schema consists of multiple relation schemas along with the constraints between them. In design, avoid calling every schema a "physical table"; a table is only one realization in a specific DBMS.

## 6. Keys and Constraints: What Makes Data Trustworthy?

Because a relation contains tuples, the system needs to know **how to distinguish tuples**, **which values are valid**, and **how tuples belonging to different relations link to one another**.

### 6.1. Keys of a Relation

- **Superkey:** a set of attributes whose values uniquely identify each tuple in every valid state of the relation.
- **Candidate key:** a *minimal* superkey: removing any attribute leaves the remaining set no longer guaranteeing uniqueness.
- **Primary key:** a candidate key chosen as the main identifier in the database design.
- **Composite key:** a key consisting of two or more attributes.
- **Foreign key:** one or more attributes referencing a referenceable key of another relation (or the same relation), according to constraints supported by the DBMS.

Suppose `SINH_VIEN.ma_sv` is the primary key. Then two tuples cannot both have `ma_sv=101`. In `DANG_KY`, the pair `(ma_sv, ma_hp)` can be the primary key **if each student is only allowed to register once per course within the scope being modeled**.

> Keys depend on **business rules**, not merely on whether values happen to differ in a sample dataset. If students are allowed to retake the same course across multiple semesters, `(ma_sv, ma_hp)` is insufficient as an identifier; semester/attempt must be included in the key, or another identifier combined with appropriate constraints must be used.

### 6.2. Domain, Entity, and Referential Constraints

| Group | Example rule | Meaning |
| --- | --- | --- |
| **Domain** | `nam_sinh` within a reasonable range. | Prevents data of the wrong type or out of range. |
| **Entity/identity** | `ma_sv` is the primary key, non-duplicate and non-`NULL`. | Every student has a clear identifier. |
| **Referential** | `DANG_KY.ma_sv` must correspond to an existing `SINH_VIEN.ma_sv`. | Prevents "orphan" registrations. |
| **Multi-tuple business rules** | A student cannot register for more than the allowed credits. | May require transactions, check queries, or other specialized mechanisms. |

Note: in SQL, a regular foreign key can allow `NULL` if the column is not constrained with `NOT NULL`, and some DBMSs allow deferred constraint checking. Therefore, you must read the **actual SQL schema** and not assume that having a `FOREIGN KEY` means every value must have a reference.

## 7. Realization in SQL: Three Tables Corresponding to Three Relations

The following example uses common SQL syntax runnable on PostgreSQL (other systems may differ slightly in syntax):

```sql
CREATE TABLE sinh_vien (
    ma_sv INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    nam_sinh INTEGER NOT NULL CHECK (nam_sinh BETWEEN 1900 AND 2100)
);

CREATE TABLE hoc_phan (
    ma_hp VARCHAR(20) PRIMARY KEY,
    ten_hp VARCHAR(120) NOT NULL
);

CREATE TABLE dang_ky (
    ma_sv INTEGER NOT NULL,
    ma_hp VARCHAR(20) NOT NULL,
    ngay_dang_ky DATE NOT NULL,
    PRIMARY KEY (ma_sv, ma_hp),
    FOREIGN KEY (ma_sv) REFERENCES sinh_vien(ma_sv),
    FOREIGN KEY (ma_hp) REFERENCES hoc_phan(ma_hp)
);
```

Some sample tuples:

```sql
INSERT INTO sinh_vien (ma_sv, ho_ten, nam_sinh) VALUES
    (101, 'Nguyễn An', 2004),
    (102, 'Trần Bình', 2003),
    (103, 'Lê Chi', 2004);

INSERT INTO hoc_phan (ma_hp, ten_hp) VALUES
    ('DB101',  'Cơ sở dữ liệu cơ bản'),
    ('NET102', 'Mạng máy tính');

INSERT INTO dang_ky (ma_sv, ma_hp, ngay_dang_ky) VALUES
    (101, 'DB101',  DATE '2026-09-01'),
    (101, 'NET102', DATE '2026-09-02'),
    (102, 'DB101',  DATE '2026-09-01');
```

In this snippet:

- Each `CREATE TABLE` describes part of the **schema**; `INSERT` changes the data **state**.
- The columns `ma_sv`, `ma_hp`, `ngay_dang_ky` act as **attributes**.
- Each `VALUES` row creates a **row** corresponding to a logical **tuple** in the table.
- `PRIMARY KEY`, `FOREIGN KEY`, and `CHECK` concretize important integrity rules.
- The `dang_ky` table represents the many-to-many relationship between students and courses via linking tuples, with a registration date for each key pair.

Examples of constraint violations:

```sql
-- Rejected if no student with ID 999 exists:
INSERT INTO dang_ky (ma_sv, ma_hp, ngay_dang_ky)
VALUES (999, 'DB101', DATE '2026-09-03');

-- Rejected because primary key ma_sv=101 already exists:
INSERT INTO sinh_vien (ma_sv, ho_ten, nam_sinh)
VALUES (101, 'Người khác', 2005);
```

The examples above assume the tables and sample data have been created as before, and constraints are enabled. They illustrate how the RDBMS **enforces declared rules**; designing a proper schema remains the developer's responsibility.

## 8. Relational Operations: Operating on Sets of Tuples

**Relational algebra** is the formal foundation for expressing operations to retrieve and combine data. The key point: the result of relational operations can itself be viewed as a relation.

| Operation | Common notation | Meaning | Example |
| --- | --- | --- | --- |
| **Selection** | `σ` | Keeps tuples satisfying a condition. | Select students born in 2004. |
| **Projection** | `π` | Keeps attributes of interest; set result removes duplicate tuples. | Get the set of birth years that appear. |
| **Cartesian product** | `×` | Pairs every tuple of two relations. | Create every student–course pair. |
| **Join** | `⋈` | Pairs tuples matching a join condition. | Join `SINH_VIEN` with `DANG_KY` on `ma_sv`. |
| **Union** | `∪` | Takes tuples belonging to at least one of two compatible relations. | Merge two sets of student IDs. |
| **Difference** | `−` | Takes tuples in the first relation but not in the second compatible relation. | Students who have not registered for a course. |

Relational algebra example:

\[
\sigma_{\text{nam\_sinh}=2004}(\text{SINH\_VIEN})
\]

Means "retrieve student tuples with `nam_sinh=2004`." Roughly equivalent SQL query:

```sql
SELECT ma_sv, ho_ten, nam_sinh
FROM sinh_vien
WHERE nam_sinh = 2004;
```

A join between registrations and students:

\[
\pi_{\text{SINH\_VIEN.ma\_sv},\ \text{ho\_ten},\ \text{ma\_hp}}
(\text{SINH\_VIEN}\ \bowtie_{\text{SINH\_VIEN.ma\_sv}=\text{DANG\_KY.ma\_sv}}\ \text{DANG\_KY})
\]

In SQL:

```sql
SELECT sv.ma_sv, sv.ho_ten, dk.ma_hp
FROM sinh_vien AS sv
JOIN dang_ky AS dk ON dk.ma_sv = sv.ma_sv
ORDER BY sv.ma_sv, dk.ma_hp;
```

Result on the sample dataset:

| ma_sv | ho_ten | ma_hp |
| ---: | --- | --- |
| 101 | Nguyễn An | DB101 |
| 101 | Nguyễn An | NET102 |
| 102 | Trần Bình | DB101 |

The `JOIN` operation combines information from tuples across two relations based on **key values**; it does not require a single row to already contain all related data.

## 9. How Do Mathematical Relations Differ from SQL Tables?

SQL tables are a very familiar realization, but they **do not match set-theoretic relations identically**.

| Characteristic | Relation in the classical mathematical model | SQL tables and query results |
| --- | --- | --- |
| **Duplicate tuples** | Do not exist in the same relation because tuples form a set. | A table without declared keys/uniqueness can hold duplicate rows; `SELECT` results typically keep duplicate rows. |
| **Tuple ordering** | No logical order. | `SELECT` without `ORDER BY` guarantees no result order; `ORDER BY` requests a display order. |
| **Unknown/missing values** | The simplified set model does not use SQL-style `NULL`. | SQL has `NULL` and three-valued logic for conditions involving it. |
| **Attribute identification** | Attributes have names and domains. | Columns have names, data types, and constraint rules checked by the DBMS. |
| **Uniqueness** | Every tuple differs on at least one attribute. | `PRIMARY KEY`/`UNIQUE` support uniqueness rules; the meaning of `NULL` in `UNIQUE` depends on the product. |
| **Operations** | Operate on sets of tuples; projection removes duplicates. | SQL often uses **bag semantics** (multiset); `DISTINCT` must be used to remove duplicate rows. |

### 9.1. Key Difference: `SELECT` vs. `SELECT DISTINCT`

With the student data above, two students were born in 2004. Running:

```sql
SELECT nam_sinh FROM sinh_vien;
```

The result may contain values `2004`, `2003`, `2004` (order not guaranteed). These are **three result rows**, in which `2004` repeats.

In set-based relational algebra, projecting onto one attribute keeps each distinct resulting tuple only once. Equivalent SQL:

```sql
SELECT DISTINCT nam_sinh
FROM sinh_vien
ORDER BY nam_sinh;
```

The result is `2003` and `2004`, each once. You should not infer from the definition "a relation has no duplicate tuples" that every SQL `SELECT` statement automatically deduplicates.

### 9.2. Key Difference: `NULL` Is Not Zero or an Empty String

`NULL` in SQL typically represents an absent, unknown, or inapplicable value, depending on context. Regular comparisons with `NULL` do not return `TRUE` or `FALSE`, but return `UNKNOWN`.

```sql
-- How to check for NULL in SQL:
SELECT *
FROM sinh_vien
WHERE ho_ten IS NULL;

-- Do not use: WHERE ho_ten = NULL
```

In the sample table, `ho_ten` has `NOT NULL`, so the `IS NULL` query finds no rows. SQL uses the `NULL` mechanism, whereas the formal relational model we are considering assumes attributes take values from defined domains. Therefore, when reasoning about SQL conditions, you must account for three-valued logic and actual constraints.

### 9.3. Key Difference: Physical Position Is Not Logical Order

A DBMS may use heaps, data pages, B-tree indexes, partitioning, or other storage techniques. Whether a row was written earlier or "sits at the top of the table" carries no business ordering meaning. If you need a list of students in ascending ID order, state it explicitly:

```sql
SELECT ma_sv, ho_ten
FROM sinh_vien
ORDER BY ma_sv ASC;
```

When multiple rows share the same sort value, add a secondary attribute to `ORDER BY` for deterministic ordering if the scenario requires it, such as when paginating results.

## 10. From Relational Concepts to Good Data Design

When designing a relational model, walk through these questions in order:

1. **What does each relation represent?** `SINH_VIEN` represents students; `HOC_PHAN` represents courses; `DANG_KY` represents a registration as defined by the business rules.
2. **What event/object does one tuple correspond to?** For example, one `DANG_KY` tuple is currently defined as one unique student–course pair.
3. **Which attributes properly describe that tuple?** `ngay_dang_ky` belongs to the registration; `ten_hp` belongs to the course and should not be arbitrarily repeated on every registration.
4. **What are the domains and constraints?** Valid registration date, course ID must exist, student name is required.
5. **What are the candidate keys and primary key?** Can they distinguish any two tuples in every valid situation, including re-registering in a later semester?
6. **Which tables relate via foreign keys?** Which conditions must be protected when updating or deleting records?
7. **What are the common queries?** Do we need to look up a student by ID, find a student's course list, or aggregate enrollment counts by course? From this, decide on indexes and suitable execution strategies.

Splitting data into relations avoids certain forms of duplication and lays the groundwork for normalization, but **it does not mean splitting into as many tables as possible is always better**. Design must also weigh data dependencies, business constraints, frequent queries, and join costs.

### Quick Reference Diagram

```mermaid
flowchart TB
    M["Relational model"]
    M --> S["Schema: relation name, attributes, domains, constraints"]
    M --> I["State: set of currently existing tuples"]
    S --> A["Attribute ≈ logical column"]
    I --> T["Tuple ≈ logical row"]
    S --> K["Keys, foreign keys, CHECK, ..."]
    M --> Q["Relational algebra → query foundation"]
    Q --> SQL["SQL is a common realization language<br/>with differences such as NULL and duplicate rows"]
```

## 11. Self-Check

**Question 1.** In `SINH_VIEN(ma_sv, ho_ten, nam_sinh)` with 15,000 tuples, what are the degree of the relation and the cardinality of that state?

*Suggested answer:* Degree is **3**, cardinality is **15,000**.

**Question 2.** If the `sinh_vien` table has two people with the same name, does the relation violate tuple uniqueness?

*Suggested answer:* Not necessarily. Two tuples still differ if the student ID or another attribute differs. Uniqueness considers the **entire tuple** or an appropriate key, not just a single attribute like name.

**Question 3.** Why is `(ma_sv, ma_hp)` not always a good key for a course registration relation?

*Suggested answer:* If a student can retake the same course in another semester, one ID pair will have multiple valid registrations. You must add a factor distinguishing the registration/semester or change the model.

**Question 4.** In SQL, why can `SELECT nam_sinh FROM sinh_vien` return multiple rows with the value `2004`?

*Suggested answer:* SQL `SELECT` keeps duplicate rows by default (bag semantics), whereas projection in set-based relational algebra eliminates duplicate tuples. Use `DISTINCT` if you need distinct values.

**Question 5.** Why must you not rely on the data order observed in a single query run to build pagination?

*Suggested answer:* Tuples in a relation have no logical order, and SQL guarantees no order without `ORDER BY`. You must sort explicitly, usually with a tie-breaker key sufficient to distinguish rows.

## Summary

A **relation** is a set of **tuples** sharing a set of **attributes** and corresponding domains. In tabular presentation, we commonly associate **relation ↔ table**, **tuple ↔ row**, **attribute ↔ column**, but remember that **SQL tables and results have specific characteristics** such as `NULL`, the possibility of duplicate rows, and ordering guaranteed only when explicitly requested.

This theoretical foundation explains why relational databases need **schemas, keys, integrity constraints, and query operations**. Whenever designing any table, clearly determine: *what does each tuple represent, which domain does each attribute belong to, and what makes that tuple unique and valid?*
