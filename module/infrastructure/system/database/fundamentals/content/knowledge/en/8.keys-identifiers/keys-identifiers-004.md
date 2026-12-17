# Foreign Keys and the Relationship Between Identity and Reference

In an order management system, an order needs to know **which customer it belongs to**. The customers table may use an identifier `customer_id` to distinguish each customer; the orders table stores that same ID to reference an existing customer. The mechanism that lets the database verify this relationship is called a **foreign key** (**FK**).

Foreign keys connect two foundational ideas: **identity** allows accurately identifying an entity or record; **reference** allows another record to point to that entity. When properly declared and enforced, foreign keys help prevent records with invalid references while clarifying relationships between tables in the relational model.

This lesson belongs to the **Keys and Identifiers** chapter in the **DATABASE_FUNDAMENTALS** module, focusing on table structures, keys, integrity constraints, and foundational SQL. These concepts also connect to normalization, transactions, concurrency, indexes, application connectivity design, and database operations principles. SQL examples primarily use **PostgreSQL**; other DBMSs may support different syntax or behaviors.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish primary keys, candidate keys, unique keys, and foreign keys in the relationship between **identity** and **reference**.
2. Explain referential integrity constraints and the consequences of inserting, updating, and deleting records.
3. Use foreign keys to model **one-to-many**, **one-to-one**, **many-to-many**, and **self-referencing** relationships.
4. Read and write SQL statements declaring single-column FKs, composite FKs, `ON DELETE`, and `ON UPDATE`.
5. Distinguish FK constraints from `JOIN` operations, indexes, uniqueness, access permissions, and logical references in distributed/NoSQL systems.
6. Recognize common mistakes and choose data modification/deletion policies suitable for business needs.

## 2. From Identity to Reference

Suppose the `customers` table stores customers and the `orders` table stores orders:

| customers.customer_id | customers.full_name |
|---:|---|
| 101 | Nguyễn An |
| 102 | Trần Bình |

| orders.order_id | orders.customer_id | orders.total_amount |
|---:|---:|---:|
| 5001 | 101 | 150000 |
| 5002 | 101 | 220000 |
| 5003 | 102 | 90000 |

In this example:

- `customers.customer_id` is the unique **identity** of a customer.
- `orders.order_id` is the unique **identity** of an order.
- `orders.customer_id` is a **reference** from an order to a customer.
- Repeating `101` across multiple orders is normal: one customer can place many orders.

Two columns sharing the name `customer_id` do not automatically create a relationship. **The relationship is enforced by the DBMS only when an appropriate FOREIGN KEY constraint is declared**; if you only keep a column holding IDs without declaring an FK, the application must validate it manually and invalid references may slip through.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        numeric total_amount
    }
