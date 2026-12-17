# Mapping Weak Entities and Self-Referencing Relationships

In the Entity–Relationship (**ER**) model, not every entity has an independent identifying key, and not every relationship connects two different entity types. An **order line** may be distinguished only by its sequence number *within the parent order*. An **employee** may report to *another employee* within the same employee set. Both cases must be represented accurately when translating an ER diagram into SQL tables and constraints.

This lesson belongs to the **Relational Design** chapter of the **DATABASE_FUNDAMENTALS** module. The focus is on **mapping rules** from ER models to relational models for two situations:

1. **Weak entities:** the child entity's identity depends on the owner entity's key.
2. **Self-referencing (recursive/unary) relationships:** the roles in the relationship belong to the same **entity type**, such as employee–manager, course–prerequisite, or user–follower.

Learners will practice composite primary keys, foreign keys (including self-referencing foreign keys), relationship optionality/mandatory rules, aliased `JOIN`s, recursive queries, and controls that cannot be solved by foreign keys alone.

## 1. Reading Business Requirements Before Designing Tables

When converting ER to SQL, answer questions about **identity**, **roles**, and **cardinality**.

| Question | Example | Impact on Design |
|---|---|---|
| What does each row represent? | One line item in an order | Determines the entity type to map |
| Is there an independent key? | `line_no` is unique only within an order | Requires owner key plus partial key |
| Who is the owner? | The order containing the line item | Requires FK to the order |
| How many objects participate? | An employee has one direct manager and many subordinates | Choose self-referencing FK for 1–N |
| Are both ends the same entity type? | Employee manages employee | Use one table with **two distinct roles** |
| Which rules span multiple rows? | No management cycles allowed | Requires extra checks beyond ordinary FKs |
| What happens on deletion? | Deleting an order or manager | Choose deletion policy by business lifecycle |

An ER diagram is a **conceptual** model; SQL tables are a **logical/implementation** model. A good mapping preserves ER semantics via keys, constraints, and appropriate business workflows. You cannot deduce every rule solely by drawing arrows between tables.

## 2. Principles of Mapping Weak Entities

### 2.1. Why Does a Weak Entity Need an Owner Key?

Suppose `ORDER` has key `order_id`. Order line `ORDER_LINE` has attribute `line_no`, which only distinguishes lines **within the same order**:

| order_id | line_no | product_code | quantity |
|---:|---:|---|---:|
| 1001 | 1 | KB01 | 2 |
| 1001 | 2 | MS01 | 1 |
| 1002 | 1 | MN01 | 3 |

`line_no = 1` is not globally unique across the table. Therefore, a row of `ORDER_LINE` is identified by **(order_id, line_no)**.

- **Owner entity:** `ORDER`, which has its own key `order_id`.
- **Weak entity:** `ORDER_LINE`, which requires an owner for identification.
- **Partial key / discriminator:** `line_no`, unique within the scope of one owner.
- **Identifying relationship:** the link to `ORDER` contributes to `ORDER_LINE`'s identity.
- **Total participation on the weak side:** every line item must belong to a real order.

In Chen notation, weak entities are commonly drawn with **double rectangles** and identifying relationships with **double diamonds**. When implementing as tables, the key thing to observe is **the owner key component inside the child's primary key**, paired with a **foreign key** referencing the owner.

### 2.2. Conversion Rules

For a weak entity with one owner:

1. Create the **owner entity** table with its primary key.
2. Create the **weak entity** table with its own attributes.
3. Add **all components of the owner's primary key** to the weak table.
4. Set **weak table primary key = owner key + partial key**.
5. Create a **foreign key** from the owner-key components in the weak table to the owner table.
6. Specify mandatory values and delete/update policies per business rules.

Relational notation:

```text
ORDER(
    order_id,
    ordered_at,
    status
)
PK: (order_id)

ORDER_LINE(
    order_id,
    line_no,
    product_code,
    quantity,
    unit_price
)
PK: (order_id, line_no)
FK: (order_id) -> ORDER(order_id)
```

An SQL primary key does not accept `NULL`. Thus, `order_id` inside the composite primary key is already non-nullable; the foreign key additionally guarantees the owner order exists.

### 2.3. ER Diagram After Mapping

```mermaid
erDiagram
    ORDERS ||--o{ ORDER_LINES : "identifies and owns"
    ORDERS {
        bigint order_id PK
        date ordered_on
        varchar status
    }
    ORDER_LINES {
        bigint order_id PK, FK
        int line_no PK
        varchar product_code
        int quantity
        decimal unit_price
    }
```

The `o{` branch shows an order can have **0 to many** lines while still in draft status. The order-line side participates mandatorily: each line has exactly one owner order in this design. If the business requires "a confirmed order must have at least one line," that is an **additional** rule to verify on state transitions; the FK from lines to orders does not guarantee the owner always has children.

## 3. Complete SQL Example for a Weak Entity

The hands-on examples use **PostgreSQL** in an empty database. Other DBMSs may differ in ID generation, constraint syntax, and error messages.

