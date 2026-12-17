# Third Normal Form (3NF) and Transitive Dependencies

In an employees table, if every row stores the department ID, department name, and department phone number, information for the same department gets repeated across many rows. When the department phone number changes, the system must update every related row; missing just one row makes the data contradictory.

**Third Normal Form (3NF)** helps organize relational data to curb such duplication. The key is identifying **functional dependencies** and **transitive dependencies**: information about one entity may be piggybacking through an intermediate attribute belonging to another entity.

This lesson belongs to the **Data Normalization** chapter of the **DATABASE_FUNDAMENTALS** module. The goal is to understand the 3NF criterion accurately, learn how to split tables, preserve integrity, and implement in SQL, while recognizing the limits of normalization when building and operating databases.

## 1. Learning outcomes

After this lesson, learners can:

1. Interpret functional dependency notation `X → Y` and distinguish it from coincidences in sample data.
2. Detect transitive dependencies causing redundancy and **insertion, update, and deletion anomalies**.
3. Apply the exact 3NF condition: for every non-trivial functional dependency `X → A`, **`X` is a superkey** or **`A` is a prime attribute**.
4. Decompose a 3NF-violating table into tables with appropriate primary keys, foreign keys, and constraints.
5. Understand the requirements of **lossless join** and **dependency preservation**.
6. Distinguish 2NF, 3NF, and BCNF, avoiding the claim that every transitive dependency automatically violates 3NF.

## 2. Foundations: functional dependencies and keys

### 2.1. A functional dependency is a rule about data

In a relational schema `R`, write:

```text
X → Y
```

to state that: **if two rows have the same values on all attributes in `X`, they must have the same values on all attributes in `Y`**. `X` and `Y` may be single attributes or attribute sets.

For example, under company business rules:

```text
employee_id → employee_name, department_id
department_id → department_name, department_phone
```

This means:

- An `employee_id` identifies an employee, thereby determining their name and department ID.
- A `department_id` determines the official name and phone number of **that department**, regardless of how many employees belong to the department.

A functional dependency is a **semantic constraint assumed to hold across all valid states**, not an observation that a column "happens not to duplicate yet" in three rows currently being viewed.

For example, if a table currently has three people with three different phone numbers, you cannot conclude `employee_phone → employee_id` is a valid functional dependency: phone numbers can be shared, changed, or unassigned.

### 2.2. Attribute sets, superkeys, and candidate keys

Core concepts:

| Term | Meaning | Example |
|---|---|---|
| **Determinant** | Left-hand side `X` in functional dependency `X → Y` | `department_id` in `department_id → department_name` |
| **Superkey** | Attribute set sufficient to uniquely distinguish every valid row | `employee_id`; or `(employee_id, department_id)` if `employee_id` is already unique |
| **Candidate key** | **Minimal** superkey: dropping any component loses identification sufficiency | `employee_id` in the example under consideration |
| **Primary key** | A candidate key selected and declared as the main identifier in SQL | `PRIMARY KEY (employee_id)` |
| **Prime attribute** | Attribute appearing in **at least one** candidate key | `employee_id`; there can be multiple prime attributes if multiple candidate keys exist |
| **Non-prime attribute** | Does not appear in any candidate key | `department_name` in the employee example |

**Note:** the term "prime attribute" in the 3NF definition means a member of **any candidate key**, not only the primary key chosen by the development team.

### 2.3. Trivial and non-trivial dependencies

Dependency `X → A` is **trivial** if `A` already belongs to `X`. For example:

```text
(employee_id, department_id) → employee_id
```

is always logically true and creates no normalization issue.

Conversely:

```text
department_id → department_name
```

is **non-trivial** if `department_name` does not belong to the left-hand side. The 3NF condition is checked on **non-trivial** dependencies.

## 3. How do transitive dependencies form?

Consider an `EMPLOYEE_DIRECTORY` table merging employee and department data:

| employee_id | employee_name | department_id | department_name | department_phone |
|---:|---|---|---|---|
| 101 | An | D10 | Data Platform | 028-1001 |
| 102 | Bình | D10 | Data Platform | 028-1001 |
| 103 | Chi | D20 | Infrastructure | 028-2001 |
| 104 | Dũng | D10 | Data Platform | 028-1001 |

Suppose the company specifies: each employee belongs to exactly one department at a time, and each department ID uniquely determines its official name and phone number. Then:

```text
employee_id   → employee_name, department_id
department_id → department_name, department_phone
-------------------------------------------------
employee_id   → department_name, department_phone
```

The last line is derived by **transitivity of functional dependencies**:

```text
If A → B and B → C, then A → C.
```

Here we have the chain:

```mermaid
flowchart LR
    A["employee_id\nCandidate key"] --> B["department_id\nIntermediate determinant"]
    B --> C["department_name,\ndepartment_phone"]
```

Attributes `department_name` and `department_phone` depend on the employee key **via `department_id`**. However, `department_id` is **not a superkey of the employees table**, since multiple employees can share department D10. Department name and phone are also **not part of any candidate key** under the example's assumptions.

This is the pattern of a **transitive dependency of non-prime attributes through a non-superkey determinant**, causing this schema to violate 3NF.

**Do not equate every `A → B → C` chain with a 3NF error.** Transitivity is an inference property of functional dependencies; it only indicates a 3NF violation after checking the roles of the LHS and RHS attributes against the formal criterion in section 5.

## 4. Why does a merged table cause data anomalies?

### 4.1. Update anomaly

Department D10 changes its phone number from `028-1001` to `028-9999`. If department data sits on every employee row, the application must update **all rows with `department_id = 'D10'`**.

If employee 101 is updated while 102 and 104 are not, the same department ID D10 appears with **multiple phone numbers**, contradicting `department_id → department_phone`.

### 4.2. Insertion anomaly

The company wants to create a new department D30 before hiring employees. With only the merged employees table, there is no employee row to hold D30's info. Attempting to insert a "dummy employee" row is semantically wrong and may violate primary keys or required fields.

### 4.3. Deletion anomaly

If employee Chi is the only person in D20 and Chi's row is deleted, all info about **D20's name and phone number** vanishes from the table too, even though the department still exists in the business.

| Operation | Issue in merged table | Root cause |
|---|---|---|
| Update department phone | Must edit many rows, risking conflicting copies | Department attributes repeat per employee |
| Add department with no employees | No place to store department independently | Department and employee lifecycles are coupled |
| Delete last employee of a department | Can lose department information | Department data lives inside employee rows |

Normalization targets this **anomaly-inducing structure**, rather than just writing extra application code to sync multiple copies.

## 5. Formal condition of Third Normal Form (3NF)

A relational schema `R` is in **3NF** if for **every non-trivial functional dependency `X → A`**, where `A` is **a single attribute**, **at least one** of the following holds:

1. **`X` is a superkey of `R`**, or
2. **`A` is a prime attribute**, meaning `A` belongs to at least one candidate key of `R`.

This criterion is more accurate than the introductory phrasing "every non-prime attribute must depend on the key, the whole key, and not transitively through another non-prime attribute."

### 5.1. Applying it to the employees table

With schema:

```text
R(employee_id, employee_name, department_id, department_name, department_phone)
```

and the stated functional dependencies, `employee_id` is the sole candidate key under the problem's assumptions.

Checking both groups of dependencies:

| Functional dependency | LHS is superkey? | RHS is prime attribute? | Conclusion |
|---|---|---|---|
| `employee_id → employee_name` | Yes | No further check needed | Satisfies |
| `employee_id → department_id` | Yes | No further check needed | Satisfies |
| `department_id → department_name` | **No** | **No** | **Violates 3NF** |
| `department_id → department_phone` | **No** | **No** | **Violates 3NF** |

Uniqueness of `employee_id` **cannot fix** the violation caused by determinant `department_id`.

### 5.2. 3NF is not simply "every LHS must be a key"

If you state that **every non-trivial functional dependency must have a superkey on the left-hand side**, you are describing **BCNF** (*Boyce–Codd Normal Form*), which is stronger than 3NF.

3NF additionally permits cases where **the right-hand side is a prime attribute**, even if the left-hand side is not a superkey. This exception matters in schemas with **multiple candidate keys**.

### 5.3. Example in 3NF but not BCNF

Consider the abstract schema:

```text
R(A, B, C)
F = { AB → C, C → B }
```

Under the given dependencies, the candidate keys are:

- `(A, B)`: from `AB → C`, derives all of `A, B, C`.
- `(A, C)`: from `C → B`, derives all of `A, B, C`.

