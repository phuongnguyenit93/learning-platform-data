# Boyce–Codd Normal Form (BCNF) and Relationship to Candidate Keys

Suppose a training school stores **student – course – instructor** data in one table. Each student enrolls in a course with an instructor; at the same time, under the assumed system rules, **each instructor teaches only one course**. When hundreds of students study with the same instructor, the course code repeats many times. If the course code or title taught by an instructor is edited inconsistently, the database can contradict itself.

Data normalization studies how to decompose tables to reduce **insertion, update, and deletion anomalies** based on **functional dependencies (FDs)**. Among them, **Boyce–Codd Normal Form (BCNF)** imposes a strong requirement: every attribute or group of attributes that **non-trivially determines** another attribute must be a **superkey** of the relation.

This lesson belongs to the **Data Normalization** chapter in the **DATABASE_FUNDAMENTALS** course. BCNF connects closely with the relational model, candidate keys, primary keys, integrity constraints, table structure, and SQL queries. Understanding BCNF also helps weigh trade-offs between data correctness, constraint enforceability, JOIN cost, and operational needs.

## 1. Learning objectives

After this lesson, learners can:

1. Explain **functional dependencies**, **determinants**, **superkeys**, **candidate keys**, and **prime attributes**.
2. Compute **attribute closures** to test superkeys and find candidate keys from a set of functional dependencies.
3. State the exact BCNF condition and distinguish it from **Third Normal Form (3NF)**.
4. Recognize a relation that **is in 3NF yet not in BCNF**, even when every attribute participates in some candidate key.
5. Perform BCNF decomposition, explaining **lossless join** and **dependency preservation**.
6. Recognize cases where BCNF decomposition **loses the ability to check a dependency using single-table constraints alone**.
7. Read PostgreSQL examples and choose among BCNF, 3NF, or another business model when designing systems.

## 2. Why do we need BCNF?

Consider a relation with three attributes:

~~~text
DANG_KY(SinhVien, HocPhan, GiangVien)
~~~

Suppose the business rules simultaneously require:

- A student in a course is assigned **exactly one** instructor: `(SinhVien, HocPhan) → GiangVien`.
- Each instructor teaches **only one** course within the scope of this table: `GiangVien → HocPhan`.
- One course **can** be taught by multiple instructors; each instructor can teach multiple students.

Sample data:

| SinhVien | HocPhan | GiangVien |
|---|---|---|
| SV01 | DB101 | GV01 |
| SV02 | DB101 | GV01 |
| SV03 | DB101 | GV01 |
| SV01 | ALG101 | GV03 |
| SV04 | DB101 | GV02 |

In this table, `GiangVien → HocPhan` causes the course taught by `GV01` to be repeated three times. Consequences:

| Anomaly | Scenario | Risk |
|---|---|---|
| **Update** | Reassign GV01 to teach a different course. | Must update every row with GV01; missing one leaves an instructor tied to two courses against the rule. |
| **Insert** | School has GV05 teaching SEC101 with no enrolled students yet. | Cannot record "GV05 teaches SEC101" in the enrollment table without creating a dummy enrollment record. |
| **Delete** | Delete the last enrollment of GV03. | Can erase the fact that GV03 teaches ALG101. |

The cause is that **a fact about instructors and courses** is stored repeatedly inside a table meant for **student enrollments**. BCNF helps detect `GiangVien → HocPhan` so that information can be separated properly.

> **Important:** the functional dependencies above are **business assumptions of this problem**, not universal rules of every school. If an instructor can teach multiple courses within the same scope, `GiangVien → HocPhan` is **false**, and key/BCNF analysis must be redone.

## 3. Foundations: functional dependencies, superkeys, and candidate keys

### 3.1. What does FD X → Y mean?

Given relational schema `R` and two attribute sets `X`, `Y` of `R`. The notation:

\[
X \rightarrow Y
\]

means: in **every valid data state under business rules**, if two rows have identical values on **all attributes in X**, they must have identical values on **all attributes in Y**.

Example:

~~~text
MaSinhVien → HoTen, NgaySinh
MaHang     → TenHang, DonViTinh
(MaDon, SoDong) → MaHang, SoLuong, DonGia
~~~

These dependencies hold only if the system **defines** student IDs, item codes, and line numbers under those rules. A name like `MaHang` does not automatically guarantee uniqueness if the business allows duplicate codes across stores.

**The left-hand side `X`** is called the **determinant** – the determining attribute group. A determinant can be a **key** or a **non-key**. That distinction is the heart of BCNF.