### 3.1. Schema Definition

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED'))
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_code VARCHAR(30) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,

    CONSTRAINT order_lines_pk
        PRIMARY KEY (order_id, line_no),

    CONSTRAINT order_lines_order_fk
        FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
        ON DELETE CASCADE,

    CONSTRAINT order_lines_line_no_positive
        CHECK (line_no > 0),

    CONSTRAINT order_lines_quantity_positive
        CHECK (quantity > 0),

    CONSTRAINT order_lines_unit_price_nonnegative
        CHECK (unit_price >= 0)
);
```

There are two distinct constraints and both are necessary:

- `PRIMARY KEY (order_id, line_no)` prevents two lines **in the same order** from sharing a line number.
- `FOREIGN KEY (order_id)` prevents a line from referencing **a nonexistent order**.

`CHECK` validates values within a single row; it does not replace primary keys or foreign keys.

The `ON DELETE CASCADE` policy is only to illustrate **physically deleting draft orders along with their lines**. For confirmed orders or accounting retention requirements, real systems may forbid physical deletion and use a cancelled status to preserve history.

### 3.2. Inserting Data

```sql
INSERT INTO orders (order_id, ordered_on)
VALUES
    (1001, DATE '2026-12-01'),
    (1002, DATE '2026-12-02');

INSERT INTO order_lines
    (order_id, line_no, product_code, quantity, unit_price)
VALUES
    (1001, 1, 'KB01', 2, 350000),
    (1001, 2, 'MS01', 1, 180000),
    (1002, 1, 'MN01', 3, 2200000);
```

Two rows with `line_no = 1` are completely valid because they belong to different orders.

### 3.3. Finding a Line by Full Key

```sql
SELECT order_id, line_no, product_code, quantity, unit_price
FROM order_lines
WHERE order_id = 1001
  AND line_no = 1;
```

The result has one row: `(1001, 1, 'KB01', 2, 350000.00)`. Querying by `line_no = 1` alone can return multiple rows because **the partial key is not table-wide unique**.

### 3.4. Querying Linked to the Owner

```sql
SELECT
    o.order_id,
    o.ordered_on,
    l.line_no,
    l.product_code,
    l.quantity * l.unit_price AS line_total
FROM orders AS o
JOIN order_lines AS l
  ON l.order_id = o.order_id
WHERE o.order_id = 1001
ORDER BY l.line_no;
```

The result has two rows with `line_total` of **700000** and **180000**. To get the order total from current data:

```sql
SELECT
    o.order_id,
    COALESCE(SUM(l.quantity * l.unit_price), 0) AS order_total
FROM orders AS o
LEFT JOIN order_lines AS l
    ON l.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id;
```

The total is **880000**. `LEFT JOIN` still returns the order if it has no lines yet; `COALESCE` turns an empty sum into 0.

### 3.5. Testing Constraint Failures

The two statements below are **expected to fail**; run each separately to observe the error messages:

```sql
-- Fails because (1001, 1) already exists in the table.
INSERT INTO order_lines
    (order_id, line_no, product_code, quantity, unit_price)
VALUES (1001, 1, 'ALT01', 1, 100000);

-- Fails because orders has no order_id = 9999.
INSERT INTO order_lines
    (order_id, line_no, product_code, quantity, unit_price)
VALUES (9999, 1, 'KB01', 1, 100000);
```

The first violates `PRIMARY KEY`; the second violates `FOREIGN KEY`. If run inside an explicit PostgreSQL transaction, an error may force the transaction to `ROLLBACK` before trying the next statement.

## 4. Multi-Level Weak Entities and Composite Foreign Keys

Identifying dependence can span multiple levels:

- `BUILDING` has key `building_id`.
- `ROOM` has `room_no` unique only **within one building**.
- `SEAT` has `seat_no` unique only **within one room**.

Mapping:

```text
BUILDING: PK (building_id)
ROOM:     PK (building_id, room_no)
          FK (building_id) -> BUILDING
SEAT:     PK (building_id, room_no, seat_no)
          FK (building_id, room_no) -> ROOM