`C` is **not** a superkey because from `C` we derive only `B` and `C`, not `A`. However, `B` is a **prime attribute** because it belongs to candidate key `(A, B)`.

For dependency `C → B`:

- LHS `C` is not a superkey.
- RHS `B` is a prime attribute.

Therefore **3NF permits this dependency**, whereas **BCNF forbids it**. This example reminds us that "3NF eliminates all transitive dependencies" is only an **approximate memory aid**, not a sufficiently accurate definition for all schemas.

## 6. Comparing 1NF, 2NF, 3NF, and BCNF

| Normal form | Main check idea | Typical issue |
|---|---|---|
| **1NF** | Attributes hold single values per modeled domain; avoid repeating column groups representing multiple values of the same kind | `phone_1, phone_2, phone_3` or a cell stuffed with multiple unmodeled phone numbers |
| **2NF** | In 1NF and no **non-prime** attribute depends on a **proper subset** of any candidate key | `(student_id, course_id) → grade` while `course_id → course_name` |
| **3NF** | For every non-trivial FD `X → A`, `X` is a superkey **or** `A` is a prime attribute | `department_id → department_name` in employees table, where `department_id` is not a superkey and `department_name` is non-prime |
| **BCNF** | For every non-trivial FD `X → A`, **`X` must be a superkey** | 3NF prime-attribute exception cases such as `C → B` in section 5.3 |

A schema in BCNF is in 3NF; in 3NF is in 2NF; in 2NF is in 1NF, under standard relational normalization definitions.

**Common pitfall:** a table with a **single-column** primary key will not encounter partial dependencies on **that primary key**, yet if **another multi-column candidate key** exists, all candidate keys must be checked for 2NF. In the employees table above, we assumed `employee_id` is the **sole candidate key**, so it has no 2NF issue while still violating 3NF.

## 7. Decomposing the employees table to 3NF

### 7.1. Splitting on the determinant causing the transitive dependency

From the dependency:

```text
department_id → department_name, department_phone
```

we create table **`DEPARTMENTS`** so each department is stored once. Table **`EMPLOYEES`** keeps employee info and the referenced department ID:

```text
DEPARTMENTS(
    department_id,
    department_name,
    department_phone
)
PK: department_id

EMPLOYEES(
    employee_id,
    employee_name,
    department_id
)
PK: employee_id
FK: department_id -> DEPARTMENTS(department_id)
```

```mermaid
erDiagram
    DEPARTMENTS ||--o{ EMPLOYEES : "has employees"
    DEPARTMENTS {
        varchar department_id PK
        varchar department_name
        varchar department_phone
    }
    EMPLOYEES {
        bigint employee_id PK
        varchar employee_name
        varchar department_id FK
    }
```

This diagram lets one department have **0 or many employees** and requires each employee to **belong to one department** in this problem version. If the business permits unassigned employees, `department_id` in `employees` can be designed as nullable, though the business rules for the unassigned state must then be interpreted explicitly.

### 7.2. What changes?

| Before splitting | After splitting |
|---|---|
| Department name and phone appear on every employee row | Department name and phone have one row in `departments` |
| Updating department phone requires editing many employee records | Edit **one** department row |
| Cannot naturally store a department with no employees yet | Insert into `departments` without needing `employees` |
| Deleting the last employee can lose department data | Deleting an employee does not delete the department row |
| Duplicate department info must be guarded in app code | PK on `departments` and FK from `employees` enforce the link |

**Normalization does not erase the relationship between employees and departments.** It expresses the relationship via a **foreign key**, and `JOIN` retrieves combined details when reading.

## 8. PostgreSQL SQL example from merged design to 3NF

The SQL statements below run in an **empty practice database**. To avoid table collisions, the merged illustration uses `employee_directory_flat`; the normalized design uses `departments` and `employees`.

### 8.1. Simulating the merged table

```sql
CREATE TABLE employee_directory_flat (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    department_id VARCHAR(10) NOT NULL,
    department_name VARCHAR(100) NOT NULL,
    department_phone VARCHAR(30) NOT NULL
);

INSERT INTO employee_directory_flat
    (employee_id, employee_name, department_id,
     department_name, department_phone)
VALUES
    (101, 'An',  'D10', 'Data Platform',  '028-1001'),
    (102, 'Bình','D10', 'Data Platform',  '028-1001'),
    (103, 'Chi', 'D20', 'Infrastructure', '028-2001'),
    (104, 'Dũng','D10', 'Data Platform',  '028-1001');
```