### 3.2. Trivial and non-trivial dependencies

FD `X → Y` is **trivial** if `Y ⊆ X`:

~~~text
(SinhVien, HocPhan) → SinhVien
(A, B) → A
~~~

These FDs hold by definition and pose no BCNF issue.

FD `X → Y` is **non-trivial** if at least one attribute of `Y` is not in `X`:

~~~text
GiangVien → HocPhan
(SinhVien, HocPhan) → GiangVien
~~~

For FDs with multiple attributes on the RHS, each single attribute `X → A` can be checked. When testing BCNF, what matters is whether there is **a non-trivial dependency whose determinant is not a superkey**.

### 3.3. Superkey

An attribute set `K` is a **superkey** of relation `R` if values on `K` uniquely identify one row in **every valid state**. In FD notation:

\[
K \rightarrow R
\]

meaning `K` determines all attributes of `R`.

For relation `SAN_PHAM(ProductId, SKU, TenSanPham)` assuming `ProductId` is unique:

- `{ProductId}` is a superkey.
- `{ProductId, TenSanPham}` is also a superkey, despite carrying a **redundant** attribute.
- `{TenSanPham}` is not necessarily a superkey since multiple products can share a name.

A common mistake is thinking BCNF requires **every FD left-hand side to be a candidate key**. The exact condition is **superkey**; a superkey is allowed to contain extra attributes.

### 3.4. Candidate key

A **candidate key** is a **minimal superkey**: removing any attribute from it leaves a group that is no longer a superkey.

Example:

~~~text
R(A, B, C)
FD: A → B, C
~~~

`{A}` is a candidate key; `{A, B}` is a superkey but not minimal, since `A` alone suffices.

A relation can have **multiple candidate keys**. Only **one** of them is normally selected as the **primary key (`PRIMARY KEY`)**; remaining candidate keys must be protected with appropriate constraints, such as `UNIQUE` and `NOT NULL` in SQL.

A **prime attribute** is an attribute belonging to **at least one candidate key**. Attributes not belonging to any candidate key are **non-prime**. The prime concept is vital when distinguishing **3NF** from **BCNF**.

## 4. Computing attribute closure to find keys

### 4.1. Closure X⁺

The **closure of attribute set X** under FD set `F`, denoted `X⁺`, is the set of all attributes derivable from `X` via FDs in `F`.

Computation steps:

1. Start with `X⁺ = X`.
2. Find an FD `U → V` whose attributes in `U` are all already inside `X⁺`.
3. Add attributes of `V` to `X⁺`.
4. Repeat until no new attributes can be added.

If `X⁺` contains **every attribute of R**, `X` is a **superkey**. To determine whether `X` is a **candidate key**, check **minimality** next.

### 4.2. Detailed example on the enrollment relation

Use shorthand names:

~~~text
R(S, C, I)
S = SinhVien
C = HocPhan
I = GiangVien

F = {
    (S, C) → I,
    I → C
}
~~~

**Closure of `{I}`:**

~~~text
I⁺ = {I}
I → C  => I⁺ = {I, C}
Cannot derive S.
~~~

Thus `{I}` is **not a superkey**.

**Closure of `{S, C}`:**

~~~text
{S, C}⁺ = {S, C}
(S, C) → I  => {S, C}⁺ = {S, C, I}
~~~

Because the closure contains all of `R`, and neither `S` alone nor `C` alone determines all of `R`, `{S, C}` is a **candidate key**.

**Closure of `{S, I}`:**

~~~text
{S, I}⁺ = {S, I}
I → C  => {S, I}⁺ = {S, I, C}
~~~

`{S, I}` is also a **candidate key**, because dropping `S` or `I` fails to determine all attributes.

Summary:

| Attribute set | Closure | Role |
|---|---|---|
| `{S}` | `{S}` | Not a superkey. |
| `{C}` | `{C}` | Not a superkey. |
| `{I}` | `{I, C}` | Not a superkey. |
| `{S, C}` | `{S, C, I}` | **Candidate key**. |
| `{S, I}` | `{S, C, I}` | **Candidate key**. |
| `{C, I}` | `{C, I}` | Not a superkey. |
| `{S, C, I}` | `{S, C, I}` | Superkey, **not minimal**. |

The two candidate keys are `{S, C}` and `{S, I}`. All three attributes `S`, `C`, `I` are **prime** because each appears in at least one candidate key.

**Key takeaway:** `I → C` is a valid FD yet `I` is **not** a superkey. Therefore this is a BCNF violation, even though `C` is a member of a candidate key.

