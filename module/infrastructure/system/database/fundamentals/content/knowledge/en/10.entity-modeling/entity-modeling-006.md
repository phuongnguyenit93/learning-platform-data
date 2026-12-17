# Mandatory and Optional Participation on Each Side of a Relationship

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **mandatory participation** and **optional participation** in the Entity–Relationship (ER) model.
2. Determine both **minimum count** and **maximum count** on **each side** of a relationship, instead of only applying a generic "one-to-many" label.
3. Read `0..1`, `1..1`, `0..N`, `1..N` notations and Crow's Foot symbols on ER diagrams.
4. Translate modeled constraints into `NOT NULL`, `FOREIGN KEY`, `UNIQUE`, and junction tables where appropriate, while recognizing the limits of standard SQL constraints.
5. Analyze business examples, detect relationships designed too tightly or too loosely, and propose integrity enforcement strategies.

This lesson belongs to the **Entity Modeling** chapter of the `DATABASE_FUNDAMENTALS` module. Defining mandatory and optional participation supports deliberate relational and non-relational modeling, meaningful key and constraint placement, and avoids confusion when implementing with SQL and transactions.

## 1. Why Ask "Is Participation Mandatory?"

Suppose a store has two entities:

- **Customer** (`KHACH_HANG`).
- **Order** (`DON_HANG`).

We know a customer **can place many orders**, and each order **belongs to one customer**. Yet "one-to-many" still leaves two questions unanswered:

- Is a newly registered customer who **has never purchased** valid?
- Is creating an order **without a customer** allowed?

Under typical rules for this example, the answer is **yes** for the first question and **no** for the second:

| Question | Business Rule | Modeling Meaning |
| --- | --- | --- |
| How many **orders** must each **customer** have? | Possibly none yet; many later. | **0..N** orders per customer. |
| How many **customers** must each **order** link to? | Exactly one. | **1..1** customer per order. |

This relationship is **optional in the customer → order direction**, yet **mandatory in the order → customer direction**. There is no contradiction: these are **two independent constraints**.

```mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : "places"
```

Reading the diagram: each `DON_HANG` belongs to **exactly one** `KHACH_HANG`; each `KHACH_HANG` has **zero or many** `DON_HANG`.

> Golden rule: **Never ask "is this relationship mandatory or optional?" as though there is one shared answer. Ask separately for each side: at least how many instances on the other side must one instance on this side link to?**

## 2. Two Numbers on Each Side: Minimum and Maximum

Given two entity types `A` and `B`, for **each** entity `A`, ask:

1. **At least how many** entities `B` can it link to?
2. **At most how many** entities `B` can it link to?

We denote the range as **`min..max`**. Then ask the exact same two questions for **each entity `B`** in the opposite direction.

### 2.1. Minimum Value

- **`min = 0` — optional:** an entity is permitted to exist while **not yet linked** to any entity on the other side.
- **`min = 1` — mandatory:** every entity within the rule's scope must have **at least one valid link**.

In introductory ERDs, the minimum is usually `0` or `1`. A specialized domain rule might require a minimum of `2` or `3` links; in that case document it explicitly via rules or supporting notation rather than forcing everything into two "optional/mandatory" labels.

### 2.2. Maximum Value

- **`max = 1`:** an entity links to at most **one** entity on the other side.
- **`max = N` or `*`:** an entity links to **many** entities on the other side—not literally infinite, just unbounded at the basic modeling level.

Maximums can have specific business caps (e.g., at most 5 sub-accounts), though `N` in an ERD simply means **many**, without promising a specific numeric limit.

| Notation | Reading | Participation | Maximum Links |
| --- | --- | --- | --- |
| `0..1` | Zero or one. | Optional. | One. |
| `1..1` | Exactly one. | Mandatory. | One. |
| `0..N` | Zero or many. | Optional. | Many. |
| `1..N` | One or many. | Mandatory. | Many. |

**Do not confuse optionality/mandatory participation with maximum cardinality.** Two relationships both categorized broadly as `1:N` can differ completely at their **0** vs. **1** ends.

