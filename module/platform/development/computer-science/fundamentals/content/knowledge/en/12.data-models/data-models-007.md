# One-to-One, One-to-Many, Many-to-Many Relationships and Representations

In a learning platform, each learner can have **one extended profile**, a course has **many lessons**, and each learner can enroll in **many courses** while a course also has many learners. Three similar-sounding descriptions lead to three different data designs. If stored incorrectly, the system can duplicate records, fail to tell whose data is whose, or allow invalid links.

**One-to-one (1:1)**, **one-to-many (1:N)**, and **many-to-many (N:M)** relationship types help translate business rules into structural models. This is a core part of **data modeling**: connecting mathematical sets and relations to keys, tables, graphs, data structures, SQL queries, APIs, and real database operations.

Importantly: **relationships describe rules between entities, not merely the shape of one table**. Before picking a foreign key or junction table, ask clearly how many objects on each side may or must relate to one another.

## Learning Objectives

After this lesson, you can:

1. Distinguish **entities**, **identifiers**, **attributes**, and **relationships** in a data model.
2. Determine relationship cardinality and mandatory/optional **participation**, expressing them via `0..1`, `1..1`, `0..N`, and `1..N`.
3. Represent 1:1, 1:N, and N:M relationships accurately using **primary keys, foreign keys, UNIQUE, NOT NULL, and junction tables**.
4. Distinguish **valid linked pairs** from **all candidate pairs** in a Cartesian product; query accurately with `JOIN`.
5. Design junction tables with their own attributes, handling duplicates, history, and integrity under concurrent updates.
6. Choose appropriate representations in SQL, Python structures, JSON, or document databases.
7. Detect bugs involving relationship direction, foreign keys, row multiplication in queries, cascading deletes, and rules that change over time.

## 1. Start from Entities, Attributes, and Identifiers

An **entity** is an object whose information the system must manage independently. In the learning platform example:

- `HocVien`: a learner with a distinct identity in the system.
- `HoSoHocVien`: extended learner data such as bio and display preferences.
- `KhoaHoc`: a published course.
- `BaiHoc`: a unit of content belonging to a course.
- `DangKy`: an instance linking a learner with a course under enrollment rules.

An **attribute** describes a characteristic of an entity, such as `ten_hien_thi`, `tieu_de`, or `thu_tu`.

An **identifier** distinguishes one object from another. For example, `hoc_vien_id = 101` can be used to look up one exact learner. An identifier does not have to be a person's name or a display code, since those values can change or collide.

### 1.1. Distinguishing Values from Links

A title like `"Introduction to Computer Science"` is an **attribute value**. Learner `101` enrolling in course `7`, on the other hand, is a **relationship between two identified entities**.

```text
Learner:   id=101, ten="Lan"
Course:    id=7,   tieu_de="CS Fundamentals"

Enrollment relationship: (hoc_vien_id=101, khoa_hoc_id=7)
```

If course titles are stored directly inside learner records instead of linking by identifier, renaming a course may require updating many copies; and if two courses share the same title, it is hard to tell which course the learner enrolled in.

### 1.2. A Relationship Is a Domain Rule

In mathematics, a binary relation `R` between two sets `A` and `B` is a **subset of the Cartesian product**:

$$
R\subseteq A\times B.
$$

The Cartesian product contains **every possible pair from the two domains**; the relation keeps only pairs that **actually satisfy the rule**. For example, not every learner enrolls in every course, even though every `(learner, course)` pair is type-valid as a candidate.

A relationship can be described as an **action**, **permission**, **ownership**, **participation**, or **dependency**. Clear names like "enrolls in", "contains lesson", "has profile" are better than a vague label like "relates to".

## 2. Cardinality and Participation: Read Both Directions Properly

**Cardinality (multiplicity)** states **how many entities on the other side** one entity on this side can relate to at most. **Participation (optionality)** states whether at least one link is **mandatory**.

These two aspects are commonly expressed as a **min..max** pair:

| Notation | Meaning for One Object |
| --- | --- |
| `0..1` | Zero or at most one related object |
| `1..1` | Mandatory, exactly one related object |
| `0..N` | Zero or many related objects |
| `1..N` | Mandatory at least one, possibly many |

Some data-modeling notations write `*` instead of `N` for an arbitrary count. In real models, counts are always bounded by data and resources at any instant, yet `N` expresses that the model **does not impose a small fixed upper bound**.

### 2.1. Why Must We Ask in Both Directions?

For instance, "every lesson belongs to one course" describes only the **Lesson → Course** direction. We still must ask:

> How many lessons can a course have?

If the answer is "zero or many lessons", we have:

- Each `BaiHoc` belongs to **exactly one** `KhoaHoc` (`1..1`).
- Each `KhoaHoc` has **zero or many** `BaiHoc` (`0..N`).

This is a **one-to-many** relationship, even though in the reverse direction it is described as **many-to-one (N:1)**.

### 2.2. Different Statements Even When Both Are Called 1:1

Between learner and extended profile, the rule might be:

- Each learner has `0..1` profile (the profile is optional).
- Each profile must belong to `1..1` learner.

That is **1:1 optional on the learner side**, not "every learner is required to already have a profile". If the business requires **every learner to have a profile**, corresponding constraints or creation workflows must be added.

### 2.3. Overall Diagram

```mermaid
erDiagram
    HOC_VIEN ||--o| HO_SO_HOC_VIEN : has
    KHOA_HOC ||--o{ BAI_HOC : contains
    HOC_VIEN ||--o{ DANG_KY : makes
    KHOA_HOC ||--o{ DANG_KY : receives
    HOC_VIEN {
        bigint id PK
        string ten_hien_thi
    }
    HO_SO_HOC_VIEN {
        bigint hoc_vien_id PK,FK
        string gioi_thieu
    }
    KHOA_HOC {
        bigint id PK
        string tieu_de
    }
    BAI_HOC {
        bigint id PK
        bigint khoa_hoc_id FK
        int thu_tu
    }
    DANG_KY {
        bigint hoc_vien_id PK,FK
        bigint khoa_hoc_id PK,FK
        string trang_thai
    }
```

