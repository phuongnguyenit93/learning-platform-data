# Self-Referencing, Hierarchical, and Attributed Relationships

In an enterprise management system, **employees can manage other employees**, **product categories can contain subcategories**, and **students can enroll in multiple classes**. These cases cannot be described completely just by listing the entities `NHAN_VIEN`, `DANH_MUC`, `SINH_VIEN`, and `LOP_HOC`. We must also describe **the relationships**, participant counts, each side's role, and sometimes **attributes of the relationship itself**.

Three especially important modeling patterns are:

1. **Self-referencing (recursive) relationship:** instances of **the same entity type** relate to one another, such as employee A managing employee B.
2. **Hierarchical relationship:** entities are arranged in a parent–child structure, such as category "Computers" containing "Laptops."
3. **Relationship with attributes:** the link itself carries data, such as *a student's enrollment in a class* having an enrollment date, status, and final grade.

This lesson belongs to the **Entity Modeling** chapter of the **DATABASE_FUNDAMENTALS** module. Mastering these three patterns helps translate ER models to relational schemas, set keys and integrity constraints, normalize tables, write SQL, handle transactions, and select suitable data structures.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Recognize self-referencing relationships and distinguish **roles** at both ends even when they belong to the same entity.
2. Determine **cardinality** and **optionality** in one-to-many and many-to-many relationships.
3. Model trees or forests using a **self-referencing foreign key**, and explain roots, leaves, depth, and cycles.
4. Write **recursive queries (recursive CTEs)** to fetch descendants in PostgreSQL and understand limitations when cycles exist in data.
5. Compare hierarchy representations: **adjacency list**, **materialized path**, **closure table**, and **nested set**.
6. Determine when an attribute belongs to an **entity** vs. a **relationship**, and design junction tables with appropriate keys and constraints.
7. Identify risks in deleting parents, reparenting, allowing multiple parents per node, tracking relationship history, and concurrent access.

## 2. Reading Relationships in the Entity–Relationship (ER) Model

In the **ER model**, an **entity** represents an identifiable object type, while a **relationship** describes an association among entities. A sound model must answer simultaneously:

- **Who or what participates?** E.g., `NHAN_VIEN` with `NHAN_VIEN`, or `SINH_VIEN` with `LOP_MO`.
- **What role does each side play?** E.g., *manager* and *subordinate* are both employees yet hold different roles.
- **How many times can each object participate?** One manager has many employees; each employee has at most one direct manager under the assumed policy.
- **Is participation mandatory?** The top executive may have no direct manager; a newly opened class may have zero students yet.
- **Does the relationship carry its own data?** Management start date, enrollment date, grade for an attempt, or quantity on an order line.

### Common Cardinalities

| Cardinality | Meaning | Example |
|---|---|---|
| **1:1** | One record on each side links to at most one record on the other side. | An account is attached to at most one dedicated configuration profile, if required by business rules. |
| **1:N** | One record on side A links to many records on side B; each B belongs to at most one A. | An employee manages many direct reports. |
| **M:N** | Each side can link to many records on the other side. | Students enroll in many classes; each class has many students. |

Notations such as `0..1`, `1..1`, `0..N`, and `1..N` add **minimum and maximum bounds**. For example, `0..1` indicates a link may be absent, while `1..1` indicates a mandatory and unique link.

**Cardinality is a business rule, not something inferred from table names.** "An employee has one direct manager" holds only when the enterprise specifies it; in a matrix organization, an employee may report to multiple managers across different roles.

## 3. Self-Referencing Relationships: One Entity in Two Roles

### 3.1. Concept and Examples

A **self-referencing (recursive) relationship** exists when two or more roles in the same relationship are filled by instances of **the same entity type**.

For example, in the `QUAN_LY` (manages) relationship:

~~~text
NHAN_VIEN (role: manager)
          |
          | QUAN_LY
          v
NHAN_VIEN (role: subordinate)
~~~

We do not need two completely separate entities `QUAN_LY` and `NHAN_VIEN` when a manager is still an employee. **Role names** clarify who manages and who is managed.

Other examples:

- **Users following users:** roles *follower* and *followed*.
- **Employees mentoring employees:** *mentor* and *mentee*.
- **Categories containing subcategories:** *parent category* and *child category*.
- **Products substituting for products:** *original product* and *substitute product*.
- **Tasks depending on tasks:** *predecessor task* and *dependent task*.

A self-referencing relationship **is not automatically a hierarchy**. "Follows" relationships can form an arbitrary network, and "friends" can be symmetric; meanwhile, parent–child category relationships usually obey an acyclic rule.

### 3.2. 1:N Relationship: Employee Has a Direct Manager

Suppose each employee has **at most one** direct manager, while a manager can supervise many employees. Logical model:

~~~mermaid
erDiagram
    NHAN_VIEN o|--o{ NHAN_VIEN : "directly manages"
    NHAN_VIEN {
        bigint employee_id PK
        text full_name
        bigint manager_id FK
    }
~~~

Interpretation:

- An `NHAN_VIEN` in the **subordinate** role has **0 or 1** direct manager.
- An `NHAN_VIEN` in the **manager** role can manage **0 to many** employees.
- The top-level executive may have no manager; `manager_id` can then be `NULL`.

For a 1:N self-referencing relationship, the standard SQL implementation is **a foreign key on the table pointing to the primary key of the same table**.

~~~sql
-- PostgreSQL: each employee has at most one direct manager.
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL CHECK (BTRIM(full_name) <> ''),
    manager_id  BIGINT REFERENCES employees(employee_id)
                ON DELETE SET NULL,
    CONSTRAINT employee_cannot_manage_self
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);