An **incomplete** update example showing the inconsistency risk:

```sql
-- Anomaly illustration: only one D10 row gets its phone updated.
UPDATE employee_directory_flat
SET department_phone = '028-9999'
WHERE employee_id = 101;
```

From this point, the table records two different phone numbers for the same department D10, even though the business has only **one official number**.

To detect departments with more than one distinct phone number:

```sql
SELECT
    department_id,
    COUNT(DISTINCT department_phone) AS different_phone_count
FROM employee_directory_flat
GROUP BY department_id
HAVING COUNT(DISTINCT department_phone) > 1;
```

The result includes `D10` with `different_phone_count = 2`. This is a way to spot signs of inconsistency, yet **does not replace normalization**, as the dataset may still conflict under other unchecked rules.

### 8.2. Creating the two normalized tables

```sql
CREATE TABLE departments (
    department_id VARCHAR(10) PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL,
    department_phone VARCHAR(30) NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    department_id VARCHAR(10) NOT NULL,
    CONSTRAINT employees_department_fk
        FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);
```

These are two 3NF tables under the assumed dependencies:

- In `departments`: `department_id → department_name, department_phone`, with `department_id` as primary key.
- In `employees`: `employee_id → employee_name, department_id`, with `employee_id` as primary key.

Both also satisfy **BCNF** under the stated dependencies; that is a specific outcome of this example, not a guarantee that every 3NF split automatically yields BCNF.

### 8.3. Loading clean data

Because the merged table was intentionally made **inconsistent** in section 8.1, we cannot copy all phone numbers into the departments table without deciding **which value is right**. In practice, check authoritative sources and resolve conflicts before migrating.

Here we assume D10's authoritative phone is `028-9999`:

```sql
INSERT INTO departments
    (department_id, department_name, department_phone)
VALUES
    ('D10', 'Data Platform',  '028-9999'),
    ('D20', 'Infrastructure', '028-2001');

INSERT INTO employees (employee_id, employee_name, department_id)
VALUES
    (101, 'An',   'D10'),
    (102, 'Bình', 'D10'),
    (103, 'Chi',  'D20'),
    (104, 'Dũng', 'D10');
```

We can add department D30 **with no employees yet**:

```sql
INSERT INTO departments
    (department_id, department_name, department_phone)
VALUES ('D30', 'Information Security', '028-3001');
```

Now D30 exists independently in `departments`, requiring no dummy employee row.

### 8.4. JOINing to read info like a merged table

```sql
SELECT
    e.employee_id,
    e.employee_name,
    d.department_id,
    d.department_name,
    d.department_phone
FROM employees AS e
JOIN departments AS d
    ON e.department_id = d.department_id
ORDER BY e.employee_id;
```

The query returns employee info alongside department info in the familiar format. All D10 employees receive the same `028-9999` phone from **one** department row; no three copies are stored across three employees.

### 8.5. Operations become semantically clear

```sql
-- Change department phone: update one row.
UPDATE departments
SET department_phone = '028-1111'
WHERE department_id = 'D10';

-- Transfer employee 104 to department D20: update FK link.
UPDATE employees
SET department_id = 'D20'
WHERE employee_id = 104;

-- Delete employee 103: department D20 remains stored.
DELETE FROM employees
WHERE employee_id = 103;
```

If the application tries setting `employees.department_id = 'D99'` when D99 does not exist, the FK rejects it. The rule "employee's department ID must be valid" is enforced inside the RDBMS.

### 8.6. Viewing departments with no employees too

```sql
SELECT
    d.department_id,
    d.department_name,
    COUNT(e.employee_id) AS employee_count
FROM departments AS d
LEFT JOIN employees AS e
    ON e.department_id = d.department_id
GROUP BY d.department_id, d.department_name
ORDER BY d.department_id;
```

`LEFT JOIN` ensures D30 still appears with `employee_count = 0`. Use `COUNT(e.employee_id)` instead of `COUNT(*)` so the padded `NULL` row on the employee side is not counted as an actual employee.

## 9. Splitting tables must guarantee lossless join