## 5. Exact statement of the BCNF condition

A relational schema `R` is in **BCNF** with respect to functional dependency set `F` if for **every** non-trivial FD `X → Y` implied by `F`, **`X` is a superkey of `R`**.

Stated briefly:

> **BCNF: Every determinant of a non-trivial functional dependency must be a superkey.**

When checking each FD `X → A`, proceed step by step:

1. Is the FD **non-trivial**? If `A ∈ X`, this single-attribute FD is trivial and causes no violation.
2. Compute `X⁺` from the business FDs.
3. Does `X⁺` cover every attribute of `R`?
4. If **no**, `X → A` violates BCNF. If **yes**, that FD satisfies BCNF.

Example:

~~~text
R(A, B, C)
F: A → B, C
~~~

`A` is a candidate key, so every non-trivial FD with LHS `A` or a superkey containing `A` satisfies BCNF. Assuming no other violating business dependencies exist, `R` is in BCNF.

Conversely:

~~~text
R(A, B, C)
F: A → B,  B → C
~~~

`A⁺ = {A, B, C}`, so `A` is a candidate key. However `B⁺ = {B, C}` lacks `A`; hence `B → C` violates BCNF.

BCNF is a **property of a schema together with its intended functional dependencies across all valid states**, not something verifiable simply by looking at table names, declared primary keys, or a few current data rows.

## 6. How does BCNF differ from Third Normal Form (3NF)?

### 6.1. Comparing definitions

Assume the relation already has atomic attribute values in the model's sense and we are evaluating functional dependencies.

For every non-trivial FD `X → A`, where `A` is **a single attribute**:

- **3NF:** accepts if **`X` is a superkey** **or** **`A` is a prime attribute** (belongs to at least one candidate key).
- **BCNF:** accepts **only if `X` is a superkey**. No exception is made for prime RHS attributes.

| Criterion | 3NF | BCNF |
|---|---|---|
| Checked using | FDs, superkeys, prime attributes. | FDs and superkeys. |
| Non-trivial FD with superkey determinant | Valid. | Valid. |
| Non-trivial FD with non-superkey determinant, prime RHS | **Can be valid**. | **Violation**. |
| Strength in curbing FD-driven redundancy | Strong, with a prime-attribute exception. | Stronger than 3NF for FDs. |
| Does decomposition always preserve lossless join and all FDs? | 3NF synthesis algorithm yields lossless, FD-preserving decomposition. | Lossless BCNF decomposition may **not preserve all FDs**. |

Every relation in BCNF is in 3NF under the FD definitions above, while the converse is **false**.

### 6.2. Example: "3NF but not BCNF"

Return to `R(S, C, I)` with:

~~~text
(S, C) → I
I → C
~~~

Candidate keys:

~~~text
{S, C}
{S, I}
~~~

Checking each FD:

| FD | Determinant is superkey? | RHS is prime? | 3NF | BCNF |
|---|---|---|---|---|
| `(S,C) → I` | **Yes** | Yes | Satisfies | Satisfies |
| `I → C` | **No** | **Yes** | **Satisfies** | **Violates** |

Because every attribute `S`, `C`, `I` is prime in this example, the relation is in **3NF**. Yet `I → C` still violates BCNF because an instructor does not uniquely identify an enrollment row: multiple students can study with that instructor.

**This is the single most important difference:** BCNF never exempts a non-superkey determinant just because the attribute it determines lies in another candidate key.

### 6.3. Why is 3NF's exception still useful?

Decomposing to BCNF can make checking **all functional dependencies** via single-table constraints harder. 3NF may tolerate controlled redundancy in order to **keep dependencies together** and support enforcement with appropriate keys/constraints.

That is not a reason to ignore BCNF, but a **design trade-off**: reducing redundancy and update anomalies **versus** enforcing constraints without complex cross-table checks.

## 7. Decomposing a relation into BCNF: step-by-step example

### 7.1. Pick a violating dependency

Original relation:

~~~text
R(SinhVien, HocPhan, GiangVien)
F = {
    (SinhVien, HocPhan) → GiangVien,
    GiangVien → HocPhan
}
~~~

The violating FD is:

~~~text
GiangVien → HocPhan
~~~

Because `GiangVien⁺ = {GiangVien, HocPhan}`, which cannot determine `SinhVien`, `GiangVien` is **not a superkey**.

### 7.2. Split into two relations

For violating FD `X → Y`, a standard BCNF decomposition step uses:

\[
R_1 = X \cup Y,\qquad R_2 = R - (Y - X)
\]

