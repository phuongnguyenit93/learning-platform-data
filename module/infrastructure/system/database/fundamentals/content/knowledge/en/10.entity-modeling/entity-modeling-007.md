# Weak Entities and Dependence on Owner Entities

In a sales system, each **order** has its own identifier, such as `order_id = 1001`. Yet an **order line** inside the order may only be numbered `line_no = 1`, `2`, `3`. Line 1 of order 1001 and line 1 of order 1002 are two distinct records. Looking only at `line_no`, we cannot tell which line is meant; we must know **which order the line belongs to**.

This is the classic case of a **weak entity** in the **Entity–Relationship (ER)** model. A weak entity lacks a complete identifying key from its own attributes alone under the conceptual model under consideration. It is identified using the key of an **owner entity** combined with its own **partial key**.

This lesson belongs to the **Entity Modeling** chapter in the **DATABASE_FUNDAMENTALS** module. Learners will connect ER modeling to relational tables, primary and foreign keys, integrity constraints, normalization, and SQL transactions when implementing weak entities.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **strong entities**, **weak entities**, **owner entities**, and **identifying relationships**.
2. Explain why a **partial key** is not globally unique across the entire entity set.
3. Read and draw ER models depicting identification dependency and total participation of weak entities.
4. Translate an ER model containing weak entities into SQL tables with **composite primary keys** and appropriate **foreign keys**.
5. Choose deletion, update, key-generation, and concurrency strategies according to business rules.
6. Avoid confusing **weak entities**, ordinary tables with foreign keys, and many-to-many junction tables.

## 2. Foundational Concepts

### 2.1. Strong Entities and Owner Entities

A **strong entity** is an entity type that can be identified by a key of its own without borrowing another entity's key into its identifying key. For example, in a sales model:

- `ORDER` has key `order_id`, such as `1001`.
- `PRODUCT` has key `product_id`, such as `501`.

When an entity supplies a key component to identify a weak entity, it is the **owner entity** in that relationship. An owner entity does not have to be a strong entity in every complex model; a weak entity can itself own an even deeper weak entity.

### 2.2. Weak Entities

A **weak entity** has an **identification dependency** on an owner entity: the attribute set identifying it becomes unique only when combined with the owner's key.

For example, an order with its lines:

| order_id | line_no | product_id | quantity |
|---:|---:|---:|---:|
| 1001 | 1 | 501 | 2 |
| 1001 | 2 | 502 | 1 |
| 1002 | 1 | 503 | 3 |

In this table, `line_no = 1` appears twice. Only the pair `(order_id, line_no)` distinguishes each line.

Under the rule "each order has many lines, and line numbers do not repeat **within the same order**":

- `ORDER` is the **owner entity**.
- `ORDER_LINE` is the **weak entity**.
- `line_no` is the **partial key** of `ORDER_LINE`.
- `(order_id, line_no)` is the **full identifying key** of the order line.

### 2.3. A Partial Key Is Not an Independent Primary Key

A **partial key (discriminator)** is an attribute or group of attributes that distinguishes weak entities **belonging to the same owner**. It does not need to be unique system-wide.

In the example, `line_no` can repeat across orders. Only the combination `(order_id, line_no)` must be unique.

A partial key can consist of **multiple attributes**, such as `(section_code, seat_no)` in a seating chart dependent on a theater. In that case, the full identifying key includes **the owner's key plus all attributes of the partial key**.

### 2.4. Identifying Relationships and Total Participation

An **identifying relationship** connects a weak entity to the owner it needs for identification. In classic ER modeling:

- Each weak entity instance must have **a corresponding owner entity**.
- Participation of the weak entity in the identifying relationship is **total participation**: no order line exists without belonging to an order.
- An owner entity can typically own **many** weak entities, and depending on business rules may also have **zero** weak entities at a given point in time.

The term "total" refers to **the weak entity side**. It **does not automatically mean** every order must have at least one order line.

