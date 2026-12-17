# Mapping One-to-Many Relationships with Foreign Keys

In an online store, **one customer can place many orders**, while **each order belongs to exactly one customer**. From this business statement, we must design tables so the database knows which order belongs to which customer, prevents references to nonexistent customers, and allows querying from a customer to all of their orders.

This is a **one-to-many (1–N)** relationship. The most common mapping in a relational database is placing a **foreign key (FK) on the "many" side table**, pointing to the primary key or an appropriate unique key on the "one" side table.

This lesson belongs to the **Relational Design** chapter of the **DATABASE_FUNDAMENTALS** module. It connects the entity–relationship model with table structures, keys and integrity constraints, basic SQL, `JOIN`, indexes, transactions, and choices made when operating systems with many related records.

## 1. Understanding "One" and "Many" in Business Requirements

Let us start with two questions:

- **Looking from a customer to orders:** how many orders can be found? **Zero, one, or many orders** (0..N).
- **Looking from an order to customers:** how many customers placed the order? Under this assumption, **exactly one customer** (1).

These numbers represent **cardinality**; the 0/1 notation at the start of the range also indicates **optionality** (optional or mandatory participation).

| Reading Direction | Rule | Cardinality |
| --- | --- | --- |
| Customer → Order | A newly registered customer may have placed no orders yet; another customer has placed 12 orders. | **0..N** |
| Order → Customer | Every recorded order must have one valid customer. | **1..1** |

ER diagram using crow's foot notation:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    CUSTOMERS {
        bigint customer_id PK
        string full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
        string status
    }
```

The symbol next to `CUSTOMERS` means **exactly one** customer per order; next to `ORDERS` means **zero or many** orders per customer. The names `CUSTOMERS`/`ORDERS` are just illustrative table names; what matters is that **business rules are accurately expressed in both directions**.

**Distinction:** the 1–N relationship here does not mean every customer must have at least one order. If the problem requires "VIP customers must have placed an order," an additional check mechanism is needed; a foreign key from orders to customers **does not automatically ensure each customer has children**.

## 2. Why Does the Foreign Key Live on the "Many" Side?

Suppose we have the following data:

**Table `customers` (the one side):**

| customer_id | full_name |
| ---: | --- |
| 10 | Lan |
| 20 | Minh |
| 30 | Hoa |

**Table `orders` (the many side):**

| order_id | customer_id | status |
| ---: | ---: | --- |
| 501 | 10 | confirmed |
| 502 | 10 | shipped |
| 503 | 20 | draft |

Orders 501 and 502 both belong to customer 10. Order 503 belongs to customer 20. Customer 30 has no orders yet.

**A single column `orders.customer_id` is enough to represent the relationship:** each order row stores the ID of the customer it belongs to. Multiple order rows can share the same customer ID, while each order row has only **one `customer_id` value** under this model.

```text
customers                      orders
-------------                  -----------------------
customer_id PK                 order_id PK
10  Lan            <---------- 501 | customer_id = 10
                    <---------- 502 | customer_id = 10
20  Minh           <---------- 503 | customer_id = 20
30  Hoa                       (no orders yet)
```

### 2.1. Avoid Repeating Columns on the One Side

The following design is **inflexible**:

```text
customers(
  customer_id,
  full_name,
  order_id_1,
  order_id_2,
  order_id_3
)
```

It imposes an arbitrary assumption of "at most three orders per customer," creates many empty cells, causes trouble when a customer places a fourth order, and complicates querying and integrity checks. You also should not store a string `'501,502'` in a column of `customers` and treat it as a full relationship: the DBMS struggles to enforce foreign keys on individual string elements, and searching or updating becomes error-prone.

The relational solution is to make **each order a row in the `orders` table**, carrying a foreign key `customer_id`. A customer's order count is represented by **the number of referencing child rows** rather than repeating columns.

### 2.2. What Does a Foreign Key Reference?

A **foreign key** holds values that must correspond to a referenceable key in the parent table, usually the **primary key** or a **unique key** meeting DBMS requirements.

In the example:

- `customers.customer_id` is the **primary key (PK)**: unique, non-`NULL` in the customers table.
- `orders.order_id` is the **order table's own primary key**.
- `orders.customer_id` is the **foreign key (FK)** referencing `customers.customer_id`.
- `orders.customer_id` **does not need to be unique**: different orders must be allowed to point to the same customer.

This leads to a practical principle: **each table must separately define the key identifying its own rows and the key used to link to another table**. A column can be both PK and FK in certain other models, but that is not the typical 1–N pattern.

## 3. Mapping to SQL Tables

Below is an illustrative SQL schema on a relational DBMS supporting `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, and `CHECK`, such as PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('draft', 'confirmed', 'shipped')),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