**Lossless join decomposition** means when splitting a relation along valid functional dependencies, a natural join on common attributes can recover **the exact original tuples**, without losing rows or creating "spurious" combinations.

Given original schema:

```text
R(employee_id, employee_name, department_id,
  department_name, department_phone)
```

split into:

```text
R1(department_id, department_name, department_phone)
R2(employee_id, employee_name, department_id)
```

The common attribute set is `{department_id}`. Since we have:

```text
department_id → department_name, department_phone
```

`department_id` determines **all of `R1`**, so this is a **lossless** split by the classic binary criterion. Simply joining on `department_id` restores the original contents **when initial data obeys the assumed dependencies**.

> **Migration note:** `employee_directory_flat` in section 8.1 was edited to **intentionally violate the functional dependency**. You cannot "prove" the split reproduces even conflicting copies using one authoritative phone per department. Before migrating to a 3NF model, corrupted data must be identified and cleaned first.

### 9.1. A bad split can create spurious rows

Given a relation recording two people's favorite colors:

| person_id | department_id | favorite_color |
|---:|---|---|
| 1 | D10 | Red |
| 2 | D10 | Blue |

If arbitrarily split into:

```text
R1(person_id, department_id)
R2(department_id, favorite_color)
```

and joined on `department_id`, the result becomes:

| person_id | department_id | favorite_color |
|---:|---|---|
| 1 | D10 | Red |
| 1 | D10 | **Blue** |
| 2 | D10 | **Red** |
| 2 | D10 | Blue |

The two bold rows are **spurious rows** because sharing department D10 does not mean sharing color preferences. Here **`department_id → favorite_color` is not a valid functional dependency**. Hence you cannot split merely because rows share a department ID.

**Lesson:** split decisions must rest on **true functional dependencies** and lossless-join criteria; splitting by intuition like "group columns that look alike" can corrupt data meaning.

## 10. Dependency preservation after splitting

A good split should also achieve **dependency preservation**: the identified functional dependency rules can be enforced or verified within individual resulting relations, **without having to JOIN multiple tables to detect violations**.

In the employees example:

```text
employee_id → employee_name, department_id
department_id → department_name, department_phone
```

are kept separately:

- `employees.employee_id` is PK, ensuring `employee_id` determines an employee row.
- `departments.department_id` is PK, ensuring `department_id` determines a department row.

`FOREIGN KEY` links both tables to ensure **an employee's department ID exists**. It protects referential integrity, which differs from checking internal FDs inside each table.

Summary table:

| Criterion | Question | In the example split |
|---|---|---|
| **Lossless join** | Does JOIN reconstruct exact valid contents? | Yes: joined on `department_id`, determinant of departments |
| **Dependency preservation** | Can key dependencies still be checked in single tables? | Yes: FDs are held by corresponding PKs |
| **Referential integrity** | Can an employee reference a non-existent department? | No when FK is enabled and enforced |
| **Other business invariants** | Are all complex rules guaranteed? | Not necessarily: other appropriate checks are still needed |

In more complex problems, decomposing all the way to **BCNF** can lose the ability to preserve certain FDs via local checks. That is one reason **3NF** is often a pragmatic design target: with a proper 3NF synthesis algorithm, you can achieve a **lossless and dependency-preserving** decomposition.

## 11. Workflow to check and convert a schema to 3NF

You can apply this workflow to design or review a new table.

### Step 1: Identify what one row means

State explicitly "one row is one **employee**," "one row is one **course enrollment**," or "one row is one **order line item**." Without defining the unit of information, attributes from different entities easily end up mixed into the same table.

### Step 2: List functional dependencies guaranteed by the business

For example:

```text
employee_id → employee_name, department_id
department_id → department_name, department_phone
```

Gather rules from business docs and confirm with data owners. Never infer FDs solely from a few sample values.

### Step 3: Find candidate keys

One systematic way is computing **attribute closure**. Denote `X⁺` as the set of all attributes derivable from `X` via functional dependencies.

In the example:

```text
{employee_id}⁺
= {employee_id, employee_name, department_id,
   department_name, department_phone}
```

Because `employee_id` determines every attribute of the table and no component can be dropped, it is a candidate key.

Conversely:

```text
{department_id}⁺
= {department_id, department_name, department_phone}
```

does not contain `employee_id` or `employee_name`, so `department_id` is **not** a superkey of the merged table.