The sets in the formula denote **set union and set difference**, not arithmetic on data values.

Applying `X = {GiangVien}` and `Y = {HocPhan}`:

~~~text
R1(GiangVien, HocPhan)
R2(SinhVien, GiangVien)
~~~

Meaning:

- `R1` stores **which course an instructor teaches**.
- `R2` stores **which instructor a student is assigned to**.
- The common attribute of both relations is `GiangVien`.

Diagram:

~~~mermaid
flowchart TD
    A["R(SinhVien, HocPhan, GiangVien)"] --> B{"FD violating BCNF:<br/>GiangVien → HocPhan"}
    B --> C["R1(GiangVien, HocPhan)<br/>PK: GiangVien"]
    B --> D["R2(SinhVien, GiangVien)<br/>PK: SinhVien + GiangVien"]
    C --> E["JOIN on GiangVien"]
    D --> E
~~~

Under the assumed FD set, `R1` has candidate key `GiangVien`, and `R2` has candidate key `(SinhVien, GiangVien)`. Assuming no omitted FDs exist, **both are in BCNF**.

### 7.3. Sample data after decomposition

**R1 – PHAN_CONG_GIANG_VIEN**

| GiangVien | HocPhan |
|---|---|
| GV01 | DB101 |
| GV02 | DB101 |
| GV03 | ALG101 |

**R2 – SINH_VIEN_GIANG_VIEN**

| SinhVien | GiangVien |
|---|---|
| SV01 | GV01 |
| SV02 | GV01 |
| SV03 | GV01 |
| SV01 | GV03 |
| SV04 | GV02 |

To recover original enrollment tuples, join by instructor:

~~~sql
SELECT
    a.student_id,
    t.course_code,
    a.instructor_id
FROM student_instructors AS a
JOIN instructor_courses AS t
  ON t.instructor_id = a.instructor_id;
~~~

In the example, this SQL query assumes the two tables created in section 9. The JOIN result recovers the original rows without repeating `course_code` for every student.

## 8. Two decomposition properties to distinguish

### 8.1. Lossless join

A decomposition `R → (R1, R2)` is **lossless** if for **every valid relation R** satisfying the FDs, projecting R onto R1 and R2 and taking the natural join returns **exactly R**, without generating spurious tuples or losing tuples.

For binary decomposition on an FD, a sufficient and characteristic condition under the FD set is:

\[
(R_1 \cap R_2) \rightarrow R_1
\quad\text{or}\quad
(R_1 \cap R_2) \rightarrow R_2
\]

In the example:

~~~text
R1 ∩ R2 = {GiangVien}
GiangVien → {GiangVien, HocPhan} = R1
~~~

Therefore, the decomposition is **lossless** under the given FDs. Each instructor corresponds to one course, so JOIN cannot invent an arbitrary course for that instructor.

**Do not reason in reverse:** a JOIN that happens to return the right sample data does not prove the decomposition is lossless for **all valid data**. Rely on keys and business FDs.

### 8.2. Dependency preservation

A decomposition **preserves dependencies** if every FD of the original relation can be inferred from **the set of FDs projected and enforced on individual child relations**, without joining multiple tables to check.

In the example:

- `GiangVien → HocPhan` is preserved directly inside `R1`.
- `(SinhVien, GiangVien)` is the key of `R2`.
- Yet `(SinhVien, HocPhan) → GiangVien` is **no longer preserved solely by the internal FDs of R1 and R2**.

Why? Suppose `R1` allows **two different instructors to teach the same course**:

~~~text
R1:
GV01 → DB101
GV02 → DB101
~~~

And `R2` contains:

~~~text
R2:
SV01 → GV01
SV01 → GV02
~~~

Each child table can remain valid under its own keys and internal FDs. Yet JOIN produces:

~~~text
(SV01, DB101, GV01)
(SV01, DB101, GV02)
~~~

Two rows with the same `(SinhVien, HocPhan)` have **different GiangVien**, violating the original relation's dependency:

~~~text
(SinhVien, HocPhan) → GiangVien
~~~

Conclusion:

> **Lossless** does not mean **preserving all functional dependencies**.

For valid original states, a lossless decomposition still recovers exact data. The issue here is that after splitting, **new states accepted by the child tables independently** can JOIN into a relation **violating the original rule** unless extra checking exists.

### 8.3. BCNF does not guarantee both properties simultaneously

BCNF decomposition based on violating FDs can be structured to keep the **lossless** property at each step. However, **not every schema and FD set has a BCNF decomposition that is both lossless and preserves all FDs**.