INSERT INTO employees(employee_id, full_name, manager_id)
VALUES (1, 'Director', NULL);

INSERT INTO employees(employee_id, full_name, manager_id)
VALUES
    (2, 'Team Lead A', 1),
    (5, 'Team Lead B', 1);

INSERT INTO employees(employee_id, full_name, manager_id)
VALUES
    (3, 'Engineer C', 2),
    (4, 'Specialist D', 2);
~~~

Resulting relationships:

~~~mermaid
flowchart TD
    A["1 · Director"] --> B["2 · Team Lead A"]
    A --> E["5 · Team Lead B"]
    B --> C["3 · Engineer C"]
    B --> D["4 · Specialist D"]
~~~

Several rules are enforced by the DBMS:

- `PRIMARY KEY(employee_id)`: every employee has a unique identifier.
- `REFERENCES employees(employee_id)`: any non-null `manager_id` must point to an existing employee.
- `CHECK (manager_id IS NULL OR manager_id <> employee_id)`: an employee cannot **point directly to themselves**.
- `ON DELETE SET NULL`: if a manager is deleted, references from direct reports become `NULL` under this rule.

**Warning:** `ON DELETE SET NULL` is an **illustrative policy choice**, not always the right default. When deleting a manager, turning all direct reports into top-level roots may be **wrong in business terms**. Depending on the system, choose `RESTRICT/NO ACTION`, reassign reports before deletion, or deactivate accounts while keeping history.

### 3.3. Querying One Level of the Relationship

Find employees whose direct manager has `employee_id = 2`:

~~~sql
SELECT employee_id, full_name
FROM employees
WHERE manager_id = 2
ORDER BY employee_id;
~~~

The result is employees **3 and 4**. To also show the manager's name, use a **self JOIN** with two distinct aliases:

~~~sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON m.employee_id = e.manager_id
ORDER BY e.employee_id;
~~~

`e` represents the employee in the **subordinate** role, and `m` represents the employee in the **manager** role. Using `LEFT JOIN` retains employees without a direct manager; their `manager_name` will be `NULL`.

**A standard self JOIN only traverses one edge** in this example. Finding all subordinates across multiple levels requires recursive querying or a data model designed for hierarchical queries.

## 4. Hierarchies: Trees, Forests, and Directed Graphs

### 4.1. Structural Concepts

In a **tree** directed from parent to child:

- **Root:** a node with no parent in the tree.
- **Parent / child:** two nodes directly connected by one level.
- **Ancestor / descendant:** nodes connected by a parent–child path across one or more levels.
- **Leaf:** a node with no children.
- **Depth:** number of edges from the root to the node, with the root conventionally at depth 0.
- **Subtree:** a node together with all of its descendants.

A **forest** is a collection of trees, allowing multiple independent roots. A standard tree/forest hierarchy typically enforces:

1. Each node has **at most one parent**.
2. No **cycles** exist, such as A is parent of B, B is parent of C, and C is parent of A.
3. Parent–child links point to **existing nodes**.

Some domains allow a node to have **multiple parents**, e.g., a product belonging to multiple topic categories or an employee reporting to both a functional manager and a project manager. In that case the structure is no longer a simple tree: it may be a **directed acyclic graph (DAG)** if cycles remain forbidden, or a general directed graph otherwise.

> **Crucial distinction:** "having levels/hierarchy" is not enough to conclude data is a tree. Ask explicitly **at most how many parents a node can have** and **whether paths looping back to an earlier node are allowed**.

### 4.2. Modeling a Category Tree in One Table

Example product category tree:

~~~mermaid
flowchart TD
    A["10 · Electronics"] --> B["11 · Computers"]
    A --> E["14 · Audio"]
    B --> C["12 · Laptops"]
    B --> D["13 · Components"]
~~~

We can represent this using an **adjacency list**: store `parent_category_id` on each child row.

~~~sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    category_name TEXT NOT NULL
                  CHECK (BTRIM(category_name) <> ''),
    parent_category_id BIGINT REFERENCES categories(category_id),
    CONSTRAINT category_not_own_parent
        CHECK (
            parent_category_id IS NULL
            OR parent_category_id <> category_id
        )
);

INSERT INTO categories(category_id, category_name, parent_category_id)
VALUES (10, 'Electronics', NULL);

INSERT INTO categories(category_id, category_name, parent_category_id)
VALUES
    (11, 'Computers', 10),
    (14, 'Audio', 10);

INSERT INTO categories(category_id, category_name, parent_category_id)
VALUES
    (12, 'Laptops', 11),
    (13, 'Components', 11);
~~~

In the table:

| category_id | category_name | parent_category_id |
|---:|---|---:|
| 10 | Electronics | NULL |
| 11 | Computers | 10 |
| 12 | Laptops | 11 |
| 13 | Components | 11 |
| 14 | Audio | 10 |