## 3. Recognizing Weak Entities on an ER Diagram

In **Chen** notation, a weak entity is typically drawn as a **double rectangle**, an identifying relationship as a **double diamond**, and a partial key with a **dashed underline**. Double lines connecting the weak entity to the identifying relationship denote total participation.

When using **Crow's Foot** or other ERD tools, shapes and line styles may differ from Chen. What must be preserved is **meaning**: which relationship supplies identifying components, which attributes compose the key, and which side participates mandatorily.

The illustrative relational diagram below uses Mermaid:

```mermaid
erDiagram
    ORDER ||--o{ ORDER_LINE : "identifies and owns"
    PRODUCT ||--o{ ORDER_LINE : "referenced by"
    ORDER {
        bigint order_id PK
        date ordered_on
        varchar status
    }
    ORDER_LINE {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
    PRODUCT {
        bigint product_id PK
        varchar product_name
    }
```

This diagram expresses:

- **Each order line belongs to exactly one order**.
- **An order can have zero to many order lines** while in draft stage.
- `order_id` in `ORDER_LINE` is both part of the **primary key** and a **foreign key** to `ORDER`.
- `PRODUCT` is referenced to indicate the product on the line; it **does not participate in the line's identifying key** in this design.

Mermaid ERDs do not support full Chen weak-entity notation. Therefore, read **the composite key**, **ownership constraints**, and the label "identifies and owns" together to grasp the conceptual model.

### Illustration with Two Orders

```text
ORDER 1001
 ├── ORDER_LINE (1001, 1) -> product 501
 └── ORDER_LINE (1001, 2) -> product 502

ORDER 1002
 └── ORDER_LINE (1002, 1) -> product 503
```

Line number `1` appears under both orders, yet the two lines remain distinct via `order_id`.

## 4. Identification Dependency vs. Existence Dependency

These two ideas are closely related yet must be distinguished.

**Identification dependency** means an instance is identified through the key of another entity. For example, the label "line 2" only makes full sense when you know **which order**.

**Existence dependency** means in business terms, an instance cannot exist independently of its owner. For example, an order line cannot exist if its containing order is no longer valid in the storage model.

In a typical weak-entity model, both appear together. However:

- An entity can be **existence-dependent** while still having **its own identifier**. For instance, `INVOICE` has a system-wide unique `invoice_id` while mandatorily referencing `CUSTOMER`; that alone does not make `INVOICE` a weak entity in the identification sense.
- A **mandatory** relationship or a `NOT NULL` foreign key **does not automatically** turn a child table into a weak entity.
- **`ON DELETE CASCADE`** expresses a SQL deletion policy; having cascade alone **does not prove** an entity is weak.

Therefore, to identify weak entities, ask together: **what is this record, what identifies it, and what does its relationship with the owner mean?**

## 5. Translating Weak Entities from ER to the Relational Model

Typical mapping steps for a weak entity with **one owner**:

1. Create a table for the owner entity with its own primary key.
2. Create a table for the weak entity containing its attributes.
3. Copy **the owner's primary key columns** into the weak table as a **foreign key**.
4. Combine the owner's key with the **partial key** to form a **composite primary key** on the weak table.
5. Make identifying components **non-NULL**; consider deletion/update policies matching the business lifecycle.

| Element in the ER Model | Element in SQL Implementation |
|---|---|
| Owner `ORDER` with `order_id` | `orders(order_id PRIMARY KEY)` |
| Weak entity `ORDER_LINE` | Table `order_lines` |
| Identifying relationship | `order_lines.order_id` references `orders.order_id` |
| Partial key `line_no` | Column `order_lines.line_no` |
| Full key of weak entity | `PRIMARY KEY (order_id, line_no)` |
| Mandatory participation of order line | `order_id` is in the PK so it cannot be `NULL`; FK must be valid |
| Handling owner deletion | Choose `CASCADE`, `RESTRICT`, or another lifecycle policy per business rules |