### Step 4: Check non-trivial dependencies

For each dependency `X → A`, ask:

- Is `A` already in `X`? If yes, the dependency is trivial.
- If not, **is `X` a superkey?**
- If not, **does `A` belong to at least one candidate key?**
- If both of the latter are "no," the schema **violates 3NF**.

Split multi-attribute right-hand sides into single-attribute FDs to check precisely—e.g., `department_id → department_name, department_phone` into two dependencies.

### Step 5: Create new relations around appropriate determinants

For the department dependency, create `DEPARTMENTS` to store department details once; keep `department_id` in `EMPLOYEES` as a foreign key. If a problem has multiple overlapping dependencies, use a systematic 3NF synthesis algorithm rather than ad-hoc splitting.

### Step 6: Verify lossless join and dependency preservation

It is not enough for split tables to "look clean." Verify:

- Does rejoining produce spurious rows or lose information?
- Are important dependencies preserved?
- Are primary keys, foreign keys, and required attributes intact?

### Step 7: Write SQL, clean legacy data, and test operations

Write DDL and migrations in proper order. Check legacy data violating FDs, resolve conflicts, migrate parent tables before child tables if FKs require it; test inserts, updates, deletes, and JOINs.

In a live system, consider **transactions**, locks during migration, application synchronization, latency, and phased cutover plans.

## 12. Example with a composite key: distinguishing 2NF and 3NF

Consider a hypothetical course enrollment table:

```text
ENROLLMENT_FLAT(
    student_id,
    course_id,
    course_title,
    instructor_id,
    instructor_name,
    grade
)
```

**Example rules:** each student enrolls in each course at most once; each course has **one assigned instructor** in this data scope; one instructor can teach many courses. If the real program has multiple terms, class sections, or changing instructor history, the model must add entity attributes such as `course_offering_id` or `term_id`.

Dependencies:

```text
(student_id, course_id) → grade
course_id              → course_title, instructor_id
instructor_id          → instructor_name
```

The candidate key of the merged table by assumption is `(student_id, course_id)`.

### 12.1. The 2NF issue appears first

`course_title` and `instructor_id` depend on `course_id` alone, which is **part** of the composite candidate key. This is a **partial dependency**, causing the table to violate 2NF.

Splitting into:

```text
ENROLLMENTS(student_id, course_id, grade)
COURSES(course_id, course_title, instructor_id, instructor_name)
```

eliminates the partial dependency in the enrollment table.

### 12.2. A 3NF issue still remains in COURSES

In `COURSES`, we have:

```text
course_id     → instructor_id
instructor_id → instructor_name
```

`instructor_id` is not a superkey because one instructor can teach multiple courses; `instructor_name` does not belong to a candidate key. This is a **transitive dependency** causing `COURSES` to violate 3NF.

Split further:

```text
INSTRUCTORS(instructor_id, instructor_name)
COURSES(course_id, course_title, instructor_id)
ENROLLMENTS(student_id, course_id, grade)
```

SQL example:

```sql
CREATE TABLE instructors (
    instructor_id BIGINT PRIMARY KEY,
    instructor_name VARCHAR(100) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(20) PRIMARY KEY,
    course_title VARCHAR(150) NOT NULL,
    instructor_id BIGINT NOT NULL REFERENCES instructors(instructor_id)
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id VARCHAR(20) NOT NULL REFERENCES courses(course_id),
    grade NUMERIC(4, 2),
    PRIMARY KEY (student_id, course_id),
    CHECK (grade IS NULL OR grade BETWEEN 0 AND 10)
);
```

Here `enrollments` illustrates a **minimal schema** so it omits an FK from `student_id` to `students`, as that table was not created in this standalone snippet. In a complete system, create `students` and declare the corresponding FK.

**Important conclusion:** 2NF handles **partial dependencies**; 3NF additionally examines dependencies through **non-superkey determinants**. Simply splitting a table along part of a composite key does not guarantee 3NF.

## 13. 3NF does not replace constraints and transactions

After splitting tables, the system still needs data controls:

- **`PRIMARY KEY`**: identifies departments and employees, preventing duplicate IDs.
- **`FOREIGN KEY`**: prevents an employee from referencing a non-existent department.
- **`NOT NULL`**: enforces required attributes.
- **`UNIQUE`**: protects codes or other attributes specified as unique by the business.
- **`CHECK`**: validates row-level conditions, such as percentages staying between 0 and 100.
- **Transactions and concurrency control**: protect multi-statement workflows when concurrent sessions modify data.

