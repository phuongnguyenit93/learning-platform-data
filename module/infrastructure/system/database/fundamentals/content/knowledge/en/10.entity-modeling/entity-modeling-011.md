# Reading ER Diagrams and Crow's Foot Notation

> **Chapter:** Entity Modeling  
> **Scope:** `DATABASE_FUNDAMENTALS` — fundamentals of DBMS, relational and non-relational models, table structures, keys and integrity constraints, normalization, core SQL, transactions, concurrency, indexes, and principles for choosing, connecting, and operating data warehouses.

## 1. Why Learn to Read Diagrams Before Writing SQL?

A sales system needs to store customers, orders, products, and line items per order. Database designers must answer questions such as:

- Can a customer exist without having placed any orders yet?
- Must every order belong to exactly one customer?
- Can an order contain many products?
- Can a product appear in many orders?
- Must every order have at least one line item?
- If a customer is deleted, what happens to past orders?

Looking only at disconnected tables makes relationship rules easy to misread. An **Entity–Relationship Diagram** (ERD) visually presents entities, attributes, and the relationships among them. **Crow's Foot notation** expresses how many entities can participate on each side of a relationship, especially **minimum** and **maximum** bounds.

An ERD is **a description of structure and business rules**, not a snapshot of currently populated rows. A line stating "a customer can have many orders" does not mean every customer currently in the table has many orders.

### Learning Objectives

After this lesson, you will be able to:

1. Identify entities, attributes, identifying keys, and relationship lines in an ERD.
2. Decode Crow's Foot symbols into `0..1`, `1..1`, `0..N`, and `1..N` bounds.
3. Read a relationship accurately **in both directions** without swapping endpoints.
4. Distinguish **one-to-one (1:1)**, **one-to-many (1:N)**, **many-to-many (N:M)** relationships and optionality/mandatory participation.
5. Recognize associative entities, self-referencing relationships, and identifying relationships.
6. Translate a simple ERD into SQL tables, primary keys, foreign keys, and constraints.
7. Identify ERD rules that `FOREIGN KEY` or `NOT NULL` **do not automatically enforce** in a DBMS.
8. Use ERDs to communicate, review, and explain data models before implementation.

## 2. Recognizing the Three Core Components

An ERD typically contains:

| Component | Common Visual Representation | Meaning |
|---|---|---|
| **Entity** | Rectangle containing a name | A category of objects to manage, e.g., `CUSTOMER`, `ORDER` |
| **Attribute** | Rows inside an entity box or ovals depending on notation | Information describing the object, e.g., `email`, `order_date` |
| **Relationship** | Line connecting entities, often with a verb label | Association rule, e.g., "customer places order" |
| **Key** | Key icon, `PK`/`FK` labels, or underline | How an entity is identified or references another entity |
| **Endpoint symbols** | Bars, circles, and crow's feet | Minimum/maximum participation counts |

Simple example:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
    CUSTOMER {
        bigint customer_id PK
        string full_name
        string email
    }
    SALES_ORDER {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
        string status
    }