**If the owner's primary key is already composite**, all of those key components usually must also participate in the weak entity's full identifying key. Do not drop a component merely because its name looks redundant.

## 6. SQL Practice: Orders and Order Lines

The following examples use **PostgreSQL**. To run sequentially, start in a practice database with no existing tables named `orders`, `products`, and `order_lines`. Syntax and error messages may differ in MySQL, SQL Server, SQLite, or Oracle.

### Step 1: Create Owner Table, Product Catalog, and Weak Table

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'DRAFT',
    CONSTRAINT orders_status_allowed
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELLED'))
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,

    CONSTRAINT order_lines_pk
        PRIMARY KEY (order_id, line_no),

    CONSTRAINT order_lines_order_fk
        FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
        ON DELETE CASCADE,

    CONSTRAINT order_lines_product_fk
        FOREIGN KEY (product_id)
        REFERENCES products(product_id)
        ON DELETE RESTRICT,

    CONSTRAINT order_lines_line_no_positive
        CHECK (line_no > 0),

    CONSTRAINT order_lines_quantity_positive
        CHECK (quantity > 0),

    CONSTRAINT order_lines_price_nonnegative
        CHECK (unit_price >= 0)
);
```

Here, `order_lines` **has no single-column primary key**. The pair `(order_id, line_no)` is the full identifier.

Constraints serve distinct roles:

| Constraint | Guarantees |
|---|---|
| `PRIMARY KEY (order_id, line_no)` | Within the same order, no two lines share a line number; components cannot be `NULL` |
| `FOREIGN KEY (order_id)` | Lines only reference real orders |
| `ON DELETE CASCADE` on order FK | Physically deleting an order physically deletes its lines in this example |
| `FOREIGN KEY (product_id)` | Referenced product must exist in the catalog |
| `ON DELETE RESTRICT` on product FK | Prevents deleting a product currently referenced by order lines |
| `CHECK` constraints | Line number and quantity are positive; unit price is non-negative |

**Note:** `unit_price` in `order_lines` is the **unit price when the line was created**, which may differ from the product's current price. Storing unit price on the line to preserve transaction details is an intentional business choice.

### Step 2: Insert Data in Dependency Order

```sql
INSERT INTO orders (order_id, ordered_on, status)
VALUES
    (1001, DATE '2026-12-01', 'DRAFT'),
    (1002, DATE '2026-12-02', 'DRAFT');

INSERT INTO products (product_id, product_name)
VALUES
    (501, 'Keyboard'),
    (502, 'Mouse'),
    (503, 'Monitor');

INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (1001, 1, 501, 2, 450000),
    (1001, 2, 502, 1, 200000),
    (1002, 1, 503, 1, 2500000);
```

Both `(1001, 1)` and `(1002, 1)` are valid because they belong to **two different owners**. With only `line_no` and no `order_id`, you cannot specify which line to update.

### Step 3: Query a Weak Entity Using Its Full Key

```sql
SELECT
    order_id, line_no, product_id, quantity, unit_price
FROM order_lines
WHERE order_id = 1001
  AND line_no = 1;
```

Result is exactly one row:

| order_id | line_no | product_id | quantity | unit_price |
|---:|---:|---:|---:|---:|
| 1001 | 1 | 501 | 2 | 450000.00 |

Meanwhile:

```sql
SELECT order_id, line_no, product_id
FROM order_lines
WHERE line_no = 1
ORDER BY order_id;
```

returns **two rows**, because `line_no` is only a partial key.

### Step 4: Joining with Owner and Product Catalog

```sql
SELECT
    o.order_id,
    o.ordered_on,
    l.line_no,
    p.product_name,
    l.quantity,
    l.unit_price,
    l.quantity * l.unit_price AS line_total
FROM orders AS o
JOIN order_lines AS l
    ON l.order_id = o.order_id
JOIN products AS p
    ON p.product_id = l.product_id