## 3. Reading Both Ends on a Crow's Foot Diagram

*Crow's Foot* notation expresses minimum and maximum counts using symbols placed **right next to each end of the relationship line**:

| Symbol at One End | Meaning | Phrasing |
| --- | --- | --- |
| `o|` | `0..1` | Optional, at most one. |
| `||` | `1..1` | Mandatory, exactly one. |
| `o{` or mirrored `}o` | `0..N` | Optional, many. |
| `|{` or mirrored `}|` | `1..N` | Mandatory, one or many. |

In the table, `o` is a circle indicating minimum **0**; `|` is a bar indicating **1**; the "crow's foot" indicates **many**. Visual glyphs may vary slightly across diagramming tools; always check the tool's legend.

**Endpoint reading rule:** The symbol **near entity `B`** states **how many `B`s one `A` links to**; the symbol near `A` states **how many `A`s one `B` links to**.

Example:

```mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : "places"
    NGUOI ||--o| HO_CHIEU_HIEN_HANH : "holds"
```

Reading each side:

- `KHACH_HANG ||--o{ DON_HANG`: each customer has **0..N orders**; each order has **1..1 customer**.
- `NGUOI ||--o| HO_CHIEU_HIEN_HANH`: each person holds **0..1 current passport**, and each passport in the model has **1..1 owner**. This is an **illustrative business assumption**, not a legal statement true in all countries or for historical passports.

### 3.1. Why Do People Often Misread It?

Beginners often look at the crow's foot near `DON_HANG` and conclude "an order has many customers." In fact, that symbol tells you **how many orders one customer has**, not **how many customers one order has**.

Reading trick: start at one box, say **"each [current box] has ... [other box]"**, and read the symbol **near the other box**. Then walk backward and repeat.

## 4. Optionality Is a Business Rule, Not Current Row Counts

A customers table has 1,000 customers, and right now all 1,000 have orders. That **does not prove** customer participation in orders is mandatory. Tomorrow, a newly signed-up customer might have zero orders.

Conversely, a `1..N` rule might not be reflected accurately in legacy sample data due to historical inconsistencies; the designer's job is to detect and prevent invalid states.

Ask about **allowed states across the entity's entire lifecycle**:

1. Can an entity be created **before** being linked?
2. Is it allowed to **temporarily lack** a link while in draft/pending status?
3. Is **removing the last remaining link** allowed?
4. When the entity on the other side is deleted or deactivated, does the link remain valid?
5. Does the rule apply to **every record** or only records in a specific status such as `da_kich_hoat` (activated)?

For instance, "a class must have at least one learner" might hold only once the class has **started**. An open-enrollment class with zero learners yet is still valid. Ignoring lifecycle makes a blanket `1..N` rule for **all classes** overly strict and blocks class creation.

## 5. One-to-Many: Mandatory on the Child, Optional on the Parent

This is the most common pattern when translating an ERD to a relational database.

**Rules:**

- Each **order** must belong to exactly **one customer**: `1..1`.
- A **customer** may have **zero or many orders**: `0..N`.

In PostgreSQL:

```sql
CREATE TABLE khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_khach VARCHAR(30) NOT NULL UNIQUE,
    ten TEXT NOT NULL
);

CREATE TABLE don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    ngay_dat DATE NOT NULL DEFAULT CURRENT_DATE,
    tong_tien NUMERIC(14, 2) NOT NULL CHECK (tong_tien >= 0),
    CONSTRAINT fk_don_hang_khach
        FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang(id)
        ON DELETE RESTRICT
);
```

Explaining each constraint:

- `FOREIGN KEY` guarantees `don_hang.khach_hang_id` **matches an existing customer**.
- `NOT NULL` guarantees **every order specifies a customer**, never left empty.
- No `UNIQUE` on `don_hang.khach_hang_id`, because **one customer can have many orders**.
- Nothing forces a customer to appear in `don_hang`; thus customer → order is **optional**.
- `ON DELETE RESTRICT` forbids deleting a customer who still has orders, protecting referential history per this example's choice.