The foreign key is placed on **`orders`**, the N side. The `FOREIGN KEY (...) REFERENCES ...` clause creates **referential integrity**:

- If `orders.customer_id = 10`, then `customers` must have `customer_id = 10`, according to the DBMS's checking mechanism.
- You cannot assign `orders.customer_id = 999` if customer 999 does not exist, except under valid deferred constraint mechanisms supported by the DBMS, which still must hold at the required check time.
- `customer_id BIGINT NOT NULL` forces **every order to have a customer ID** in this design.
- Do not write `UNIQUE (customer_id)` on `orders`: doing so would prevent a customer from having more than one order, breaking the 1–N semantics.

You can write a short inline foreign key right after the column declaration:

```sql
customer_id BIGINT NOT NULL REFERENCES customers(customer_id)
```

Both declarations express the same single-column relationship. For **multi-column composite foreign keys**, the `FOREIGN KEY (col1, col2)` form is usually easier to spot and less error-prone.

### 3.1. Inserting Data and Observing Constraints

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (10, 'Lan'),
    (20, 'Minh'),
    (30, 'Hoa');

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES
    (501, 10, '2026-12-10 09:00:00', 'confirmed'),
    (502, 10, '2026-12-11 14:20:00', 'shipped'),
    (503, 20, '2026-12-12 10:00:00', 'draft');
```

Afterwards, the insert:

```sql
-- Illustrating an operation rejected because customer_id = 999 does not exist:
INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES (504, 999, '2026-12-12 15:00:00', 'draft');
```

will violate the foreign key in a DBMS enforcing constraints. That mechanism prevents **orphan orders**: an order pointing to a nonexistent customer.

If order 503 needs to be transferred from customer 20 to customer 10, assuming business rules permit ownership transfer, the update is:

```sql
UPDATE orders
SET customer_id = 10
WHERE order_id = 503;
```

The foreign key checks that customer 10 **exists**, but does not by itself evaluate "whether the operator has permission to transfer the order" or "whether a paid order is allowed to be transferred." Those rules must be enforced in the business layer and appropriate transaction/authorization mechanisms.

## 4. How Do Mandatory 1–N and Optional 1–N Differ?

Two common situations:

1. **Every order must belong to a customer:** the orders table contains `customer_id NOT NULL`.
2. **An employee may not yet be assigned to a department:** the employees table contains `department_id` **allowing `NULL`**.

### 4.1. Example: An Employee Allowed to Have No Department Yet

```sql
CREATE TABLE departments (
    department_id BIGINT PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    department_id BIGINT,
    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);