WHERE o.order_id = 1001
ORDER BY l.line_no;
```

Result:

| order_id | line_no | product_name | quantity | unit_price | line_total |
|---:|---:|---|---:|---:|---:|
| 1001 | 1 | Keyboard | 2 | 450000.00 | 900000.00 |
| 1001 | 2 | Mouse | 1 | 200000.00 | 200000.00 |

The foreign key to `PRODUCT` serves **referential linking**; it is not a required part of the order line's identifying key. A line can be updated to a different product while remaining **line 1 of order 1001**, if business rules permit.

### Step 5: Testing a Duplicate Identifier Error

Run the following statement separately after loading the data:

```sql
-- Fails: line 1 of order 1001 already exists.
INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (1001, 1, 503, 1, 2500000);
```

The RDBMS rejects it due to `order_lines_pk`. Changing `product_id` does not make a **duplicate identifying pair** valid.

### Step 6: Testing a Missing Owner Entity Error

```sql
-- Fails: order 9999 does not exist.
INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (9999, 1, 501, 1, 450000);
```

The pair `(9999, 1)` does not collide with the primary key, yet it is still **invalid** because `order_id = 9999` does not exist in `orders`. That is the role of the **foreign key**, distinct from the uniqueness check of the primary key.

### Step 7: Demonstrating Lifecycle Dependency

With `ON DELETE CASCADE` in Step 1's schema, deleting an order deletes its lines. You can test inside a transaction and roll back:

```sql
BEGIN;

DELETE FROM orders
WHERE order_id = 1001;

-- No lines remain for order 1001 inside the current transaction.
SELECT order_id, line_no
FROM order_lines
WHERE order_id = 1001;

-- Restore both the order and the lines deleted above.
ROLLBACK;
```

After `ROLLBACK`, the sample data returns to its prior state. Do not default to `CASCADE` in production systems: for paid orders or audit records, the business usually requires **retaining history**, **logical cancellation**, or **forbidding physical deletion**.

The error-demonstrating statements in Steps 5 and 6 should be run **separately**. In PostgreSQL, if a statement errors inside an explicit transaction block, the transaction enters an aborted state and requires `ROLLBACK` before continuing.

## 7. Every Weak Entity Must Have an Owner, Yet Not Every Owner Must Have Children

This is a very common point of confusion when reading ER diagrams.

### Constraints on the Weak Entity Side

Because an order line requires an order to exist and be identified, every `order_lines` row must have a valid `order_id`:

```sql
order_id BIGINT NOT NULL
    REFERENCES orders(order_id)