```

The diagram describes: a customer can have **0, 1, or many orders**; each order in this model belongs to **exactly one customer** if the FK column also has a `NOT NULL` constraint.

### 2.1. Related Key Types

| Term | Meaning | Example |
|---|---|---|
| **Superkey** | An attribute set sufficient to uniquely identify a row; may contain redundant attributes | `(customer_id, full_name)` if `customer_id` is already unique |
| **Candidate key** | A minimal superkey with no redundant attributes | `customer_id` or `email` if both are guaranteed unique and non-`NULL` |
| **Primary key (PK)** | The candidate key chosen as the main identifier; unique and non-`NULL` | `customers.customer_id` |
| **Alternate key** | Another candidate key not chosen as PK | `customers.email` if unique and mandatory |
| **Foreign key (FK)** | One or more columns referencing an eligible key in the referenced table | `orders.customer_id → customers.customer_id` |

**An FK does not have to point to a PK** in every DBMS: a key or set of columns with appropriate uniqueness can also serve as a reference target, per the DBMS's specific rules. For instance, a system could reference `customers.email` if email is declared as a valid target. However, emails often change; a stable identifier is usually more convenient for long-term links.

### 2.2. Natural Keys and Surrogate Keys

- A **natural key** relies on data with business meaning, such as an organization-managed product code, provided it is truly unique and stable within the appropriate scope.
- A **surrogate key** is created primarily to identify a record, such as `BIGINT IDENTITY` or a UUID, and is not intended to carry business meaning.

Neither key type is universally superior in every circumstance. Surrogate IDs reduce impact when business attributes change; however, appropriate `UNIQUE` constraints are still required to prevent duplicate business data. Whichever key is chosen, **referencing tables must use the identifier value of the right entity**.

## 3. Referential Integrity Constraints

A **referential integrity constraint** states that: any non-`NULL` FK value must match a corresponding row in the referenced target key, according to the FK's matching rules.

In the order model:

> For every row in `orders` with `customer_id = x`, there must be a row in `customers` with `customer_id = x`. If `orders.customer_id` is declared `NOT NULL`, this relationship cannot be left empty.

When the DBMS enforces an FK, key operations are checked as follows:

| Operation | What the DBMS Must Protect |
|---|---|
| **INSERT** an order | The referenced customer must exist; unless `NULL` is allowed or checking is validly deferred |
| **UPDATE** the FK column | The new customer ID must be valid under the constraint |
| **DELETE** a customer | Must not break remaining references; the `ON DELETE` policy dictates behavior |
| **UPDATE** the referenced key | Must not invalidate existing FKs; the `ON UPDATE` policy dictates behavior |

### 3.1. Role of `NULL`

An FK **does not automatically imply a mandatory relationship**. A nullable single-column FK can signify "unknown" or "not applicable." In SQL, `NULL` is not a real identifier and does not require a parent row with ID `NULL`.

For example, `orders.customer_id BIGINT NULL REFERENCES customers(customer_id)` technically permits an order with no customer attached. If business rules require every order to belong to a customer, use **`NOT NULL` together with `FOREIGN KEY`**.

For **composite FKs** spanning multiple columns, the default `MATCH SIMPLE` in PostgreSQL allows skipping the match check whenever **any** referencing component is `NULL`. `MATCH FULL` permits only **all `NULL`** or **all non-`NULL` and matching**. When every component is declared `NOT NULL`, this distinction no longer affects the validity of new rows.

### 3.2. FKs Do Not Solve Every Data Problem on Their Own

An FK verifies **the existence of the reference target**, but it does not guarantee:

- Whether the customer or order satisfies other business rules;
- That the order has not been canceled, the account is active, or the state is valid under complex workflows;
- That data is free of duplicates by business criteria;
- That a user is permitted to read all related records;
- That data across other systems is synchronized simultaneously.

Those requirements may need `CHECK`, `UNIQUE`, transactions, access controls, application logic, or separate synchronization processes.

## 4. Declaring and Testing FKs in PostgreSQL

The examples below use fresh tables in a learning environment. In real deployments, inspect the existing schema and manage changes with migrations. Assume neither table exists yet in schema `public`.

### 4.1. Creating Parent and Child Tables

```sql
CREATE TABLE public.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL
);

CREATE TABLE public.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES public.customers (customer_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);
```

Here, the **referenced/parent table** is `customers`; the **referencing/child table** is `orders`. The terms "parent/child" describe the reference relationship, not business ownership hierarchy or physical storage placement.

The `fk_orders_customer` constraint has an explicit name to aid error reading and metadata inspection. The DBMS ensures FK values are valid at the time the constraint is checked.

### 4.2. Inserting Valid Data

In PostgreSQL, you can retrieve the newly generated key via `RETURNING` and immediately use it to insert an order in the same statement:

```sql
WITH new_customer AS (
    INSERT INTO public.customers (email, full_name)
    VALUES ('an@example.test', 'Nguyễn An')
    RETURNING customer_id
)
INSERT INTO public.orders (customer_id, total_amount)
SELECT customer_id, 150000.00
FROM new_customer
RETURNING order_id, customer_id;
```

This avoids assuming the first ID is always `1`: the ID generator might already have been used or skipped values. When an ID is needed across multiple steps, the application can retain the database-returned ID and execute operations within an appropriate transaction.

### 4.3. Testing a Non-Existent Reference

```sql
-- Assume there is no customer with customer_id = 999999999:
INSERT INTO public.orders (customer_id, total_amount)
VALUES (999999999, 50000.00);
```

When the FK is enforced and the assumption holds, PostgreSQL rejects the operation with a foreign key violation error (SQLSTATE **23503**). A rejected operation never auto-creates a "blank customer" to satisfy the FK.

To inspect valid orders alongside their customers:

```sql
SELECT o.order_id, c.full_name, o.total_amount
FROM public.orders AS o
JOIN public.customers AS c
  ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