Testing creating a customer with no orders:

```sql
INSERT INTO khach_hang (ma_khach, ten)
VALUES ('KH-01', 'Nguyễn An');

-- Customer KH-01 exists even with no rows in don_hang: valid.
SELECT k.ma_khach, COUNT(d.id) AS so_don
FROM khach_hang AS k
LEFT JOIN don_hang AS d ON d.khach_hang_id = k.id
WHERE k.ma_khach = 'KH-01'
GROUP BY k.id, k.ma_khach;
-- so_don = 0
```

Testing creating an order with a customer:

```sql
INSERT INTO don_hang (khach_hang_id, tong_tien)
SELECT id, 250000.00
FROM khach_hang
WHERE ma_khach = 'KH-01';
```

If `ma_khach` does not exist, `INSERT ... SELECT` inserts **0 rows** rather than raising a foreign key error; the application must check affected row counts when order creation must be guaranteed. With `INSERT ... VALUES (999999, ...)` when no customer `id=999999` exists, the FK rejects the row.

### 5.1. What If the Order's Link to Customer Is Optional?

Some systems allow counter walk-in orders with an **unidentified customer**, giving a rule of `0..1` customer per order:

```sql
-- Illustrates an optional FK column design; not an ALTER for the table above.
khach_hang_id BIGINT NULL REFERENCES khach_hang(id)
```

`NULL` represents "no link" in data semantics; **any non-`NULL` value must still reference an existing customer**. Optionality does not permit storing an arbitrary nonexistent ID.

## 6. One-to-One: Checking Optionality on Both Sides

Suppose a system tracks **people** and **currently valid passports** under a simplified rule:

- Each person can have **0 or 1** current passport.
- Each current passport must belong to **exactly 1** person.

Thus it is `0..1` from person → passport, and `1..1` from passport → person.

```mermaid
erDiagram
    NGUOI ||--o| HO_CHIEU_HIEN_HANH : "holds"
```

Implementation in PostgreSQL:

```sql
CREATE TABLE nguoi (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE ho_chieu_hien_hanh (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nguoi_id BIGINT NOT NULL UNIQUE,
    so_ho_chieu VARCHAR(30) NOT NULL UNIQUE,
    ngay_het_han DATE NOT NULL,
    FOREIGN KEY (nguoi_id)
        REFERENCES nguoi(id)
        ON DELETE RESTRICT
);
```

Here:

- `ho_chieu_hien_hanh.nguoi_id NOT NULL` + FK: every passport **must belong to an existing person**.
- `UNIQUE (nguoi_id)`: one person **cannot be assigned two current passports** in the table.
- No constraint forces every person **to have** a passport; people without passports remain valid.

### 6.1. Both Sides Optional (`0..1` ↔ `0..1`)

For instance, business rules allow two independent profile types, each existing before pairing, each matching at most one record on the other side. Here both sides **can remain unlinked**.

Multiple implementations exist: a junction table with two `NOT NULL UNIQUE` foreign keys, or a `NULL UNIQUE` FK column on one side, depending on lifecycle and linking needs. With a junction table, each **link row** still needs two valid foreign keys; that does not turn the two profile types into mandatory participants.

### 6.2. Both Sides Mandatory (`1..1` ↔ `1..1`)

If **every `A` must have exactly one `B`** and **every `B` must have exactly one `A`**, placing `NOT NULL UNIQUE REFERENCES` on `B` **only enforces that B has A and A has at most one B**; it **does not enforce that A has B**.

Options to consider:

- If both entities are always created and deleted together, share one lifecycle, and have no reason to split, **merging into one table** may be simpler.
- If they must stay separate, design mechanisms guaranteeing existence in **both directions**, potentially including appropriate constraints, transactions, atomic pair-creation workflows, and extra integrity checks. A standard one-way FK does not solve this requirement alone.
- If a **draft** status exists, enforce full pairing only upon transitioning to **active**, rather than on the first row insert.

Avoid designing circular foreign keys just to make "both sides mandatory" without working through creation order, deletion handling, and deferred constraint checking.