```

Here:

- A department can have **0..N employees**.
- An employee can belong to **0..1 departments**.
- `employees.department_id IS NULL` can represent "unassigned" per defined rules.
- If `department_id` is non-`NULL`, that value must point to a valid department.

```mermaid
erDiagram
    DEPARTMENTS |o--o{ EMPLOYEES : "may_assign"
```

The optionality symbol on the `DEPARTMENTS` side indicates that an employee may **have no department**. Do not look only at the presence or absence of a foreign key while ignoring `NOT NULL`, because `NOT NULL` is what changes the minimum parent cardinality constraint on a simple FK relationship.

### 4.2. Does NULL Mean "No Parent" or "Unknown Parent"?

SQL only expresses that **no specific value is defined** in the column. For `employees.department_id`, the business may define it as "unassigned." If you need to distinguish "unassigned," "in transfer," and "missing input data," a dedicated status may be required.

In a **single-column** foreign key, a child row with a `NULL` FK is generally accepted if the column allows `NULL`: the constraint does not require a corresponding parent row for a missing value. For multi-column composite FKs, `NULL` checking behavior also depends on the DBMS's `MATCH` rules; see the composite key section.

### 4.3. Asymmetric Two-Way Constraints

| Business Rule | Simple Representing Constraint | Automatically Guaranteed? |
| --- | --- | --- |
| Order must have a customer | `orders.customer_id NOT NULL` combined with FK. | **Yes**, for the customer's existence. |
| One order cannot have two customers via this FK column | Each order row holds one `customer_id` value. | **Yes** under the chosen model. |
| One customer can have many orders | No `UNIQUE` placed on `orders.customer_id`. | **Possible**, DBMS imposes no single-order limit. |
| One customer must have at least one order | No equivalent simple condition inside the order's FK. | **No**; requires additional checking. |
| Only active employees can be assigned orders | FK to employees confirms **existence**, not status. | **No**; requires business rules. |

**Summary:** an FK protects the **child → existing parent** direction. It does not prove every parent has a child, or that every parent–child pair is valid under dynamic business conditions.

## 5. When Does UNIQUE Distort Multiplicity?

Compare two declarations:

```sql
-- Allows multiple orders belonging to the same customer:
customer_id BIGINT NOT NULL REFERENCES customers(customer_id)

-- Adding the following constraint will PREVENT a customer from having multiple orders:
UNIQUE (customer_id)
```

Because `UNIQUE(customer_id)` forbids two order rows from using the same non-`NULL` customer ID, a customer can have **at most one** order in the table. That is an at-most 1–1 relationship from customer to order, **no longer 1–N** as originally intended.

`UNIQUE(order_id, customer_id)` **does not substitute for** `UNIQUE(customer_id)`: because `order_id` is already unique, the pair is also unique, yet **does not limit** how many orders a customer can place.

A quick design check: **try inserting two child rows with the same FK and different PKs**. If the business allows it but the DDL rejects it, check whether a `UNIQUE` constraint, composite primary key, or other condition accidentally locked down the "many" side.

## 6. Querying from the Many Side to the One Side and Vice Versa

### 6.1. From Orders to Customers: INNER JOIN

```sql
SELECT
    o.order_id,
    o.status,
    c.customer_id,
    c.full_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

On the sample data before running the `UPDATE` transferring order 503, the result is:

| order_id | status | customer_id | full_name |
| ---: | --- | ---: | --- |
| 501 | confirmed | 10 | Lan |
| 502 | shipped | 10 | Lan |
| 503 | draft | 20 | Minh |

In a mandatory relationship with valid FKs, each order joins to exactly one customer by a unique key. Do not join on `full_name`: names can collide or change.

### 6.2. From Customers to Orders: LEFT JOIN to Keep Parents Without Children

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id | status |
| ---: | --- | ---: | --- |
| 10 | Lan | 501 | confirmed |
| 10 | Lan | 502 | shipped |
| 20 | Minh | 503 | draft |
| 30 | Hoa | NULL | NULL |

Because customer 30 **has no orders**, `LEFT JOIN` still retains that customer and fills `NULL` in the right-hand columns. By contrast, `INNER JOIN` will **not** display customer 30.

**Note:** `LEFT JOIN` can produce multiple rows for a customer with multiple orders; this is the natural result of a 1–N relationship, not an indication that `customers` contains multiple records for customer 10.

### 6.3. Counting Children: COUNT(*) vs. COUNT(Child Key)

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

| customer_id | full_name | order_count |
| ---: | --- | ---: |
| 10 | Lan | 2 |
| 20 | Minh | 1 |
| 30 | Hoa | 0 |

Use `COUNT(o.order_id)` because the order primary key column is **non-`NULL` on real child rows**. For a customer with no orders, the row produced by `LEFT JOIN` has `o.order_id IS NULL`, so the count is 0. If `COUNT(*)` were used, customer 30 would be counted as **1 joined result row** despite having no real orders.

### 6.4. Finding Only Parents Without Children: NOT EXISTS

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

The result is customer **30 — Hoa**. This is the "no order exists for customer" problem, well suited to `NOT EXISTS`; avoid relying on `NOT IN` when a right-hand column may contain `NULL`.

## 7. Deleting or Changing a Parent Key: Referential Integrity Policies

Suppose we want to delete customer 10, who has two orders. The DBMS must be configured to know whether to **block**, **delete related orders**, or **unlink** them. This choice is not merely syntax; it is a decision about **business data lifecycle and retention**.

Common foreign key actions:

| Action | When Deleting a Parent Row | When Typically Considered |
| --- | --- | --- |
| `ON DELETE RESTRICT` | Blocks parent deletion if referencing children remain. | Orders/logs must keep history tied to the customer without losing links. |
| `ON DELETE NO ACTION` | If an FK violation remains at the required check time, the operation cannot complete. | Integrity control is needed; check timing may differ from `RESTRICT` when the DBMS supports deferred constraints. |
| `ON DELETE CASCADE` | Deletes related child rows in the same operation per DBMS mechanics. | Dependent items only make sense while the parent exists, such as certain auxiliary records or temporary lines. |
| `ON DELETE SET NULL` | Sets the child's FK to `NULL`. | Optional relationship where children are allowed to exist without a parent. |
| `ON DELETE SET DEFAULT` | Assigns the default value to the child's FK. | Only suitable if supported by the DBMS and the default value satisfies the FK; rarely the default choice. |

### 7.1. Example of Protecting Order History

```sql
CREATE TABLE orders_restrict_demo (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
        ON DELETE RESTRICT
);
```

If this demo table has an order pointing to customer 10, deleting customer 10 is blocked by this FK. Do not infer that this forbids deleting customers who have orders in **every table**: the outcome depends on existing FKs and actual data.

**Financial orders or audit data should generally not be mass-deleted when deleting a customer.** Design a retention policy, hide/remove personal data compliantly, anonymize where appropriate, and preserve history rather than picking `CASCADE` out of habit.

### 7.2. Example of an Optional Relationship with SET NULL

```sql
CREATE TABLE employee_assignments_demo (
    assignment_id BIGINT PRIMARY KEY,
    employee_id BIGINT NOT NULL,
    department_id BIGINT,
    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
        ON DELETE SET NULL
);
```

If a department is deleted, the `department_id` reference on related rows can be set to `NULL`, while assignment rows continue to exist. `SET NULL` only works if the column actually allows `NULL` and other constraints do not forbid it.

**Do not write `ON DELETE SET NULL` on `orders.customer_id NOT NULL` intending to keep orders while dropping the customer**, because `NOT NULL` makes the post-delete state invalid; redesign the business logic rather than just changing one keyword.

### 7.3. ON UPDATE Also Needs a Decision

If a customer identifier is changed in the DBMS, `ON UPDATE RESTRICT`/`NO ACTION`, `CASCADE`, and other supported actions determine how children are checked/updated. However, internal primary keys are usually designed to be **stable**, so the simplest approach is often **not changing the key**, only changing customer attributes.

Do not use `ON UPDATE CASCADE` as an excuse to frequently mutate IDs that external systems, URLs, log records, or data warehouses are referencing. FK mechanisms only manage references **within the DBMS and declared constraints**.

## 8. 1–N Relationships and Transactions: Operations That Must Be Consistent

Suppose the application creates a **new customer and their first order**. Because `orders.customer_id` references `customers.customer_id`, the normal order of operations is **create customer first, then create order**, or use deferred constraint handling if supported by the DBMS and workflow.

Illustrative example inside a transaction:

```sql
BEGIN;

INSERT INTO customers (customer_id, full_name)
VALUES (40, 'Bình');

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES (505, 40, '2026-12-13 08:00:00', 'draft');

COMMIT;
```

If the second operation fails and the transaction is **ROLLED BACK**, customer creation can also be undone under DBMS transaction rules, avoiding partial data unwanted by the workflow. In real applications, handle errors and rollbacks explicitly; do not assume every statement in every configuration automatically forms a multi-step transaction.

### 8.1. FKs Do Not Automatically Check All "Parent–Child" Conditions

For example, an order may only be created for an **active customer**. The FK confirms a matching customer row exists, but does not check the `active` attribute or whether the acting user has permission to create the order. Business checks may live in the service layer, triggers, stored procedures, or another DBMS mechanism depending on architecture.

If the rule must hold under concurrent access, design appropriate isolation levels, locking/synchronization, or atomic operations to prevent the customer from being deactivated between the application's check and order insertion.

### 8.2. Can a Parent Without Children Be Deleted?

With `RESTRICT`, a customer **with no orders** can usually be deleted if no other constraints block it. A customer **with orders** will be blocked. If the application wants to "soft delete" a customer, a `deleted_at` or `is_active` state can be added instead of physical deletion, but note: **the FK still points to an existing parent row**, even when that row is marked inactive.

### 8.3. When Importing Legacy Data

If `orders` already contains rows referencing nonexistent `customer_id` values, adding an FK to an existing populated table may fail or require a validation step depending on DBMS mechanics. Check for orphan data, list invalid records, identify the source of truth, and migrate in a controlled manner. Do not invent fake customers just to "pass the constraint" if doing so distorts business semantics.

## 9. Indexing Foreign Keys: Correct Data Is Not Necessarily Fast Enough

The parent table's primary key usually has an index created by the DBMS by design. However, **there is no general guarantee that the DBMS automatically creates an index on every foreign key in child tables**. Querying from customer to orders, parent deletion checks, or joins can benefit from an index on the N-side FK.

For example, the system frequently runs:

```sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 10
ORDER BY ordered_at DESC, order_id DESC;
```

You might consider:

```sql
CREATE INDEX idx_orders_customer_ordered
ON orders(customer_id, ordered_at DESC, order_id DESC);
```

This index is **suggested for evaluation**, not mandatory for every table. The optimizer may use it to filter by `customer_id` and satisfy ordering by `ordered_at`/`order_id`, depending on the DBMS, data, and execution plan.

| Consideration | Impact |
| --- | --- |
| Table with very many orders across many customers | An index on `customer_id` can help filtering and joining. |
| Table with few records | A table scan is sometimes cheaper than using an index. |
| Frequently viewing a customer's newest orders | A composite index including timestamp columns can be useful. |
| Heavy inserts/updates | Adding indexes increases write cost and storage size. |
| Deleting or updating parent keys | The DBMS must check child references; an appropriate index can reduce check work. |

Conclude via **testing and `EXPLAIN`/execution plans on the actual DBMS**, rather than assuming an FK automatically makes queries fast or implies an index.

## 10. Important Variant: Composite Foreign Keys in Multi-Store Systems

Suppose each store assigns **local** customer numbers, so Store A and Store B can both have `customer_no = 10`. Storing only `orders.customer_no` is then insufficient to identify a customer system-wide. The 1–N relationship must be identified by a **pair of values**.

```sql
CREATE TABLE store_customers (
    store_id BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    PRIMARY KEY (store_id, customer_no)
);

CREATE TABLE store_orders (
    store_id BIGINT NOT NULL,
    order_no BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    PRIMARY KEY (store_id, order_no),
    FOREIGN KEY (store_id, customer_no)
        REFERENCES store_customers(store_id, customer_no)
);
```

Points to note:

1. The customers table has composite key `(store_id, customer_no)`.
2. The orders table has its own key `(store_id, order_no)`, so order numbers only need to be unique **within a store**.
3. The composite FK `(store_id, customer_no)` requires the order to point to a **customer in the same store**, not accidentally linking Store A's customer 10 to Store B's customer 10.
4. Both `store_id` and `customer_no` are `NOT NULL`, avoiding missing-data semantics in a mandatory relationship.

### 10.1. NULL in Composite Foreign Keys

In SQL, for a composite FK where one or more columns allow `NULL`, checking behavior depends on the matching rule (*MATCH*) and DBMS support. Under common `MATCH SIMPLE`, if **any component of a composite FK is `NULL`**, the constraint may not require a matching parent record. `MATCH FULL` has stricter rules for partially `NULL` combinations, though support varies by system.

Therefore, for a **mandatory** relationship, the clearest and safest approach is declaring **`NOT NULL` on every composite FK component**, in addition to checking DBMS capabilities.

### 10.2. Foreign Keys Are Not Enough to Protect All Tenant Boundaries

A composite FK helps protect valid per-store links within the **declared schema**. However, it does not replace **tenant-level access control**, input filtering, or authorization policies. The backend must still ensure an account in Store A cannot access Store B's orders by guessing key tuples.

When loading data into an analytical warehouse, also preserve sufficient scope identifiers or source info; `order_no` alone could cause orders from two stores to be merged by mistake.

## 11. Cases Where You Should Not Rush into a Simple One-to-Many FK

### 11.1. When One Child Can Relate to Multiple Parents

"A student takes many courses; a course has many students" is **N–N**, which cannot be fully represented by a single column `courses.student_id` or `students.course_id` when multiple links are needed.

The standard approach is adding a **junction table**:

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);
```

This is an illustrative pattern **assuming `students` and `courses` already exist** with matching keys. The junction table turns an N–N relationship into **two 1–N relationships** to store each link.

If students can re-enroll across multiple terms, `PRIMARY KEY (student_id, course_id)` may not suffice; add a term/attempt or give each enrollment event an ID.

### 11.2. When the Relationship Needs to Store History

If an employee can transfer departments multiple times, `employees.department_id` only describes the **current department**. To know history, you may need `employee_department_history(employee_id, department_id, valid_from, valid_to)`.

Each history row also has FKs to employee and department, but you must also define the **history row key**, effective-date rules, and whether overlapping intervals are permitted.

### 11.3. When a One-to-Many Rule Changes Over Time

For instance, initially "each project has exactly one manager," later becoming "a project has multiple managers by role." Keeping a single `manager_id` in `projects` loses the ability to represent the new requirement. Clearly establish **multiplicity at design time**, and watch for signs it might evolve into N–N or a historical relationship.

You do not necessarily need to create a junction table upfront for every relationship that might change; what matters is understanding **the 1–N assumption being applied** and the consequences if that assumption stops holding.

## 12. Common Design and Query Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting `order_id_1`, `order_id_2`, ... in the customers table. | Fixed order count limit, hard to search and validate. | Put `customer_id` as an FK in each order row. |
| Storing child ID lists as a CSV string. | Hard to apply foreign keys, join, or edit individual links. | Each row on the N side carries one FK. |
| Placing `UNIQUE (orders.customer_id)`. | Each customer can have at most one order. | Remove UNIQUE on the FK if business allows multiple orders. |
| Forgetting `NOT NULL` when children must have a parent. | Orders without a customer can exist. | Declare `NOT NULL` combined with FK. |
| Assuming an FK ensures every parent has at least one child. | Customers with zero orders remain valid. | Add business checks or extra constraint mechanisms if needed. |
| Using `INNER JOIN` to list all customers. | Drops customers who have not placed orders. | Use `LEFT JOIN` when parents without children must be kept. |
| Using `COUNT(*)` after `LEFT JOIN` to count orders. | Parents without children get counted as 1. | Use `COUNT(child.pk)`. |
| Using `CASCADE` by default for historical transactions. | Can mass-delete data that should be retained. | Define lifecycle policies first. |
| Using `SET NULL` on a `NOT NULL` FK. | Post-delete state violates constraint. | Only use when the link is optional and the column is nullable. |
| Assuming FKs auto-create child indexes on all DBMSs. | Queries and parent-delete checks may be slow. | Evaluate indexes based on workload, stats, and execution plans. |
| Using local IDs without store/tenant scope. | Links mistakenly to customers from another source. | Use composite FKs or globally managed identifiers. |
| Replacing FKs with UI validation. | Other requests or concurrent processes can write bad data. | Use DBMS constraints combined with business checks. |

## 13. Self-Check Process When Mapping 1–N

Before creating tables, use this checklist:

1. **Name the two entity types:** e.g., `Customer` and `Order`.
2. **Write rules in both directions:** how many orders can a customer have; how many customers can an order have?
3. **Determine mandatory vs. optional:** must an order have a customer, or can it be unassigned?
4. **Identify each table's identifying key:** `customers.customer_id` and `orders.order_id`.
5. **Place the FK on the N side:** `orders.customer_id`; point to an appropriate key on the 1 side.
6. **Define `NOT NULL`, `UNIQUE`, `CHECK`:** do not accidentally create 1–1; control missing values.
7. **Design delete and key-change behavior:** keep history, allow unlinking, or cascade delete?
8. **Test sample queries:** order → customer with `JOIN`; customer → all orders with `LEFT JOIN`; parents without children with `NOT EXISTS`.
9. **Identify indexes to benchmark:** querying by FK, sorting by time, data volume, and write frequency.
10. **Test edge cases:** two children with same parent, parent without children, child pointing to bad parent, `NULL` FK, deleting parent with children, duplicate IDs across tenants.

If a valid business scenario **cannot be recorded in the table** or an invalid scenario **can still be written undetected**, go back and inspect multiplicity, optionality, and related constraints.

## 14. Practice Exercises with Solutions

### Exercise 1 — Choosing Which Side Holds the Foreign Key

"An author can write many posts; each post has exactly one author." Which table should hold the FK?

**Answer:** place `posts.author_id` in the `posts` table (many side), pointing to `authors.author_id` (one side), and declare `NOT NULL` if posts must have an author.

### Exercise 2 — Distinguishing 0..N and 1..N

A customer newly creates an account and has no orders yet. Does this violate `orders.customer_id NOT NULL REFERENCES customers(customer_id)`?

**Answer:** No. The FK checks that **each order has a valid customer**, not that **every customer must have an order**. A customer with 0 orders is valid under 0..N rules.

### Exercise 3 — Spotting UNIQUE Breaking Multiplicity

In the orders table, a developer writes:

```sql
customer_id BIGINT NOT NULL UNIQUE
    REFERENCES customers(customer_id)