```

In the diagram above:

- `CUSTOMER` and `SALES_ORDER` are two **entity types**.
- `customer_id` is the primary key of `CUSTOMER`.
- `order_id` is the primary key of `SALES_ORDER`.
- `SALES_ORDER.customer_id` is a foreign key expected to reference `CUSTOMER.customer_id`.
- `places` describes the relationship meaning: customer **places** order.
- `||` near `CUSTOMER` and `o{` near `SALES_ORDER` are Crow's Foot symbols explained next.

An **entity instance** is a specific customer or order. It differs from the **entity type** `CUSTOMER` or `SALES_ORDER` depicted in the diagram.

### 2.1. Entity Names Do Not Have to Equal Physical Table Names

At the **conceptual** level, a diagram may show just "Customer", "Order", and a "places" line. At the **logical** level, designers add attributes, candidate keys, and constraints. At the **physical** level, the model maps to tables, columns, data types, indexes, a specific DBMS, and real SQL names.

Therefore, when reading an ERD, identify whether it is **conceptual, logical, or physical**. Do not assume every box already exists as a table in the DBMS.

### 2.2. Entity vs. Attribute: Choosing the Right Modeling Level

For example, "shipping address" can be a group of columns on an order (street, district, city), or a separate `ADDRESS` entity if multiple orders reference a saved address. The decision depends on:

- Does an address have its own identity and independent lifecycle?
- Does a customer need multiple addresses?
- Must an order preserve **a snapshot at purchase time** or always reflect the current address?
- Are there rules for sharing, editing, or deleting addresses?

An ERD does not automatically decide normalization: designers must determine business semantics and choose entities, attributes, and relationships accordingly.

## 3. Decoding Crow's Foot Notation

Crow's Foot notation typically pairs **a minimum symbol** and **a maximum symbol** at each end of a relationship line.

Basic shapes:

- **Circle** `o`: minimum **0**, meaning optional participation.
- **Vertical bar** `|`: in the minimum position, means at least **1**; in the maximum position, means at most **1**.
- **Crow's foot** `{` (resembling three prongs at the line end): maximum **many**, often written `N` or `*`.

Combining two marks at **one end** yields four main combinations:

| Visual Shape at One End | Mermaid Symbol at **Right End** | Bounds | Reading |
|---|---|---|---|
| Circle + bar | `o|` | `0..1` | Zero or one |
| Bar + bar | `||` | `1..1` | Exactly one |
| Circle + crow's foot | `o{` | `0..N` | Zero or many |
| Bar + crow's foot | `|{` | `1..N` | One or many |

At the **left end**, characters may be mirrored geometrically depending on rendering; do not memorize string tokens mechanically for both ends. Look directly at the **circle, bar, and crow's foot shapes** at the endpoint you are reading.

### 3.1. Illustrating the Four Common Cases

```mermaid
erDiagram
    A ||--o| B : zero_or_one
    C ||--|| D : exactly_one
    E ||--o{ F : zero_or_many
    G ||--|{ H : one_or_many
```

Reading from the left entity to the right entity:

1. One `A` links to **0 or 1** `B`.
2. One `C` links to **exactly 1** `D`.
3. One `E` links to **0 or many** `F`.
4. One `G` links to **1 or many** `H`.

In this illustrative diagram, the left ends are all `||`, so each instance on the right also links to **exactly one** instance on the left. Letters A–H only illustrate notation, not a recommended domain model.

### 3.2. Two Marks at Each End Read in Opposite Directions

This is the single most important rule in Crow's Foot:

> **The symbol near entity X tells you how many instances of X can link to one instance of the entity on the opposite end.**

For example:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
```

Read in both directions:

- **From customer to order:** A customer has **0 to many** orders, because the symbol **near SALES_ORDER** is `o{`.
- **From order to customer:** Each order belongs to **exactly one** customer, because the symbol **near CUSTOMER** is `||`.

Seeing a crow's foot next to `SALES_ORDER` and saying "each order has many customers" is **reading the wrong end of the line**.

### 3.3. "Mandatory" — Mandatory for Which Side?

Saying "an order must have a customer" means **each order** must link to at least one customer: the end near `CUSTOMER` is `||`.

Saying "a customer must have an order" means **each customer** must link to at least one order: the end near `SALES_ORDER` is `|{` (if customers can have many orders).

These are two independent rules. Systems usually allow creating customer accounts before placing orders, so `CUSTOMER ||--o{ SALES_ORDER` makes sense: customers can have 0 orders, while every order must have exactly 1 customer.

## 4. Reading One-to-One (1:1) Relationships

A **1:1** relationship caps each side at a maximum of one linked instance. It can be **mandatory or optional** on either or both sides.

Example: each order can have **at most one consolidated invoice**, while each invoice **must** belong to exactly one order. Newly created orders may not have an invoice yet:

```mermaid
erDiagram
    SALES_ORDER ||--o| INVOICE : has
    SALES_ORDER {
        bigint order_id PK
        string status
    }
    INVOICE {
        bigint invoice_id PK
        bigint order_id FK,UK
        datetime issued_at
    }
```

How to read:

- From order to invoice: **0 or 1** invoice (`o|` near `INVOICE`).
- From invoice to order: **exactly 1** order (`||` near `SALES_ORDER`).

Note this is an **illustrative business assumption**. Real invoicing systems often need multiple invoices, credit notes, or refunds, requiring a different model.

### 4.1. Implementing 1:1 in SQL

In PostgreSQL, a common approach:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE invoices (
    invoice_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE
        REFERENCES sales_orders(order_id),
    issued_at TIMESTAMPTZ NOT NULL
);
```

- `invoices.order_id` is a `FOREIGN KEY`, preventing invoices from pointing to nonexistent orders.
- `NOT NULL` forces each invoice to have an `order_id`.
- `UNIQUE` limits each order to being referenced by **at most one** invoice.
- Having no invoice yet violates nothing, since `sales_orders` does not require a matching row in `invoices`.

You could also use `invoices.order_id` as **both primary key and foreign key** (*shared primary key*), depending on lifecycle and invoice identity needs.

### 4.2. Why 1:1 Does Not Always Require Two Tables

If invoice fields are minimal, always appear alongside the order, and share the same lifecycle, designers can consider grouping them into the order table. Splitting into two 1:1 tables helps when access permissions differ, attributes are optional/large, lifecycles diverge, or normalization requires it.

**An ERD shows links**, without automatically proving two tables are optimal. Evaluate business rules and real queries.

## 5. Reading One-to-Many (1:N) Relationships

This is the most common relationship in relational databases.

Example:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
```

**One customer** can place many orders. **Each order** belongs to exactly one customer.

At the relational storage level, the foreign key typically lives on **the many side**—the `sales_orders` table storing `customer_id`:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Here, `NOT NULL` + `FOREIGN KEY` protects that **each order has exactly one valid customer**. Yet those constraints **do not force every customer to have at least one order**. That is why `o{` near orders is accurate.

### 5.1. Optionality on the One Side: Nullable Foreign Key

Suppose an employee **may not yet be assigned to a department**. Each employee belongs to at most one department, while a department can have many employees:

```mermaid
erDiagram
    DEPARTMENT o|--o{ EMPLOYEE : includes
```

How to read:

- From department to employee: a department has **0 to many** employees.
- From employee to department: each employee has **0 or 1** department.

SQL example:

```sql
CREATE TABLE departments (
    department_id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    department_id BIGINT NULL REFERENCES departments(department_id)
);
```

Nullable `department_id` expresses that an employee can lack a department. When non-`NULL`, the foreign key must reference an existing row per DBMS rules.

If the rule becomes **every employee must belong to a department**, change to `department_id BIGINT NOT NULL REFERENCES ...` and draw `||` near `DEPARTMENT`.

### 5.2. "One-to-Many" Alone Does Not Say Whether Zero Is Allowed

Under the umbrella "1:N," you can encounter both:

- `CUSTOMER ||--o{ SALES_ORDER`: a customer has **0..N** orders.
- `SALES_ORDER ||--|{ ORDER_ITEM`: an order has **1..N** line items.

Both have a "many" side, yet **their minimums differ**. In requirements documents, writing only "1:N" without optionality leaves the specification incomplete.

## 6. Reading Many-to-Many (N:M) Relationships and Associative Entities

Suppose learners enroll in courses:

- A learner can take many courses.
- A course can have many learners.

Conceptually you can draw:

```mermaid
erDiagram
    STUDENT }o--o{ COURSE : enrolls_in
```

This is an **N:M** relationship. Both sides can participate multiple times. In the diagram, both ends include optionality circles, so a learner may have no courses and a course may have no learners.

However, **an ordinary relational table cannot store a list of multiple courses in a `student_id` column**, nor should you store a multivalued string like `course_ids = "C01,C02,C03"`. In relational modeling, we introduce an **associative entity** (*junction table*, *bridge table*) named `ENROLLMENT`.

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : creates
    COURSE ||--o{ ENROLLMENT : receives
    STUDENT {
        bigint student_id PK
        string full_name
    }
    COURSE {
        bigint course_id PK
        string title
    }
    ENROLLMENT {
        bigint student_id PK,FK
        bigint course_id PK,FK
        datetime enrolled_at
        string status
    }
```

How to read:

1. A student has **0 or many** enrollment records.
2. Each enrollment record belongs to **exactly one** student.
3. A course has **0 or many** enrollment records.
4. Each enrollment record belongs to **exactly one** course.

### 6.1. SQL for the Junction Table

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    PRIMARY KEY (student_id, course_id)
);
```

Composite primary key `(student_id, course_id)` guarantees a student–course pair appears at most once in the table. This works if a student **cannot re-enroll in the same course**.

If retaking is allowed or each enrollment term is a separate event, a composite key on **just these two columns** is too tight. You may need a dedicated `enrollment_id` or add `attempt_no`/`session_id` to distinguish attempts. **Key design must follow entity rules, not merely the N:M visual.**

### 6.2. Why Associative Entities Often Have Their Own Attributes

An enrollment record is not just a pair of IDs. It can carry `enrolled_at`, `status`, `grade`, `fee_paid`... Those attributes describe **the specific link occurrence**, not solely the student or the course. That is a clear indicator for an associative entity.

Similarly, with products and orders, `quantity` belongs to **the order item** (`ORDER_ITEM`) because the same product can be purchased in different quantities across orders.

## 7. Complete Sales ERD Example and How to Read It

Let's combine these elements into one logical diagram:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
    SALES_ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : appears_in
    SALES_ORDER ||--o| INVOICE : receives
    CUSTOMER {
        bigint customer_id PK
        string full_name
        string email UK
    }
    SALES_ORDER {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
        string status
    }
    PRODUCT {
        bigint product_id PK
        string sku UK
        string product_name
        decimal current_price
    }
    ORDER_ITEM {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
    INVOICE {
        bigint invoice_id PK
        bigint order_id FK,UK
        datetime issued_at
    }
```

**Business assumptions of the diagram:**

- A customer can have **0..N** orders; each order belongs to **1** customer.
- An order must have **1..N** line items; each line item belongs to **1** order.
- A product can appear in **0..N** line items; each line item references **1** product.
- An order has **0..1** invoice; each invoice belongs to **1** order.

Reading each relationship in both directions:

| Line | Left to Right | Right to Left |
|---|---|---|
| `CUSTOMER` — `SALES_ORDER` | A customer has 0..N orders | An order has exactly 1 customer |
| `SALES_ORDER` — `ORDER_ITEM` | An order has 1..N line items | A line item belongs to exactly 1 order |
| `PRODUCT` — `ORDER_ITEM` | A product has 0..N order line items | A line item has exactly 1 product |
| `SALES_ORDER` — `INVOICE` | An order has 0..1 invoice | An invoice belongs to exactly 1 order |

**Important:** the diagram states the intended business invariants. Relying solely on `FOREIGN KEY` from `ORDER_ITEM` to `SALES_ORDER`, the DBMS guarantees **every line item has a valid order**, yet **does not guarantee every order has at least one line item**. A minimum bound of `1` on the many side may require creating the order and lines in one transaction, status workflows, or additional DB mechanisms.

### 7.1. Do Not Confuse Relationship Direction with One-Way Data Flow

In ERDs, relationship lines generally do not mean "data only flows left to right." Left/right placement serves layout and phrasing roles. A relationship must always be readable in **both directions**. Which table holds the FK, which direction APIs query, or which side uses `LEFT JOIN` in SQL are downstream implementation details.

## 8. Translating an ERD into SQL Tables and Constraints

Diagrams are a solid starting point for deriving tables, keys, and partial integrity. Let's translate the sales example into PostgreSQL DDL:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(254) UNIQUE
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    current_price NUMERIC(12,2) NOT NULL
        CHECK (current_price >= 0)
);

CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES sales_orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE invoices (
    invoice_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE
        REFERENCES sales_orders(order_id),
    issued_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

These statements illustrate common mappings:

- `PRIMARY KEY` identifies rows and prevents duplicates.
- `FOREIGN KEY` guarantees referenced targets exist.
- `NOT NULL` can express **a mandatory link from child row to parent row**.
- `UNIQUE` on `invoices.order_id` expresses at most one invoice per order.
- Primary key `(order_id, line_no)` keeps line numbers unique **within one order**, without requiring global uniqueness across all orders.

**Additional rules requiring verification** that this DDL does not fully protect on its own:

1. Every **confirmed** order must have at least one line item.
2. Upon confirmation, line quantities and prices must be valid as of order time.
3. Invoices may only be issued for eligible orders.
4. Certain deletes must be blocked or follow history-preserving workflows.
5. Whether the current user has permission to read or edit that customer's data.

These rules belong to **transactions, business state machines, authorization**, or advanced logic—they cannot be inferred automatically from crow's feet and a few FKs.

### 8.1. Why Not Put `order_ids` as a String in Customers?

A customer can have many orders. Writing `order_ids = '12,15,19'` into a single cell makes per-element FK checking, joining, adding/removing, indexing, and integrity protection difficult. Standard relational modeling uses **one row per order** and a `customer_id` FK inside `sales_orders`. This aligns with atomic values in relational tables and clean referential integrity management.

## 9. Optionality and `NULL`: A Relationship to Read Carefully

A `0..1` link from child row to parent row can be implemented via a **nullable FK**, yet that works only when the column role and opposite-side bounds are accurately understood.

For example, an employee with an optional department:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    department_id BIGINT NULL
        REFERENCES departments(department_id)
);
```

`department_id = NULL` indicates no linked department in this design. However, **`NULL` is not a department row**; never create a fake "NULL department" row just to link unassigned employees.

Meanwhile, a `0..N` link from department to employee **does not call for an array column of N IDs** on departments. It is normally represented by multiple employee rows referencing the same `department_id`.

### 9.1. Cases Where `NULL` Cannot Express Enough Meaning

If the business must distinguish:
- Not yet assigned.
- Department not applicable.
- Previously had a department, assignment ended.
- Department restricted from disclosure.

then a single `department_id = NULL` cannot express all those states. You may need a status column or an assignment history table. The ERD flags optional participation, while the business model explains **why** it is optional.

### 9.2. `ON DELETE CASCADE` Cannot Be Inferred from Crow's Feet

Notations `1:N`, `0..1`, or `1..N` **do not dictate deletion behavior**. Deleting a customer might need to:
- Be rejected if orders exist.
- Only mark the customer inactive.
- Anonymize personal data while keeping orders under retention policies.
- Cascade delete in certain tightly coupled child relationships.

Design `ON DELETE RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL`, or application logic according to business and DBMS semantics. There is no rule saying "crow's foot implies CASCADE."

## 10. Identifying vs. Non-Identifying Relationships

Some ERD tools use **solid lines** and **dashed lines** to distinguish:

- **Identifying relationship:** the parent entity's key becomes **part of the child entity's primary key**.
- **Non-identifying relationship:** the child holds an FK to the parent, yet the FK **is not inside the child's primary key**.

However, **line-style conventions** vary across tools and modeling notations. Always inspect the diagram's **legend**. Never conclude solely from a solid line that a relationship is mandatory, nor equate "identifying" with "cascade delete."

### 10.1. Identifying Relationship Example

In `order_items`:

```text
ORDER_ITEM(
    order_id   -- FK to SALES_ORDER, also part of PK
    line_no    -- line number within an order, also part of PK
    product_id -- FK to PRODUCT
    quantity
)

PRIMARY KEY (order_id, line_no)
```

A line cannot be identified solely by `line_no = 1` because every order can have line 1. You must use `(order_id, line_no)`. Thus `SALES_ORDER → ORDER_ITEM` is a natural example of an identifying relationship.

### 10.2. Non-Identifying Relationship Example

With `SALES_ORDER` having its own PK `order_id` and FK `customer_id`, there is no need to put `customer_id` into the order's PK. Thus `CUSTOMER → SALES_ORDER` is typically **non-identifying** in this design, even though an order must still have a customer via `NOT NULL` FK.

**Conclusion:** "child must have parent" is an **optional/mandatory** question; "parent key is part of child key" is an **identifying/non-identifying** question. These two classifications are independent.

### 10.3. Weak Entities and Lifecycle

In classic ER modeling, a weak entity typically lacks a complete identifier apart from its owner entity. For example, an order item identified by `order_id + line_no` can be viewed as identification-dependent on the order. Yet different tools use "weak entity" and symbols differently.

A table using a surrogate key `order_item_id` while still holding an FK to orders may be treated as **non-identifying** in primary-key terms, even though its lifecycle and deletion rules still depend on the order. Do not infer lifecycle constraints from line styles alone.

## 11. Self-Referencing (Recursive) Relationships

Sometimes an entity type relates to **itself**. For example, an employee can have one manager, and a manager can supervise many employees.

Role illustration:

```mermaid
erDiagram
    EMPLOYEE o|--o{ EMPLOYEE : manages
```

Because both ends are `EMPLOYEE`, label roles clearly so readers do not get confused:

- For the **subordinate** role, there are **0..1** employees in the manager role.
- For the **manager** role, there are **0..N** employees in the subordinate role.

SQL:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    manager_id BIGINT NULL
        REFERENCES employees(employee_id),
    CONSTRAINT ck_not_self_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
```

`manager_id` is a self-referencing FK. `NULL` allows employees with no direct manager, such as the top executive.

**Limitation:** `CHECK (manager_id <> employee_id)` only stops someone from pointing directly to themselves. It **does not prevent longer cycles** like A manages B, B manages C, C manages A. If the business requires an acyclic hierarchy, add update-time checks, suitable procedures, or graph validation rules.

## 12. Ternary Relationships and When Not to Force Everything into 1:N Lines

Most introductory ERDs connect **two** entity types per line. Yet some business facts bind **three** entity types simultaneously, for example:

> An instructor teaches a course in a specific semester.

Three elements jointly define one assignment:
- `INSTRUCTOR`,
- `COURSE`,
- `SEMESTER`.

Drawing three disconnected binary links ("instructor teaches course," "course in semester," "instructor has semester") can **lose information** about which exact instructor–course–semester combinations are actually assigned.

When mapping to a relational database, create an associative entity `TEACHING_ASSIGNMENT` holding the FKs:

```mermaid
erDiagram
    INSTRUCTOR ||--o{ TEACHING_ASSIGNMENT : teaches
    COURSE ||--o{ TEACHING_ASSIGNMENT : for
    SEMESTER ||--o{ TEACHING_ASSIGNMENT : during
    TEACHING_ASSIGNMENT {
        bigint assignment_id PK
        bigint instructor_id FK
        bigint course_id FK
        bigint semester_id FK
        string classroom
    }
```

Uniqueness constraints on combinations depend on business rules. If **one course can have multiple class sections in the same semester**, `UNIQUE(course_id, semester_id)` would be too strict; `class_section` may be needed. This illustrates why an ERD is only the starting step to ask the right questions about keys, identity, and relationships.

## 13. Distinguishing Cardinality in ERDs vs. Cardinality of a Relation

The term **cardinality** appears in different contexts across `DATABASE_FUNDAMENTALS`:

| Context | Meaning of Cardinality |
|---|---|
| **Relational model** | Number of tuples/rows currently in a relation |
| **ERD / Crow's Foot** | Number of entity instances **permitted to link** to one opposite-side instance, such as `0..1`, `1..N` |
| **Column / index statistics** | Can refer to the number of distinct values in an attribute |

For instance, `CUSTOMER ||--o{ SALES_ORDER` states **a customer can have 0..N orders**, yet from that symbol **you cannot tell how many rows currently exist** in `sales_orders`.

A database might have 10,000 customers and 500 orders and still obey the diagram. Or 1 customer with 100 orders and 9,999 customers with zero orders also satisfies `0..N`.

**Do not confuse Crow's Foot notation with actual row counts**; SQL row counts must be checked via queries/aggregations respecting transaction state.

## 14. What ERDs Usually Do Not Express Fully

A Crow's Foot diagram is very useful, yet **it does not replace a full system specification**. It usually does not capture completely:

### 14.1. State Transition Rules

An ERD may show `SALES_ORDER.status`, without telling you whether an order can transition from `CANCELED` back to `CONFIRMED`. That is a lifecycle rule needing a state machine, business logic, or conditional updates.

### 14.2. Time-Bounded Limits

A student can retake a course a year later: N:M still holds, yet `ENROLLMENT`'s identifying key must include an element distinguishing attempts. A timeless diagram can obscure this requirement.

### 14.3. Multi-Row Conditions

`1..N` on the order-item side states **every order needs at least one line**, yet a DBMS with basic FKs still lets an empty order be inserted. Enforcing minimum-1 child rows may require transactions, `DRAFT`/`CONFIRMED` statuses, triggers, or confirmation-time checks.

### 14.4. Access Control and Security Policies

A connecting line does not prove a user is allowed to view data in the related table. Systems need authentication/authorization, DB grants, or RLS where appropriate. Data links **are not access permissions**.

### 14.5. Deletion, History Retention, and Continuity

ERDs do not specify hard delete vs. soft delete, versioning, or cascading deletes. Those decisions involve compliance, auditing, transactions, and data lifecycles.

### 14.6. Physical Performance

ERDs do not describe query load, indexes, partitioning, caching, physical storage, or network paths. You can deduce candidate keys and FKs to evaluate for indexing, yet tuning performance requires measuring realistic workloads.

## 15. A Systematic Process for Reading ERDs

When handed an unfamiliar diagram, follow this order:

### Step 1. Identify Context and Diagram Level

What domain does it depict: admissions, retail, healthcare, or logistics? Is it conceptual, logical, or physical? Which Crow's Foot variant does it use, and does it have a **legend**?

### Step 2. Read Entity Boxes and Key Attributes

List entities and available identifiers. If boxes mark PK/FK, note which columns are primary keys and which reference other tables. Do not assume a relationship solely from matching column names if no line connects them.

### Step 3. Read **Each End** as a Min/Max Pair

Look at the mark **near the right end**, and state how many right-side entities one left-side entity can have. Then look at the mark **near the left end** and read the reverse direction. Always form **two sentences**.

### Step 4. Translate into Concrete Business Sentences

Instead of saying only "1:N", write:

- "Each customer can have **0 or many** orders."
- "Each order must have **exactly one** customer."

If either sentence conflicts with product policy, fix the diagram **before** designing tables.

### Step 5. Identify Expected FK Columns and Constraints

- 1:N typically puts the FK on the many side.
- 1:1 typically needs an FK with `UNIQUE` or a shared PK.
- N:M typically needs an associative entity.
- Mandatory child-to-parent edges typically map to `NOT NULL` FKs.
- Minimum-one child checks or cross-row rules usually require mechanisms beyond simple FKs.

### Step 6. Ask About Lifecycles and Exceptions

Can an entity exist independently? When can it be deleted? Can entities re-register, transfer owners, or hold multiple roles? These questions affect keys and constraints even when symbols look identical.

### Step 7. Cross-Check Against SQL and Sample Data

Create a few sample rows testing zero links, one link, many links, and constraint violations. If the ERD specifies "exactly one" while DDL lacks `UNIQUE`, or the ERD specifies mandatory while the FK is nullable, a **model–implementation mismatch** exists.

## 16. Common Mistakes When Reading Crow's Foot

**"A crow's foot next to CUSTOMER means customers have many orders."** Wrong if the crow's foot is actually at the **CUSTOMER end**. Symbols near CUSTOMER describe how many customers per opposite-side entity. Always read both directions.

**"If there's a circle anywhere, the whole relationship is optional."** Incomplete. A circle belongs to **one end of the line** and indicates min=0 for that direction. The opposite end can still be mandatory.

**"1:N means the one side must always have at least one many-side record."** False. Distinguish `0..N` from `1..N`.

**"Drawing 1:1 just needs an FK."** False. To cap each parent at most one child, you generally need `UNIQUE` on the FK or a shared PK.

**"N:M is stored as comma-separated IDs in a single cell."** Unsuitable for standard relational modeling. Use an associative table with proper FKs and keys.

**"A 1..N line means the DBMS automatically forces every parent to have at least one child."** False with standard FKs. Enforce min=1 on the many side with extra mechanisms if critical.

**"An identifying relationship is the same as a mandatory relationship."** No. Identifying asks whether the FK is part of the child's PK; mandatory asks whether minimum participation is 1.

**"Solid lines mean the same thing across all tools."** No. Chen, Crow's Foot, IDEF1X, UML, and tool variants differ; always check the legend.

**"N:M notation shows current row counts."** No. It defines permitted link multiplicity, not `COUNT(*)` of a table.

**"An FK in the diagram guarantees the DBMS already enforces the constraint."** Not necessarily. A logical diagram may only be a spec; inspect the actual DDL.

**"An ERD implies CASCADE when drawing a line to a child table."** No. Delete/update behavior must be designed separately.

**"A child row with a non-NULL FK guarantees all business rules are met."** FK + NOT NULL enforces target existence and presence per DBMS rules; authorization, status, and capacity rules still require handling.

## 17. Self-Practice

### Exercise 1. Reading Customer–Order

Given:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
```

**Question:** Can a customer have zero orders? Can an order have zero customers?

*Answer:* A customer can have **0** orders because the end near SALES_ORDER is `o{`. An order must have **exactly 1** customer because the end near CUSTOMER is `||`.

### Exercise 2. Reading At-Most-One Notation

Given:

```mermaid
erDiagram
    SALES_ORDER ||--o| INVOICE : has
```

**Question:** Can an order have two invoices? Can an invoice belong to no order?

*Answer:* No: an order has `0..1` invoice. Every invoice must belong to exactly one order, because the end touching SALES_ORDER is `||`.

### Exercise 3. Choosing Foreign Key Placement

A department has many employees, and each employee must belong to exactly one department. **Where should the FK live?**

*Answer:* Put `employees.department_id NOT NULL REFERENCES departments(department_id)` on the many-side table. Notation: `DEPARTMENT ||--o{ EMPLOYEE` if departments may start empty; switch `o{` to `|{` if business rules require at least one employee always.

### Exercise 4. From N:M to Tables

A student can join many clubs and each club has many students. Join date must be stored. **How should the three tables be designed?**

*Answer:* `STUDENT`, `CLUB`, and `MEMBERSHIP(student_id FK, club_id FK, joined_at)`. If each student can join a club only once, use `PRIMARY KEY(student_id, club_id)`; if leaving and rejoining multiple times is allowed, use a key identifying each membership occurrence.

### Exercise 5. An FK Alone Is Not Enough

The ERD states `SALES_ORDER ||--|{ ORDER_ITEM`. You already have `order_items.order_id NOT NULL REFERENCES sales_orders(order_id)`. **What is still not enforced automatically by the DB?**

*Answer:* It does not enforce that **every order has at least one line item**. An order can still be created with zero lines. You need status rules, confirmation-time transactions/validation, or suitable DB enforcement.

### Exercise 6. Distinguishing Identifying vs. Non-Identifying

Two tables:

```text
ORDERS(order_id PK, customer_id FK)
ORDER_ITEMS(order_id PK, FK; line_no PK; product_id FK)
```

**Question:** Which relationship is typically identifying and why?

*Answer:* `ORDERS → ORDER_ITEMS` is identifying because `order_id` (parent PK) becomes part of the child's PK. `CUSTOMERS → ORDERS` can be non-identifying because `customer_id` is not part of `ORDERS`'s PK.

### Exercise 7. Self-Referencing

An employee can have one manager, while a manager can have many subordinates. **Which column should you add and what should you watch out for?**

*Answer:* Add nullable `employees.manager_id` FK referencing `employees.employee_id`. Direct self-management can be blocked with `CHECK(manager_id <> employee_id)` per DBMS `NULL` rules, yet blocking multi-person cycles requires extra validation.

### Exercise 8. Reading from Sample Data

Suppose the orders table contains:

| order_id | customer_id |
|---:|---:|
| 10 | 2 |
| 11 | 2 |
| 12 | 3 |

Customer 1 has not placed any orders. **Does this data fit `CUSTOMER ||--o{ SALES_ORDER`?**

*Answer:* Fits, provided customers 1, 2, and 3 all exist and FKs are enforced: customer 1 has 0 orders, customer 2 has 2 orders, customer 3 has 1 order; each order has exactly one customer.

### Exercise 9. Distinguishing ER Cardinality from COUNT

A diagram allows a product to appear in unlimited order lines. `SELECT COUNT(*) FROM order_items WHERE product_id = 5` returns 0. **Is there a contradiction?**

*Answer:* No. `0..N` is the **permitted** number of links; `COUNT(*) = 0` is the **actual** row count at query time.

### Exercise 10. Specifying 1:1 Constraints

An order has at most one handover report, and every handover report must belong to one order. **Is `handover.order_id REFERENCES orders(order_id)` alone enough?**

*Answer:* Not enough; add `NOT NULL` so every handover links to an order, and `UNIQUE` (or shared PK) so each order has at most one handover report.

### Exercise 11. Spotting an Incomplete Model

An `INSTRUCTOR`–`COURSE` diagram allows many-to-many, yet an instructor can teach the same course across multiple semesters. **Is `instructor_course(instructor_id, course_id)` with a two-column PK enough?**

*Answer:* No if multiple assignments per instructor–course pair are needed. Model individual assignments per semester/section by adding `semester_id`, `section_id`, or a dedicated assignment key per business rules.

### Exercise 12. Explaining a Dashed Line

An ERD tool draws a dashed line between CUSTOMER and SALES_ORDER. **Can you conclude orders do not require a customer?**

*Answer:* No. In many tools, dashed lines indicate a **non-identifying relationship**; that says nothing about whether the FK is nullable. Check the min/max endpoint symbols, FK/`NOT NULL` constraints, and the tool's legend.

## 18. Key Takeaways

- **ERDs** describe entities, attributes, keys, and association rules; **Crow's Foot** makes participation limits explicit at both ends of a relationship.
- **Circle `o`** normally means min=0; **bar `|`** means one; **crow's foot** means max=many.
- **Read the symbol near side X to know how many X's an opposite-side instance can link to.** Always read relationship lines in both directions.
- Specify **`0..1`, `1..1`, `0..N`, `1..N`** instead of writing only 1:1 or 1:N.
- **1:N** typically puts the FK on the many side; **1:1** may need FK + `UNIQUE`; **N:M** typically uses an associative entity.
- **Mandatory/optional** differs from **identifying/non-identifying**. A relationship with a `NOT NULL` FK can still be non-identifying if the FK is outside the child's PK.
- **FKs do not automatically require a parent to have at least one child**, nor do they dictate `ON DELETE`, status history, security, or full business correctness.
- **Cardinality on an ERD** specifies allowed links; **cardinality of a relation** is the current row/tuple count.
- To implement accurately, **cross-check diagrams, DDL, sample data, and edge cases**.

Once fluent in reading Crow's Foot notation, you do not just recognize "one-to-one," "one-to-many," or "many-to-many"—you express precisely **how many other objects each object must, may, and may not link to**. That is the foundation for building tables, keys, integrity constraints, and SQL queries faithful to the business.