```

In our practice table definition, `order_id` is part of `PRIMARY KEY`, so it already cannot be `NULL`. The `FOREIGN KEY` constraint ensures this value has a corresponding order.

**Result:** there cannot be an "orphan" order line while constraints are enforced normally.

### Constraints on the Owner Entity Side

A **draft** order may not have any lines yet. Therefore `ORDER ||--o{ ORDER_LINE` fits the example: each line belongs to one order, and each order has **0 to many** lines.

If a new rule states "only orders in `PAID` status must have at least one line," a `FOREIGN KEY` on the line table alone **is insufficient**. This rule requires checking **the existence of at least one child row** coordinated inside the order status-transition transaction, or another appropriate mechanism. A row-level `CHECK` on `orders` normally cannot directly count rows in another table.

### Distinguishing from One-to-One Relationships

A **detailed profile** can have its own `profile_id` primary key while mandatorily belonging to a user via `user_id NOT NULL`. One-to-one or one-to-many **does not decide** whether an entity is weak. What decides is **how identity is established in the conceptual model**.

## 8. Identifying Relationships Differ from Ordinary Referencing Relationships

Consider both relationships appearing in the sales model:

| Relationship | Key in Child Table | Meaning |
|---|---|---|
| `ORDER` — `ORDER_LINE` | `order_lines.order_id` is in **PK (order_id, line_no)** | **Identifying** relationship: owner key helps identify the line |
| `PRODUCT` — `ORDER_LINE` | `order_lines.product_id` is an FK **outside the PK** | **Referencing** relationship: line records which product is sold |

If you put `product_id` into the line's primary key such as `PRIMARY KEY (order_id, product_id)`, you have **changed the business rule**: an order can no longer have two distinct lines for the same product. That rule might fit another design, yet it is not an automatic consequence of an order line referencing a product.

A foreign key can be:

- Outside the primary key: ordinary referencing relationship.
- **Part of the primary key**: common when implementing identifying relationships.
- **The entire primary key**: seen in one-to-one extension entities, though you must examine the model to confirm whether it is truly an identifying relationship.

**Never infer entity type solely from the presence of a FOREIGN KEY.** Analyze identification semantics first, then design SQL.

## 9. Choosing Owner Deletion and Update Policies

Weak entities typically depend on their owner's lifecycle, yet **data deletion decisions** must be driven by retention and audit requirements.

| Mechanism | General Behavior | Appropriate When |
|---|---|---|
| `ON DELETE CASCADE` | Deleting the owner deletes referencing child rows | Child data is a component safe to discard with its owner, such as a draft cart |
| `ON DELETE RESTRICT` / `NO ACTION` | Prevents deleting the owner while child rows reference it, subject to DBMS rules and check timing | Child records must be protected against accidental cascading deletes |
| Soft delete | Marks cancelled/deleted status while preserving data | Transaction history, auditing, or recovery is needed |
| Separate archiving | Moves or retains historical copies per policy | Long-lived data under specific retention regulations |

Do not treat `ON DELETE CASCADE` as **mandatory** for every weak entity. It is a choice made when **translating a conceptual model into operational behavior**.

If an owner's key value changes, child tables referencing that key must also be handled properly, such as via an appropriate `ON UPDATE` policy or by keeping owner keys **stable**. In many models, owner IDs should rarely or never change.

## 10. Can a Surrogate Key Be Used for a Weak Entity?

Yes. In the **conceptual ER model**, `ORDER_LINE` is still considered a weak entity if its business identity means **"line N of order X."** In SQL implementation, a team may add a **surrogate identifier** like `order_line_id` to simplify referencing.

Alternative design example, using a different table name to avoid colliding with `order_lines` in the practice section:

```sql
CREATE TABLE order_lines_with_id (
    order_line_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),

    CONSTRAINT order_lines_with_id_business_key
        UNIQUE (order_id, line_no),

    CONSTRAINT order_lines_with_id_line_no_positive
        CHECK (line_no > 0)
);
```

In this design:

- `order_line_id` is a **single-column primary key** at the implementation level.
- `(order_id, line_no)` must still be **unique** per business rules.
- `order_id` must still reference an existing order.
- Dropping `UNIQUE (order_id, line_no)` would let two rows with different IDs both claim to be "line 1 of order 1001."

Both approaches are valid in different contexts:

| Criterion | Composite PK `(order_id, line_no)` | Surrogate PK `order_line_id` + `UNIQUE` |
|---|---|---|
| Expressing business identity directly | Explicit right in the PK | Business rule enforced by `UNIQUE` |
| Referencing a line from other tables | Usually requires two FK columns | Can use a single FK column |
| Changing line numbers | Affects references pointing to PK | ID is more stable; `UNIQUE` must still hold |
| Columns in key / index | Multiple components | Single-column PK plus a unique constraint |
| Dependence on the order | Shown directly in PK and FK | Preserved via FK, `NOT NULL`, `UNIQUE`, and lifecycle rules |

**Do not equate an auto-generated primary key with business independence of the entity.** Conceptual models and physical key choices can differ as long as required invariants remain enforced.

## 11. Multi-Level Weak Entities and Multiple Related Entities

### 11.1. Multi-Level Identification Dependency

Consider a theater management system:

- `BUILDING` is identified by `building_id`.
- `ROOM` is identified by `(building_id, room_no)`.
- `SEAT` is identified by `(building_id, room_no, seat_no)`.

`ROOM` is a weak entity relative to `BUILDING`; `SEAT` can be a weak entity relative to `ROOM`. A seat's identity inherits the room's identifying components.

```mermaid
erDiagram
    BUILDING ||--o{ ROOM : "owns room"
    ROOM ||--o{ SEAT : "owns seat"
    BUILDING {
        bigint building_id PK
    }
    ROOM {
        bigint building_id PK, FK
        int room_no PK
    }
    SEAT {
        bigint building_id PK, FK
        int room_no PK, FK
        int seat_no PK
    }
```

Illustrative SQL:

```sql
CREATE TABLE buildings (
    building_id BIGINT PRIMARY KEY
);

CREATE TABLE rooms (
    building_id BIGINT NOT NULL REFERENCES buildings(building_id),
    room_no INTEGER NOT NULL CHECK (room_no > 0),
    PRIMARY KEY (building_id, room_no)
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

The composite foreign key on `seats` guarantees a seat belongs to **a valid building–room pair**. Referencing `room_no` alone is insufficient because multiple buildings can each have a room 1.

### 11.2. Is a Many-to-Many Junction Table Always a Weak Entity?

For example, `ENROLLMENT(student_id, course_id, enrolled_on)` records a student enrolling in a course. The two foreign keys can form a **composite primary key** `(student_id, course_id)`.

However, this is first and foremost an **associative entity** or junction table representing a many-to-many relationship. Whether it is treated as a weak entity under an identifying relationship in the conceptual model depends on **notation, owner definition, and business meaning**. There is no universal rule that every table whose composite primary key consists of foreign keys is automatically a weak entity in every ER methodology.

If the business allows retaking the same course across multiple terms, `(student_id, course_id)` is no longer sufficient to identify rows; `term_id` or an enrollment ID may be needed. That proves **keys must be chosen from business rules**, not merely from how tables connect.

## 12. Normalization and Integrity Constraints Around Weak Entities

Separating `ORDER` and `ORDER_LINE` distinguishes data at two levels:

- Information **belonging to the order**: `ordered_on`, status, customer, shipping address at order time.
- Information **belonging to an order line**: `line_no`, product, quantity, line unit price.

If `ordered_on` and order status were repeated on **every line**, updating status would touch multiple rows and risk inconsistency if updated partially. Splitting tables reduces unnecessary duplication, aligning with **normalization** when functional dependencies support that design.

In the `order_lines` design from Section 6, under the chosen rules:

```text
(order_id, line_no) -> product_id, quantity, unit_price
order_id           -> ordered_on, status
product_id         -> product_name
```

These arrows denote **functional dependencies** in the model's semantics. They explain why `ordered_on` belongs in orders and `product_name` belongs in the product catalog. `unit_price` on the line can be a historical transaction price, so it does not necessarily depend on the product's current price.

**Foreign keys** validate existence of owner and product; **primary keys** enforce unique identification; **CHECK** validates per-row conditions like positive quantity. Each constraint has a clear role and should be applied in the right place.

### An Important Limitation of Table Constraints

If **order total** must equal `SUM(quantity * unit_price)` across all lines, that rule spans **multiple rows**. Do not assume a single-row `CHECK` on `orders` can automatically validate sums across a child table. You must design transactions, query-time computation, suitable triggers, or another mechanism ensuring totals and lines stay in sync.

## 13. Generating Partial Keys and Handling Concurrency

In practice, applications must generate `line_no` for new lines. A common idea is:

```sql
-- Illustrates a pattern prone to concurrency errors.
SELECT COALESCE(MAX(line_no), 0) + 1
FROM order_lines
WHERE order_id = 1001;
```

Then the application uses the returned number in `INSERT`. If **two transactions** read the max value before either writes, both can pick the same line number. One transaction will fail on `PRIMARY KEY (order_id, line_no)`; if the application does not handle the error, adding the line fails unexpectedly.

Common handling strategies:

1. **Accept conflicts and retry cleanly:** keep `PRIMARY KEY` as the final safeguard; when a contention duplicate error occurs, regenerate the line number according to a retry policy.
2. **Serialize numbering per order:** e.g., acquire an appropriate lock on the `orders` row within the same transaction before computing the next line number, requiring **all write paths** to follow the locking convention.
3. **Use a surrogate identifier:** if contiguous line numbers are unnecessary, generate `order_line_id` independently while maintaining display ordering/labels separately.

In PostgreSQL, a workflow can **lock the order row first**, then determine the next line number and insert the line inside the same transaction; correctness requires all writers to respect the locking protocol and suitable isolation levels.

**Do not treat display line order as a stable identifier if users can freely reorder lines.** Use a separate `position` column for display ordering alongside an immutable ID for identity, or explicitly define whether mutating `line_no` is permitted.

## 14. When Should You Choose a Weak Entity Model?

A weak entity is a good fit when:

- Identity is **local within an owner's scope**: line numbers in an order, room numbers in a building, seat numbers in a room.
- The data's lifecycle **is tied to a specific owner**.
- The partial key rarely changes, and referencing by **owner key + partial key** is clear.
- There is no strong business need to identify the entity **independently** of its owner across the whole system.

Consider a different model when:

- An object can **change owners** while still remaining **the same object**.
- Many external systems need to reference the entity using **a single globally stable code**.
- Identifying attributes borrowed from the owner change frequently, causing cascading foreign key updates.
- The business tracks the object across phases even after its original owner is deleted or replaced.

For example, a **physical asset** may transfer between warehouses. If identified by `(warehouse_id, local_asset_no)`, transferring warehouses changes its key. An independent `asset_id` makes more sense if the asset must retain identity across transfers, whereas bin locations inside a warehouse can remain modeled as warehouse-dependent data.

## 15. Misconceptions to Avoid

| Common Misconception | Correct Understanding |
|---|---|
| "Every table with a foreign key is a weak entity." | FKs express references; weak entities also have **identification dependency** on an owner. |
| "Weak entities have no key at all." | They have a **full key**, which includes the owner's key. |
| "A partial key must be unique across the whole table." | It only distinguishes weak entities **belonging to the same owner**, per chosen rules. |
| "Every owner entity must have at least one weak entity." | Total participation applies to **the weak entity side**; an owner can have 0 children if the business allows. |
| "Having `ON DELETE CASCADE` is enough to define a weak entity." | Cascade is just a deletion policy; keys, FKs, and identification semantics are what define it. |
| "Using a surrogate key eliminates owner dependency." | Business dependency may remain; keep FKs and local uniqueness constraints. |
| "Every FK on a child table must be inside the PK." | Only components involved in **identification** belong in the PK; FKs to a product catalog can stay outside the PK. |
| "Line numbers are always distinct across all orders." | `line_no` can repeat; only `(order_id, line_no)` is unique. |
| "`MAX(line_no) + 1` is always safe." | Concurrent reads and writes can collide; PK and conflict handling are needed. |
| "Deleting an owner must always cascade." | Evaluate history, auditing, and lifecycle before picking a deletion behavior. |

## 16. Self-Check Exercises

### Exercise 1. Identify Owner Entity and Partial Key

A company has multiple branches. Each branch numbers its service counters 1, 2, 3... Counter numbers are unique only **within a branch**. Table `BRANCH` has a company-wide unique `branch_id`.

**Task:** Identify the strong/owner entity, weak entity, partial key, and full key.

**Suggested Answer:** `BRANCH` is the owner; `COUNTER` is the weak entity if counters are identified per branch; `counter_no` is the partial key; the full key is `(branch_id, counter_no)`.

### Exercise 2. Valid Row or Key Collision?

Given `ORDER_LINE` with primary key `(order_id, line_no)` and existing data:

```text
(2001, 1)
(2001, 2)
(2002, 1)
```

State whether each pair below collides with the key:

- `(2001, 1)`
- `(2002, 2)`
- `(2003, 1)`

**Suggested Answer:** `(2001, 1)` collides; the other two **do not collide** with the PK. However, for inserting `(2003, 1)` to succeed, **order 2003 must exist** and other constraints must be satisfied.

### Exercise 3. Writing Primary and Foreign Keys

Design:

```text
HOTELS(hotel_id, hotel_name)
ROOMS(hotel_id, room_no, max_guests)
```

Each `room_no` is unique only within a hotel; `max_guests` must be greater than 0.

**One SQL Answer:**

```sql
CREATE TABLE hotels (
    hotel_id BIGINT PRIMARY KEY,
    hotel_name VARCHAR(100) NOT NULL
);

CREATE TABLE rooms (
    hotel_id BIGINT NOT NULL,
    room_no INTEGER NOT NULL,
    max_guests INTEGER NOT NULL CHECK (max_guests > 0),
    PRIMARY KEY (hotel_id, room_no),
    FOREIGN KEY (hotel_id) REFERENCES hotels(hotel_id)
);
```

Why not `PRIMARY KEY (room_no)`? Because two hotels can both have room 101.

### Exercise 4. Is It a Weak Entity?

Table `INVOICES(invoice_id PRIMARY KEY, customer_id NOT NULL REFERENCES customers, total)` has a system-wide unique `invoice_id`. Every invoice must belong to a customer.

**Question:** Based solely on these facts, can we claim `INVOICE` is a weak entity?

**Suggested Answer:** **No.** An invoice has its own identifying key `invoice_id`. It has a mandatory relationship to a customer, yet **does not need the customer's key to identify rows** in the stated model. Existence dependency does not automatically equal identification dependency.

### Exercise 5. Spot the JOIN Bug on a Composite Key

A multi-company system stores `ROOMS(company_id, room_no)` with a composite primary key. Table `BOOKINGS` holds `company_id` and `room_no` referencing a room. A query runs:

```sql
-- Wrong in a model where room_no is only unique per company.
SELECT *
FROM bookings AS b
JOIN rooms AS r
  ON r.room_no = b.room_no;
```

**Task:** Fix the query.

**Suggested Answer:**

```sql
SELECT *
FROM bookings AS b
JOIN rooms AS r
  ON r.company_id = b.company_id
 AND r.room_no = b.room_no;
```

All components must be matched to avoid joining a booking with a same-numbered room at a different company.

### Exercise 6. Multiple Choice

Which statement is most accurate?

A. A weak entity cannot have a primary key when translated into a SQL table.

B. Every child row with `ON DELETE CASCADE` is a weak entity.

C. A partial key combined with the owner entity's key can form the weak entity's full identifier.

D. A partial key must be unique across the entire database.

**Answer:** **C**. The other statements confuse full keys, identification dependency, and deletion policies.

## 17. Key Takeaways

A **weak entity** is an entity whose **identity depends on an owner entity** in the ER model. A **partial key** only distinguishes instances sharing the same owner; it must be combined with the **owner's key** to form a full identifier. Identifying relationships typically come with **total participation of the weak entity**, meaning no weak instance can exist without a corresponding owner.

In RDBMS implementations, the standard pattern is a **composite primary key combining owner key and partial key**, alongside a **foreign key** enforcing owner existence. However, a **surrogate key** may be used provided required business constraints remain enforced. Deletion rules, line numbering, transactions, and auditability must all be designed around the actual lifecycle.

Distinguishing **identification dependency**, **existence dependency**, and **ordinary referencing relationships** is key to drawing accurate ERDs, picking sensible keys, normalizing tables, and operating consistent data.