```

What happens when a customer places a second order?

**Answer:** Inserting the second order with the same `customer_id` is blocked by the `UNIQUE` constraint. If the business requires 1–N, do not put a single-column UNIQUE on this FK.

### Exercise 4 — Choosing the Right JOIN

Requirement: list **all customers**, including customers with no orders yet, along with order IDs if any. Choose `INNER JOIN` or `LEFT JOIN`?

**Answer:** `LEFT JOIN` from `customers` to `orders`; it keeps left-side rows without matching child rows and returns `NULL` for order columns. A customer with multiple orders appears in multiple result rows.

### Exercise 5 — Counting Orders Correctly

In the sample data, customer Hoa has 0 orders. Why does `COUNT(*)` after `LEFT JOIN` return 1 for her, and what must it be changed to?

**Answer:** `LEFT JOIN` produces **one result row** for Hoa with `NULL` in `orders` columns. `COUNT(*)` counts that result row; use `COUNT(o.order_id)` to count only real orders.

### Exercise 6 — Deleting a Parent

An order has financial value requiring history retention. Why can `ON DELETE CASCADE` from customer to order be dangerous?

**Answer:** Deleting a customer will cascade-delete related orders, potentially losing historical records. Choose an appropriate policy such as restricting physical deletion, soft delete, controlled handling of personal data, or a history-preserving model per applicable rules.

### Exercise 7 — Optional FK

An employee does not yet belong to any department but must still exist in the system. Write the appropriate column and FK definition.

**Illustrative answer:**

```sql
department_id BIGINT,
FOREIGN KEY (department_id)
    REFERENCES departments(department_id)