`category_id = 10` is the **root**; `12`, `13`, and `14` are **leaves**. `11` is the direct parent of `12` and `13`; `10` is an ancestor of all four other categories.

### 4.3. Querying Multiple Levels with `WITH RECURSIVE`

Example fetching **the entire subtree starting at category 11**, including node 11 itself. PostgreSQL supports **recursive CTEs** via `WITH RECURSIVE`:

~~~sql
WITH RECURSIVE category_subtree AS (
    -- Anchor step: start at category 11.
    SELECT
        c.category_id,
        c.category_name,
        c.parent_category_id,
        0 AS depth,
        ARRAY[c.category_id]::BIGINT[] AS path
    FROM categories AS c
    WHERE c.category_id = 11

    UNION ALL

    -- Recursive step: find children of each discovered node.
    SELECT
        child.category_id,
        child.category_name,
        child.parent_category_id,
        parent.depth + 1,
        parent.path || child.category_id
    FROM categories AS child
    JOIN category_subtree AS parent
      ON child.parent_category_id = parent.category_id
    WHERE NOT child.category_id = ANY(parent.path)
)
SELECT category_id, category_name, depth, path
FROM category_subtree
ORDER BY path;
~~~

Illustrative result:

| category_id | category_name | depth | path |
|---:|---|---:|---|
| 11 | Computers | 0 | `{11}` |
| 12 | Laptops | 1 | `{11,12}` |
| 13 | Components | 1 | `{11,13}` |

**How it works:**

1. The first branch selects the root node **of the target subtree**.
2. `UNION ALL` combines already discovered nodes with their children.
3. `JOIN category_subtree` repeats until no new children match the query condition.
4. `depth` measures levels from node 11.
5. The `path` array records visited IDs; `NOT child.category_id = ANY(parent.path)` avoids revisiting a node **along the same path**, preventing infinite recursion if cycles exist in the data.

Having a cycle guard in the **query** does not mean **the table itself is guaranteed cycle-free**. The query merely avoids looping along a path; data constraints must be enforced separately.

### 4.4. Querying Ancestors and Path to Root

Find ancestors of Laptops (ID 12), walking up `parent_category_id`:

~~~sql
WITH RECURSIVE ancestor_chain AS (
    SELECT
        category_id, category_name, parent_category_id,
        0 AS distance,
        ARRAY[category_id]::BIGINT[] AS path
    FROM categories
    WHERE category_id = 12

    UNION ALL

    SELECT
        p.category_id, p.category_name, p.parent_category_id,
        a.distance + 1,
        a.path || p.category_id
    FROM categories AS p
    JOIN ancestor_chain AS a
      ON p.category_id = a.parent_category_id
    WHERE NOT p.category_id = ANY(a.path)
)
SELECT category_id, category_name, distance
FROM ancestor_chain
ORDER BY distance;
~~~

Result: `12 – Laptops` (distance 0), `11 – Computers` (1), `10 – Electronics` (2). If only **strict ancestors** are wanted, add `WHERE distance > 0` in the outer query.

### 4.5. Finding Leaf Categories

A category is a **leaf** when no other category references it as a parent:

~~~sql
SELECT c.category_id, c.category_name
FROM categories AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM categories AS child
    WHERE child.parent_category_id = c.category_id
)
ORDER BY c.category_id;
~~~

In the sample data, the result is categories **12, 13, and 14**. `NOT EXISTS` states intent cleanly and avoids common `NULL` traps associated with `NOT IN`.

## 5. Key Constraints for Hierarchical Data

### 5.1. Prohibiting Direct Self-Reference Is Not Enough to Ban Cycles

The constraint:

~~~sql
CHECK (parent_category_id IS NULL
       OR parent_category_id <> category_id)
~~~

only blocks a self-loop `A → A`. It **does not block** longer cycles such as:

~~~text
A is parent of B
B is parent of C
C is parent of A
~~~

In the employee diagram from Section 3, if we set `manager_id = 3` for employee 2 while employee 3 still reports directly to employee 2, both IDs exist and neither points directly to itself; yet a cycle **2 ↔ 3** is formed.

A pre-reparenting check can walk upward from the **prospective new parent** to see if it encounters the **node being moved**:

~~~sql
-- Example: would setting employee 2 to report to
-- employee 3 create a cycle?
WITH RECURSIVE prospective_ancestors AS (
    SELECT
        employee_id,
        manager_id,
        ARRAY[employee_id]::BIGINT[] AS path
    FROM employees
    WHERE employee_id = 3

    UNION ALL

    SELECT
        e.employee_id,
        e.manager_id,
        pa.path || e.employee_id
    FROM employees AS e
    JOIN prospective_ancestors AS pa
      ON e.employee_id = pa.manager_id
    WHERE NOT e.employee_id = ANY(pa.path)
)
SELECT EXISTS (
    SELECT 1
    FROM prospective_ancestors
    WHERE employee_id = 2
) AS would_create_cycle;
~~~

On Section 3's data, the result is **TRUE**, because walking upward from employee 3 reaches employee 2. **This is only a check query**, and does not automatically prevent another `UPDATE` from creating a cycle.

