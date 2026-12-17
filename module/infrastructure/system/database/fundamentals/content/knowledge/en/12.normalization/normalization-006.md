# Second Normal Form (2NF) and Partial Key Dependencies

## Learning objectives

After this lesson, learners can:

1. State **Second Normal Form (2NF)** accurately based on First Normal Form, candidate keys, and functional dependencies.
2. Distinguish a **full functional dependency** from a **partial dependency on part of a candidate key**, especially for composite keys.
3. Identify **prime attributes** and **non-prime attributes** when checking 2NF.
4. Analyze insertion, update, and deletion anomalies caused by information repetition and decompose tables to resolve them.
5. Implement decomposed tables using `PRIMARY KEY`, `FOREIGN KEY`, and SQL; explain why 2NF **is not synonymous** with 3NF.

This lesson is part of the **Data Normalization** chapter in the `DATABASE_FUNDAMENTALS` module. Concepts of the relational model, attributes, keys, constraints, and SQL all contribute to designing understandable schemas, reducing duplication, and maintaining integrity when concurrent transactions update data.

## 1. From course enrollment to signs of an unnormalized table

Suppose a training system stores all course enrollment info in **a single table**:

```text
DANG_KY_TONG_HOP(
    ma_sv,
    ho_ten_sv,
    ma_hp,
    ten_hp,
    so_tin_chi,
    hoc_ky,
    diem
)
```

A sample data state:

| ma_sv | ho_ten_sv | ma_hp | ten_hp | so_tin_chi | hoc_ky | diem |
| --- | --- | --- | --- | ---: | --- | ---: |
| SV01 | Nguyễn An | DB101 | Database Systems | 3 | 2026-1 | 8.5 |
| SV01 | Nguyễn An | NET102 | Computer Networks | 3 | 2026-1 | 9.0 |
| SV02 | Trần Bình | DB101 | Database Systems | 3 | 2026-1 | 7.5 |
| SV01 | Nguyễn An | DB101 | Database Systems | 3 | 2026-2 | `NULL` |

**Business assumptions of the example:**

- Each student has a unique `ma_sv`; at the moment under consideration, that ID determines their current full name.
- Each course has a unique `ma_hp`; the course code determines the course title and credit count per the current catalog.
- A student may retake the same course in **a different term**, but cannot enroll twice in the same course during the same term.
- Grade `diem` is the score attached to **an enrollment attempt**; `NULL` indicates no grade yet.

Therefore, a **candidate key** of the table is:

\[
K = \{\text{ma\_sv},\text{ma\_hp},\text{hoc\_ky}\}.
\]

`ma_sv` alone cannot identify a row because one student has many enrollments. `ma_hp` alone cannot either because many students take the same course. The pair `(ma_sv, ma_hp)` is also insufficient because retakes can happen in other terms.

Looking closer, **student full name** does not depend on course code or term; **course title** does not depend on the enrolled student. They depend only on **part of the composite key**. That is the issue 2NF addresses.

## 2. Concepts to master before checking 2NF

### 2.1. Functional dependency (FD)

In relational schema `R`, the notation:

\[
X \rightarrow Y
\]

is read **`X` functionally determines `Y`**: in every valid state of the relation, **two tuples with identical values on `X` must have identical values on `Y`**.

For example, if student ID identifies a student profile:

\[
\text{ma\_sv} \rightarrow \text{ho\_ten\_sv}.
\]

Read as: knowing `ma_sv` determines `ho_ten_sv` in the current data state under business rules. It does not mean full names can never change; if a name changes, every place storing that current info must stay consistent.

Similarly:

\[
\text{ma\_hp} \rightarrow \{\text{ten\_hp},\text{so\_tin\_chi}\}.
\]

And assuming one enrollment per term:

\[
\{\text{ma\_sv},\text{ma\_hp},\text{hoc\_ky}\}\rightarrow \text{diem}.
\]

**A functional dependency is a rule over all valid states**, not something safely deduced from just a few sample rows. Sample data can **refute** an FD if a counterexample is found, yet cannot by itself prove the FD will always hold in the future.

### 2.2. Superkey, candidate key, and composite key

- **Superkey:** an attribute set sufficient to uniquely identify one tuple in the relation.
- **Candidate key:** a **minimal** superkey; removing any attribute means the remaining set no longer guarantees identification.
- **Primary key:** a candidate key chosen as the main identifying key when designing the table.
- **Composite key:** a key consisting of two or more attributes.