## 7. One-to-Many: Requiring the Parent to Have at Least One Child

Switch the example to:

- Every **member** must belong to exactly one **group**: `1..1`.
- Every **active group** must have at least one **member**: `1..N`.

In ER terms for active groups:

```mermaid
erDiagram
    NHOM ||--|{ THANH_VIEN : "includes"
```

Subtle point: `THANH_VIEN.nhom_id NOT NULL REFERENCES NHOM(id)` only enforces that **a member has a group**. It **does not enforce that a group has members**.

```sql
CREATE TABLE nhom (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'nhap'
        CHECK (trang_thai IN ('nhap', 'hoat_dong'))
);

CREATE TABLE thanh_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nhom_id BIGINT NOT NULL REFERENCES nhom(id) ON DELETE RESTRICT,
    ten TEXT NOT NULL
);
```

With this schema, the following statement **is valid**:

```sql
INSERT INTO nhom (ten, trang_thai)
VALUES ('Project Group A', 'hoat_dong');
-- At this moment the group can still have 0 members.
```

`NOT NULL`, `FOREIGN KEY`, and `CHECK` **cannot enforce** the rule "an active group must have at least one member." That rule requires checking **the existence of child rows**.

### 7.1. Multi-Row Integrity Rules Must Be Designed Explicitly

Approaches depend on scale and DBMS:

1. Allow creating a group in **`nhap` (draft)** status while it has no members yet.
2. When **activating the group**, check inside a transaction that it has at least one member; if not, reject the state transition.
3. When **deleting or moving the last member** out of an active group, block the operation or transition the group to an appropriate status.
4. Design locking and concurrency so competing transactions cannot both pass individual `SELECT` checks; locking, isolation levels, or triggers/constraint triggers may be needed depending on DBMS.

A query to detect active groups with zero members:

```sql
SELECT n.id, n.ten
FROM nhom AS n
WHERE n.trang_thai = 'hoat_dong'
  AND NOT EXISTS (
      SELECT 1
      FROM thanh_vien AS tv
      WHERE tv.nhom_id = n.id
  );
```

This is a **violation-detection query**, not an automatic constraint. Running it only at group activation without guarding member deletion/reassignment **still leaves room for violations later**.

> **Limitation to remember:** A standard `FOREIGN KEY` checks from **the referencing record** to **the referenced record**. It does not automatically require every referenced record to have at least one referencing record.

## 8. Many-to-Many: Optional and Mandatory Are Still Two Separate Questions

Example:

- A **student** may have **no course registrations yet**, or register for many courses: `0..N`.
- A **course** may have **no students yet**, or be taken by many students: `0..N`.

Conceptually, this is many-to-many **optional on both sides**.

```mermaid
erDiagram
    SINH_VIEN }o--o{ HOC_PHAN : "enrolls_in"
```

In relational design, we usually convert many-to-many links into a **junction table / associative entity**:

```sql
CREATE TABLE sinh_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE hoc_phan (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE dang_ky (
    sinh_vien_id BIGINT NOT NULL REFERENCES sinh_vien(id),
    hoc_phan_id BIGINT NOT NULL REFERENCES hoc_phan(id),
    ngay_dang_ky DATE NOT NULL DEFAULT CURRENT_DATE,
    PRIMARY KEY (sinh_vien_id, hoc_phan_id)
);
```

Every `dang_ky` row must point to **one real student** and **one real course**, because both FK columns are `NOT NULL`. However:

- A student with **zero `dang_ky` rows** is still valid.
- A course with **zero `dang_ky` rows** is still valid.
- `PRIMARY KEY (sinh_vien_id, hoc_phan_id)` only ensures **each pair appears at most once**, per this example's business assumption.

If students can retake the same course across multiple terms, the primary key must include term/attempt or an appropriate registration identifier. If a course may open only when at least one student enrolls, operational rules beyond the two FKs are needed as in Section 7.

### 8.1. Many-to-Many with Minimum One on One or Both Sides

Consider possible rules:

| Student → Course | Course → Student | Meaning |
| --- | --- | --- |
| `0..N` | `0..N` | Both sides may exist unlinked. |
| `1..N` | `0..N` | Every student in scope must take at least one course; a course may have nobody yet. |
| `0..N` | `1..N` | A student may not be enrolled yet; every course in scope must have at least one student. |
| `1..N` | `1..N` | Every entity on both sides requires at least one link. |

Having two `NOT NULL` FKs on the junction table **does not turn** both sides into `1..N`. It only ensures that **an existing link row** cannot point to a missing student or course.

## 9. The Boundary Between ER Models and SQL Constraints

A relationship on an ERD is a **business statement**. The database must choose structures and constraints to uphold that statement. Not every condition on an ERD translates into a single simple SQL constraint.

| Business Requirement | Common Implementation | Conditions / Limitations |
| --- | --- | --- |
| Each order must belong to an existing customer. | `don_hang.khach_hang_id NOT NULL REFERENCES khach_hang(id)`. | Prevents missing and nonexistent references. |
| Each order may have no customer. | Nullable FK. | Non-`NULL` values must still match a real customer. |
| Each person has at most one current passport. | `ho_chieu.nguoi_id UNIQUE`. | "Current" rule must be modeled accurately; `NULL` semantics vary by DBMS. |
| Each passport must belong to one person. | `ho_chieu.nguoi_id NOT NULL REFERENCES nguoi(id)`. | Distinct from forcing every person to have a passport. |
| Each active group has at least one member. | `EXISTS` checks with suitable transactions/triggers. | FK from member to group is **not sufficient**. |
| Each learner registers at most once per course. | `PRIMARY KEY`/`UNIQUE` on key pair in junction table. | Must evaluate retakes across terms. |
| Each student must take at least one course. | Multi-row rule, possibly status- or cutoff-dependent. | Not enforced by FKs from the registration table. |

### 9.1. `NOT NULL` Does Not Always Mean "Mandatory Participation" for the Whole Relationship

A `NOT NULL` on `khach_hang_id` expresses that **every order row must have a customer key value**. Yet "every customer must have an order" is a condition **on the set of related order rows**, which cannot be inferred from that `NOT NULL`.

In a junction table, `NOT NULL` FK columns mean **one link row has both endpoints populated**, not that every entity in each parent table must appear in the junction table.

### 9.2. `UNIQUE` Controls Maximum, Not Minimum

`UNIQUE (nguoi_id)` in the passport table guarantees a person has **at most one** current passport; it does not guarantee every person has **at least one**. Conversely, dropping `UNIQUE` lets a person have multiple passport rows unless another rule restricts it.

In PostgreSQL, a `UNIQUE` column allows `NULL` by default; therefore, for mandatory participation in passport → person, `NOT NULL` is still required. Other DBMSs have their own rules regarding `NULL` and `UNIQUE`.

### 9.3. `ON DELETE` Reflects Link Lifecycle

When a child table references a parent table:

- `ON DELETE RESTRICT` or `NO ACTION` typically **prevents deleting a parent** while valid child references exist, with check-timing differences depending on DBMS.
- `ON DELETE CASCADE` deletes matching child rows when the parent is deleted; appropriate only if cascading deletion matches business semantics.
- `ON DELETE SET NULL` detaches the link by setting the FK to `NULL`; this **is incompatible with a `NOT NULL` FK** whenever child rows must be updated.

`SET NULL` implies **the child record can continue living without a link**; if the model states a child must always have a parent, `SET NULL` and `NOT NULL` contradict each other semantically.

Soft deletion, such as setting `deleted_at`, **does not delete the record**. The parent row still exists so FKs remain satisfied, even though the business treats it as "inactive." Always clarify whether participation rules refer to **physical existence** or **active status**.

## 10. Four Steps to Analyze a Relationship Before Drawing an ERD

Apply this method to any pair of entities `A` and `B`:

### Step 1: Write One Sentence for Each Direction

For example:

1. "A **customer** can have **how many orders**?"
2. "An **order** can belong to **how many customers**?"

Never use a vague phrase like "customer and order are one-to-many" while skipping the reverse direction.