For instance, if a workflow moves an employee to a new department while deleting the old department, operations must be ordered and committed under consistent rules. Normalization gives each piece of information a clear management location, yet **does not determine transaction isolation levels, access permissions, or error handling**.

### 13.1. NULL issues and functional dependency assumptions

Functional dependencies belong to the logical relational model. In practical SQL, `NULL` represents unknown or missing values, and comparisons with `NULL` follow three-valued logic. Thus, when translating an FD into SQL constraints, decide **which columns are mandatory**, **how missing values are handled**, and **the RDBMS's uniqueness rules**.

A nullable `UNIQUE` column can treat multiple missing values differently across engines. `PRIMARY KEY` forbids `NULL`; if an ID is truly a mandatory identifier, pick suitable constraints and check input data semantics.

### 13.2. Not every FD is automatically understood by the RDBMS

Writing a schema does not make the engine "infer" all rules from business specs. If you only create `employee_directory_flat` with `employee_id PRIMARY KEY`, PostgreSQL **does not automatically know** `department_id → department_phone`. Rows in the same department can easily end up with two different phone numbers.

After normalization, `department_id` becomes the PK of `departments`, enforcing the dependency per the designed model. In other schemas, complex FDs may require `UNIQUE`, extra tables, triggers, or transactional logic, depending on the DBMS's expressive and checking capabilities.

## 14. Normalization vs. intentional denormalization

3NF reduces redundancy and anomalies, yet does not mean **every query on 3NF tables is always fastest**. When displaying department name next to employee name, the application must `JOIN`; this is routine and RDBMSs handle it well with proper keys/indexes, though there is still a measurable cost.

Some systems **denormalize** after having a normalized source model to serve fast reads or reports:

- Daily revenue summary tables.
- Copies of department names placed in a specialized read model.
- Materialized views refreshed on a schedule or by events.
- Analytical data warehouses using star schemas to optimize a query suite.

Denormalization can make sense given an **authoritative source of truth**, a sync strategy, latency bounds, and discrepancy monitoring. It introduces new operational responsibilities: copied data may not update instantaneously.

**Do not confuse historical data with redundant copies.** For example, an order storing **shipping address at order time** does not violate normalization when that address is a **historical event**, distinct from the customer's current address. Decisions must rest on attribute semantics and actual functional dependencies.

## 15. Common misconceptions about 3NF

| Misconception | Accurate understanding |
|---|---|
| "Just having a primary key puts the table in 3NF." | A primary key does not block FDs like `department_id → department_phone` inside the employees table. |
| "Every transitive dependency violates 3NF." | Check the formal condition: LHS is a superkey **or** RHS is a prime attribute. |
| "3NF requires every FD's LHS to be a key." | That is **BCNF** for non-trivial FDs, which is stronger than 3NF. |
| "Splitting into as many tables as possible is cleanest." | Improper splits can produce spurious tuples, lose info, or break dependency preservation. |
| "Having child tables and foreign keys means 3NF is reached." | FDs **inside each remaining relation** must still be checked. |
| "A table with a single-column primary key is definitely 3NF." | Transitive dependencies via non-superkey columns can still exist. |
| "Normalization automatically solves all data errors." | Still requires PK, FK, `NOT NULL`, `CHECK`, transactions, and business rules. |
| "3NF always makes queries faster." | Performance depends on query patterns, indexes, data scale, and execution plans. |
| "Once split, any column with duplicated content is wrong." | Historical values or intentional read copies exist; evaluate semantics and operations. |

## 16. Self-check exercises

### Exercise 1. Finding transitive dependencies

Table `BOOKS(book_id, title, publisher_id, publisher_name)` has dependencies:

```text
book_id      → title, publisher_id
publisher_id → publisher_name
```

Suppose `book_id` is the sole candidate key; one publisher publishes many books.

**Question:** Does the table violate 3NF? How should it be split?

**Suggested answer:** Yes. `publisher_id` is not a superkey of `BOOKS`, and `publisher_name` is not a prime attribute. Split:

```text
PUBLISHERS(publisher_id PK, publisher_name)
BOOKS(book_id PK, title, publisher_id FK)
```