In the crow's-foot diagram above:

- `||` at an end denotes **exactly one** corresponding entity.
- `o|` denotes **zero or one**.
- `o{` denotes **zero or many**.

The relationships express **cardinalities under the current design**, and do not automatically capture all conditions such as "course is published", "meets age requirement", "paid", or "no overlapping schedule".

## 3. One-to-One (1:1) Relationships: The Foreign Key Must Be Unique

A **one-to-one** relationship means an entity on each side relates to **at most one** entity on the other side. To state "exactly one" versus "may have none", add participation rules.

### 3.1. Example: Learner and Extended Profile

Rules:

1. A learner may not have created an extended profile yet.
2. Each learner has **at most one** extended profile.
3. Each profile must belong to **exactly one** existing learner.

A **shared primary key** can be used:

```sql
CREATE TABLE hoc_vien (
    id BIGINT PRIMARY KEY,
    ten_hien_thi VARCHAR(200) NOT NULL
);

CREATE TABLE ho_so_hoc_vien (
    hoc_vien_id BIGINT PRIMARY KEY,
    gioi_thieu VARCHAR(500),
    FOREIGN KEY (hoc_vien_id)
        REFERENCES hoc_vien(id)
        ON DELETE CASCADE
);
```

In the `ho_so_hoc_vien` table:

- Column `hoc_vien_id` is a **foreign key**, so it must reference a real learner.
- That same column is the **primary key**, so it is **unique and non-NULL**.
- Because two profile rows cannot share the same `hoc_vien_id`, each learner has **at most one profile**.
- Having no profile row for a learner is still valid, so from the learner's side the relationship is `0..1`.

`ON DELETE CASCADE` is used here solely as **an example policy**: deleting a learner deletes their dependent profile. For data with retention, auditing, or privacy requirements, a different policy may be needed; do not default to cascading deletes automatically.

### 3.2. Why Is a Foreign Key Alone Insufficient for 1:1?

If the profile table has `hoc_vien_id` only as a foreign key **without `UNIQUE`/`PRIMARY KEY`**, the database can allow:

```text
ho_so_id | hoc_vien_id | gioi_thieu
----------+-------------+-----------
1         | 101         | ...
2         | 101         | ...
```

Data-wise, that becomes **multiple profiles for one learner**, falling into a 1:N structure regardless of whether business docs call it "one-to-one".

Another option is keeping a separate primary key for profiles and placing `UNIQUE(hoc_vien_id)` together with `NOT NULL`. Both designs enforce uniqueness; which one to choose depends on the profile's lifecycle and identity.

### 3.3. When Should 1:1 Be Split Into Two Tables?

Several practical reasons:

- The extended profile is **optional** and not always queried.
- The data has **different access permissions or protection rules** from the main record.
- The two halves have **different lifecycles, update frequencies, or sizes**.
- There is a need to separate very large or rarely accessed attributes.

If two attribute groups always appear together, share the same lifecycle and access rights, and have no reason to split, placing them **in one table** can be simpler. **Not every 1:1 relationship must be split into two tables.**

### 3.4. "Every Learner Must Have a Profile" Is Harder Than "Every Profile Has a Learner"

A foreign key in the profile table only guarantees **profiles are not orphaned**. It **does not guarantee** every learner has a profile: learners without a corresponding row can still exist.

If existence on both sides is mandatory, consider one of these directions:

- Merge the data into a single table if appropriate.
- Create both records inside a **transaction** and check consistency per workflow.
- Use additional constraint mechanisms supported by the DBMS alongside appropriate lifecycle design.

Never claim that a single `FOREIGN KEY` and `UNIQUE` alone enforce **mandatory existence** on both sides.

## 4. One-to-Many (1:N) Relationships: Foreign Key on the Many Side

In the learning platform example:

- One `KhoaHoc` can have many `BaiHoc`.
- One `BaiHoc` belongs to **one** `KhoaHoc` in this model.

The standard relational representation places the **foreign key on the many-side table**:

```sql
CREATE TABLE khoa_hoc (
    id BIGINT PRIMARY KEY,
    tieu_de VARCHAR(200) NOT NULL
);

CREATE TABLE bai_hoc (
    id BIGINT PRIMARY KEY,
    khoa_hoc_id BIGINT NOT NULL,
    thu_tu INTEGER NOT NULL,
    tieu_de VARCHAR(200) NOT NULL,
    FOREIGN KEY (khoa_hoc_id) REFERENCES khoa_hoc(id),
    CONSTRAINT bai_hoc_thu_tu_duong CHECK (thu_tu > 0),
    CONSTRAINT bai_hoc_thu_tu_unique UNIQUE (khoa_hoc_id, thu_tu)
);
```

Each constraint has a specific role:

| Constraint | What Is Guaranteed |
| --- | --- |
| `PRIMARY KEY (id)` on `khoa_hoc` | Every course has a unique identifier |
| `FOREIGN KEY (khoa_hoc_id)` | Every lesson references an existing course per referential integrity rules |
| `NOT NULL` on `khoa_hoc_id` | Cannot store a lesson missing a course identifier |
| `CHECK (thu_tu > 0)` | Lesson order number must be positive |
| `UNIQUE (khoa_hoc_id, thu_tu)` | Within one course, no two lessons share the same order number |

The foreign key together with `NOT NULL` ensures each lesson belongs to **exactly one course** in the model. Still, **a course may have zero lessons yet**. If business rules require published courses to have at least one lesson, an additional rule tied to **publication status** is needed.