### Step 2: Determine Minimum Count

Ask "is **0** allowed?" If yes, it is **optional**; if no, the minimum is usually **1**. Check newly created, unactivated, cancelled, and historical states.

### Step 3: Determine Maximum Count

Ask "are **2** or more allowed?" If no, the maximum is **1**; if yes, usually write **N**. If there is a specific numeric cap per business contract, document it explicitly rather than assuming crow's foot symbols can express exact numbers.

### Step 4: Cross-Check Storage and Constraints

Clarify:

- Will the relationship use an **FK in the child table** or a **junction table**?
- Is the FK column nullable? Does it have `UNIQUE`?
- Does the FK only enforce **child has parent**, or do we also need to verify **parent has child**?
- Which `INSERT`, `UPDATE`, `DELETE`, and business-status mutations could violate bounds?
- Are transactions, multi-row checks, triggers, or activation workflows needed?

## 11. Case Study: Project Management

A task-management platform has three entities:

- `DU_AN` (Project): a project can be created before having tasks.
- `CONG_VIEC` (Task): every task always belongs to one project, and may be unassigned initially.
- `NHAN_VIEN` (Employee): an employee may not be assigned any tasks yet; one employee can be assigned many tasks.

### 11.1. ER Model

```mermaid
erDiagram
    DU_AN ||--o{ CONG_VIEC : "has"
    NHAN_VIEN o|--o{ CONG_VIEC : "assigned_to"
```

Read as **four sentences**:

1. Each **project** has `0..N` **tasks**.
2. Each **task** belongs to `1..1` **project**.
3. Each **employee** is assigned `0..N` **tasks**.
4. Each **task** is assigned to `0..1` **employee**.

These are two `1:N` relationships by maximum count, yet they differ in **mandatory vs. optional participation from task → the other side**.

### 11.2. Translating into Table Structure

```sql
-- PostgreSQL: standalone example
CREATE TABLE du_an (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE nhan_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE cong_viec (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    du_an_id BIGINT NOT NULL
        REFERENCES du_an(id) ON DELETE RESTRICT,
    nguoi_phu_trach_id BIGINT
        REFERENCES nhan_vien(id) ON DELETE SET NULL,
    ten TEXT NOT NULL
);
```

- `du_an_id NOT NULL`: a task cannot lack a project.
- `nguoi_phu_trach_id` **allows `NULL`**: an unassigned task is valid.
- No `UNIQUE` on `du_an_id` or `nguoi_phu_trach_id`: a project or employee can link to many tasks.
- Both projects and employees can be created before having tasks, so project → task and employee → task are both **optional**.
- `ON DELETE SET NULL` for the assignee matches the requirement that tasks continue existing if an employee is deleted from the table. For projects, `RESTRICT` prevents deletion while tasks remain.

### 11.3. Thought-Testing with Operations

| Operation | Valid Under Design? | Why? |
| --- | --- | --- |
| Create a project with no tasks yet. | Yes. | Projects have `0..N` tasks. |
| Create a task with `du_an_id = NULL`. | No. | Violates `NOT NULL`. |
| Create a task pointing to a nonexistent project. | No. | Violates `FOREIGN KEY`. |
| Create a task with `nguoi_phu_trach_id = NULL`. | Yes. | Optional assignee link. |
| Assign ten tasks to the same employee. | Yes. | No `UNIQUE` restricting the assignee side. |
| Delete an employee who currently has tasks. | Possible. | Under `SET NULL`, tasks are kept and unlinked if no other constraint blocks deletion. |
| Delete a project that still has tasks. | No. | `ON DELETE RESTRICT` prevents losing the referenced target. |

**Assumption to document clearly:** If a task can have **multiple employees working on it together**, the `0..1` assignee-per-task model is already wrong. You would need a many-to-many relationship and a dedicated assignment table.

## 12. Common Modeling Mistakes

**Mistake 1 — Assuming `1:N` automatically means "the one side must have the many side."**  
Incorrect. `1:N` only describes maximum counts. A customer with `0..N` orders and an active group with `1..N` members are two different constraints.