```

Do not add `NOT NULL` to `department_id`. If a value is present, it must point to a valid department; if `NULL`, then under this model the employee is unassigned.

### Exercise 8 — Composite Foreign Keys

Two stores both have `customer_no = 10`. An order from Store A must link to Store A's customer 10. Is an FK on `customer_no` alone enough?

**Answer:** No, if customer numbers are only unique within each store. Use the tuple `(store_id, customer_no)` to reference the matching composite key, or use a clearly managed global customer identifier.

### Exercise 9 — Missing Business Constraint

The system requires **every `confirmed` order to have at least one line item**. `order_items` already has an FK to `orders`. Is the condition guaranteed?

**Answer:** Not yet. The FK ensures **if a line item exists, the referenced order exists**, not that a confirmed order has at least one line item. A confirmation rule with consistency checks or an appropriate DBMS mechanism is needed.

### Exercise 10 — Indexing an FK

The application frequently fetches a customer's 20 newest orders. Should we assume an FK on `orders.customer_id` automatically creates an optimal index?

**Answer:** No. Check the DBMS and execution plan; consider a composite index like `(customer_id, ordered_at DESC, order_id DESC)`, then evaluate write costs and query benefits on real workloads.

### Exercise 11 — Classifying Relationships

A student can join multiple clubs and a club has multiple students. Can `students.club_id` alone store the full relationship?

**Answer:** No, if a student can join multiple clubs. That is N–N; typically use a junction table `memberships(student_id, club_id, ...)` with two FKs—that is, two 1–N relationships connected through the junction table.

## Key Takeaways

**Mapping 1–N with foreign keys:** the table on the **many** side stores an FK referencing a valid key of the table on the **one** side. Different child rows can point to the same parent; the foreign key protects referencing an **existing parent**, while `NOT NULL` determines whether a child must have a parent.

When implementing, avoid unintended `UNIQUE` on the many-side FK; use `LEFT JOIN` when keeping parents without children, `COUNT(child.pk)` to count children, and choose `ON DELETE`/`ON UPDATE` per business lifecycle. **An FK does not guarantee every parent has a child, does not enforce all business rules, does not replace authorization/transactions, and does not automatically equal a suitable index across all DBMSs.**