In this example, `{ma_sv, ma_hp, hoc_ky}` is a composite candidate key. Meanwhile `{ma_sv, ma_hp, hoc_ky, ho_ten_sv}` is a **non-minimal** superkey, because adding full name is redundant for identification.

### 2.3. Prime and non-prime attributes

A **prime attribute** is an attribute appearing in **at least one candidate key**. A **non-prime attribute** is an attribute **not belonging to any candidate key**.

Assuming `DANG_KY_TONG_HOP` has only the candidate key `K` stated above:

| Attribute category | Attributes in the example |
| --- | --- |
| **Prime** | `ma_sv`, `ma_hp`, `hoc_ky` |
| **Non-prime** | `ho_ten_sv`, `ten_hp`, `so_tin_chi`, `diem` |

Note: "prime" here **does not mean** "belongs to the single primary key"; **all candidate keys** must be inspected. Likewise, "non-prime" does not mean low-value or unimportant to the business.

## 3. Full functional dependency vs. partial key dependency

### 3.1. Full functional dependency

Suppose `X \rightarrow A`. We say `A` is **fully functionally dependent on `X`** when:

1. `X` determines `A`; and
2. **no proper subset of `X`** still determines `A`.

Written in set notation:

\[
X\rightarrow A
\quad \text{and} \quad
\forall X' \subsetneq X,\ X'\not\rightarrow A.
\]

For the course grade in the example, we **assume**:

\[
\{\text{ma\_sv},\text{ma\_hp},\text{hoc\_ky}\}
\rightarrow \text{diem}
\]

is a **full** dependency: to know the grade of a specific attempt, student, course, and term are all required. No proper part of this key determines the grade across all valid states.

### 3.2. Partial dependency

An attribute `A` **partially depends on candidate key `K`** if `K` determines `A`, yet there exists a **proper subset `X` of `K`** such that:

\[
X \subsetneq K
\quad \text{and} \quad
X\rightarrow A.
\]

With candidate key:

```text
K = (ma_sv, ma_hp, hoc_ky)
```

we have:

```text
ma_sv                  -> ho_ten_sv
ma_hp                  -> ten_hp
ma_hp                  -> so_tin_chi
(ma_sv, ma_hp, hoc_ky) -> diem
```

Because both `{ma_sv}` and `{ma_hp}` are proper subsets of `K`, the three attributes `ho_ten_sv`, `ten_hp`, and `so_tin_chi` **depend on part of the candidate key**. Conversely, under our assumptions, `diem` requires all three components of `K`, so it has no partial dependency of this kind.

```mermaid
flowchart LR
    K["Candidate key:<br/>ma_sv + ma_hp + hoc_ky"]
    SV["ma_sv"] --> TEN["ho_ten_sv"]
    HP["ma_hp"] --> TENHP["ten_hp"]
    HP --> TC["so_tin_chi"]
    K --> DIEM["diem"]
    SV -.-> K
    HP -.-> K
```

*Diagram illustrating functional dependencies within the example's scope. Dashed arrows indicate `ma_sv` and `ma_hp` are components of the candidate key, not foreign-key relationships.*

### 3.3. Two misunderstandings to avoid

**Misunderstanding 1 — "Partial dependency" means a partially filled value.** False. "Partial" refers to the **subset of attributes on the left-hand side of an FD** relative to a composite key, not blank data or `NULL`.

**Misunderstanding 2 — Every attribute determined by a key is fully dependent.** False. `K\rightarrow A` only tells you the key determines `A`; you must check **all proper subsets** of `K` before concluding full dependency.

## 4. Exact definition of Second Normal Form (2NF)

A relational schema is in **2NF** when:

1. It is already in **First Normal Form (1NF)** under the relational interpretation being used.
2. **Every non-prime attribute is fully functionally dependent on every candidate key** of the relation; in other words, **no non-prime attribute functionally depends on a proper subset of any candidate key**.

Short summary:

> **2NF = 1NF + no partial dependency of a non-prime attribute on a candidate key.**

A detail easily overlooked is **"every candidate key"**, not only the key chosen as `PRIMARY KEY`. If a table has multiple candidate keys, every one of them must be checked.

In `DANG_KY_TONG_HOP`, `ho_ten_sv`, `ten_hp`, and `so_tin_chi` are non-prime attributes and each depends on a subset of the composite key. Thus, under the stated assumptions, the table **is not in 2NF**, even though each cell stores a single value and the table has no repeating columns.

### 4.1. Why start from 1NF?