**Distinction:** `FOREIGN KEY` is a **data constraint**; `JOIN` is a **query operation combining results**. You can `JOIN` two tables even without an FK declared if you have a matching join condition; conversely, having an FK does not mean the DBMS automatically `JOIN`s whenever reading the child table.

## 5. Representing Relationship Types with FKs

### 5.1. One-to-Many (1:N)

This is the most common pattern: one customer has many orders; each order belongs to one customer.

```text
customers(customer_id PK)
    1 ──────────── 0..N
                orders(order_id PK, customer_id FK NOT NULL)
```

The FK condition ensures **every customer ID on an order exists**. Omitting `UNIQUE` on `customer_id` in the orders table lets multiple orders reference the same customer. The FK does not force every customer to have an order.

### 5.2. One-to-One (1:1)

For example, each customer has at most one extended profile:

```sql
CREATE TABLE public.customer_profiles (
    customer_id BIGINT PRIMARY KEY
        REFERENCES public.customers(customer_id)
        ON DELETE CASCADE,
    preferred_language TEXT,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);
```

`customer_profiles.customer_id` is **both a PK and an FK**. The uniqueness of the PK limits each customer to at most one row in `customer_profiles`. If the model allows a customer without a profile, this is a **0..1 profile per customer** relationship; the FK does not automatically require every customer to have a profile.

Another approach is using an FK column with `UNIQUE` and `NOT NULL` as appropriate. **An FK alone does not create a 1:1 relationship**, because multiple child rows can reference the same parent row.

### 5.3. Many-to-Many (N:M)

For example, an order can carry multiple tags, and a tag can be attached to multiple orders. In the relational model, a **junction/association table** with two FKs is typically used:

```sql
CREATE TABLE public.tags (
    tag_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tag_name TEXT NOT NULL UNIQUE
);

CREATE TABLE public.order_tags (
    order_id BIGINT NOT NULL
        REFERENCES public.orders(order_id)
        ON DELETE CASCADE,
    tag_id BIGINT NOT NULL
        REFERENCES public.tags(tag_id)
        ON DELETE RESTRICT,
    PRIMARY KEY (order_id, tag_id)
);
```

The composite primary key `(order_id, tag_id)` prevents attaching **the same tag twice to the same order**. Two FKs ensure both the order and tag exist. Deleting a tag is set to `RESTRICT` in this example so a tag still in use cannot be deleted; deleting an order is set to `CASCADE` to clean up its associated links. These are **deliberate business choices**, not universal defaults for every N:M relationship.

### 5.4. Self-Referencing Relationships

A table can also contain an FK pointing back to itself; for example, employees and their direct managers:

```sql
CREATE TABLE public.employees (
    employee_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT NULL
        REFERENCES public.employees(employee_id)
);
```

`manager_id NULL` can represent an employee with no direct manager. The FK ensures any non-`NULL` manager ID exists, but **does not automatically ensure the management hierarchy is acyclic** (A manages B and B manages A). Preventing cycles requires additional rules and checks.

## 6. Composite Foreign Keys and Scoped Identifiers

In a **multi-tenant** system, `project_id` might only be unique **within each tenant**. In that case, a project's logical identifier is the pair `(tenant_id, project_id)` rather than `project_id` alone.

```sql
CREATE TABLE public.projects (
    tenant_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    project_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id)
);

CREATE TABLE public.tasks (
    task_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    task_name TEXT NOT NULL,
    CONSTRAINT fk_tasks_project
        FOREIGN KEY (tenant_id, project_id)
        REFERENCES public.projects (tenant_id, project_id)
);
```

For instance, project `(tenant_id=10, project_id=7)` differs from `(tenant_id=20, project_id=7)`. If `tasks` referenced only `project_id`, a task could accidentally be linked to a project in a different tenant. The composite FK forces **the ID pair on the task to match a single project row**, with both columns `NOT NULL`.

**Keep clear:** A composite FK does not mean each individual component must be unique. `project_id` values can repeat across tenants; the **pair** of values is the primary key. Similarly, the FK target columns must be declared in the exact order/scope matching a unique key accepted by the DBMS.

When a composite FK has nullable components, decide on `MATCH SIMPLE`/`MATCH FULL` semantics rather than assuming "one empty component" is a valid reference to an entity.