### 4.1. Example Data Tables

```text
khoa_hoc
id | tieu_de
---+---------------------------------
7  | Introduction to Computer Science
8  | Data Structures

bai_hoc
id | khoa_hoc_id | thu_tu | tieu_de
---+-------------+--------+------------------
71 | 7           | 1      | Bits and bytes
72 | 7           | 2      | Algorithms
81 | 8           | 1      | Arrays and lists
```

Course 7 has two lessons; course 8 has one lesson. Each lesson holds only **one foreign key `khoa_hoc_id`**, with no need to store a comma-separated list of lesson IDs in the courses table.

### 4.2. Querying a Course's Lessons

```sql
SELECT b.id, b.thu_tu, b.tieu_de
FROM bai_hoc AS b
WHERE b.khoa_hoc_id = 7
ORDER BY b.thu_tu, b.id;
```

`ORDER BY` gives the result an explicit order. In SQL, without `ORDER BY`, never assume rows come back in insertion order.

### 4.3. What If One Lesson Is Reused Across Multiple Courses?

That is a **business rule change**. If one piece of lesson content can be used in multiple courses and a course contains many lessons, the relationship between **lesson content** and **course** becomes **N:M**, requiring a junction table that can also store lesson order per course. Do not force a 1:N model simply because a `khoa_hoc_id` column already existed in the lessons table.

## 5. Many-to-Many (N:M) Relationships: The Junction Table Is an Important Entity

Consider learners and courses:

- A learner can enroll in **many courses**.
- A course can be enrolled in by **many learners**.

Trying to store `khoa_hoc_ids = "7,8,12"` in one column of the learners table makes foreign-key constraints hard to enforce, per-course queries awkward, and concurrent updates unsafe. Storing `hoc_vien_ids` on the courses side suffers the same problems.

In relational databases, the standard approach is a **junction table (associative table)**, such as `dang_ky`.

### 5.1. Junction Table with a Composite Key

Suppose **each learner–course pair has at most one enrollment record across its entire lifecycle**:

```sql
CREATE TABLE dang_ky (
    hoc_vien_id BIGINT NOT NULL,
    khoa_hoc_id BIGINT NOT NULL,
    trang_thai VARCHAR(20) NOT NULL,
    ngay_dang_ky TIMESTAMP NOT NULL,
    PRIMARY KEY (hoc_vien_id, khoa_hoc_id),
    FOREIGN KEY (hoc_vien_id) REFERENCES hoc_vien(id),
    FOREIGN KEY (khoa_hoc_id) REFERENCES khoa_hoc(id),
    CONSTRAINT dang_ky_trang_thai_hop_le
        CHECK (trang_thai IN ('ACTIVE', 'COMPLETED', 'CANCELLED'))
);
```

The primary key `(hoc_vien_id, khoa_hoc_id)` ensures **each pair appears at most once**. The two foreign keys ensure every `dang_ky` record links **a real learner and a real course**. Columns `trang_thai` and `ngay_dang_ky` describe **attributes of the enrollment relationship itself**, not general attributes of every learner or every course.

In this design:

- `HocVien → DangKy` is **1:N**.
- `KhoaHoc → DangKy` is **1:N**.
- Looking across `DangKy`, `HocVien ↔ KhoaHoc` is **N:M**.

### 5.2. From Math to Data Rows

Given:

```text
Learners: H = {101, 102}
Courses:  K = {7, 8, 9}

H × K has 2 × 3 = 6 candidate pairs.

Actual enrollment relation:
R = {
    (101, 7),
    (101, 8),
    (102, 8)
}
```

The relation `R` has only **3 pairs**, a subset of `H×K`. It can be stored in the table:

| `hoc_vien_id` | `khoa_hoc_id` | `trang_thai` |
| ---: | ---: | --- |
| 101 | 7 | ACTIVE |
| 101 | 8 | COMPLETED |
| 102 | 8 | ACTIVE |

From this table:

- Learner 101 has **2** enrollment links.
- Learner 102 has **1** enrollment link.
- Course 8 has **2** enrolled learners.
- Course 9 currently has **zero** enrollments.

One cannot conclude learner 102 enrolled in course 7, even though the pair `(102,7)` is a **type-valid** element in the Cartesian product.

### 5.3. Why Should Attributes Live on the Junction Record?

Enrollment date, enrollment status, learning progress, or final grade depend on **the learner–course pair**. For example, learner 101 may have completed course 8 while actively taking course 7; a single `trang_thai_khoa_hoc` column in the learners table cannot represent both.

Similarly, a course can contain both newly enrolled learners and completed learners. Putting enrollment status in the courses table loses per-pair information.

**Useful rule:** if a piece of information varies by **the relationship between two objects**, consider storing it on the junction record.

## 6. Composite Key or Dedicated Identifier for a Junction Table?

Both choices are common:

**Option A — Composite key of the two foreign keys**

```text
dang_ky(
    hoc_vien_id,
    khoa_hoc_id,
    ngay_dang_ky,
    trang_thai
)
PRIMARY KEY (hoc_vien_id, khoa_hoc_id)
```

Advantage: directly expresses the rule **at most one record per pair**; no extra identifier needed if each pair itself is a unique entity.

**Option B — Surrogate primary key plus unique constraint**

```sql
CREATE TABLE dang_ky_co_id (
    id BIGINT PRIMARY KEY,
    hoc_vien_id BIGINT NOT NULL,
    khoa_hoc_id BIGINT NOT NULL,
    trang_thai VARCHAR(20) NOT NULL,
    CONSTRAINT dang_ky_pair_unique
        UNIQUE (hoc_vien_id, khoa_hoc_id),
    FOREIGN KEY (hoc_vien_id) REFERENCES hoc_vien(id),
    FOREIGN KEY (khoa_hoc_id) REFERENCES khoa_hoc(id)
);
```