This is a key practical difference from 3NF synthesis: one can construct a **3NF decomposition that is lossless and dependency-preserving**. When choosing BCNF, designers must evaluate whether unpreserved FDs can be controlled by other means.

## 9. PostgreSQL practice and constraint limits

The SQL examples below use **PostgreSQL** and are intentionally illustrative design versions. Behavior regarding `NULL`, `UNIQUE`, multi-column foreign keys, and syntax can vary across DBMSs.

### 9.1. BCNF option: two separate tables

~~~sql
-- Rule: one instructor teaches exactly one course.
CREATE TABLE instructor_courses (
    instructor_id TEXT PRIMARY KEY,
    course_code   TEXT NOT NULL
);

-- Internal rule: a student–instructor pair
-- appears at most once.
CREATE TABLE student_instructors (
    student_id    TEXT NOT NULL,
    instructor_id TEXT NOT NULL
                  REFERENCES instructor_courses(instructor_id),
    CONSTRAINT pk_student_instructors
        PRIMARY KEY (student_id, instructor_id)
);

INSERT INTO instructor_courses (instructor_id, course_code)
VALUES ('GV01', 'DB101'),
       ('GV02', 'DB101'),
       ('GV03', 'ALG101');

INSERT INTO student_instructors (student_id, instructor_id)
VALUES ('SV01', 'GV01'),
       ('SV02', 'GV01'),
       ('SV03', 'GV01'),
       ('SV01', 'GV03'),
       ('SV04', 'GV02');
~~~

Now we can add a new instructor with no students yet:

~~~sql
INSERT INTO instructor_courses (instructor_id, course_code)
VALUES ('GV05', 'SEC101');
~~~

That is an improvement over the merged table: course assignment info **no longer depends on enrollment existence**.

However, the following statement is still accepted in this option:

~~~sql
INSERT INTO student_instructors (student_id, instructor_id)
VALUES ('SV01', 'GV02');
~~~

Because both GV01 and GV02 teach DB101, after JOINing, SV01 has **two instructors for the same course DB101**. This violates the assumption that each student–course pair has exactly one instructor, even though both **PRIMARY KEY** and **FOREIGN KEY** on the child tables are satisfied.

To prevent this, the BCNF design must add **cross-table validation**, or revisit the business model. Never conclude "since it is BCNF, all original constraints are automatically enforced."

### 9.2. Option preserving the dependency inside the enrollment table

Another option keeps all three attributes on each enrollment row while using the instructor–course mapping table to ensure one instructor is never recorded with two different courses.

Reusing `instructor_courses` from section 9.1, first declare a composite foreign-key target:

~~~sql
-- PostgreSQL requires referenced column pairs to have
-- a matching UNIQUE/PRIMARY KEY or UNIQUE index.
-- The UNIQUE below is redundant for uniqueness since instructor_id
-- is already PRIMARY KEY, yet serves the composite FK.
ALTER TABLE instructor_courses
ADD CONSTRAINT uq_instructor_courses_instructor_course
UNIQUE (instructor_id, course_code);

CREATE TABLE enrollments_3nf (
    student_id    TEXT NOT NULL,
    course_code   TEXT NOT NULL,
    instructor_id TEXT NOT NULL,

    CONSTRAINT pk_enrollments_3nf
        PRIMARY KEY (student_id, course_code),

    CONSTRAINT fk_enrollments_3nf_instructor_course
        FOREIGN KEY (instructor_id, course_code)
        REFERENCES instructor_courses(instructor_id, course_code)
);
~~~

With these constraints:

- **`PRIMARY KEY(student_id, course_code)`** enforces `(SinhVien, HocPhan) → GiangVien` inside the enrollment table.
- **`instructor_courses.instructor_id` is PRIMARY KEY**, so `GiangVien → HocPhan` is expressed in the assignment table.
- **The composite foreign key** ensures `(instructor_id, course_code)` on an enrollment matches a known assignment.

~~~sql
INSERT INTO enrollments_3nf
    (student_id, course_code, instructor_id)
VALUES ('SV01', 'DB101', 'GV01');

-- Fails because the student–course pair already exists.
INSERT INTO enrollments_3nf
    (student_id, course_code, instructor_id)
VALUES ('SV01', 'DB101', 'GV02');

-- Fails because GV03 is recorded as teaching ALG101,
-- not DB101.
INSERT INTO enrollments_3nf
    (student_id, course_code, instructor_id)
VALUES ('SV05', 'DB101', 'GV03');
~~~