## 7. Deleting or Updating Referenced Records

Suppose customer `101` already has two orders. If row `customers.customer_id=101` is deleted while those orders still hold `orders.customer_id=101`, the references become **orphan references**. The FK declaration specifies the policy via `ON DELETE` and `ON UPDATE`.

| Policy | When Target Key Is Deleted/Updated | Appropriate Cases and Notes |
|---|---|---|
| `NO ACTION` | Does not automatically change child rows; rejects if a violation remains when the constraint is checked | Default policy in PostgreSQL when no action is specified; checking can be deferred if the constraint is declared deferrable |
| `RESTRICT` | Prevents deleting/updating a target key that is currently referenced | Suitable when historical data must be protected; in PostgreSQL `RESTRICT` cannot be deferred |
| `CASCADE` | Deletes child rows when parent is deleted; updates corresponding FK values when parent key changes | Suitable for child data whose lifecycle depends on the parent; be very cautious with wide cascading deletions |
| `SET NULL` | Sets the child FK column to `NULL` | Use only when the relationship is optional and the column allows `NULL`; incompatible with `NOT NULL` columns |
| `SET DEFAULT` | Sets the FK column to its default value | The default value must also satisfy the FK or allow `NULL`; does not auto-create a valid parent row |

Example of two designs with different semantics:

```sql
-- Option A illustration: forbid deleting a customer who still has orders
FOREIGN KEY (customer_id)
REFERENCES public.customers(customer_id)
ON DELETE RESTRICT

-- Option B illustration: profile table whose lifecycle depends on the customer
FOREIGN KEY (customer_id)
REFERENCES public.customers(customer_id)
ON DELETE CASCADE
```

The two snippets above are only **constraint definition fragments**, not standalone statements to run directly. Option A fits `orders`; Option B fits `customer_profiles`.

No single action choice is universally right for every model. Orders or accounting documents usually require dedicated retention policies; careless `CASCADE` settings can wipe critical historical data. When "soft delete" is needed, a status column like `deleted_at` does not replace proper FK design and read queries for records marked deleted.

### 7.1. Updating Identifier Keys

One reason to prefer stable identifiers is that **changing a target key affects every reference**. With `ON UPDATE CASCADE`, PostgreSQL can update corresponding FKs when the parent key changes. Still, if using a surrogate PK, you generally should not change the PK just to edit business data like names or emails. Whenever an identifier must change, review all relationships, transactions, and external systems outside the DBMS.

### 7.2. Immediate Checking and Deferred Checking

In PostgreSQL, an FK can be declared `DEFERRABLE` to allow deferring constraint checking until the end of a transaction, which is helpful for certain cyclic updates or multi-step data transformations.

```sql
-- Example declaration of a deferrable FK:
CONSTRAINT fk_child_parent
FOREIGN KEY (parent_id)
REFERENCES parent(parent_id)
DEFERRABLE INITIALLY DEFERRED
```

This is also a definition fragment inside `CREATE TABLE` or `ALTER TABLE`, not a standalone command. The constraint is checked when enforcement time arrives, typically at transaction commit; **deferring checks does not mean skipping referential integrity**. Not all `ON DELETE`/`ON UPDATE` actions can be deferred identically, and specific behavior varies across DBMSs.

## 8. FK, JOIN, Indexes, and Performance: Related Yet Distinct

| Mechanism | Primary Goal | What Not to Infer |
|---|---|---|
| `PRIMARY KEY` / `UNIQUE` | Ensure target values are unique per key rules | Does not by itself describe all business relationships |
| `FOREIGN KEY` | Protect the existence of referenced records | Does not make the child column unique or automatically add all indexes |
| `JOIN` | Combine data across sources in a query | Does not require an FK to run; JOIN creates no constraint |
| `INDEX` | Speed up certain lookup, filter, join, or sort operations | Does not replace an FK; creating an index does not guarantee every query uses it |

In PostgreSQL, declaring a PK or `UNIQUE` constraint normally creates an index to enforce it, whereas **an FK does not automatically create an index on the child table's referencing column**. For a large `orders` table, you may consider:

```sql
CREATE INDEX idx_orders_customer_id
ON public.orders (customer_id);
```