Advantage: the enrollment record has **its own identifier** for other tables to reference, such as invoices or processing events tied to that enrollment. However, **simply adding an `id` column while dropping `UNIQUE` on the pair** allows creating multiple records for the same learner and course, violating the one-enrollment-per-pair rule.

### 6.1. If Re-Enrolling Multiple Times Is Allowed

Suppose a learner can cancel a course and later **re-enroll in the same course during another cohort/term**. Then the pair `(hoc_vien_id, khoa_hoc_id)` **is no longer a unique key across full history**.

A model might store:

```text
dang_ky(
    id,
    hoc_vien_id,
    khoa_hoc_id,
    dot_hoc_id,
    ngay_dang_ky,
    trang_thai
)
```

and place a unique constraint like `UNIQUE(hoc_vien_id, khoa_hoc_id, dot_hoc_id)` **if** the rule is one enrollment per learner per course per cohort. If **multiple enrollments, cancellations, and re-enrollments within the same cohort** must be kept, define separate enrollment events/attempts and different deduplication rules.

**Do not choose keys out of habit.** Keys must reflect what the business considers **unique** at a point in time or across entire history.

## 7. From Schema to Queries: `JOIN` Differs from `CROSS JOIN`

An N:M relationship is typically queried through the junction table.

### 7.1. Fetching a Learner's Courses

```sql
SELECT k.id, k.tieu_de, d.trang_thai
FROM dang_ky AS d
JOIN khoa_hoc AS k
    ON k.id = d.khoa_hoc_id
WHERE d.hoc_vien_id = 101
ORDER BY k.id;
```

This join starts from **actual enrollment records**, rather than generating every learner–course pair.

### 7.2. Fetching Learners in a Course

```sql
SELECT h.id, h.ten_hien_thi, d.trang_thai
FROM dang_ky AS d
JOIN hoc_vien AS h
    ON h.id = d.hoc_vien_id
WHERE d.khoa_hoc_id = 8
ORDER BY h.id;
```

This is the same N:M relationship queried in **the reverse direction**.

### 7.3. Counting Enrollments per Course, Including Courses with Zero Learners

```sql
SELECT
    k.id,
    k.tieu_de,
    COUNT(d.hoc_vien_id) AS so_dang_ky
FROM khoa_hoc AS k
LEFT JOIN dang_ky AS d
    ON d.khoa_hoc_id = k.id
GROUP BY k.id, k.tieu_de
ORDER BY k.id;
```

`LEFT JOIN` preserves **courses with no enrollment records**. For those courses, columns on the `d` side receive `NULL` in the joined result row, so:

- `COUNT(d.hoc_vien_id)` counts **0** because it skips `NULL`.
- `COUNT(*)` would count **1** row after `LEFT JOIN` when there is no link, leading to false reporting if used for "enrollment count".

This is an especially common bug when moving from 1:N modeling to statistical queries.

### 7.4. Why Not Use `CROSS JOIN`?

```sql
SELECT h.id, k.id
FROM hoc_vien AS h
CROSS JOIN khoa_hoc AS k;
```

With 10,000 learners and 500 courses, this query generates **5,000,000 candidate row pairs** before any filtering. It **does not** mean five million enrollments exist in the system.

`JOIN` on keys and relationship conditions returns pairs actually linked by source records; an unconditional `CROSS JOIN` enumerates every pair. In many tasks, avoiding a huge Cartesian product dramatically reduces work.

## 8. Cardinality Also Affects Row Counts After `JOIN`

When joining tables, the result row count can be far larger than the number of entities of interest.

### 8.1. Row Multiplication from Two Independent 1:N Relationships

Suppose learner 101 has:

- **3** enrollment records.
- **4** personal notifications.

If you join learners with **both child tables** via `LEFT JOIN` in the same query, that learner can appear in **3×4 = 12 rows**, because each enrollment is paired with every notification.

```sql
-- Illustrates row-multiplication risk, not a correct counting query:
SELECT h.id, d.khoa_hoc_id, t.id AS thong_bao_id
FROM hoc_vien AS h
LEFT JOIN dang_ky AS d
    ON d.hoc_vien_id = h.id
LEFT JOIN thong_bao AS t
    ON t.hoc_vien_id = h.id
WHERE h.id = 101;
```

If `COUNT(d.khoa_hoc_id)` is then applied to this result, each enrollment can be counted **4 times**. The bug is not in the foreign keys; it comes from **the join shape**.

### 8.2. Correct Approach When Two Counts Are Needed

**Aggregate each child table first**, then join the aggregated results to the learner record:

```sql
SELECT
    h.id,
    COALESCE(d.so_dang_ky, 0) AS so_dang_ky,
    COALESCE(t.so_thong_bao, 0) AS so_thong_bao
FROM hoc_vien AS h
LEFT JOIN (
    SELECT hoc_vien_id, COUNT(*) AS so_dang_ky
    FROM dang_ky
    GROUP BY hoc_vien_id
) AS d
    ON d.hoc_vien_id = h.id
LEFT JOIN (
    SELECT hoc_vien_id, COUNT(*) AS so_thong_bao
    FROM thong_bao
    GROUP BY hoc_vien_id
) AS t
    ON t.hoc_vien_id = h.id
WHERE h.id = 101;
```

This query assumes `thong_bao` is a notifications table with column `hoc_vien_id`; it is a supplementary example, not part of the basic DDL tables earlier. By reducing each table to **one row per learner** before joining, we avoid multiplying child rows.

Some tasks can use `COUNT(DISTINCT ...)`, yet do not treat it as a universal fix for every row-multiplying query: understand **whether you are counting distinct entities, occurrences, or relationship records**.

## 9. Referential Integrity and Participation Rules

Database constraints move **part of the business rules** down into the storage layer, rather than trusting application code alone.