This is a **physical design option** to support business enforcement in SQL. Evaluated on its own, relation `enrollments_3nf(S,C,I)` with the original FDs **still does not satisfy BCNF** because `I → C` has non-superkey `I`; adding a mapping table does not alter the BCNF status of the three-attribute relation.

As a consequence, course info still repeats in `enrollments_3nf` rows. In exchange, the composite primary key lets the DBMS reject two instructors for the same student–course pair. Choosing between this and BCNF with cross-table checks depends on real data, business rules, and operational constraints.

### 9.3. If the real business uses class offerings, model offerings explicitly

A real school may allow **an instructor to teach multiple courses**, or **a course to open multiple class offerings** across terms. Then the example's FD `GiangVien → HocPhan` is no longer valid.

Instead of forcing invalid FDs, distinguish the entities:

~~~text
HOC_PHAN(course_id, ...)
GIANG_VIEN(instructor_id, ...)
LOP_MO(offering_id, course_id, instructor_id, semester_id, ...)
DANG_KY(student_id, offering_id, enrolled_at, ...)
~~~

Here, if each offering has one course and one instructor, then:

~~~text
offering_id → course_id, instructor_id, semester_id
~~~

Other keys and FDs depend on class, term, and assignment rules. **Identifying the right entities and row grain** often solves the problem better than trying to normalize a schema that misrepresents reality.

## 10. BCNF checking and decomposition workflow

### 10.1. Conceptual analysis algorithm

Given schema `R` and business-validated FD set:

1. **Collect FDs** from data contracts, domain experts, and existing constraints; never infer FDs from a few sample rows alone.
2. **Compute closures**, find candidate keys, and identify superkeys.
3. **Check every non-trivial FD**. If the LHS is not a superkey, the relation under review **violates BCNF**.
4. **Pick a violating FD** `X → Y` and split `R` into `R1 = X ∪ Y` and `R2 = R - (Y - X)`.
5. **Project the FD set** onto each child schema; continue checking BCNF on child relations.
6. **Verify lossless join** for each step or overall decomposition.
7. **Check dependency preservation**: which FDs cannot be enforced solely via single-table constraints on child tables?
8. **Assess implementation**: primary keys, alternate candidate keys, UNIQUE/NOT NULL, FOREIGN KEY, cross-table checks, transactions, indexes, and JOIN costs.

Note on multi-step decomposition: the FD set applying to a child relation is the **projection of all implied FDs** onto that relation's attributes, not just the raw input FDs whose written LHS/RHS match directly. Missing implied FDs can lead to wrong normalization conclusions.

### 10.2. Short example preserving dependencies

Consider:

~~~text
NHAN_VIEN(MaNV, MaPhong, DiaDiemPhong)
FD:
MaNV → MaPhong
MaPhong → DiaDiemPhong
~~~

From both FDs, `MaNV → DiaDiemPhong` follows. The candidate key is `MaNV`:

~~~text
MaNV⁺ = {MaNV, MaPhong, DiaDiemPhong}
MaPhong⁺ = {MaPhong, DiaDiemPhong}
~~~

`MaPhong → DiaDiemPhong` violates BCNF because `MaPhong` does not determine `MaNV`.

Decomposition:

~~~text
PHONG_BAN(MaPhong, DiaDiemPhong)
NHAN_VIEN(MaNV, MaPhong)
~~~

- `PHONG_BAN` has key `MaPhong`.
- `NHAN_VIEN` has key `MaNV`.
- Both relations satisfy BCNF under these FDs.
- The decomposition is **lossless** because common attribute `MaPhong` determines all of `PHONG_BAN`.
- Both `MaNV → MaPhong` and `MaPhong → DiaDiemPhong` can be enforced inside their respective tables, so **dependencies are preserved**.

This example shows **not every BCNF decomposition loses dependency preservation**. Loss of preservation arises in **certain FD configurations**, such as the course-enrollment example.

### 10.3. Observing data to spot questionable assumptions

On legacy data, an FD **suspected to hold** can be checked via aggregation queries. Suppose a source table `enrollment_import` has three required columns:

~~~sql
-- Assumes instructor_id, course_code are NOT NULL.
-- Find instructors appearing with multiple course codes.
SELECT instructor_id,
       COUNT(DISTINCT course_code) AS distinct_courses
FROM enrollment_import
GROUP BY instructor_id
HAVING COUNT(DISTINCT course_code) > 1;
~~~

If rows are returned, there is data evidence **violating `GiangVien → HocPhan`** within the examined scope. Yet if no rows are returned, it only shows **current data reveals no violation**; it does not prove the FD holds for all future valid states.