Publisher name is stored once; books reference it via `publisher_id`.

### Exercise 2. 2NF or 3NF?

Given `REGISTRATIONS(student_id, course_id, course_name, mark)`, candidate key `(student_id, course_id)`, with:

```text
(student_id, course_id) → mark
course_id → course_name
```

**Question:** Does the problem start at 2NF or only at 3NF?

**Answer:** The table **already violates 2NF**, because `course_name` is a non-prime attribute depending on **part `course_id`** of the composite candidate key. Split into `COURSES(course_id, course_name)` and `REGISTRATIONS(student_id, course_id, mark)`.

### Exercise 3. Checking the formal 3NF condition

Given `R(A, B, C)` with `F = {AB → C, C → B}`. The two candidate keys are `AB` and `AC`.

**Question:** Does `C → B` violate 3NF? Does it violate BCNF?

**Answer:** It does not violate 3NF because `B` belongs to a candidate key (`AB`), even though `C` is not a superkey. It does violate BCNF because `C` is not a superkey.

### Exercise 4. Analyzing a split

An original table has:

```text
R(order_id, customer_id, customer_name)
order_id    → customer_id
customer_id → customer_name
```

Suppose each order has one customer and each customer ID maps to one canonical name. Propose a **lossless** split and explain why.

**Suggested answer:**

```text
ORDERS(order_id PK, customer_id FK)
CUSTOMERS(customer_id PK, customer_name)
```

The intersection of the two relations is `customer_id`, and `customer_id → customer_name`, so `customer_id` determines all of `CUSTOMERS`. This binary split is **lossless** under the assumed FDs.

### Exercise 5. Catching JOIN bugs after normalization

Given `departments(department_id PK, department_name)` and `employees(employee_id PK, department_id FK)`. Which query retrieves **departments with no employees too**?

A.

```sql
SELECT d.department_id, e.employee_id
FROM departments AS d
JOIN employees AS e ON d.department_id = e.department_id;
```

B.

```sql
SELECT d.department_id, e.employee_id
FROM departments AS d
LEFT JOIN employees AS e ON d.department_id = e.department_id;
```

**Answer:** **B**. `LEFT JOIN` keeps department rows on the left even without matching employee records; in that case `employee_id` will be `NULL`.

### Exercise 6. Distinguishing current attributes from historical attributes

Table `ORDERS` stores `customer_id` and `shipping_address_at_purchase`. Customers can change `current_address` in `CUSTOMERS`.

**Question:** Does storing the shipping address in `ORDERS` necessarily violate 3NF?

**Answer:** **Not necessarily**. `shipping_address_at_purchase` is historical data of the **order**; it can differ from the customer's current address. If the rule is `order_id → shipping_address_at_purchase`, storing it on the order can be right. Clarify semantics before calling data "duplicated" or a normalization violation.

### Exercise 7. Scenario question

A live application has 1 million records in `employee_directory_flat` and discovers the same `department_id` appears with different department names.

**Question:** Should we immediately run `SELECT DISTINCT department_id, department_name` and insert into `departments`?

**Answer:** No, because that can generate **multiple rows with the same `department_id`** and different names, violating the primary key or masking inconsistencies. First establish the **canonical source** for each department, clean bad data, then migrate according to a plan verifying row counts, foreign keys, permissions, and concurrent write impact.

## 17. Key takeaways

- **A functional dependency** is a semantic rule: `X → Y` means rows with identical `X` must have identical `Y`.
- **Transitive dependencies** can cause attributes of another entity to repeat along the current table's key; the result is **insertion, update, and deletion** anomalies.
- **Formal 3NF:** for every non-trivial FD `X → A`, `X` must be a **superkey**, or `A` must be a **prime attribute**. The prime-attribute exception separates 3NF from BCNF.
- **Proper table splitting** must ensure **lossless join**, strive for **dependency preservation**, and place appropriate PK/FK/`NOT NULL` constraints to protect data.
- **Normalization does not replace operations:** transactions, indexes, concurrent updates, migrations, and analytical reporting must still be designed for real requirements.

When you see a column repeating across multiple rows, do not rush to split the table merely because values repeat. Find the **functional dependencies guaranteed by the business**, identify **candidate keys and determinants**, check against the 3NF criterion, and choose a split verifiable with data and SQL.