| Mechanism | Role | Does Not Automatically Guarantee |
| --- | --- | --- |
| `PRIMARY KEY` | Unique identifier, non-NULL | That all business links are valid |
| `FOREIGN KEY` | Referenced value exists under the specified key relation | That the referenced object is "active" or permitted for use |
| `NOT NULL` | Column must have a non-NULL value | That the value has valid domain meaning |
| `UNIQUE` | Blocks duplicate keys/pairs per DBMS semantics | That all data is complete or normalized |
| `CHECK` | Validates single-row conditions per DBMS syntax and semantics | Conditions requiring inspection of multiple rows/tables |
| Transaction | Coordinates multiple reads/writes into a unit per system ACID properties | All rules if isolation levels and constraints are misdesigned |

### 9.1. Can a Foreign Key Be `NULL`?

In principle, **a single-column foreign key can allow `NULL`** if the column has no `NOT NULL` constraint; the record can then **have no attached referenced object yet**. For instance, a task might **not yet be assigned** to anyone:

```sql
CREATE TABLE nhiem_vu (
    id BIGINT PRIMARY KEY,
    nguoi_phu_trach_id BIGINT NULL,
    FOREIGN KEY (nguoi_phu_trach_id)
        REFERENCES hoc_vien(id)
);
```

This example illustrates only an optional relationship; in a real application domain, name tables, columns, and reference targets according to their actual role (e.g., `nguoi_dung` instead of `hoc_vien` if this is a task assignee).

Do not store `0`, `-1`, or an empty string to mean "none" when a valid ID is a foreign key and the system supports `NULL`; exceptions make sense only with an explicit representation contract.

### 9.2. When a Parent Record Is Deleted, What Happens to Child Records?

Common policies:

- **`RESTRICT`/`NO ACTION`:** disallow deletion if dependent links remain, per DBMS checking details.
- **`CASCADE`:** delete dependent child records when the parent record is deleted.
- **`SET NULL`:** set child foreign keys to `NULL`, feasible only if columns and rules allow it.

For example, deleting a course may still require **keeping enrollment history and academic results** for auditing, making cascading deletion of all `dang_ky` rows a risky decision. Another option is **unpublishing/marking inactive** while preserving history. Deletion rules must come from data requirements, not DDL convenience.

### 9.3. Concurrent Contention Can Create Duplicate Records

Suppose two requests simultaneously check "has learner 101 enrolled in course 7 yet?":

```text
Request A: check → none found
Request B: check → none found
Request A: INSERT
Request B: INSERT
```

If code checks first and then inserts **without a unique constraint**, both records can be persisted. `PRIMARY KEY (hoc_vien_id, khoa_hoc_id)` or an appropriate `UNIQUE` constraint enables the database to **reject duplicate inserts**, even under concurrent requests.

The application must still decide how to handle conflicts: return "already enrolled", retry conditionally, or use an appropriate *upsert* operation. **Never rely on an existence query before `INSERT` as a guarantee against duplicates** in concurrent systems.

## 10. In-Program Representations: Objects, Lists, and Key Maps

In an application, a relationship can be represented using objects, lists, or mapping structures. Yet **in-memory object shape does not automatically equal database constraints**.

### 10.1. Named-Field Records

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class HocVien:
    id: int
    ten_hien_thi: str


@dataclass(frozen=True)
class KhoaHoc:
    id: int
    tieu_de: str


@dataclass(frozen=True)
class DangKy:
    hoc_vien_id: int
    khoa_hoc_id: int
    trang_thai: str


hoc_vien = HocVien(id=101, ten_hien_thi="Lan")
khoa_hoc = KhoaHoc(id=7, tieu_de="CS Fundamentals")
dang_ky = DangKy(101, 7, "ACTIVE")
```

`DangKy` stores **two identifiers** rather than copying full learner and course objects into every record. This is a useful design choice for linked storage systems.

However, `@dataclass(frozen=True)` and type hints **do not automatically check** that `hoc_vien_id` exists in the database or that `trang_thai` belongs to the allowed list. Ensuring integrity requires validation, transactions, and storage-layer constraints.

### 10.2. Using Dictionaries for N:M Lookups

Given existing links:

```python
enrollments = [
    (101, 7),
    (101, 8),
    (102, 8),
]

# Learner -> set of courses
courses_by_student: dict[int, set[int]] = {}
for student_id, course_id in enrollments:
    courses_by_student.setdefault(student_id, set()).add(course_id)

# Course -> set of learners
students_by_course: dict[int, set[int]] = {}
for student_id, course_id in enrollments:
    students_by_course.setdefault(course_id, set()).add(student_id)