Similarly, to detect a student assigned multiple instructors for the same course:

~~~sql
SELECT student_id, course_code,
       COUNT(DISTINCT instructor_id) AS distinct_instructors
FROM enrollment_import
GROUP BY student_id, course_code
HAVING COUNT(DISTINCT instructor_id) > 1;
~~~

With nullable columns, `DISTINCT` counts can ignore NULLs and complicate FD interpretation. When designing keys, decide upfront **which fields are non-NULL**, code normalization rules, and valid record scope.

## 11. Practical trade-offs when applying BCNF

### 11.1. BCNF does not eliminate all data redundancy

BCNF addresses **redundancy arising from functional dependencies** under defined conditions. It does not automatically solve all redundancy types, multi-valued constraints, history tracking requirements, or integration challenges.

Systems with **multivalued dependencies** need **Fourth Normal Form (4NF)**. With temporal data, identification rules may require effective timestamps or versions; looking only at current columns and FDs can miss historical semantics.

### 11.2. Normalization differs from query optimization

When splitting tables:

- **Writes** can repeat less; entity attributes are edited in one place.
- **Reporting queries** may require additional `JOIN`s.
- **Integrity rules** can get simpler in some tables yet harder if an FD is not preserved.
- **Indexes and statistics** must be designed for real queries, not just key names.

A system can choose BCNF for the transactional core, then use **views, materialized views, or analytical tables** to reduce read costs. Read copies/representations need clear update and reconciliation rules.

### 11.3. BCNF and concurrent transactions

If an original FD must be verified across multiple tables after decomposition, **checking in application code before writing** without transaction protection invites race conditions: two transactions both read a valid state and write changes whose combined result violates the FD.

Solutions may require redesigning the model for simpler constraints, using DBMS-specific constraints, concurrency-safe triggers, locking, or suitable transaction isolation levels. **Never assume a trigger alone is safe** without analyzing lock ordering and concurrent operations.

### 11.4. Choosing 3NF when dependency preservation matters more

If BCNF decomposition loses the ability to check a critical business FD via simple constraints while 3NF preserves that FD and reduces coordination costs, **3NF can be a reasonable choice**.

Decisions should not rest solely on "3NF" or "BCNF" labels, but on:

- Are the FDs truly accurate and durable over the data's lifecycle?
- How many candidate keys and prime attributes exist?
- Is the decomposition **lossless**?
- Which FDs are **preserved** and which need supplemental checking?
- How are write load, read load, and JOINs affected?
- Can data validity be guaranteed under concurrent writes?

## 12. Common misconceptions

| Misconception | Accurate explanation |
|---|---|
| "Having a PRIMARY KEY means the table is in BCNF." | A PK only proves one set is a key; another FD may still have a non-superkey determinant. |
| "Every determinant must be a minimal candidate key." | BCNF requires a **superkey**, which can include extra attributes. |
| "3NF automatically implies BCNF." | False; 3NF has an exception when the FD's RHS is a prime attribute. |
| "3NF only checks the primary key." | Must inspect **all candidate keys** and prime attributes, not just the chosen PRIMARY KEY. |
| "A few rows with unique values prove an FD." | An FD must hold across **all valid states**, not just one data sample. |
| "Lossless decomposition means keeping every FD." | **Lossless join** and **dependency preservation** are distinct properties. |
| "Every BCNF decomposition loses dependency preservation." | False; some BCNF decompositions preserve FDs, though not all schemas allow preserving every FD. |
| "BCNF automatically protects all constraints after splitting." | If an FD is unpreserved, per-table keys/FKs alone may be insufficient. |
| "Putting UNIQUE on every FD's LHS is enough." | If the determinant is not a key, UNIQUE can **wrongly forbid valid records**; e.g., an instructor having many students. |
| "NULL does not affect key reasoning." | SQL has special NULL semantics; a nullable UNIQUE does not guarantee a true candidate key. |
| "BCNF is always optimal for performance." | Normalization serves structure and integrity; queries, indexes, JOINs, and workloads still need evaluation. |

## 13. Self-check exercises

### Exercise 1. Finding candidate keys

Given `R(A, B, C)` with:

~~~text
F = {
    (A, B) → C,
    C → B
}
~~~

Compute candidate keys and determine whether the relation is in BCNF.

**Answer:** `{A,B}⁺ = {A,B,C}` and `{A,C}⁺ = {A,C,B}`; both are minimal. Candidate keys are `{A,B}` and `{A,C}`. `C⁺ = {C,B}` lacks `A`, so `C` is not a superkey. FD `C → B` violates BCNF.