**Mistake 2 — Reading endpoint symbols backwards.**  
A crow's foot near the orders table describes the number of orders per **customer**, not the number of customers per order.

**Mistake 3 — Leaving an FK nullable when the model says child must have parent.**  
A single-column `FOREIGN KEY` normally accepts `NULL`. Mandatory child participation requires `NOT NULL` alongside the FK.

**Mistake 4 — Thinking `NOT NULL REFERENCES` guarantees the parent has at least one child.**  
That constraint only forces **each child to have a parent**; it does not stop creating a childless parent.

**Mistake 5 — Using `UNIQUE` to solve an "at least one" requirement.**  
`UNIQUE` enforces **at most one**, not **at least one**.

**Mistake 6 — Making both sides mandatory without considering creation lifecycle.**  
You must explain pair creation, draft states, validation timing, and how deleting/moving the last link works.

**Mistake 7 — Equating physically existing entities with active entities.**  
Standard FKs still match soft-deleted rows. Rules like "only link to active customers" need additional business checks.

**Mistake 8 — Looking at current data to decide minimum participation.**  
The fact that every existing group currently has at least one member does not prove new groups are forbidden from starting empty.

## 13. Self-Check Questions

**Question 1.** Each order has exactly one customer; a customer may exist without having placed an order. Determine `min..max` in both directions.

*Suggested Answer:* Customer → order: `0..N`; order → customer: `1..1`.

**Question 2.** What does `HO_CHIEU.nguoi_id BIGINT NOT NULL UNIQUE REFERENCES NGUOI(id)` enforce? Does it ensure everyone has a passport?

*Suggested Answer:* Every passport must point to an existing person; each person has at most one passport in the table. It does not ensure everyone has a passport.

**Question 3.** A class in draft status may have 0 learners, yet once started it must have at least 1. Should you draw a blanket `1..N` constraint for all classes or specify by status?

*Suggested Answer:* Specify scope/lifecycle: draft classes can be `0..N`; started classes require `1..N`, or design state-transition rules and maintain corresponding constraints.

**Question 4.** Is `DANG_KY(sinh_vien_id NOT NULL REFERENCES ..., hoc_phan_id NOT NULL REFERENCES ...)` enough to ensure every student takes at least one course?

*Suggested Answer:* No. Each **registration row** must have valid student/course references; a student can still be absent from `DANG_KY`.

**Question 5.** When a task is allowed to have no assignee, should you use `nguoi_phu_trach_id BIGINT NULL REFERENCES nhan_vien(id)` or `NOT NULL`?

*Suggested Answer:* Use a nullable column (`NULL`) to represent `0..1` assignee, given that business rule.

**Question 6.** If an employee may lead at most one task at a time, what change might be needed?

*Suggested Answer:* An appropriate uniqueness constraint on the assignee **within the scope of active tasks**. Not necessarily a plain `UNIQUE` if the system retains assignment history; a conditional unique index or different history model may be needed.

**Question 7.** Why might a trigger checking that a group has members immediately on `INSERT nhom` make creating a new group together with its members difficult?

*Suggested Answer:* Immediately after inserting the group, its members have not been inserted yet. You may need a draft status, an atomic creation workflow, or an appropriate check timing—while also guarding against deleting the last member.

## Summary

**Mandatory vs. optional participation is a property of each direction in a relationship**, expressed via **minimum cardinality**: `0` means optional; `1` means mandatory. **Maximum cardinality** (`1` or `N`) is an independent dimension. Therefore, determine `min..max` separately for **each side**, rather than merely labeling a relationship one-to-one, one-to-many, or many-to-many.

When translating an ERD to a database, `NOT NULL` combined with `FOREIGN KEY` usually enforces that **every child row has a parent row**; `UNIQUE` can enforce an **at-most-one** cap; junction tables represent many-to-many. Conversely, requiring **every parent row to have at least one child row** normally needs multi-row checks or additional business workflows. That is the bridge linking entity modeling, integrity constraints, SQL, and consistent data operations.