print(courses_by_student[101])  # {7, 8}
print(students_by_course[8])    # {101, 102}
```

These two structures are merely **two in-memory indexes over the same link set**. Updating one index while forgetting to update the other makes program data **inconsistent**. In systems with persistent data, usually keep **one source of truth** and build indexes or projections from it.

`set` deduplicates pairs by stored components and guarantees no business order. If enrollment timestamp, status, or multiple historical enrollments are needed, a pure set of course IDs cannot replace the relationship record without losing information.

### 10.3. Lists and Relations Do Not Share the Same Semantics

A list can hold **multiple occurrences** of the same value and has an **order**; a mathematical relation is a set of tuples and contains no duplicate copies of the same tuple. SQL tables, meanwhile, can produce **duplicate rows** under *bag semantics* unless constrained or deduplicated with `DISTINCT`.

Therefore, when converting among **lists**, **sets**, SQL tables, and mathematical relations, specify:

- Do duplicates carry meaning?
- Does ordering carry meaning?
- Can a pair repeat over time?
- Which attributes of the link must be stored?

## 11. JSON API Representations: Nested Objects or ID References?

An API can represent relationships in multiple ways. Choosing which depends on **access patterns**, **scale**, and **data-exchange contracts**.

### 11.1. One-to-One via Nested Object

```json
{
  "id": 101,
  "tenHienThi": "Lan",
  "hoSo": {
    "gioiThieu": "Studying computer science"
  }
}
```

This is a convenient representation when displaying learner and profile together. Yet if the profile requires separate access permissions, the API can return **a link or identifier** instead of nesting everything; whether to nest **does not determine** whether the underlying model is 1:1 or 1:N.

### 11.2. One-to-Many via Child List

```json
{
  "id": 7,
  "tieuDe": "CS Fundamentals",
  "baiHoc": [
    {"id": 71, "thuTu": 1, "tieuDe": "Bits and bytes"},
    {"id": 72, "thuTu": 2, "tieuDe": "Algorithms"}
  ]
}
```

This is a convenient **API response representation** for loading a course and its lessons. It does not force the database to store all lessons inside a single column or single document.

### 11.3. Many-to-Many Should Consider Returning Informative Link Records

```json
{
  "hocVienId": 101,
  "dangKy": [
    {
      "khoaHocId": 7,
      "trangThai": "ACTIVE"
    },
    {
      "khoaHocId": 8,
      "trangThai": "COMPLETED"
    }
  ]
}
```

Returning only `"khoaHocIds": [7, 8]` still represents an **ID-set** relationship, yet **loses enrollment status**. When multiple attributes are needed, explicit link records are much easier to extend.

### 11.4. Avoiding Infinite Nesting Loops

If a learner object contains a list of courses, each course contains a list of learners, each learner contains courses..., full serialization can create a **cyclic reference graph** or a huge payload.

One approach defines an **expansion depth**, uses IDs/URLs for unexpanded links, and paginates large lists. Clarify whether a response contains **a complete record** or only **a view** of the data.

## 12. Document Databases and NoSQL: Embed or Reference?

1:1, 1:N, and N:M relationship types **do not disappear** when using document databases. Only **physical representations** and consistency-enforcement mechanisms differ.

| Situation | Embedding May Make Sense When | ID Referencing May Make Sense When |
| --- | --- | --- |
| 1:1 extended profile | Always read with learner, nearly identical lifecycle | Different permissions or lifecycle, needs separation |
| 1:N lesson list | Small, bounded item count mostly read together with course | Many lessons, independent updates, needs querying/pagination |
| N:M course enrollments | Small read view, derived summary that can be rebuilt | Many learners/courses, link carries its own state |

For example, a course document embedding two lessons makes reading the small content fast, yet if tens of thousands of learners embed a copy of **the entire course** inside their profiles, renaming a course may force updating huge numbers of copies.

**Denormalization** is sometimes chosen to optimize read paths. When maintaining multiple copies, specify:

- **Source of truth** for each attribute.
- How copies are updated or refreshed.
- When **eventual consistency** is acceptable instead of immediate synchronization.
- How partial write failures, retries, and duplicate events are handled.

Never conclude "NoSQL has no relationships" or "storing as JSON needs no constraints"; business rules still exist and must be implemented using appropriate mechanisms.

## 13. Self-Referencing Relationships and Role-Bearing Relationships

Relationships do not occur only between **two different entity types**. An entity type can also relate to **itself**.

### 13.1. Self-Referencing One-to-Many

For example, each employee has **at most one direct manager**, while a manager can have many direct reports:

```sql
CREATE TABLE nhan_vien (
    id BIGINT PRIMARY KEY,
    ten VARCHAR(200) NOT NULL,
    quan_ly_id BIGINT NULL,
    FOREIGN KEY (quan_ly_id) REFERENCES nhan_vien(id),
    CONSTRAINT khong_tu_quan_ly
        CHECK (quan_ly_id IS NULL OR quan_ly_id <> id)
);
```

`quan_ly_id` is a foreign key referencing **the same table**. Someone with no direct manager can have `NULL`; each employee has at most one manager yet a manager has many employees.

The constraint `quan_ly_id <> id` only blocks **direct self-management**. It **does not block longer cycles**, such as `A` manages `B`, `B` manages `C`, and `C` manages `A`. If the structure must be an acyclic tree or hierarchy, additional checking is required.

### 13.2. Self-Referencing Many-to-Many

"User follows another user" can be a self-referencing N:M relationship:

```text
theo_doi(
    nguoi_theo_doi_id,
    nguoi_duoc_theo_doi_id
)
```

Both columns reference the users table yet hold **different roles**. If the relationship is directed, `(A,B)` does not imply `(B,A)`. If an **undirected** relationship like "mutual friendship" is specified, you may need canonical pair ordering or workflows guaranteeing symmetry.

### 13.3. A Relationship with Multiple Roles

A learner can be both a **student** and a **teaching assistant** in different courses. When participation carries a role, the junction table may need a `vai_tro` column:

```text
tham_gia_khoa(
    nguoi_dung_id,
    khoa_hoc_id,
    vai_tro
)
```

The unique key depends on the rule:

- If each person holds **a single role per course**, the pair `(nguoi_dung_id,khoa_hoc_id)` can be unique.
- If a person can hold **multiple roles in the same course**, the key may need to include `vai_tro` or separate role/assignment tables may be needed.

There is no single primary key answer right for all business domains.

## 14. Time and Scope Can Change Relationship Types

A relationship can be 1:1 **at any single instant**, while history holds many link records over time.

### 14.1. Example: Employee and Job Position

Rule: "At any point in time, each employee holds at most one primary position; whether a primary position can be held by multiple people depends on design." If history must be kept:

```text
phan_cong(
    nhan_vien_id,
    vi_tri_id,
    valid_from,
    valid_to
)
```

An employee can have multiple `phan_cong` rows **across periods**, yet at most one **currently active** row at a given time if that is the rule. Placing `UNIQUE(nhan_vien_id)` alone prevents **all historical changes**, violating the requirement.

To guarantee **non-overlapping effective intervals**, use a constraint strategy suited to the database—such as exclusion/range constraints, locks/transactions, or contention-safe check workflows. `UNIQUE(nhan_vien_id, valid_from)` only prevents two records starting at the exact same instant; it **does not prevent overlapping intervals**.

### 14.2. Scoping by Organization or Tenant

In a multi-tenant application, a class code `"L01"` may be unique **within one organization**, yet not unique **across the whole system**.

Then the business identifier may need a **composite key with `tenant_id`**. Foreign keys and permission checks must prevent a record belonging to organization A from accidentally referencing data of organization B.

For instance, knowing two rows share `khoa_hoc_id` is insufficient to conclude they are allowed to link if identifiers are scoped per organization. Design must clarify **the uniqueness scope** of every key.

### 14.3. Ternary Relationships Cannot Always Be Split Into Three Binary Relationships

A class schedule may depend simultaneously on **class section**, **room**, and **time slot**:

```text
lich_hoc(lop_hoc_id, phong_id, ca_hoc_id)
```

If the constraint genuinely involves **the triple**, splitting into three pair tables `(class,room)`, `(class,slot)`, `(room,slot)` can lose the joint constraint. Joining pairs back together can sometimes generate **triples that never existed** (*spurious tuples*).

Thus, 1:1, 1:N, and N:M labels are very useful for **binary** relationships, yet when an event depends on multiple entities simultaneously, model an **n-ary associative entity** and its constraints.

## 15. Process for Designing Relationships from Business Requirements

A process can follow these steps:

### Step 1 — List Entities and Identifiers

Identify learners, courses, lessons, profiles, and events to store. Determine which key distinguishes each object and within what scope.

### Step 2 — Write Two Sentences for Each Relationship

Example:

1. "How many courses can one learner enroll in?"
2. "How many learners can enroll in one course?"

Record both **minimum** and **maximum** counts. Do not simply label N:M without checking whether zero links are allowed.

### Step 3 — Choose Where Links Are Stored

| Relationship Type | Common Representation |
| --- | --- |
| 1:1 | Unique foreign key, or shared primary key |
| 1:N | Foreign key on the many-side table |
| N:M | Junction table carrying two foreign keys, with an appropriate unique key |

### Step 4 — Attach Constraints to the Data Contract

Specify `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, composite keys, deletion policies, and time scopes. Document which rules **the DB can enforce** and which require **transactions or cross-table checks**.