Under concurrent transactions, **an unsynchronized check-then-update sequence** can let two transactions observe the old structure and together form a cycle. A practical solution must ensure **check and mutation form a protected unit**, e.g., via suitable triggers/transaction logic, locking affected nodes, or appropriate synchronization. Adding `FOREIGN KEY` and `CHECK(parent_id <> id)` alone is not enough.

### 5.2. Deleting Parents and Preserving Referential Integrity

| Policy | Meaning | Situations to Consider |
|---|---|---|
| **RESTRICT / NO ACTION** | Forbids deleting a parent while unresolved child references remain; check timing can vary by mode and DBMS. | Suitable when children must be reassigned to another parent before deletion. |
| **SET NULL** | On parent deletion, child references become NULL. | Reasonable if children may become new roots; unsuitable when every child requires a parent. |
| **CASCADE** | Deleting a parent can cascade to delete dependent child rows per constraint. | Can be dangerous on large trees, especially if a root node is accidentally deleted. |
| **No physical delete** | Mark inactive and retain records and relationship history. | Suitable when organizational auditability, accounting records, or historical analysis is required. |

Choose the policy based on business semantics. Do not put `ON DELETE CASCADE` on an employee hierarchy just for "convenience"; deleting a manager record does not mean deleting every subordinate's employment record.

### 5.3. Hierarchies with Multiple Roots or Multiple Parents

`parent_id IS NULL` commonly denotes a **root node** in an adjacency list. A table can allow **multiple roots** when modeling a forest; if **exactly one root** is required for the whole organization, a system-level rule is needed. A single-row `CHECK` cannot enforce that exactly one row has a NULL parent.

If a category can have **multiple parent categories**, a single `parent_category_id` column cannot store all links. Extract the relationship:

~~~sql
CREATE TABLE category_parent_links (
    parent_category_id BIGINT NOT NULL
        REFERENCES categories(category_id),
    child_category_id BIGINT NOT NULL
        REFERENCES categories(category_id),
    PRIMARY KEY (parent_category_id, child_category_id),
    CHECK (parent_category_id <> child_category_id)
);
~~~

This table permits one child to have multiple parents. However, it **does not automatically forbid longer cycles**. For a DAG, the application/DBMS must still enforce acyclicity. Also decide whether to keep `categories.parent_category_id` from the old tree model or migrate completely to the edge table; maintaining both without synchronization creates two conflicting sources of truth.

### 5.4. Hierarchies Across Multiple Tenants

A multi-organization platform must prevent an employee in tenant A from reporting to an employee in tenant B just because both IDs exist.

Composite foreign key pattern in PostgreSQL:

~~~sql
CREATE TABLE tenant_employees (
    tenant_id   BIGINT NOT NULL,
    employee_id BIGINT NOT NULL,
    full_name   TEXT NOT NULL,
    manager_id  BIGINT,
    PRIMARY KEY (tenant_id, employee_id),
    FOREIGN KEY (tenant_id, manager_id)
        REFERENCES tenant_employees(tenant_id, employee_id),
    CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
~~~

Thanks to `FOREIGN KEY (tenant_id, manager_id)`, any non-null manager must belong to **the same tenant**. Under PostgreSQL's default composite foreign key matching rule (`MATCH SIMPLE`), when `manager_id` is NULL, the row can represent a root employee. However, preventing cycles within the tenant **remains a separate problem**.

## 6. Ways to Represent Hierarchies in a Database

Adjacency lists are very common, yet not always optimal for every query pattern. Four common techniques:

| Technique | Representation | Pros | Limitations |
|---|---|---|---|
| **Adjacency list** | Each node stores `parent_id`. | Simple, easy to change a single parent–child link; uses FKs directly. | Querying all descendants/ancestors needs recursion or extra handling. |
| **Materialized path** | Each node stores a path like `/10/11/12/`. | Easy prefix searches with suitable indexes/representations. | Moving a subtree may update paths of many descendants; must guard delimiters and validity. |
| **Closure table** | Table stores `(ancestor_id, descendant_id, depth)` pairs. | Convenient multi-level ancestor/descendant queries. | Extra storage rows and multiple relationship updates on tree edits. |
| **Nested set** | Each node stores `left_value`, `right_value` intervals from tree traversal. | Finds subtrees via numeric range conditions. | Inserting, deleting, or moving branches can update many nodes. |

### 6.1. Closure Table Example

For the tree `10 → 11 → 12` and `11 → 13`, a closure table can contain:

| ancestor_id | descendant_id | depth |
|---:|---:|---:|
| 10 | 10 | 0 |
| 10 | 11 | 1 |
| 10 | 12 | 2 |
| 10 | 13 | 2 |
| 11 | 11 | 0 |
| 11 | 12 | 1 |
| 11 | 13 | 1 |
| 12 | 12 | 0 |
| 13 | 13 | 0 |

Rows with `depth = 0` represent a node to itself by **closure-table convention**, not a self-looping parent–child edge. To list **strict descendants** of category 11, query `ancestor_id = 11 AND depth > 0`.

Table definition:

~~~sql
CREATE TABLE category_closure (
    ancestor_id BIGINT NOT NULL REFERENCES categories(category_id),
    descendant_id BIGINT NOT NULL REFERENCES categories(category_id),
    depth INTEGER NOT NULL CHECK (depth >= 0),
    PRIMARY KEY (ancestor_id, descendant_id),
    CHECK (
        (ancestor_id = descendant_id AND depth = 0)
        OR
        (ancestor_id <> descendant_id AND depth > 0)
    )
);
~~~

These constraints **do not automatically guarantee** the closure table lists **all and only valid paths**. Synchronized update logic is required when adding, reparenting, or deleting branches. For graphs with multiple distinct paths between the same pair of nodes (DAGs), you must also define whether `depth` represents shortest path, longest path, or individual paths; key `(ancestor_id, descendant_id)` alone cannot store multiple distinct paths.

### 6.2. Criteria for Choosing a Representation

- Structure **changes frequently**, occasional multi-level queries: adjacency list is usually the right starting point.
- Whole-subtree lookups **very frequent**, rare reparenting: materialized path or closure table may be worth considering.
- Need to support **multiple parents**: examine edge-table models and graph queries; do not force a single `parent_id` column.
- Small systems: prefer **simplicity and clear constraints**, adding precomputed paths/closure tables only when data volume and query plans justify them.

An index on `parent_id` improves child lookups and recursive JOIN steps. In PostgreSQL, a foreign key **does not automatically create an index on the referencing child column**; consider:

~~~sql
CREATE INDEX idx_categories_parent
    ON categories(parent_category_id);

CREATE INDEX idx_employees_manager
    ON employees(manager_id);
~~~

Indexes incur storage and write costs, so inspect real queries with `EXPLAIN` and suitable tools before over-optimizing.

## 7. Relationships with Attributes: Data Belonging to the Link

### 7.1. Distinguishing Entity Attributes from Relationship Attributes

Suppose a student takes many classes, and each class has many students. For each **enrollment**, the system needs:

- **Enrollment timestamp**;
- **Status**: active, dropped, or completed;
- **Final grade**, if the enrollment is completed.

This information **does not belong solely to a student**: a student can have different enrollment dates and grades across classes. Nor does it **belong solely to a class**: students enroll in the same class at different times and receive different grades.

It belongs to **the specific relationship between a student and an open class**.

~~~mermaid
erDiagram
    SINH_VIEN ||--o{ DANG_KY : "makes"
    LOP_MO ||--o{ DANG_KY : "receives"
    SINH_VIEN {
        bigint student_id PK
        text full_name
    }
    LOP_MO {
        bigint offering_id PK
        text course_code
        text semester_code
        text section_code
    }
    DANG_KY {
        bigint student_id PK, FK
        bigint offering_id PK, FK
        timestamptz enrolled_at
        text status
        numeric final_grade
    }
~~~

Conceptually in ER, this can be drawn as an **M:N relationship with attributes**. When translating to **a relational SQL model**, we usually create a **junction / associative table**; when the link carries its own state and lifecycle, that table is also called an **associative entity**.

### 7.2. From M:N Relationship to Three SQL Tables

PostgreSQL example assuming each student has **at most one enrollment per class offering**:

~~~sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name  TEXT NOT NULL
);

CREATE TABLE course_offerings (
    offering_id   BIGINT PRIMARY KEY,
    course_code   TEXT NOT NULL,
    semester_code TEXT NOT NULL,
    section_code  TEXT NOT NULL,
    UNIQUE (course_code, semester_code, section_code)
);

CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL REFERENCES students(student_id),
    offering_id BIGINT NOT NULL
                REFERENCES course_offerings(offering_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status      VARCHAR(12) NOT NULL DEFAULT 'ACTIVE'
                CHECK (status IN ('ACTIVE', 'DROPPED', 'COMPLETED')),
    final_grade NUMERIC(4, 2)
                CHECK (final_grade BETWEEN 0 AND 10),
    PRIMARY KEY (student_id, offering_id),
    CONSTRAINT grade_matches_status
        CHECK (
            (status = 'COMPLETED' AND final_grade IS NOT NULL)
            OR
            (status IN ('ACTIVE', 'DROPPED') AND final_grade IS NULL)
        )
);
~~~

Schema characteristics:

1. `students` stores **student** attributes.
2. `course_offerings` stores attributes of **a class offering per term and section**; it does not conflate a course with a single offering.
3. `enrollments` stores the link **between one student and one class offering**.
4. `PRIMARY KEY (student_id, offering_id)` prevents duplicate enrollment rows for the same pair under the assumed rule.
5. Both `FOREIGN KEY`s ensure both student and offering exist.
6. `enrolled_at`, `status`, and `final_grade` are **attributes of the enrollment**.
7. The `CHECK` expresses the rule that **grades appear only upon completion**, and completed enrollments must have a grade in this illustrative model.

For real educational institutions, grading rules can be more complex: completed before grades are finalized, deferred exams, letter grades, multiple grading components... Adjust the schema to the actual domain rather than assuming this illustrative rule applies everywhere.

### 7.3. Inserting and Querying Attributed Relationships

~~~sql
INSERT INTO students(student_id, full_name)
VALUES (101, 'Nguyễn An'),
       (102, 'Trần Bình');

INSERT INTO course_offerings
    (offering_id, course_code, semester_code, section_code)
VALUES (3001, 'DB101', '2026-FALL', '01'),
       (3002, 'DB101', '2026-FALL', '02');

INSERT INTO enrollments
    (student_id, offering_id, status, final_grade)
VALUES
    (101, 3001, 'ACTIVE', NULL),
    (102, 3001, 'COMPLETED', 8.50),
    (101, 3002, 'DROPPED', NULL);

SELECT
    s.student_id,
    s.full_name,
    co.course_code,
    co.semester_code,
    co.section_code,
    e.enrolled_at,
    e.status,
    e.final_grade
FROM enrollments AS e
JOIN students AS s
  ON s.student_id = e.student_id
JOIN course_offerings AS co
  ON co.offering_id = e.offering_id
ORDER BY s.student_id, co.offering_id;
~~~

The example shows **the same student 101** has two different statuses in two offerings; **the same class 3001** has two students with different statuses. Thus putting `status` or `final_grade` directly on `students` or `course_offerings` would misrepresent reality.

### 7.4. When a Pair of Entities Can Link Multiple Times

Composite key `(student_id, offering_id)` works only when a pair has at most one record by definition. If a student can **drop and re-enroll in the same class multiple times**, each with its own date and status, that key pair is too restrictive.

Each **enrollment attempt** can be modeled as an entity with its own identifier:

~~~sql
-- Alternative design; do not run alongside
-- CREATE TABLE enrollments from the previous section due to name collision.
CREATE TABLE enrollment_attempts (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id    BIGINT NOT NULL REFERENCES students(student_id),
    offering_id   BIGINT NOT NULL
                  REFERENCES course_offerings(offering_id),
    attempt_no    INTEGER NOT NULL CHECK (attempt_no > 0),
    enrolled_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status        TEXT NOT NULL
                  CHECK (status IN ('ACTIVE', 'DROPPED', 'COMPLETED')),
    UNIQUE (student_id, offering_id, attempt_no)
);
~~~

`enrollment_id` identifies an attempt, while `UNIQUE (student_id, offering_id, attempt_no)` enforces **unique attempt numbers within each student–class pair**. If the business also requires **at most one active attempt**, add a suitable constraint such as PostgreSQL's conditional unique index or an equivalent mechanism.

Choosing between a **composite key** and a **surrogate key** must start from the question: *"Does one row represent a single unique link, or an occurrence of the link over time?"*

## 8. Attributed Relationships in Sales and Self-Referencing M:N

### 8.1. Order Lines: Quantity and Unit Price Belong to the Purchase Relationship

An order contains many products; a product appears in many orders. This M:N relationship is represented as an order-line table:

~~~text
DON_HANG (order_id, ordered_at, customer_id, ...)
SAN_PHAM  (product_id, current_price, ...)

CHI_TIET_DON_HANG (
    order_id,
    line_no,
    product_id,
    quantity,
    unit_price_at_order
)
~~~

Here:

- `quantity` is **the quantity of the product on a specific order line**, not a fixed attribute of the product.
- `unit_price_at_order` is **the unit price applied when ordered**, not necessarily equal to today's `current_price`.
- `(order_id, line_no)` can serve as primary key to allow the same product on multiple lines with different options or pricing terms.

Example constraints on the junction table:

~~~sql
-- Standalone structural illustration, assuming orders and products
-- already exist with matching primary keys.
CREATE TABLE order_lines (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(14, 2) NOT NULL
                        CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

This is an **illustrative schema example**, not a script meant to run immediately after `students`; `orders` and `products` must exist first with compatible keys. Also avoid adding `UNIQUE(order_id, product_id)` if the business permits the same product on multiple lines with different options, timing, or prices.

Storing price at transaction time may be necessary to **preserve accounting documents and historical reconciliation**. This is not necessarily "bad redundancy": current price and committed transaction price are **two distinct business facts**.

### 8.2. Self-Referencing M:N Relationship with Attributes

Not every relationship among employees is one-manager-per-person. An employee can mentor **many** colleagues while also being mentored by **many** others. `HUONG_DAN` (mentorship) is a **self-referencing M:N** relationship carrying start date and topic attributes.

~~~sql
CREATE TABLE employee_mentorships (
    mentor_id BIGINT NOT NULL REFERENCES employees(employee_id),
    mentee_id BIGINT NOT NULL REFERENCES employees(employee_id),
    started_on DATE NOT NULL DEFAULT CURRENT_DATE,
    topic TEXT NOT NULL CHECK (BTRIM(topic) <> ''),
    PRIMARY KEY (mentor_id, mentee_id, started_on),
    CHECK (mentor_id <> mentee_id)
);
~~~

Explanation:

- Both `mentor_id` and `mentee_id` point to `employees(employee_id)`, yet hold **different roles**.
- `started_on` and `topic` belong to **the mentorship session/engagement**, not solely to one person.
- The composite key prevents recording two mentorships with the same mentor, mentee, and start date under the assumed business rule.
- `CHECK (mentor_id <> mentee_id)` blocks direct self-mentoring, **not** multi-person mentoring loops; whether loops are allowed is a separate rule.

This combines a **self-referencing relationship** with an **attributed relationship**. It does not become a tree because each employee can participate in many edges in both roles.

## 9. Deciding Where Relationship Attributes Belong

A helpful test is to ask: **"If I know only one entity without knowing its linked partner, does this attribute already have a defined value?"**

| Attribute | Belongs to Entity or Relationship? | Why? |
|---|---|---|
| Employee name | `NHAN_VIEN` | Determined by the employee, regardless of who manages them. |
| Category ID | `DANH_MUC` | Identifies the category node. |
| Current direct manager ID | Self-referencing relationship; can be stored as FK on employee | Represents the employee's active management edge. |
| Mentorship start date | `HUONG_DAN` | The same person can have different start dates with different peers. |
| Class name | `LOP_MO` | Attribute of the open class offering. |
| Enrollment date and course grade | `DANG_KY` | Determined by the specific student–class pair or enrollment attempt. |
| Order line quantity | `CHI_TIET_DON_HANG` | Depends on the specific order line. |
| Current product price | `SAN_PHAM` or price history table | Current pricing policy, distinct from locked prices on individual orders. |

### 9.1. Does an Attributed 1:N Relationship Always Need a Separate Table?

**No.** If each employee has only **one current direct manager**, `manager_id` and `manager_assigned_at` can live on the employee row. The **standalone schema** below illustrates this without altering Section 3's `employees` table:

~~~sql
CREATE TABLE employees_current_manager_example (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT
        REFERENCES employees_current_manager_example(employee_id),
    manager_assigned_at TIMESTAMPTZ,
    CONSTRAINT manager_assignment_consistent
        CHECK (
            (manager_id IS NULL AND manager_assigned_at IS NULL)
            OR
            (manager_id IS NOT NULL AND manager_assigned_at IS NOT NULL)
        ),
    CONSTRAINT employee_not_own_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
~~~

Conceptually, `manager_assigned_at` attaches to the **current management link**; relationally, it sits on the N-side row because each employee has at most one manager. To **migrate an existing populated `employees` table** from Section 3 to this model, add the column, backfill **actual assignment dates** for rows that already have managers, and only then apply the new CHECK. Never blindly backfill `CURRENT_TIMESTAMP` and fabricate historical appointment dates.

If **full history of manager changes** is needed, a single pair of current columns is insufficient. Create a table such as `management_assignments(employee_id, manager_id, valid_from, valid_to)` with keys and non-overlapping interval rules per business requirements.

### 9.2. Ternary and Multi-Role Relationships

Not every relationship can be decomposed into independent pairs without losing meaning. For example:

> *A supplier supplies a product to a branch at a contracted price.*

Price can depend **simultaneously on supplier, product, and branch**. Storing only binary links "supplier–product" and "product–branch" cannot tell us **which exact triple has a contract at what price**.

That requires a ternary relationship or associative entity holding all keys:

~~~text
GIA_CUNG_UNG(
    supplier_id,
    product_id,
    branch_id,
    agreed_price,
    valid_from,
    valid_to
)
~~~

Keys and uniqueness also depend on **how many contracts each triple can have over time**. If multiple validity periods exist, do not assume a single `UNIQUE(supplier_id, product_id, branch_id)` across all rows. This is why **relationship semantics must be clarified before placing keys**.

## 10. Common Modeling Mistakes

| Mistake | Why It Is Wrong or Risky | How to Handle |
|---|---|---|
| Creating separate `MANAGER` and `EMPLOYEE` tables even though managers are employees | Duplicate entities, hard to manage roles and promotions. | Use self-referencing relationships or clear roles/links. |
| Assuming `CHECK(parent_id <> id)` prevents all cycles | Only prevents length-1 self-loops. | Check ancestor paths and protect mutations with suitable transactions/locks. |
| Using one `parent_id` when a node can have multiple parents | Cannot represent all links. | Use an M:N edge table and define whether DAG/cycles are allowed. |
| Deleting parents with `ON DELETE CASCADE` without business review | Can unintentionally wipe out entire subtrees. | Choose deletion policy per lifecycle; consider deactivation or reparenting. |
| Placing `final_grade` on `students` | A student takes many classes and has no single shared grade. | Place on `enrollments` or the attempt entity. |
| Placing `quantity` on `products` for purchased quantity | A product appears in many orders with different quantities. | Place on `order_lines`; distinguish stock on hand from purchased quantity. |
| Using only two FKs in an enrollment table without proper UNIQUE/PK | Allows duplicate link rows when business forbids them. | Set composite/surrogate keys and properly scoped unique constraints. |
| Putting `UNIQUE(student_id, offering_id)` when multiple enrollments are allowed | Key is too strict; loses attempt history. | Model `attempt_no` or separate attempt IDs. |
| Storing only `current_price` and using it to recompute old orders | Current price may differ from transaction-time price. | Store applied price on order lines and required history. |
| Assuming `WITH RECURSIVE` validates tree structure | Queries only read existing data; bad data can still exist. | Enforce cycle prevention and consistency checks on writes. |

## 11. Design Process from Business Requirements to Relational Tables

When encountering requirements involving hierarchies or attributed relationships, proceed in order:

1. **Identify entity types** and how each record is identified (employee, category, class offering, student).
2. **Name relationships and roles**: who manages whom, parent of what, enrolled in which class, mentoring whom.
3. **Define cardinality and optionality**: 0..1 direct manager, 0..N subordinates; or M:N student–class.
4. **Ask about structure**: single parent or multiple parents? Is there a root? Are cycles allowed? Are multiple independent trees allowed?
5. **Ask where attributes belong**: owned by one object, by a link, or by **one occurrence of a link**?
6. **Choose SQL schema**: self-FK on N-side table, M:N junction table, or separate versioned/history table.
7. **Place integrity constraints**: `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, `CHECK`, and multi-row/cycle checks where needed.
8. **Test mutations**: move a node to a new parent, delete a parent, merge organizations, drop/re-enroll in a class, correct grades, update prices.
9. **Write representative queries**: find parent, children, all descendants, ancestors, leaves, link lists, and link attributes.
10. **Evaluate operations**: FK indexes, tree depth/size, read/write ratio, concurrency, history protection, and portability across DBMSs.

In **relational DBMSs**, many rules can be enforced directly with constraints. When storing data in a **document store or non-relational model**, relationships and integrity still must be specified clearly; the difference lies primarily in representation, querying, and where link-enforcement responsibility sits.

## 12. Self-Check and Practice Exercises

### Question 1. Distinguishing Self-Referencing Relationships from Hierarchies

In a social network, users can follow many users and be followed by many others. Is this a self-referencing relationship? Must it form a tree?

**Answer:** Yes, because both roles are `NGUOI_DUNG` (User). It does not have to be a tree: the relationship is M:N, can contain cycles, and does not restrict each node to one parent.

### Question 2. How Many Managers Can an Employee Have?

A company stipulates each employee has at most one direct manager, the CEO has no manager, and a manager can have many direct reports. Describe cardinalities and the appropriate link column.

**Answer:** Subordinate has `0..1` manager; manager has `0..N` subordinates. Add nullable self-referencing FK `manager_id` on `employees`, along with self-loop and cycle-prevention rules.

### Question 3. Which Constraint Is Insufficient to Ban Cycles?

A table has `parent_id REFERENCES categories(category_id)` and `CHECK(parent_id <> category_id)`. Can `A → B → C → A` still occur?

**Answer:** Yes. The FK only checks that the parent exists, and `CHECK` only blocks direct self-reference. You must check full ancestor paths and guard concurrent updates.

### Question 4. Ancestors and Descendants

Given tree `10 → 11 → 12` and `10 → 14`, list strict descendants **excluding node 10**, and ancestors of node 12.

**Answer:** Descendants of 10 are `11, 12, 14`; ancestors of 12 are `11, 10`. These results depend on parent–child paths, not SQL row storage order.

### Question 5. Where to Place Student Grades

A student can enroll in many classes, receiving a separate grade each time. Why shouldn't `final_grade` sit in `students` or `course_offerings`?

**Answer:** Grades depend on **the specific enrollment between one student and one class**, not just one of the two entities. Place it in `enrollments` or an attempt table.

### Question 6. Keys for Enrollment Relationships

A student may re-enroll in **the same class** after dropping, and history of each attempt must be retained. Why does `PRIMARY KEY(student_id, offering_id)` no longer work?

**Answer:** That key forbids repeating the student–class pair. You need an enrollment attempt ID or attempt number with suitable uniqueness rules; if only one `ACTIVE` enrollment is allowed, enforce that rule separately.

### Question 7. Self-Referencing M:N with Attributes

Employees A and B can mentor each other in different specialties. Which columns belong in the relationship table? Should `mentor_id` alone identify a row?

**Hint:** You need `mentor_id`, `mentee_id`, and relationship attributes like start date and topic; `mentor_id` alone is insufficient because one person can mentor many peers. The key must reflect either one relationship or one engagement occurrence.

### Question 8. Reparenting a Category

Category Laptops currently sits under Computers. An operator tries to move Computers underneath Laptops. What is the risk, and how do you check it?

**Answer:** It creates a cycle between Computers and Laptops. Before changing Computers' parent to Laptops, check whether Laptops lies inside **Computers' subtree**; if so, reject. Both check and update must be protected under concurrency.

### Question 9. Product Price vs. Order Line Price

Product X currently costs 120,000, yet last month's order sold it for 100,000. Why retain `unit_price_at_order`?

**Answer:** It is an attribute of **the transaction at commitment time**, not the product's current price. Future price updates must not silently alter historical documents.

### Question 10. Choosing a Hierarchy Model

A system has a few thousand categories, infrequent parent changes, and moderate subtree queries. Which model should you start with? When consider a closure table?

**Hint:** Adjacency list with FKs and recursive queries is usually a simple starting point. Consider a closure table when multi-level queries become too frequent or costly, after evaluating path synchronization costs on branch moves.

## 13. Key Takeaways

1. **Self-referencing relationships** connect instances of **the same entity type playing different roles**; they may be 1:N or M:N and are not automatically trees.
2. **Tree hierarchies** require at most one parent per node and **no cycles**. A self-referencing FK plus `CHECK(id <> parent_id)` **is not enough** to prevent multi-node cycles.
3. **Adjacency list + `WITH RECURSIVE`** is a common way to store and query trees in SQL; closure tables, materialized paths, and nested sets offer different trade-offs.
4. **Relationship attributes** must attach to **the right link or link occurrence**, such as enrollment date, grade, purchase quantity, or mentorship start date.
5. **M:N relationships usually need junction tables**; composite vs. surrogate keys must reflect uniqueness rules and whether the relationship can recur over time.
6. **Constraints, reparenting, deletion, transactions, and history** are core parts of model design, not afterthoughts to skip once the ERD is drawn.