This index can assist `JOIN`s, filtering by customer ID, and FK checks involving the child table. However, it consumes disk space and adds write overhead; decisions should be based on data volume, selectivity, execution plans, and workload. You can use `EXPLAIN` to inspect expected plans.

With a composite FK `(tenant_id, project_id)`, index column order and actual query predicates also affect efficiency. Do not equate "has a constraint" with "has an optimal index."

## 9. Referential Integrity Across Transactions and Schema Changes

### 9.1. Writing Multiple Tables in One Transaction

For example, creating a customer and an order involves multiple operations, requiring **atomicity**: if one step fails, the application generally wants related steps rolled back. Relational DBMSs support transactions to bind the commit/rollback of these operations.

```sql
BEGIN;

-- Insert customer, retrieve customer_id via RETURNING.
-- Use the retrieved customer_id to insert the corresponding order.

COMMIT;
```

This is an illustrative operational skeleton. Real applications pass ID values between statements or use CTEs as shown in section 4.2. FK verification follows transaction rules and constraint deferral modes; the DBMS uses concurrency control mechanisms to protect references against competing deletes/inserts.

### 9.2. Adding an FK to Existing Data

When a system already contains legacy data, adding an FK can fail if orders reference customers absent from `customers`. You can detect **orphan references** with:

```sql
SELECT o.order_id, o.customer_id
FROM public.orders AS o
LEFT JOIN public.customers AS c
  ON c.customer_id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.customer_id IS NULL;
```

When data is completely protected by an active FK, the ideal result is **zero rows**. This query is especially helpful before enabling a constraint on a legacy table or validating imported data. Do not blindly delete orphan rows without understanding their root cause and retention requirements.

PostgreSQL supports adding an FK as `NOT VALID` followed by `VALIDATE CONSTRAINT` to separate enforcing the constraint on new changes from validating existing rows. Lock implications, table scan duration, and migration impact must be evaluated for your DBMS version and real workload.

### 9.3. Inspecting Declared Foreign Keys

You can view FK definitions in PostgreSQL via the system catalog:

```sql
SELECT conname AS constraint_name,
       pg_get_constraintdef(oid) AS definition
FROM pg_catalog.pg_constraint
WHERE contype = 'f'
  AND conrelid = 'public.orders'::regclass
ORDER BY conname;
```

The output shows the FK constraints declared on `public.orders`, including referencing columns, target table, and actions if included in the definition. This interface is PostgreSQL-specific. Other DBMSs have different metadata tables/views; some standard metadata can be queried via `information_schema`, with support varying by system.

## 10. Relationship Between FKs and Normalization

Normalizing a relational model reduces duplication and write anomalies. For instance, instead of copying `customer_name` and `email` into **every order**, you separate customer details into `customers`, while `orders` keeps `customer_id` as an FK.

This design helps:

- Update a customer's email in **one place** rather than editing every order;
- Prevent multiple orders from storing conflicting copies of customer information;
- Clearly express the relationship between the two entity types;
- Use constraints to block links to nonexistent customers.

However, **an FK does not by itself guarantee the database is normalized**. A table can have an FK and still contain unnecessary duplicate data or improper functional dependencies. Conversely, in analytical systems, people sometimes intentionally store aggregated/denormalized data to optimize reads; in those cases, synchronization and data semantics must be explicitly managed.

## 11. When References Span Beyond a Single Relational Database

### 11.1. NoSQL and Logical References

In document or key-value databases, data can be **embedded** or store an identifier referencing another document:

```json
{
  "orderId": "5001",
  "customerId": "101",
  "totalAmount": 150000
}
```

`customerId` is a reference **by application design**. The presence of this field **does not imply** that the DBMS enforces an FK constraint as PostgreSQL does. NoSQL products vary in consistency guarantees, validation, and transaction capabilities. Without DBMS-level referential constraints, the application or data pipeline must explicitly handle orphan records, updates, and deletions.

### 11.2. Multiple Services and Multiple Databases

If the order service and customer service use **two independent databases**, an FK in one database generally cannot directly verify that a row in the other database exists. Relationships may instead rely on cross-service identifiers, APIs, events, eventual-consistency checks, compensating workflows, and data deletion policies.

Principles to consider:

- Choose **stable, scope-unambiguous** identifiers, especially in multi-tenant environments;
- Identify which system is the **source of truth** for identifiers and records;
- Specify the timing and consistency level required when creating/updating/deleting references;
- Design strategies for delayed events, deleted entities, and synchronization failures;
- Do not claim DBMS-level referential integrity when only application-level agreements exist.

## 12. Common Misconceptions

| Incorrect Statement | Accurate Understanding |
|---|---|
| "Two columns with the same name automatically form a foreign key." | An FK constraint exists only when declared and enforced by the DBMS; column names can differ. |
| "An FK must be unique on the child table." | Single-column FKs normally allow repeats; for 1:1, add `UNIQUE` or use the PK itself as the FK. |
| "An FK always requires a value." | Add `NOT NULL` if mandatory; optional references can accept `NULL`. |
| "An FK can only reference a PK." | Depending on the DBMS, an eligible unique key can also be an FK target. |
| "Having an FK makes JOIN queries fast." | Performance depends on indexes, data, statistics, and query plans. |
| "Setting CASCADE on every relationship makes things simpler." | Can cause unintended cascading deletions and violate data retention requirements. |
| "Having an FK constraint means all business rules are correct." | An FK only protects reference validity per the declared constraint. |
| "A `customerId` field in JSON is equivalent to a SQL FOREIGN KEY." | It may only be a logical reference; enforcement depends on the technology. |

## 13. Applied Exercise

**Scenario:** A learning platform stores `students`, `courses`, and `enrollments`. Each student can enroll in many courses; each course has many students. Every enrollment must link to an existing student and an existing course.

**Tasks:**

1. Design PKs, FKs, and duplicate-enrollment prevention constraints for the three tables.
2. Explain which 1:N relationships make up the N:M relationship.
3. If a course is deleted, compare `ON DELETE RESTRICT` and `ON DELETE CASCADE` on the enrollments table. When is history retention needed?
4. A row `enrollments(student_id=12, course_id=800)` is inserted when `course_id=800` does not exist yet. What happens if the FK is enforced?
5. If `courses` is moved to a separate database owned by another service, does the DBMS still automatically enforce cross-service FKs? What additional mechanisms are needed?

<details>
<summary>Suggested Answer</summary>

A minimal relational design:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_title TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL
        REFERENCES students(student_id) ON DELETE RESTRICT,
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id) ON DELETE RESTRICT,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, course_id)
);
```

1. `students.student_id` and `courses.course_id` are PKs. The corresponding two columns on `enrollments` are FKs; the composite PK `(student_id, course_id)` prevents enrolling in the same course multiple times in this design. If re-enrollment across terms is permitted, add an enrollment sequence/ID or a term-based key.
2. One student has many enrollment rows; one course has many enrollment rows. Two 1:N relationships through `enrollments` form the N:M relationship between students and courses.
3. `RESTRICT` keeps the course if enrollments still exist; `CASCADE` deletes related enrollment records when the course is deleted. If enrollment records serve as historical learning evidence, a retention, deactivation, or archival model is typically needed rather than bulk deletion; exact policy depends on business requirements.
4. The DBMS rejects the operation if no `courses.course_id=800` row exists at constraint check time (unless in a valid deferred-checking transaction context).
5. You cannot automatically rely on one database's FK to verify objects inside an independent service's database. You need identifier contracts, verification mechanisms, event/deletion handling, and data reconciliation according to consistency requirements.

</details>

## 14. Summary

- **Identity** tells who/what a row is; **reference** tells which entity that row relates to.
- A **primary key** or eligible unique key defines the reference target; a **foreign key** keeps references pointing to valid targets under DBMS rules.
- FKs are used for 1:N, 1:1 (with uniqueness), N:M (via a junction table), self-referencing relationships, and composite identifiers.
- `ON DELETE`/`ON UPDATE` should be chosen according to data lifecycle; `CASCADE`, `RESTRICT`, and `SET NULL` carry very different business meanings.
- FKs differ from `JOIN`s, indexes, `NOT NULL`, and access permissions; combine mechanisms properly to protect data and operate efficiently.
- When references cross beyond a single DBMS's constraint boundary, the design must explicitly specify how relationships are maintained and desynchronization is resolved.

Understanding foreign keys thoroughly helps learners design tightly linked tables, avoid orphan references, read SQL queries more accurately, and safely evaluate write, delete, or data-model change operations.