If a cell `ds_hoc_phan` holds a list of courses needing independent querying and updating, how those elements are organized must be resolved first. 2NF focuses on **dependencies between attributes and parts of keys**, rather than replacing 1NF's requirement of proper single-valued/non-repeating structure.

In our example, each row corresponds to **one enrollment attempt** and `ma_hp` holds only one course code, so we already have a suitable row structure for analyzing FDs and 2NF.

## 5. Data anomalies stemming from partial dependencies

When descriptive data about **students** and **courses** repeats on every **enrollment attempt**, the system suffers **anomalies**.

### 5.1. Update anomaly

Student `SV01` changes their name from "Nguyễn An" to "Nguyễn Minh An". In the combined table, `SV01` appears in three rows. If an update modifies only two rows, the data becomes:

```text
SV01 | Nguyễn Minh An | DB101  | 2026-1
SV01 | Nguyễn Minh An | NET102 | 2026-1
SV01 | Nguyễn An      | DB101  | 2026-2
```

One student ID now has **two current names**, violating `ma_sv → ho_ten_sv`.

Similarly, if course `DB101`'s title is edited, every enrollment row for that course must change simultaneously; missing one row creates contradictory data.

### 5.2. Insert anomaly

The academic office wants to add a new course `AI201`, yet **no student has enrolled**. In the combined table with primary key `(ma_sv,ma_hp,hoc_ky)` and mandatory `ma_sv`, you cannot insert a row "holding only course info" while still representing a valid enrollment.

Similarly, a student who has not enrolled in any course yet cannot easily be stored if the system only has the combined enrollment table.

### 5.3. Delete anomaly

If **the last enrollment** of `NET102` is deleted, its `ten_hp` and `so_tin_chi` info also disappears from the combined table, even though the course still exists in the curriculum.

**Root cause:** Data for object types with distinct lifecycles is locked together into the same enrollment row. Splitting along proper dependencies lets them be stored independently.

| Anomaly | Symptom | 2NF-related cause |
| --- | --- | --- |
| Update | Student/course names diverge across rows. | Attribute depends on only one key component yet repeats across the full key. |
| Insert | Cannot create a course with no enrollments yet. | Course entity has to piggyback on an enrollment row. |
| Delete | Deleting last enrollment erases course info. | Course data has no independent place of storage. |

Anomalies do not just waste storage: they create risks to **data integrity, query accuracy, and concurrency control during updates**.

## 6. Decomposing into relations in 2NF

Based on the identified functional dependencies, we split into:

```text
SINH_VIEN(
    ma_sv,          -- PK
    ho_ten_sv
)

HOC_PHAN(
    ma_hp,          -- PK
    ten_hp,
    so_tin_chi
)

DANG_KY(
    ma_sv,          -- part of PK and FK -> SINH_VIEN
    ma_hp,          -- part of PK and FK -> HOC_PHAN
    hoc_ky,         -- part of PK
    diem
)
-- PK of DANG_KY: (ma_sv, ma_hp, hoc_ky)
```

```mermaid
erDiagram
    SINH_VIEN ||--o{ DANG_KY : "enrolls"
    HOC_PHAN ||--o{ DANG_KY : "enrolled_in"
    SINH_VIEN {
        varchar ma_sv PK
        text ho_ten_sv
    }
    HOC_PHAN {
        varchar ma_hp PK
        text ten_hp
        integer so_tin_chi
    }
    DANG_KY {
        varchar ma_sv PK, FK
        varchar ma_hp PK, FK
        varchar hoc_ky PK
        numeric diem
    }
```

### 6.1. Why does this split resolve partial dependencies?

**`SINH_VIEN` relation:** `ma_sv` is primary key; `ho_ten_sv` depends on `ma_sv`. Course code and term no longer sit as extra key components in the student relation.

**`HOC_PHAN` relation:** `ma_hp` is primary key; `ten_hp` and `so_tin_chi` depend on course code. Renaming a course requires updating only **one course row**.

**`DANG_KY` relation:** `(ma_sv, ma_hp, hoc_ky)` is the composite primary key, and `diem` by assumption depends fully on **all three components**. Student names and course titles no longer repeat inside enrollment rows.

Adding a student or course no longer requires creating a dummy enrollment. Deleting the last enrollment does not delete independent student or course records.

### 6.2. Implementation in PostgreSQL