### Step 5 — Identify Real Read/Write Paths

What does the app frequently ask? Lessons per course, learners per course, enrollment status, participation counts, change history? These queries guide **indexes**, JSON response shapes, and pagination needs.

### Step 6 — Test Edge Cases

- Learner with no extended profile yet.
- Newly created course with no lessons yet.
- One learner enrolled in many courses.
- One course with many learners.
- Two concurrent enrollment requests.
- Canceling and re-enrolling in the same course.
- Deleting or retiring a course that already has history.

### Step 7 — Verify Performance and Consistency

Design indexes on frequently queried foreign-key columns, especially in N:M junction tables. Remember: **foreign keys do not automatically get indexes created on the child table in every DBMS**. Instead of guessing, inspect execution plans (*EXPLAIN*) and existing indexes.

Finally, define consistency when multiple requests update concurrently and how data is propagated to views, caches, or analytics systems.

## 16. Common Misconceptions

| Misconception | Why It Is Inaccurate | Correct Understanding |
| --- | --- | --- |
| "1:1 only needs a FOREIGN KEY" | A non-unique foreign key can still repeat | Use `UNIQUE` / shared primary key when at most one is required |
| "`NOT NULL` on profiles guarantees every learner has a profile" | It only requires each **profile** to have an owner | Mandatory existence in the reverse direction needs another mechanism |
| "1:N must store a list of IDs in the parent column" | Hard to enforce foreign keys and query per element | Usually place FK on the child table |
| "N:M can store a comma-separated string of IDs" | No per-ID referential integrity in standard relational design | Use a junction table |
| "Junction tables have no attributes" | Status/join date can belong to the relationship itself | Store attributes on the junction record |
| "Just adding an auto-increment `id` stops duplicates" | Two rows with different IDs can still share the same FK pair | Add unique constraints matching business rules |
| "Every pair in `CROSS JOIN` is a real link" | Cartesian product gives candidates, not real relations | Read from the junction table / `JOIN` |
| "`COUNT(*)` after `LEFT JOIN` always counts child records" | Parents with no children still produce one joined row | Use `COUNT(child.id)` matching the goal |
| "Two independent 1:N JOINs do not affect each other" | Can multiply child row counts | Aggregate each relationship before joining |
| "N:M models always have one fixed composite key" | History and repeat participation change uniqueness | Design keys around the lifecycle |
| "Document DBs have no relationships" | Business relationships still exist | Choose embedding/referencing and maintain consistency |
| "Foreign keys and transactions guarantee all business rules" | Many conditions depend on state, time, and contention | Design holistic workflows and constraints |

## 17. Practice Exercises with Hints

### Exercise 1 — Classify Three Relationships

An application has:

- Each account has at most one extended security settings record.
- A study group has many posts; each post belongs to one group.
- A user can join many groups; each group has many users.

Classify 1:1, 1:N, N:M and choose where to place foreign keys.

**Suggested answer:** account–settings is **1:1** (unique FK or shared PK); group–posts is **1:N** (FK `nhom_id` on posts table); user–group is **N:M** (table `thanh_vien_nhom` with two FKs).

### Exercise 2 — Spot the Missing Piece in DDL

Given a 1:1 model:

```sql
CREATE TABLE ho_so (
    id BIGINT PRIMARY KEY,
    hoc_vien_id BIGINT NOT NULL,
    FOREIGN KEY (hoc_vien_id) REFERENCES hoc_vien(id)
);
```