```

```mermaid
erDiagram
    BUILDINGS ||--o{ ROOMS : "has"
    ROOMS ||--o{ SEATS : "has"
    BUILDINGS {
        bigint building_id PK
    }
    ROOMS {
        bigint building_id PK, FK
        int room_no PK
    }
    SEATS {
        bigint building_id PK, FK
        int room_no PK, FK
        int seat_no PK
    }
```

SQL implementation:

```sql
CREATE TABLE buildings (
    building_id BIGINT PRIMARY KEY
);

CREATE TABLE rooms (
    building_id BIGINT NOT NULL,
    room_no INTEGER NOT NULL CHECK (room_no > 0),
    PRIMARY KEY (building_id, room_no),
    FOREIGN KEY (building_id) REFERENCES buildings(building_id)
);

CREATE TABLE seats (
    building_id BIGINT NOT NULL,
    room_no INTEGER NOT NULL,
    seat_no INTEGER NOT NULL CHECK (seat_no > 0),
    PRIMARY KEY (building_id, room_no, seat_no),
    FOREIGN KEY (building_id, room_no)
        REFERENCES rooms(building_id, room_no)
);
```

If `SEATS` only had an FK on `room_no`, we could not tell room 101 of building A from room 101 of building B. **A composite foreign key must reference the full identifying attribute tuple of the chosen owner.**

A weak entity can also carry a **surrogate key** such as `seat_id` if external references need a stable ID. Even then, keep `UNIQUE (building_id, room_no, seat_no)` if business rules require seat numbers not to collide within a room, alongside FKs protecting the owner. Adding an auto-generated ID does not erase business ownership rules.

## 5. What Is a Self-Referencing Relationship?

A **self-referencing relationship** (recursive or unary relationship in ER) has **participating ends of the same entity type**, yet **different roles** on each end.

Example: "**Employee A manages Employee B**."

- Both A and B belong to entity type `EMPLOYEE`.
- A plays the **manager** role.
- B plays the **subordinate** role.

This relationship does not require creating two tables `MANAGERS` and `EMPLOYEES` if both roles are employees in the same entity set. Usually, **a single `employees` table** with an FK pointing back to itself suffices.

```mermaid
flowchart TB
    CEO["Employee 1: Director"]
    MGR["Employee 2: Team Lead"]
    DEV1["Employee 3: Developer A"]
    DEV2["Employee 4: Developer B"]
    CEO -->|"manages"| MGR
    MGR -->|"manages"| DEV1
    MGR -->|"manages"| DEV2
```

For self-referencing relationships, explicitly document **roles, cardinalities, and direction**. Both ends sharing an entity type does not mean the relationship is symmetric.

## 6. Mapping One-to-Many (1–N) Self-Referencing Relationships

### 6.1. Rules

Under these rules:

- Each employee has **at most one direct manager**.
- A manager can manage **many employees**.
- The top-level director may **have no manager**.

Map by adding a **self-referencing FK** `manager_id` on the same `employees` table:

```text
EMPLOYEE(
    employee_id,
    full_name,
    manager_id
)
PK: (employee_id)
FK: (manager_id) -> EMPLOYEE(employee_id)
```

`manager_id` sits on the **N** side (managed employees). It can be `NULL` if top-level employees are allowed to have no manager.

### 6.2. Creating the SQL Table

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    manager_id BIGINT,

    CONSTRAINT employees_manager_fk
        FOREIGN KEY (manager_id)
        REFERENCES employees(employee_id),

    CONSTRAINT employees_not_own_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
```

`FOREIGN KEY` verifies that a non-`NULL` `manager_id` points to an existing employee. `CHECK` blocks **a row from managing itself**. However, this `CHECK` **does not block multi-row cycles** like A → B → C → A; that is handled later.

Sample data:

```sql
INSERT INTO employees (employee_id, full_name, manager_id)
VALUES (1, 'Giám đốc', NULL);

INSERT INTO employees (employee_id, full_name, manager_id)
VALUES
    (2, 'Trưởng nhóm', 1),
    (3, 'Lập trình viên A', 2),
    (4, 'Lập trình viên B', 2),
    (5, 'Chuyên viên tài chính', 1);
```

Inserting the top-level row first ensures referenced FKs already exist at insertion time. If cyclic references inside a transaction are ever needed, systems like PostgreSQL offer deferrable FK checks declared `DEFERRABLE`; however, a true **management tree** should generally have no cycles.

### 6.3. Reading Employees with Manager Names via Self JOIN

```sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

The crucial point is **two aliases** `e` and `m`:

- `e` represents rows in the **employee** role.
- `m` represents rows in the **manager** role.

`LEFT JOIN` preserves the director with `manager_id IS NULL`, showing `NULL` for `manager_name`. Using `INNER JOIN` would omit the director without a manager.

To find direct reports of manager ID 2:

```sql
SELECT employee_id, full_name
FROM employees
WHERE manager_id = 2
ORDER BY employee_id;
```

This returns employees 3 and 4. That covers only **one level**; retrieving all descendants requires a recursive query or another hierarchy storage model.

## 7. Multi-Level Queries with Recursion

For hierarchical employee structures, a regular query with one `JOIN` traverses only one hop. PostgreSQL supports **`WITH RECURSIVE`** to traverse multiple levels.

Example retrieving all subordinates of the director (employee 1), with depth:

```sql
WITH RECURSIVE hierarchy AS (
    -- Root, depth 0.
    SELECT
        employee_id,
        manager_id,
        full_name,
        0 AS depth,
        ARRAY[employee_id] AS visited
    FROM employees
    WHERE employee_id = 1

    UNION ALL

    -- Expand to employees whose manager_id points to a visited node.
    SELECT
        e.employee_id,
        e.manager_id,
        e.full_name,
        h.depth + 1,
        h.visited || e.employee_id
    FROM employees AS e
    JOIN hierarchy AS h
      ON e.manager_id = h.employee_id
    WHERE NOT (e.employee_id = ANY(h.visited))
)
SELECT employee_id, full_name, depth
FROM hierarchy
ORDER BY depth, employee_id;
```

Result on sample data:

| employee_id | full_name | depth |
|---:|---|---:|
| 1 | Giám đốc | 0 |
| 2 | Trưởng nhóm | 1 |
| 5 | Chuyên viên tài chính | 1 |
| 3 | Lập trình viên A | 2 |
| 4 | Lập trình viên B | 2 |

The `visited` array tracks IDs along the path to **avoid infinite loops** if data accidentally contains a cycle. With a model of one direct manager per employee, a proper hierarchy has no cycles. For general graphs with multiple paths to the same vertex, consider deduplication rules and query cost.

**Recursive queries do not replace write-time cycle-prevention constraints.** They aid reading and can support data checks, but do not stop an application from creating a cycle in an update operation.

### Index Considerations

The primary key typically has an index supporting `employee_id` lookups. Frequent child lookups by `manager_id` may benefit from an index:

```sql
CREATE INDEX idx_employees_manager
ON employees(manager_id);
```

Do not assume every FK automatically gets an index on the child side. Adding indexes should rest on execution plans and actual access loads, since indexes carry storage and update overhead.

## 8. Integrity of 1–N Self-Referencing Relationships

### 8.1. With or Without a Manager?

`manager_id` allows `NULL` if top-level heads without managers are permitted. If the business requires every employee to have a manager, you might consider `NOT NULL`, but then must handle **the top-most head** or change the model. Do not mechanically apply `NOT NULL` and make an employee "manage themselves" to bypass the error; that creates a cycle and usually violates business semantics.

### 8.2. Deleting a Manager

Some FK options for `manager_id`:

| Policy | Typical Impact | When Considered |
|---|---|---|
| `ON DELETE NO ACTION` (often default) | Prevents deletion if unhandled references remain; check timing depends on FK definition | Want to force reorganizing staff before deletion |
| `ON DELETE SET NULL` | Direct reports lose manager, becoming `manager_id = NULL` | Temporarily having no manager is allowed and handled later |
| `ON DELETE CASCADE` | Deleting an employee can cascade to **delete subordinates**, even an entire subtree | Rarely suitable for real HR records |
| Logical delete or status change | Preserves records and link history per business rules | Usually appropriate when auditing is needed |

In the example above, the FK omits `ON DELETE`, thus applying PostgreSQL's default (`NO ACTION`). To remove a manager who has subordinates, the application should **reassign subordinates to a new manager** or run a proper reorganization workflow.

### 8.3. Management Cycles

`CHECK (manager_id <> employee_id)` only stops **cycles of length one**. It **does not** stop:

```text
Employee 2 -> manager 3
Employee 3 -> manager 2
```

Both FKs can remain valid because employees 2 and 3 both exist. To ensure the structure is an **acyclic tree or forest**, additional rules are required:

- When assigning a new manager, verify the chosen manager **is not among the subordinates** of the employee being moved.
- Perform the check and update inside a **transaction** with concurrency control, since two transactions checking separately and then updating can still form a cycle together.
- Use locking, appropriate isolation levels, or specialized hierarchy structures; if using triggers, also account for concurrent updates.

**Never claim a self-referencing foreign key inherently guarantees acyclicity.**

## 9. Mapping One-to-One (1–1) Self-Referencing Relationships

A self-referencing relationship can enforce that **each person has at most one mentor and each person mentors at most one person** at a time. Both roles are employees.

You could add a `buddy_id` FK on `employees` and put `UNIQUE` on it, if the relationship is **directed** (A is mentored by B) and you want to limit each mentor to at most one mentee.

Standalone table example:

```sql
CREATE TABLE mentorship_pairs_one_to_one (
    mentee_id BIGINT PRIMARY KEY REFERENCES employees(employee_id),
    mentor_id BIGINT NOT NULL UNIQUE REFERENCES employees(employee_id),
    CHECK (mentee_id <> mentor_id)
);
```

This table expresses that each `mentee_id` appears at most once and each `mentor_id` appears at most once **in the mentor role**.

However, it **does not** prevent an employee from simultaneously being a mentor in one row and a mentee in another row, nor does it enforce "mutual consent" or "if A mentors B then B mentors A." Those rules must be modeled explicitly if required by the business.

If the relationship is **symmetric** (e.g., bidirectional friendship), storing an FK on each side easily yields contradictory data. For symmetric relationships, a **canonical ordered pair table** is usually easier to control (see Section 11).

## 10. Mapping Many-to-Many (N–M) Self-Referencing Relationships

Consider "**course A requires completing course B first**." One course can require many prerequisites; one course can be a prerequisite for many other courses. This is a directed **self-referencing N–M** relationship.

The model needs:

- `COURSE` with key `course_id`.
- `COURSE_PREREQUISITE` containing two FKs **both referencing `COURSE`**, each column playing a different role.
- Composite primary key `(course_id, prerequisite_course_id)` preventing duplicate edge declarations.

```mermaid
flowchart LR
    DB["DB101: Databases"] -->|"prerequisite for"| SQL["SQL201: Advanced SQL"]
    MATH["MATH100: Foundations of Math"] -->|"prerequisite for"| SQL
    SQL -->|"prerequisite for"| DATA["DATA301: Data Warehousing"]
```

In the illustration, arrows show **order from prerequisite course to dependent course**.

### 10.1. SQL Creating a Self-Referencing N–M Relationship

```sql
CREATE TABLE courses (
    course_id VARCHAR(20) PRIMARY KEY,
    title VARCHAR(150) NOT NULL
);

CREATE TABLE course_prerequisites (
    course_id VARCHAR(20) NOT NULL,
    prerequisite_course_id VARCHAR(20) NOT NULL,

    PRIMARY KEY (course_id, prerequisite_course_id),

    FOREIGN KEY (course_id) REFERENCES courses(course_id),
    FOREIGN KEY (prerequisite_course_id) REFERENCES courses(course_id),

    CHECK (course_id <> prerequisite_course_id)
);
```

Here `course_id` is **the course needing the prerequisite**, and `prerequisite_course_id` is **the course that must be taken first**. Swapping the two columns reverses the meaning. Whenever a table references the same table twice, **column names and roles** must be crystal clear.

### 10.2. Inserting Data and Querying

```sql
INSERT INTO courses (course_id, title)
VALUES
    ('DB101', 'Cơ sở dữ liệu'),
    ('MATH100', 'Toán cơ sở'),
    ('SQL201', 'SQL nâng cao'),
    ('DATA301', 'Kho dữ liệu');

INSERT INTO course_prerequisites
    (course_id, prerequisite_course_id)
VALUES
    ('SQL201', 'DB101'),
    ('SQL201', 'MATH100'),
    ('DATA301', 'SQL201');
```

Fetch **direct prerequisites** of SQL201:

```sql
SELECT
    c.course_id,
    c.title,
    p.course_id AS prerequisite_id,
    p.title AS prerequisite_title
FROM course_prerequisites AS cp
JOIN courses AS c ON c.course_id = cp.course_id
JOIN courses AS p ON p.course_id = cp.prerequisite_course_id
WHERE c.course_id = 'SQL201'
ORDER BY p.course_id;
```

Both aliases `c` and `p` point to `courses` while holding distinct roles. Result includes **DB101** and **MATH100**.

To find **all direct and indirect prerequisites** of DATA301:

```sql
WITH RECURSIVE needed AS (
    SELECT prerequisite_course_id
    FROM course_prerequisites
    WHERE course_id = 'DATA301'

    UNION

    SELECT cp.prerequisite_course_id
    FROM course_prerequisites AS cp
    JOIN needed AS n ON cp.course_id = n.prerequisite_course_id
)
SELECT c.course_id, c.title
FROM needed AS n
JOIN courses AS c ON c.course_id = n.prerequisite_course_id
ORDER BY c.course_id;
```

`UNION` deduplicates IDs in the recursive result set; this query terminates for a **finite set of courses**, even if stored data unexpectedly contains a cycle. Result includes `SQL201`, `DB101`, and `MATH100`. However, `UNION` does not remove cycles from **stored data**.

### 10.3. Avoiding Prerequisite Cycles

`CHECK (course_id <> prerequisite_course_id)` blocks a course from requiring **itself**. It does not block longer cycles:

```text
A requires B
B requires C
C requires A
```

All FKs can remain valid if the courses exist. If the business requires the prerequisite graph to be **acyclic** (*directed acyclic graph, DAG*), you must:

1. When adding edge `A → B` (A requires B), verify that **B has no prerequisite chain leading back to A**.
2. Block cycle-forming updates inside a **transaction** controlling concurrent writes.
3. Use recursive queries or structures supporting reachability computation if needed, paired with appropriate locking/isolation strategies.

Running a pre-write check query alone **is not safe under concurrent transactions**, as the check result may no longer hold at commit time. This is where relational design must combine with transactions and concurrency control.

## 11. Directed vs. Undirected Relationships Between Rows of the Same Table

Not every self-referencing relationship is directed:

- **Directed:** A manages B; A follows B; course A requires course B.
- **Undirected/symmetric:** A and B are friends (if the system treats friendship as bidirectional).

For directed `FOLLOW(user_id, follows_user_id)`, `(A, B)` and `(B, A)` express **two different actions**; both can coexist.

For symmetric friendships, `(A, B)` and `(B, A)` usually represent **the same relationship**. One way to avoid duplicate entries in PostgreSQL SQL is storing **canonically ordered pairs**, e.g., `user_low_id < user_high_id`:

```sql
CREATE TABLE app_users (
    user_id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);

CREATE TABLE friendships (
    user_low_id BIGINT NOT NULL REFERENCES app_users(user_id),
    user_high_id BIGINT NOT NULL REFERENCES app_users(user_id),

    PRIMARY KEY (user_low_id, user_high_id),
    CHECK (user_low_id < user_high_id)
);
```

The application canonicalizes pairs before writing by placing the smaller ID into `user_low_id`. For numeric IDs, PostgreSQL's `LEAST(a, b)` and `GREATEST(a, b)` can compute them; `CHECK` then blocks reversed pairs and self-friending, and the PK blocks duplicates.

Example fetching friends of user 10 from both sides:

```sql
SELECT
    CASE
        WHEN user_low_id = 10 THEN user_high_id
        ELSE user_low_id
    END AS friend_id
FROM friendships
WHERE user_low_id = 10 OR user_high_id = 10
ORDER BY friend_id;
```

If the business requires **friend requests with pending, accepted, or rejected states**, you may need status attributes, sender roles, and transition workflows. The canonical pair structure only solves **identifying an existing undirected link**.

## 12. Mapping Rules Table by Multiplicity and Role

| ER Model | Common Relational Representation | Notable Keys and Constraints |
|---|---|---|
| **Weak entity** with partial key | Child table containing owner key and own attributes | PK = owner key + partial key; FK to owner; mandatory participation |
| **1–N self-referencing** | Self-referencing FK column on the N side | E.g., `manager_id REFERENCES employees(employee_id)`; `NULL` if roots allowed |
| **Directed 1–1 self-referencing** | Self-referencing FK with `UNIQUE` or separate pair table | Check mandatory rules, prevent self-links, distinct roles |
| **Directed N–M self-referencing** | Junction table with **two FKs referencing the same table** | Composite PK across both roles; check duplicate pairs and self-links |
| **Symmetric self-referencing** | Canonically ordered pair table or equivalent mechanism | Block reverse-direction duplicates and self-pairs |
| **Multi-level dependency chain** | Chained weak tables or recursive hierarchy | Full composite FKs; cycle checks if acyclicity is required |

These approaches are **common patterns**, not the only mappings. For example, a self-referencing N–M relationship can carry its own attributes like `assigned_on`, `relationship_type`, or `created_by`, in which case they belong on the **junction table**.

### Check Cardinality Before Adding UNIQUE

A common mistake is placing `UNIQUE (manager_id)` on `employees`. That forces **each manager to have at most one subordinate**, accidentally turning a 1–N relationship into 1–1. In a many-to-one relationship from employee to manager, `manager_id` **must be allowed to repeat**.

By contrast, in `mentorship_pairs_one_to_one`, `mentor_id UNIQUE` is intentional because each mentor guides **at most one person**. Constraints must reflect **modeled multiplicity**, not indexing habits.

## 13. Both Relationship Types Can Appear Together

Consider a system storing hierarchical tasks and task steps:

- `TASK` has independent key `task_id`.
- A `TASK` can have `parent_task_id` pointing to another `TASK`: **1–N self-referencing**.
- Each `TASK_STEP` is identified by `(task_id, step_no)`: **weak entity** of `TASK`.

```mermaid
erDiagram
    TASKS ||--o{ TASKS : "contains subtasks"
    TASKS ||--o{ TASK_STEPS : "has steps"
    TASKS {
        bigint task_id PK
        bigint parent_task_id FK
        varchar task_name
    }
    TASK_STEPS {
        bigint task_id PK, FK
        int step_no PK
        varchar instruction
    }
```

SQL:

```sql
CREATE TABLE tasks (
    task_id BIGINT PRIMARY KEY,
    parent_task_id BIGINT REFERENCES tasks(task_id),
    task_name VARCHAR(100) NOT NULL,
    CHECK (parent_task_id IS NULL OR parent_task_id <> task_id)
);

CREATE TABLE task_steps (
    task_id BIGINT NOT NULL REFERENCES tasks(task_id),
    step_no INTEGER NOT NULL CHECK (step_no > 0),
    instruction VARCHAR(500) NOT NULL,
    PRIMARY KEY (task_id, step_no)
);
```

The two relationships work differently:

- `tasks.parent_task_id` **does not participate in the primary key** `tasks.task_id`: it is only a self-referencing FK building the task tree; each task still has its own ID.
- `task_steps.task_id` **participates in the composite primary key** of the steps table: step numbers themselves only make sense within the scope of an owner task.

This also illustrates that **a table having an FK to another table**, **a table having an FK to itself**, and **weak entities** are distinct model-level features.

### Querying Recursively While Fetching Weak Entities

You can retrieve the steps of a task and all of its subtasks:

```sql
WITH RECURSIVE subtree AS (
    SELECT task_id, parent_task_id, 0 AS depth
    FROM tasks
    WHERE task_id = 50

    UNION ALL

    SELECT child.task_id, child.parent_task_id, parent.depth + 1
    FROM tasks AS child
    JOIN subtree AS parent
      ON child.parent_task_id = parent.task_id
)
SELECT
    t.task_id,
    t.depth,
    s.step_no,
    s.instruction
FROM subtree AS t
LEFT JOIN task_steps AS s ON s.task_id = t.task_id
ORDER BY t.depth, t.task_id, s.step_no;
```

This query assumes **the task tree is acyclic**; if the application permits cycles, `UNION ALL` may loop until aborted or out of resources. In production systems, block cycles at write time or use a path-tracking query like the `employees` example in Section 7.

`LEFT JOIN` preserves tasks without steps, helpful when reporting draft trees.

## 14. Constraints Not Yet Covered by PK, FK, and CHECK

When designing schemas, know the limits of the chosen mechanisms:

| Requirement | Standard PK/FK/CHECK Enough? | Additional Direction |
|---|---|---|
| A line item must belong to an existing order | **Yes**: mandatory FK to order | `NOT NULL`, FK, and suitable primary key |
| Line numbers do not duplicate within an order | **Yes**: composite PK/UNIQUE | `PRIMARY KEY (order_id, line_no)` |
| A person does not manage themselves | **Yes**: single-row CHECK | `CHECK (manager_id <> employee_id)` handling `NULL` |
| No A → B → C → A cycle in a tree | **Not yet** | Path checking and concurrent write control |
| A confirmed order has at least one line item | **Not yet** | Check on state transition inside a transaction |
| Two transactions do not issue the same new `line_no` | PK blocks duplicate saves; **does not** ensure both succeed | Coordinated numbering or catch error and retry |
| Moving to a new owner while keeping the object's identity | Depends on key choice | Consider stable IDs and `UNIQUE` on business identifiers |
| Deleting a manager without losing subordinate records | Depends on FK policy | `NO ACTION`, `SET NULL`, reassign manager, logical delete |

### Example of Contention When Generating a Partial Key

If two concurrent sessions run:

```sql
SELECT COALESCE(MAX(line_no), 0) + 1
FROM order_lines
WHERE order_id = 1001;
```

both can get the number 3. `PRIMARY KEY (order_id, line_no)` will reject one duplicate insert, yet **will not automatically issue a new number** to the failed transaction. You need owner-scoped numbering, transactions with appropriate locks, or bounded retries.

It is vital to distinguish **protecting final integrity** from **ensuring business operations succeed under contention**.

## 15. Indexes and Performance for Both Mapping Types

### Weak Entities

Composite primary key `(order_id, line_no)` is usually backed by a unique index in popular RDBMSs. In PostgreSQL, a multi-column B-tree index can support queries filtering by the leading column `order_id` and by both columns:

```sql
SELECT * FROM order_lines WHERE order_id = 1001;
SELECT * FROM order_lines WHERE order_id = 1001 AND line_no = 2;
```

Long composite keys can bloat index sizes and FKs in other referencing tables. For multi-level models or objects frequently transferred across owners, evaluate using a surrogate key while keeping business uniqueness constraints.

### Self-Referencing Relationships

The `employees` table has primary key `employee_id`; querying from employee to manager looks up the primary key. Conversely, querying from manager to subordinates filters `manager_id` and may need an extra index.

`course_prerequisites` has PK `(course_id, prerequisite_course_id)`, suited for fetching prerequisites of a course. To find "which courses depend on DB101," consider:

```sql
CREATE INDEX idx_course_prerequisites_reverse
ON course_prerequisites(prerequisite_course_id);
```

You cannot conclude an index will always be used or always improve performance; check `EXPLAIN`, data size, selectivity, read/write frequency, and specific RDBMS behavior.

### When Hierarchical Data Grows Very Large

The **adjacency list** model using `parent_id`/`manager_id` is easy to update and understand, yet multi-level traversal can be costly on deep trees with frequent queries. You can evaluate:

- **Closure table:** pre-stores ancestor–descendant pairs; faster multi-level reads under some workloads, more complex updates.
- **Materialized path:** stores a node's path; convenient for fetching entire subtrees, though moving a branch requires updating paths.
- **Nested sets:** encodes interval orderings; suits certain read patterns, though tree updates can be expensive.
- **Graph database:** can be advantageous when relationships have many types and complex path traversals.

These are choices driven by **workload**; no single option wins unconditionally.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix Direction |
|---|---|---|
| Using `line_no` as table-wide PK of `order_lines` | Forbids two orders from both having line 1 | Composite PK `(order_id, line_no)` |
| Adding `order_id` to weak table without an FK | Allows saving orphan line items | Create FK to owner table |
| Using owner key + partial key without uniqueness protection | Duplicate business identities allowed | Declare composite PK/UNIQUE |
| Creating separate `managers` and `employees` tables for the same entity type without business reason | Easily duplicates employee info | Use one table, self-referencing FK with clear roles |
| Self-`JOIN employees` without distinct aliases | Easy to write wrong join conditions or confuse roles | Use aliases `e`, `m` |
| Using `INNER JOIN` when root employees must be retained | Drops rows without a manager | Use `LEFT JOIN` |
| Adding `UNIQUE(manager_id)` for a 1–N management relationship | Limits each manager to one subordinate | Do not enforce uniqueness on the N-side FK |
| Blocking `employee_id = manager_id` and assuming the tree is acyclic | Longer cycles can still exist | Check paths and manage concurrency |
| Treating both directions of friendship as two independent records | Symmetric relationship gets duplicated | Canonicalize pair order or use an equivalent mechanism |
| Using `ON DELETE CASCADE` on the entire employee tree | Can cascade-delete critical data | Design delete policy by lifecycle |
| Using `MAX(line_no) + 1` without contention handling | Concurrent sessions issue the same number | Locking/transactions or retries |
| Dropping a column when joining on a composite FK | Can join to the wrong owner | Join all FK components |

## 17. Pre-Deployment Model Verification Process

For each weak entity or self-referencing relationship, review in sequence:

1. **State the rule in business language.** "Line 1 is unique only within an order"; "each employee has at most one direct manager."
2. **Write both endpoint roles explicitly.** Separate `manager`/`subordinate` and `course`/`prerequisite`; never write just "relates to."
3. **Determine keys and multiplicity.** Partial key, owner key, 1–1, 1–N, or N–M; directed or symmetric.
4. **Build tables and FKs.** Weak table receives owner key; 1–N self-referencing puts FK on the same table; N–M uses a junction table.
5. **Apply appropriate PK/UNIQUE/NOT NULL/CHECK.** Protect proper uniqueness scope, required values, and intra-row conditions.
6. **Evaluate rules exceeding standard constraints.** Cycles, minimum child counts, multi-row business limits, concurrent ID generation.
7. **Define lifecycle.** When deleting/transferring owners, deleting a manager, or changing links, how must child data be handled?
8. **Test edge cases and measure queries.** Two owners sharing a partial key; a root employee; two people swapping managers concurrently; multi-level trees; reverse FK lookups.

A good ER model is a specification **translatable into verifiable constraints and data operations**, not merely a pretty diagram.

## 18. Self-Check Exercises

### Exercise 1. Mapping a Weak Entity

A hotel has many rooms. Room number `room_no` is unique only **within one hotel**. `HOTELS` has globally unique `hotel_id`.

**Requirement:** Propose `ROOMS` with `hotel_id`, `room_no`, `capacity`; declare PK, FK, and positive capacity condition.

**One answer:**

```sql
CREATE TABLE hotels (
    hotel_id BIGINT PRIMARY KEY
);

CREATE TABLE hotel_rooms (
    hotel_id BIGINT NOT NULL,
    room_no VARCHAR(10) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    PRIMARY KEY (hotel_id, room_no),
    FOREIGN KEY (hotel_id) REFERENCES hotels(hotel_id)
);
```

**Explanation:** `room_no` is the partial key; `(hotel_id, room_no)` is the full identifier; the FK ensures a room belongs to a real hotel.

### Exercise 2. Classifying Self-Referencing Relationships

A user can follow many users and be followed by many users. Both ends are users.

**Question:** Is this 1–N or N–M? Should a self-referencing FK be placed on `users` or a junction table created?

**Suggested answer:** This is **directed N–M**. Create `follows(follower_id, followed_id)` with two FKs to `users(user_id)`, PK `(follower_id, followed_id)`, and `CHECK (follower_id <> followed_id)` if self-following is disallowed.

### Exercise 3. Reading Self JOIN Results

In `employees`, three rows are:

```text
employee_id | full_name | manager_id
----------- | --------- | ----------
1           | An        | NULL
2           | Bình      | 1
3           | Chi       | 2
```

Run:

```sql
SELECT e.full_name AS employee, m.full_name AS manager
FROM employees AS e
LEFT JOIN employees AS m ON m.employee_id = e.manager_id
ORDER BY e.employee_id;
```

**Answer:** `(An, NULL)`, `(Bình, An)`, `(Chi, Bình)`. `LEFT JOIN` keeps An, who has no manager.

### Exercise 4. Finding Missing Constraints

Table `course_prerequisites(course_id, prerequisite_course_id)` has two FKs to `courses(course_id)` and `PRIMARY KEY (course_id, prerequisite_course_id)`.

**Question:** Do the two FKs and PK prevent course A from requiring A itself, or cycle A → B → C → A?

**Suggested answer:** **Not yet.** Add `CHECK (course_id <> prerequisite_course_id)` to forbid self-edges; longer cycles still require path checks and concurrent update control.

### Exercise 5. Distinguishing Weak Entities and Self-Referencing Relationships

Given two tables:

```sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    parent_category_id BIGINT REFERENCES categories(category_id)
);

CREATE TABLE category_labels (
    category_id BIGINT NOT NULL REFERENCES categories(category_id),
    label_no INTEGER NOT NULL,
    label_text VARCHAR(100) NOT NULL,
    PRIMARY KEY (category_id, label_no)
);
```

**Requirement:** In this model, which is the self-referencing relationship and which is the weak entity?

**Suggested answer:** `categories.parent_category_id` represents a **1–N self-referencing relationship** between categories; `category_labels` is a proper implementation of a **weak entity** identified by `(category_id, label_no)`.

### Exercise 6. Transaction Analysis

Two people concurrently add new lines to order 1001 and both compute `MAX(line_no) + 1`.

**Question:** What can happen even though the table already has a composite primary key? How should it be handled?

**Suggested answer:** Both transactions may pick the same line number; one gets rejected for duplicate PK. The PK protects the data, but the application needs **coordinated numbering** or **controlled retries** after conflicts.

## 19. Key Takeaways

- **Weak entity mapping:** the weak table holds the owner key and partial key; the primary key is typically **the two-part combination**, and an FK points to the owner. A surrogate ID can be used if business uniqueness and owner-dependency constraints are kept.
- **1–N self-referencing mapping:** a table has an FK pointing to **itself**; `JOIN` aliases express manager and subordinate roles. `NULL` in the FK can represent root nodes.
- **N–M self-referencing mapping:** a junction table has **two FKs to the same table**, distinguishing roles and direction; a composite PK prevents duplicate edges.
- **Identity, referencing, and acyclicity are three separate issues:** PK/FK protect direct rules, whereas longer cycles and cross-row conditions require extra mechanisms considering concurrent transactions.
- **Choose deletion policies, indexes, and query patterns from real business needs** to both preserve data integrity and support connectivity and data warehouse operations.

Mastering these two mappings helps translate ER diagrams into accurate SQL, build reliable hierarchies and data links, and recognize boundaries where standard SQL constraints alone do not suffice.