```sql
CREATE TABLE sinh_vien (
    ma_sv VARCHAR(20) PRIMARY KEY,
    ho_ten_sv TEXT NOT NULL
);

CREATE TABLE hoc_phan (
    ma_hp VARCHAR(20) PRIMARY KEY,
    ten_hp TEXT NOT NULL,
    so_tin_chi INTEGER NOT NULL CHECK (so_tin_chi > 0)
);

CREATE TABLE dang_ky (
    ma_sv VARCHAR(20) NOT NULL
        REFERENCES sinh_vien(ma_sv) ON DELETE RESTRICT,
    ma_hp VARCHAR(20) NOT NULL
        REFERENCES hoc_phan(ma_hp) ON DELETE RESTRICT,
    hoc_ky VARCHAR(20) NOT NULL,
    diem NUMERIC(4, 2) CHECK (diem BETWEEN 0 AND 10),
    PRIMARY KEY (ma_sv, ma_hp, hoc_ky)
);
```

The constraints serve two purposes:

- `PRIMARY KEY` protects uniqueness of **each entity and each enrollment**.
- `FOREIGN KEY` prevents creating enrollments pointing to non-existent students/courses; `CHECK` constrains credit and grade domains.

`diem` allows `NULL` to store enrollments **without a grade yet**. PostgreSQL's `CHECK (diem BETWEEN 0 AND 10)` does not block `NULL`; if business rules require a grade when status is completed, an additional status column and corresponding rule must be designed.

### 6.3. Inserting data

```sql
INSERT INTO sinh_vien (ma_sv, ho_ten_sv) VALUES
    ('SV01', 'Nguyễn An'),
    ('SV02', 'Trần Bình');

INSERT INTO hoc_phan (ma_hp, ten_hp, so_tin_chi) VALUES
    ('DB101', 'Database Systems', 3),
    ('NET102', 'Computer Networks', 3);

INSERT INTO dang_ky (ma_sv, ma_hp, hoc_ky, diem) VALUES
    ('SV01', 'DB101',  '2026-1', 8.5),
    ('SV01', 'NET102', '2026-1', 9.0),
    ('SV02', 'DB101',  '2026-1', 7.5),
    ('SV01', 'DB101',  '2026-2', NULL);
```

### 6.4. Reconstructing the combined view with `JOIN`

The application can still retrieve results containing student name, course title, and grade without duplicating those fields in every enrollment:

```sql
SELECT dk.ma_sv,
       sv.ho_ten_sv,
       dk.ma_hp,
       hp.ten_hp,
       hp.so_tin_chi,
       dk.hoc_ky,
       dk.diem
FROM dang_ky AS dk
JOIN sinh_vien AS sv ON sv.ma_sv = dk.ma_sv
JOIN hoc_phan AS hp ON hp.ma_hp = dk.ma_hp
ORDER BY dk.ma_sv, dk.ma_hp, dk.hoc_ky;
```

Because parent tables have unique keys and the enrollment table has valid foreign keys, each enrollment row matches **exactly one** student row and **exactly one** course row. Under the example's assumptions, `JOIN` accurately reconstructs the information present in the original enrollment rows.

### 6.5. Updating and deleting after decomposition

```sql
-- Update student name in one place:
UPDATE sinh_vien
SET ho_ten_sv = 'Nguyễn Minh An'
WHERE ma_sv = 'SV01';

-- Update course title in one place:
UPDATE hoc_phan
SET ten_hp = 'Foundational Databases'
WHERE ma_hp = 'DB101';

-- Delete one enrollment without deleting the course record:
DELETE FROM dang_ky
WHERE ma_sv = 'SV01'
  AND ma_hp = 'NET102'
  AND hoc_ky = '2026-1';
```

If additional rules exist for preserving academic grade history, grade-edit permissions, or enrollment timestamps, those are **additional business constraints**; 2NF does not define them by itself.

## 7. Proper decomposition must check lossless join and dependency preservation

Normalization does not mean simply chopping tables into small pieces is good. Two critical criteria must be verified:

### 7.1. Lossless-join decomposition

**Lossless** means when joining the decomposed relations under appropriate conditions, we neither create **spurious enrollment tuples** nor lose valid enrollment tuples that existed in the original relation.

In this example, `SINH_VIEN.ma_sv` and `HOC_PHAN.ma_hp` are unique keys, and `DANG_KY` references them. When joining `DANG_KY` with both parent tables, each enrollment matches exactly one student and one course. Thus we never have to guess student/course names from duplicated text.

**Scope note:** After splitting, `SINH_VIEN` can store **students with no enrollments yet**, and `HOC_PHAN` can store **courses with no students yet**. An `INNER JOIN` starting from `DANG_KY` returns data only for **existing enrollments**; this is not a sign of data loss in the new design. It is the result of each entity type being stored independently.