### Exercise 2. Why can the relation in Exercise 1 be in 3NF?

**Answer:** `A`, `B`, `C` are all prime attributes because each belongs to one of the two candidate keys. FD `C → B` has a non-superkey determinant yet `B` is prime; 3NF's exception permits this FD. BCNF does not.

### Exercise 3. BCNF decomposition

Given `R(A,B,C)` and `AB → C, C → B`, provide a BCNF decomposition along `C → B`.

**Answer:** `R1(C,B)` and `R2(A,C)`. The intersection is `C`, and `C → R1` so the split is lossless. Both child relations satisfy BCNF under projected FDs; however `AB → C` is no longer preserved solely by internal FDs of `R1` and `R2`.

### Exercise 4. Distinguishing candidate keys and superkeys

If `A` is a candidate key of `R(A,B,C,D)`, is `(A,B)` a superkey? Is it a candidate key?

**Answer:** `(A,B)` is a **superkey** because it contains candidate key `A`. It is **not a candidate key** because `B` can be dropped while still determining the whole relation.

### Exercise 5. Is the table in BCNF?

Given:

~~~text
EMPLOYEE(EmpId, DeptId, DeptLocation)
EmpId → DeptId
DeptId → DeptLocation
~~~

Suppose many employees can share a department. Explain why the table is not in BCNF, and how to split it.

**Answer:** `DeptId` is not a superkey yet determines `DeptLocation`. Split into `DEPARTMENT(DeptId,DeptLocation)` and `EMPLOYEE(EmpId,DeptId)`. The split is lossless and preserves both FDs.

### Exercise 6. Lossless yet not FD-preserving decomposition

In the student–instructor–course example, a student gets assigned **two instructors teaching the same course** after splitting into two tables. Why don't the keys of both tables block it?

**Answer:** `PRIMARY KEY(GiangVien)` in the course-assignment table allows **multiple instructors for one course**; `PRIMARY KEY(SinhVien,GiangVien)` in the student-assignment table allows one student to have multiple instructors. `(SinhVien,HocPhan) → GiangVien` requires checking across a JOIN, so it is not preserved by those single-table constraints.

### Exercise 7. Does sample data prove an FD?

A table lists 10 instructors, each appearing with only one course. Can we conclude `GiangVien → HocPhan` always holds?

**Answer:** No. Check business policies, time scope, and all valid states. For instance, an instructor may teach two courses next term, or the dependency may apply to `(GiangVien, HocKy)` rather than `GiangVien` alone.

### Exercise 8. Choosing between BCNF and 3NF

An important FD is not preserved after BCNF decomposition; enforcing it requires a trigger checking multiple tables in a transaction. What questions should be asked before accepting the design?

**Hint:** verify the FD, ensure lossless join, compare with the 3NF option, DBMS constraint enforcement capabilities, concurrency control, JOIN cost, write volume, and testability/migration.

### Exercise 9. When should the model be revisited?

An instructor teaches multiple courses, and each course opens multiple sections per term. Why should we not force keeping FD `GiangVien → HocPhan`?

**Answer:** The FD is false in the real business domain. Model courses, class offerings, instructors, and enrollments with the right scope—e.g., `offering_id → course_id, instructor_id` if each class offering has one assigned instructor.

### Exercise 10. Short BCNF check

Given `R(P,Q,R)`, the only meaningful dependency is `P → Q,R`. `P` is a candidate key. Assuming no other FDs exist, is the relation in BCNF?

**Answer:** Yes. Non-trivial FDs implied by the given set have determinant `P` or a superkey containing `P`; they satisfy BCNF.

## 14. Key takeaways

1. **BCNF** requires the left-hand side of **every non-trivial functional dependency** to be a **superkey** of the relation.
2. **Superkeys** can contain extra attributes; **candidate keys** are minimal superkeys. BCNF checks must examine **all candidate keys and FDs**, not just the primary key.
3. **3NF** allows an exception when the FD's right-hand attribute is **prime**. Hence a relation can be **in 3NF yet not BCNF**.
4. **Attribute closure** helps find keys and test whether a determinant is a superkey; FDs must rest on **business rules**, not just sample data.
5. **BCNF decomposition can be lossless yet fail to preserve all FDs**. Lost constraints and post-split enforcement methods must be evaluated.
6. A reliable design balances **data integrity, business model, keys/constraints, JOIN queries, indexes, and write concurrency correctness**; choosing BCNF or 3NF is a reasoned decision rather than chasing a normalization label.