What is missing if each learner may have at most one profile? Suggest a change.

**Answer:** `UNIQUE(hoc_vien_id)` is needed, or use `hoc_vien_id` as primary key. `FOREIGN KEY` and `NOT NULL` do not prevent two profiles belonging to the same learner.

### Exercise 3 — Counting N:M

Given `H={101,102,103}` and `K={7,8}`. Enrollment pairs are:

```text
(101,7), (101,8), (103,8)
```

What is `|H×K|`; how many actual enrollment records exist; how many learners does course 7 have?

**Answer:** the Cartesian product has `3×2=6` pairs; the actual relation has **3** records; course 7 has **1** enrolled learner.

### Exercise 4 — Which Relationship Does the Attribute Belong To?

A person participates in two projects with **two different roles**: member in project A, lead in project B. Should `vai_tro` be placed in the person table or the project table?

**Answer:** since the role depends on **the `(person, project)` pair**, store it in the junction table `tham_gia_du_an` or an appropriate assignment entity, not as a global role field on the person or project.

### Exercise 5 — Counting Correctly When Child Records Are Absent

Write SQL counting lessons for **every** course, including courses with no lessons yet. Why can using `COUNT(*)` on a `LEFT JOIN` be wrong?

**Hint:**

```sql
SELECT k.id, COUNT(b.id) AS so_bai
FROM khoa_hoc AS k
LEFT JOIN bai_hoc AS b ON b.khoa_hoc_id = k.id
GROUP BY k.id;
```

Courses with no lessons still produce one row via `LEFT JOIN`, yet `b.id` is `NULL` in that row so `COUNT(b.id)=0`.

### Exercise 6 — Uniqueness Over History

A learner can retake the same course in different cohorts. Should `(hoc_vien_id, khoa_hoc_id)` be the primary key for the entire history table?

**Answer:** no, if multiple enrollments for the same pair must be retained. Define what distinguishes "one enrollment"—such as `dot_hoc_id`, `lan_dang_ky_id`, or another rule; key design must reflect real uniqueness.

### Exercise 7 — Row-Multiplication Bug from `JOIN`

A learner has 2 enrollments and 3 notifications. How many rows can joining learners with both child tables produce for that learner? To count enrollments and notifications accurately, what should be done?

**Answer:** it can produce `2×3=6` rows. Aggregate the two child sets **separately** and then join the results by `hoc_vien_id`, or use another query form preserving exact counting semantics.

### Exercise 8 — Choosing a JSON Representation

An API returns a learner and enrolled courses; each enrollment needs `trangThai` and `ngayDangKy`. Compare two options:

```json
{"khoaHocIds": [7, 8]}
```

and:

```json
{
  "dangKy": [
    {"khoaHocId": 7, "trangThai": "ACTIVE", "ngayDangKy": "2026-11-28"},
    {"khoaHocId": 8, "trangThai": "COMPLETED", "ngayDangKy": "2026-11-20"}
  ]
}
```

**Hint:** the first option preserves only the ID set; the second also represents **attributes of each link**. Standardize time formats, field meanings, and API exposure policies.

### Exercise 9 — Self-Referencing Relationship

If an employee has at most one manager yet a manager has many employees, where should the foreign key be placed? Is `quan_ly_id <> id` enough to prevent all cycles?

**Answer:** place foreign key `quan_ly_id` on the employees table itself, referencing `nhan_vien.id`. The non-self-management condition blocks only cycles of length 1; multi-employee cycles require other controls.

### Exercise 10 — Temporal Relationship Model

A learner can enroll in the same course multiple times across different cohorts. Design the main columns of the junction table and state the constraint needed if each learner has **one enrollment per cohort**.

**Hint:** columns could be `hoc_vien_id`, `khoa_hoc_id`, `dot_hoc_id`, `trang_thai`, and `ngay_dang_ky`. A unique constraint on the triple `(hoc_vien_id,khoa_hoc_id,dot_hoc_id)` fits the prompt's assumption; FKs for the IDs and status-transition policies are needed.

## 18. Checklist When Finalizing a Relational Model

1. **Entities:** are objects and identifiers of each type properly identified?
2. **Relationship direction:** have link counts been asked in **both directions**?
3. **Participation:** does each side allow 0, 1, or many; are there optional states?
4. **1:1:** is there a unique foreign key / shared primary key; has two-sided mandatory participation been handled?
5. **1:N:** is the foreign key on the many-side table, properly named, with the right `NULL` rules?
6. **N:M:** is there a junction table, foreign keys, unique keys, and link-specific attributes?
7. **History:** is the ID pair truly unique over the entire lifecycle or only per cohort/time?
8. **Integrity:** are appropriate `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, and `CHECK` constraints in place?
9. **Deletes and updates:** have `CASCADE`, restricted deletes, or history retention been decided per business rules?
10. **Queries:** do queries use `JOIN` along real relationships rather than accidentally producing Cartesian products; is there child row-multiplication risk when counting?
11. **Access paths:** have foreign-key indexes, pagination, and execution plans been considered?
12. **Concurrency:** do link-creation operations have duplicate-prevention constraints right at the data layer?
13. **API representation:** use IDs, nested objects, or link records; are nesting loops and oversized payloads avoided?
14. **Scope:** are keys unique per tenant, time window, and business context?

**Takeaway:** 1:1, 1:N, and N:M describe **the permitted numbers of links between entities**, not merely where columns sit. In relational models, **1:1** typically needs a unique foreign key, **1:N** typically puts the foreign key on the many side, and **N:M** typically needs a **junction table**. Designing well requires combining **cardinality, participation, identity, referential integrity, time, and business rules**, then verifying query shapes and how data is exchanged across programs, APIs, or other storage systems.