### 7.2. Dependency preservation

Important dependencies need sensible places to be enforced:

| Business dependency | Decomposed table | Corresponding constraint |
| --- | --- | --- |
| `ma_sv → ho_ten_sv` | `SINH_VIEN` | `PRIMARY KEY(ma_sv)`. |
| `ma_hp → ten_hp, so_tin_chi` | `HOC_PHAN` | `PRIMARY KEY(ma_hp)`. |
| `(ma_sv, ma_hp, hoc_ky) → diem` | `DANG_KY` | `PRIMARY KEY(ma_sv, ma_hp, hoc_ky)`. |
| Every enrollment references a real student/course. | `DANG_KY` → two parents | Two `FOREIGN KEY`s. |

In this example, core functional dependencies are represented directly inside their corresponding tables. In more complex problems, a decomposition may not simultaneously satisfy every goal (high normal form, lossless, preserving all dependencies); this must be analyzed prior to applying it.

## 8. Second example: warehouse inventory by warehouse and product

Consider schema:

```text
TON_KHO_TONG_HOP(
    ma_kho,
    ten_kho,
    ma_san_pham,
    ten_san_pham,
    so_luong
)
```

**Assumptions:**

- Each product has a unique code; current product name is determined by that code.
- Each warehouse has a unique code; current warehouse name is determined by warehouse code.
- Each pair `(ma_kho, ma_san_pham)` has one current inventory count.

Therefore:

```text
(ma_kho, ma_san_pham) -> so_luong
ma_kho                -> ten_kho
ma_san_pham           -> ten_san_pham
```

If `(ma_kho, ma_san_pham)` is the candidate key, the two names `ten_kho` and `ten_san_pham` depend on **individual components** of the key. This table has the same 2NF issue as the course enrollment example.

Design after splitting:

```text
KHO(ma_kho, ten_kho)
SAN_PHAM(ma_san_pham, ten_san_pham)
TON_KHO(ma_kho, ma_san_pham, so_luong)
```

```sql
-- Standalone example, PostgreSQL
CREATE TABLE kho (
    ma_kho VARCHAR(20) PRIMARY KEY,
    ten_kho TEXT NOT NULL
);

CREATE TABLE san_pham (
    ma_san_pham VARCHAR(20) PRIMARY KEY,
    ten_san_pham TEXT NOT NULL
);

CREATE TABLE ton_kho (
    ma_kho VARCHAR(20) NOT NULL REFERENCES kho(ma_kho),
    ma_san_pham VARCHAR(20) NOT NULL REFERENCES san_pham(ma_san_pham),
    so_luong INTEGER NOT NULL CHECK (so_luong >= 0),
    PRIMARY KEY (ma_kho, ma_san_pham)
);
```

The system updates warehouse or product names in one place; each inventory row stores only what belongs to the **warehouse–product pair**. Still, 2NF does not solve **concurrent transactions deducting inventory simultaneously**: the system still requires transactions, conditional updates, locking, and proper isolation levels.

## 9. Three common pitfalls when evaluating 2NF

### 9.1. Single-attribute key: normally no partial dependency

Consider schema:

```text
NHAN_VIEN(ma_nv, ma_phong, ten_phong)
```

Assume `ma_nv` is the **sole candidate key**. Then `{ma_nv}` has no **non-empty** proper subset to cause standard partial dependencies. Hence, if the table satisfies 1NF and the appropriate FDs, it **is in 2NF**, even though department data repeats.

For example:

```text
ma_nv    -> ma_phong
ma_phong -> ten_phong
```

Here `ten_phong` depends **transitively** on `ma_nv` through `ma_phong`. That issue is analyzed further in **Third Normal Form (3NF)**, not necessarily a 2NF flaw.

> Having a single-attribute candidate key **does not guarantee** the table is in 3NF, BCNF, or free of redundancy.

### 9.2. An auto-generated `id` primary key does not "cure" 2NF flaws

Suppose we add an auto-incrementing `id` column to `DANG_KY_TONG_HOP`:

```text
DANG_KY_TONG_HOP(
    id, ma_sv, ho_ten_sv, ma_hp, ten_hp,
    so_tin_chi, hoc_ky, diem
)
```

The design has two mandatory uniqueness constraints:

```sql
-- Structural illustration, not a statement to apply to tables created above.
id BIGINT PRIMARY KEY,
ma_sv VARCHAR(20) NOT NULL,
ma_hp VARCHAR(20) NOT NULL,
hoc_ky VARCHAR(20) NOT NULL,
UNIQUE (ma_sv, ma_hp, hoc_ky)
```

Now there are **at least two candidate keys**:

- `{id}` — chosen as the primary key.
- `{ma_sv, ma_hp, hoc_ky}` — composite business candidate key.

Meanwhile, `ma_sv → ho_ten_sv` remains a dependency on **part of the composite candidate key**. By the strict definition checking **all candidate keys**, the table **still violates 2NF**, even though the primary key `id` has only one column.

**Conversely**, if the system declares only `id` as unique and has **no business rule** making the triple a candidate key, re-examine the data semantics; you cannot assume the triple is a key from sample data alone. Adding an ID column does not eliminate update anomalies, and formal 2NF conclusions must rely on **all real candidate keys**.

### 9.3. Prime vs. non-prime attributes

Some introductory materials phrase 2NF as "every **non-key** attribute must depend on **the entire primary key**." This phrasing works conveniently when there is **only one candidate key**, yet causes errors when multiple candidate keys exist and attributes participate in different keys.

The stricter standard definition uses **non-prime attributes** and **all candidate keys**. Any attribute participating in any candidate key is **prime**, even if it is not inside the chosen primary key.

| Verification question | Accurate answer |
| --- | --- |
| "Has an `id` column as PK, so it's definitely 2NF?" | Insufficient; must find **all candidate keys**. |
| "Can a composite candidate key coexist with a single-column key?" | Yes. |
| "Does any partial dependency violate 2NF?" | The 2NF condition focuses on **non-prime** attributes partially depending on a candidate key. |
| "Does 2NF guarantee no transitive dependencies remain?" | No. That is part of 3NF. |
| "Is checking sample data for no duplicates enough to identify keys?" | No. Requires business constraints holding over all valid states. |

## 10. How does 2NF differ from 1NF and 3NF?

| Normal form | Main focus | Problem example |
| --- | --- | --- |
| **1NF** | Relational structure with attributes having defined domains; avoid repeating groups such as multiple columns for the same set of elements needing independent manipulation. | `mon_1`, `mon_2`, `mon_3` in one student row. |
| **2NF** | Do not let **non-prime** attributes depend on **part of a candidate key**. | `ten_hp` depends only on `ma_hp` in an enrollment table with a composite key. |
| **3NF** | Address improper dependencies among attributes per 3NF conditions, especially transitive dependencies via non-superkey determinants. | `ma_nv → ma_phong → ten_phong` where `ma_phong` is not a superkey and `ten_phong` is non-prime. |

**Hierarchy relationship:** A relation in 3NF is also in 2NF; a relation in 2NF is also in 1NF. The converse **does not hold automatically**.

Do not apply the slogan "2NF handles partial dependencies, 3NF handles transitive dependencies" as the sole mechanical test: for formal conclusions, analyze **functional dependencies and all candidate keys**.

## 11. Workflow to check 2NF for a new table

### Step 1 — Confirm data structure is suitable for 1NF evaluation

Inspect values and repeating groups: what does each row represent? Should lists stored in one cell become independent child rows? Can it split into enrollment, order-detail, or employee-skill entities?

### Step 2 — List all candidate keys

Do not list only the current `PRIMARY KEY`. Ask:

- Which column pairs/groups are guaranteed unique by the business?
- Can an attribute be dropped while still identifying a row?
- Do natural keys and surrogate keys coexist?
- Does `UNIQUE` handle `NULL` appropriately to serve as a mandatory identifier?

### Step 3 — List reliable functional dependencies

Write with arrows, for example:

```text
ma_sv -> ho_ten_sv
ma_hp -> ten_hp, so_tin_chi
(ma_sv, ma_hp, hoc_ky) -> diem
```

Cross-check against business rules. Do not infer "`ma_hp → so_tin_chi`" if credit count can vary by **curriculum version, time period, or class type** not distinguished by the course code.

### Step 4 — Mark prime and non-prime attributes

The union of all attributes belonging to **any candidate key** forms the prime attribute set. All remaining attributes are non-prime.

### Step 5 — Find dependencies from proper subsets of each candidate key

For each composite candidate key `K`, check if there is `X \subsetneq K` such that `X → A`, where `A` is a non-prime attribute. If so, the relation **is not in 2NF**.

### Step 6 — Decompose along meaningful dependencies

Move attributes describing independent objects into those objects' tables, e.g.:

```text
ma_sv -> ho_ten_sv          => SINH_VIEN
ma_hp -> ten_hp, so_tin_chi => HOC_PHAN
composite key -> diem       => DANG_KY
```

Do not divide tables based merely on column names; the goal is **placing attributes with the exact object they depend on**.

### Step 7 — Verify joins and constraints after decomposition

Confirm no spurious tuples are generated, no enrollments are lost, important FDs are preserved, `PRIMARY KEY`/`UNIQUE`/`FOREIGN KEY` are placed, and update/delete policies are defined. Test common `JOIN` queries.

### Step 8 — Check 3NF/BCNF and operational needs next

2NF is **one step**, not the finish line. If transitive dependencies remain, new tables can still contain redundancy. Also design indexes, transactions, and operational practices suited to real read/write workloads.

## 12. Notes when implementing on a system with existing data

### 12.1. Clean duplicate/conflicting data before decomposing

Suppose the current combined table contains:

| ma_sv | ho_ten_sv | ma_hp | hoc_ky |
| --- | --- | --- | --- |
| SV01 | Nguyễn An | DB101 | 2026-1 |
| SV01 | Nguyễn Minh An | NET102 | 2026-1 |

If `ma_sv → ho_ten_sv` is a real rule, this data is **conflicting**. Do not rush to run `SELECT DISTINCT ma_sv, ho_ten_sv` to populate `SINH_VIEN`, because it still produces **two rows with the same student ID** and triggers a primary key error.

You must determine the **correct value** from business sources, master records, or reconciliation rules before migrating:

1. Identify codes with multiple distinct descriptive values.
2. Decide the correct value and log cases needing manual handling.
3. Load unique student/course tables first, then load enrollment records.
4. Add and verify foreign keys, primary keys, and other constraints.
5. Compare enrollment counts and contents before/after migration.

Example diagnostic query **detecting** student IDs with multiple distinct names, assuming legacy table `dang_ky_tong_hop` exists:

```sql
SELECT ma_sv,
       COUNT(DISTINCT ho_ten_sv) AS so_ten_khac_nhau
FROM dang_ky_tong_hop
GROUP BY ma_sv
HAVING COUNT(DISTINCT ho_ten_sv) > 1;
```

In PostgreSQL, `COUNT(DISTINCT ...)` ignores `NULL`; if the source allows `NULL` names, check missing data separately. This is solely a diagnostic query and **does not automatically fix** a violated functional dependency.

### 12.2. Historical data may require a different model

If a course changes title or credits across years, and past academic transcripts must retain the **version at the time of study**, the simple assumption `ma_hp → ten_hp, so_tin_chi` may no longer suit historical data.

One option is modeling **course versions**:

```text
HOC_PHAN(ma_hp, ten_hien_tai, ...)
PHIEN_BAN_HOC_PHAN(ma_hp, phien_ban, so_tin_chi_ap_dung, ...)
DANG_KY(ma_sv, ma_hp, phien_ban, hoc_ky, diem, ...)
```

Here keys and FKs must be redesigned accordingly; `phien_ban` can be part of the course version record's key. Do not move all attributes along an FD true only for **current data** and accidentally overwrite historical meaning.

### 12.3. Normalization has performance trade-offs

After decomposition, reporting queries often require more `JOIN`s. This is not a design flaw: each table now manages **one kind of information** independently. However:

- Appropriate indexes are needed for foreign keys and common filter conditions.
- Multi-table write transactions must guarantee atomicity.
- During batch data loads, sequence and constraint enforcement must be managed.
- For read-heavy reports, views, materialized views, or separate analytical data models can be used **once measured with clear justification**.

Do not **denormalize** just to avoid writing `JOIN`s without assessing the cost and how copied data will stay consistent.

## 13. Common mistakes

**Mistake 1 — "Every table with a composite key violates 2NF."**  
No. Composite keys are completely valid. An issue arises only when a **non-prime attribute** depends on a **proper subset of a candidate key**.

**Mistake 2 — "Just drop duplicate-name columns from the enrollment table."**  
Insufficient. You must create proper relations, keys, and foreign keys, and verify no data loss or spurious tuples occur.

**Mistake 3 — "Having an auto-increment ID prevents partial dependencies."**  
False if **another composite candidate key** exists or anomalies arise from misplaced info. 2NF examines all candidate keys.

**Mistake 4 — "2NF is just a rule to save bytes."**  
No. The main goal is reducing redundancy that causes **update, insert, and delete anomalies**, thereby protecting consistency.

**Mistake 5 — "Every repeated value violates normalization."**  
No. A student ID appearing in multiple `DANG_KY` rows to represent a foreign key is normal. The problem is **repeating descriptive attributes belonging to another table** outside their proper place.

**Mistake 6 — "2NF resolves all functional dependencies."**  
No. Transitive dependencies can exist in a table that satisfies 2NF. Higher normal forms have their own rules.

**Mistake 7 — "Looking at current data suffices to determine all functional dependencies."**  
No. FDs reflect business rules over all valid states; a small sample might simply lack counterexamples by chance.

**Mistake 8 — "Splitting tables automatically preserves history."**  
No. When attributes change by version/time, historical semantics and effective timestamps must be explicitly modeled.

## 14. Self-check

**Question 1.** Given `DON_HANG_DONG(don_id, stt_dong, ngay_dat, ma_sp, so_luong)`, candidate key `(don_id, stt_dong)`, and FD `don_id → ngay_dat`. Does `ngay_dat` violate 2NF?

*Suggested answer:* Yes, if `ngay_dat` is non-prime. It depends on `don_id`, which is **part** of the composite candidate key. Move `ngay_dat` to the `DON_HANG` table.

**Question 2.** With `DANG_KY(ma_sv, ma_hp, hoc_ky, diem)`, key `(ma_sv,ma_hp,hoc_ky)`, and assuming grade requires all three components, is `diem` partially dependent?

*Suggested answer:* No; under the assumption it depends **fully** on the entire key.

**Question 3.** A table has sole candidate key `{id}` and FDs `id → ma_phong`, `ma_phong → ten_phong`. Can it be in 2NF? What issue might remain?

*Suggested answer:* It can be in 2NF if already in 1NF, since a single-column candidate key has no non-empty proper subset to cause partial dependencies. However, the transitive dependency may violate **3NF**.

**Question 4.** `NHAN_VIEN(id, ma_nv, ten_nv, ma_phong)` has `PRIMARY KEY(id)` and `UNIQUE(ma_nv)`. What must be done before concluding it is in 2NF?

*Suggested answer:* List **all candidate keys** (both `id` and `ma_nv` if `ma_nv` is mandatory and unique), mark prime/non-prime attributes, and check FDs. Inspecting primary key `id` alone is insufficient for overall evaluation.

**Question 5.** If `SV01` has two full names in the enrollment table, why does `SELECT DISTINCT ma_sv, ho_ten_sv` fail to build a valid student table keyed by `ma_sv`?

*Suggested answer:* Because `(SV01, name A)` and `(SV01, name B)` are distinct as pairs yet duplicate `ma_sv`. You must reconcile the rule `ma_sv → ho_ten_sv` and select the right value.

**Question 6.** After splitting the combined enrollment table into `SINH_VIEN`, `HOC_PHAN`, and `DANG_KY`, how can an enrollment list still display student names and course titles?

*Suggested answer:* Use `JOIN` from `DANG_KY` to both tables via foreign keys instead of duplicating names inside `DANG_KY`.

**Question 7.** In an inventory table, `(ma_kho,ma_sp) → so_luong`, `ma_kho → ten_kho`, `ma_sp → ten_sp`. Which tables should it be split into?

*Suggested answer:* `KHO(ma_kho,ten_kho)`, `SAN_PHAM(ma_sp,ten_sp)`, and `TON_KHO(ma_kho,ma_sp,so_luong)` with appropriate PKs/FKs.

**Question 8.** Course titles and credits vary by curriculum version, while past grades must retain the info from when the student studied. Should `ma_hp → so_tin_chi` always be assumed true?

*Suggested answer:* Not necessarily; clarify the actual FD, possibly using `(ma_hp,phien_ban) → so_tin_chi_ap_dung` and referencing the version in historical records.

## Summary

**Second Normal Form (2NF)** requires a relation to be in **1NF** and **every non-prime attribute to be fully functionally dependent on every candidate key**. The characteristic flaw is a descriptive attribute such as `ho_ten_sv` or `ten_hp` depending on only **one component** of a composite candidate key while stored repeatedly in every enrollment.

The solution is analyzing **candidate keys and functional dependencies**, then placing attributes in **the exact relation they describe**, linked by foreign keys. When decomposing, verify **lossless join, dependency preservation, business rules, and historical data**. Reaching 2NF reduces insertion/update/deletion anomalies, yet does not eliminate all transitive dependencies or replace designing transactions, indexes, and DBMS integrity constraints.
