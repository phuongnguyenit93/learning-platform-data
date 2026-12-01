# PRIMARY KEY and Unique Identification Requirements

In a relational database, a **PRIMARY KEY** is a constraint used to **uniquely identify each row in a table**. The primary key tells the database management system (DBMS) which set of columns serves as the official identifier of a record, so that retrieval, update, and data-linking operations have an unambiguous basis.

A primary key is not just an `id` column commonly seen in SQL examples. It represents a schema-level contract: **no two rows can have the same primary key value, and no component of the primary key can be `NULL`**. The DBMS must enforce this contract across every valid write statement, even when multiple connections update concurrently.

This lesson focuses on the meaning of unique identification, how to declare and choose a primary key, its relationship with `UNIQUE`, `NOT NULL`, and `FOREIGN KEY`, as well as its impact on data design and system operations. Practical examples use **PostgreSQL**; the core principles of primary keys belong to SQL in general, though certain details of syntax, indexing, and auto-generation depend on the DBMS.

## 1. Why Must Each Row Be Unambiguously Identified?

Suppose a system stores product data:

| product_name | price |
| --- | ---: |
| Ballpoint pen | 8000 |
| Ballpoint pen | 8000 |
| Ballpoint pen | 10000 |

If `product_name` is used to identify a record, an operation to "update the price of ballpoint pen" becomes ambiguous. Two rows with the same name and price could represent two different products with different codes, or duplicated data written by mistake. Looking at just the name and price is not enough to determine which row should be updated.

We can add an identifier:

| product_id | product_name | price |
| ---: | --- | ---: |
| 101 | Ballpoint pen | 8000 |
| 102 | Ballpoint pen | 8000 |
| 103 | Ballpoint pen | 10000 |

Now a SQL statement can target a specific row:

```sql
UPDATE products
SET price = 9000
WHERE product_id = 102;
```

**Having a column named `id` does not automatically make its values unique.** If you only declare an ordinary numeric column, the DBMS may still allow multiple rows with the same number or `NULL` values depending on other constraints. A primary key is how you put the rule "each row has a valid, non-duplicate identifier" into the database.

### 1.1. What Is the Scope of Table-Level Identification?

Primary key values are unique **within the table on which the constraint is declared**. `customers.id = 1` and `orders.id = 1` can coexist; they refer to two different types of objects. The number `1` itself is not a global identifier. When communicating across services or multiple systems, you also need the object type, organization/tenant scope, data source, or an appropriate identification strategy.

A primary key protects the uniqueness of **currently existing rows in the database state**. It does not by itself prevent a deleted value from being reused later if the application allows it. The requirement "codes must never be reused" is an additional rule that must be explicitly designed.

## 2. Two Mandatory Properties of a PRIMARY KEY

Every primary key has two foundational properties:

1. **Uniqueness (`UNIQUE`):** no two rows in the table have the same combination of primary key values.
2. **Non-nullability (`NOT NULL`):** every column participating in the primary key must have a value.

These properties are checked on `INSERT` and `UPDATE` operations, not only when reading with `SELECT`.

```sql
CREATE TABLE demo_students (
    student_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL
);

INSERT INTO demo_students (student_id, full_name)
VALUES
    (1, 'An'),
    (2, 'Binh');

-- Error: student_id = 1 already exists.
-- INSERT INTO demo_students VALUES (1, 'Chi');

-- Error: primary key cannot be NULL.
-- INSERT INTO demo_students VALUES (NULL, 'Dung');
```

In PostgreSQL, the two commented-out statements will be rejected by the primary key constraint. There is no need to write a manual `SELECT` to check for duplicates before each `INSERT`; the database is responsible for enforcing the invariant.

### 2.1. PRIMARY KEY Is a Data Constraint, Not Just a Column Name

The following two declarations are equivalent in purpose for a single-column key:

```sql
CREATE TABLE demo_a (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);
```

```sql
CREATE TABLE demo_b (
    id BIGINT NOT NULL,
    name TEXT NOT NULL,
    CONSTRAINT pk_demo_b PRIMARY KEY (id)
);
```

In PostgreSQL, `PRIMARY KEY` automatically implies `NOT NULL`; writing `NOT NULL` directly in the column definition is not required to achieve both properties. **Naming the constraint** (`pk_demo_b`) makes error messages and migration scripts easier to read.

A table can have **at most one `PRIMARY KEY` constraint**, though that key can consist of **one or more columns**. A table can still have multiple `UNIQUE` constraints for other identification schemes.

## 3. Single-Column Primary Keys and Composite Primary Keys

### 3.1. Single-Column Primary Keys

This is the familiar form where each entity is assigned one code:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
);
```

In this example:

- `product_id` is the primary key, identifying each product row.
- `sku` is a business code with `UNIQUE` and `NOT NULL` constraints; it also identifies a product, but was not chosen as the primary key.
- `product_name` can have duplicates, since multiple products may have similar names.
- `unit_price` has a domain validity constraint and **does not participate in identification**.

`GENERATED ALWAYS AS IDENTITY` is PostgreSQL syntax for values generated by the DBMS via an identity/sequence mechanism. It generates new numbers on `INSERT` without the application having to compute `MAX(id) + 1`. **It is `PRIMARY KEY` that guarantees uniqueness in the table**; auto-generating values and enforcing uniqueness are related but distinct functions.

Creating a product:

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES ('PEN-BLUE-01', 'Blue ballpoint pen', 8000)
RETURNING product_id, sku;
```

`RETURNING` is PostgreSQL's way of retrieving the generated ID from the write statement itself; retrieving auto-generated IDs in JDBC or other DBMSs may differ.

### 3.2. Composite Primary Keys

When the natural identifier of a row depends on **multiple columns together**, a composite key can be chosen. For example, each line item within an order has its own line number:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no)
);
```

Here `line_no = 1` can appear in many orders, but the **pair `(order_id, line_no)`** must be unique:

| order_id | line_no | product_id | quantity |
| ---: | ---: | ---: | ---: |
| 500 | 1 | 101 | 2 |
| 500 | 2 | 102 | 1 |
| 501 | 1 | 101 | 1 |

These three rows can be valid when the corresponding product IDs and orders already exist. A second occurrence of `(500, 1)` will be rejected, even if `product_id` or `quantity` differs.

A composite key is declared at the **table level** with `PRIMARY KEY (order_id, line_no)`. You cannot create two independent primary keys by putting `PRIMARY KEY` on each column; that does not express "two columns together identify one row."

Because every component of a primary key must be non-NULL, in this example both `order_id` and `line_no` must have values. A composite key does not require each column to be unique on its own: only the **full combination** must be unique.

### 3.3. Choosing a Single-Column Key vs. a Composite Key

| Criterion | Single-Column Key | Composite Key |
| --- | --- | --- |
| Ease of referencing | One value for JOIN / FOREIGN KEY | Must carry all identifying columns |
| Model fit | Entities with an independent code | Records meaningful only within a parent entity or combination |
| Key and index size | Usually compact if using BIGINT | Can be larger, depending on column types and count |
| Key updates | Rarely changes if the generated code is stable | Risky if a meaningful component can change |
| Business uniqueness | May require an additional UNIQUE constraint | Can directly express the business combination |

Neither form is always better. Choose based on **whether the identifier is stable, how other tables need to reference it, and actual query patterns**.

## 4. Natural Keys, Surrogate Keys, and Candidate Keys

In relational design, a table can have **multiple candidate keys**: each set of columns that can uniquely identify a row and is minimal as a key. The designer chooses one of them as the `PRIMARY KEY`, and the remaining ways of identifying rows can be protected with `UNIQUE` along with `NOT NULL` if needed.

- **Natural key:** originates from the business domain, such as an ISO country code or an identification number already guaranteed unique within a defined scope.
- **Surrogate key:** created to identify rows, such as `BIGINT IDENTITY` or UUID; the value itself does not necessarily carry business meaning.
- **Primary key:** the key chosen as the official identifier in the table.
- **Alternate key:** a candidate key not chosen as the `PRIMARY KEY`, usually declared using appropriate constraints.

Example of a small country code table in a system that trusts a standard code set:

```sql
CREATE TABLE countries (
    iso_code CHAR(2) PRIMARY KEY,
    country_name TEXT NOT NULL
);
```

A two-character ISO code can work well as a natural key if the code set is canonical and its change policy is clear. However, not every natural key is stable:

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);
```

Emails are usually required not to duplicate in the system, yet users can change their emails. Having child tables reference `user_id` allows the application to change an email without having to update all foreign keys attached to the user.

**An auto-generated key does not replace business uniqueness constraints.** If you only use `user_id` and omit `UNIQUE(email)` while the product forbids two accounts with the same normalized email, the system can still store two rows with different IDs that violate the account rule.

### 4.1. Uniqueness Requirements Must Specify Scope and Comparison Rules

Not every name, email, SKU, or contract code is unique across the entire system.

For example, in a multi-tenant application, order code `ORDER-001` might exist in two different organizations. The requirement may be **no two orders in the same organization have the same sequence number**, rather than globally unique sequence numbers:

```sql
CREATE TABLE tenants (
    tenant_id BIGINT PRIMARY KEY,
    tenant_name TEXT NOT NULL
);

CREATE TABLE tenant_invoices (
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    invoice_no TEXT NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, invoice_no)
);
```

In this table, `(tenant_id = 1, invoice_no = 'INV-001')` and `(tenant_id = 2, invoice_no = 'INV-001')` do not collide. If the product requires an independent identifier to share across multiple systems, you can use a global surrogate key and add `UNIQUE(tenant_id, invoice_no)`.

For emails or text codes, you must define normalization rules for case sensitivity, whitespace, collation, and length before enforcing uniqueness. For instance, PostgreSQL compares text according to the configured type and collation; a plain `UNIQUE(email)` does not automatically mean "case-insensitive email" in every configuration. You may need a `normalized_email` column normalized per policy with a `UNIQUE` constraint on it, or an appropriate type/index.

## 5. How Does PRIMARY KEY Differ from UNIQUE, NOT NULL, and FOREIGN KEY?

These four constraints work together, not as replacements for one another:

| Constraint | Question Answered | Main Guarantee |
| --- | --- | --- |
| `PRIMARY KEY` | What officially identifies this row? | One unique value combination, all components NOT NULL |
| `UNIQUE` | What other combinations must not repeat? | Prevents duplicates on a column/combination, with DBMS-specific NULL rules |
| `NOT NULL` | Which fields are required to have a value? | Disallows NULL |
| `FOREIGN KEY` | Which valid record does this record reference? | Protects referential integrity against the referenced key |

### 5.1. Are PRIMARY KEY and UNIQUE the Same?

In PostgreSQL:

```sql
CREATE TABLE demo_codes (
    id BIGINT PRIMARY KEY,
    code TEXT UNIQUE
);

INSERT INTO demo_codes (id, code)
VALUES
    (1, NULL),
    (2, NULL),
    (3, 'A-001');
```

Two rows with `code = NULL` are accepted by PostgreSQL's default `UNIQUE`; meanwhile `id` cannot be `NULL` and cannot repeat. A `UNIQUE` constraint can be combined with `NOT NULL` to enforce both properties of a candidate key:

```sql
CREATE TABLE demo_accounts (
    account_id BIGINT PRIMARY KEY,
    account_no TEXT NOT NULL UNIQUE,
    display_name TEXT
);
```

Here `account_id` is the `PRIMARY KEY`, and `account_no` is still protected as a non-duplicate, non-NULL identifier. The table still has **one** `PRIMARY KEY`.

Rules for `NULL` in `UNIQUE` differ across DBMSs. Starting from version 15, PostgreSQL supports the `NULLS NOT DISTINCT` option when `NULL`s need to be treated as equal for uniqueness checks. Do not apply the conclusion "UNIQUE always accepts multiple NULLs" to every SQL system.

### 5.2. Primary Keys and Foreign Keys

A `FOREIGN KEY` does not generate IDs by itself; it requires the referenced value to exist in a valid target key (a `PRIMARY KEY` or a DBMS-supported `UNIQUE` constraint/structure).

Example:

```sql
CREATE TABLE customer_settings (
    customer_id BIGINT PRIMARY KEY
        REFERENCES customers(customer_id),
    language_code TEXT NOT NULL DEFAULT 'vi'
);
```

`customer_settings.customer_id` is both a `PRIMARY KEY` (each customer has **at most one** settings row) and a `FOREIGN KEY` (no settings row can exist for a nonexistent customer). This models an **optional one-to-one** relationship from customer to settings: nothing forces every customer to have a settings row unless an additional rule enforces it.

With composite keys, a foreign key usually must reference all components:

```sql
CREATE TABLE invoice_payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    invoice_no TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    CONSTRAINT fk_payment_invoice FOREIGN KEY (tenant_id, invoice_no)
        REFERENCES tenant_invoices(tenant_id, invoice_no)
);
```

This example ensures a payment can only be attached to an invoice belonging to the **right tenant** with the matching invoice number. The two-column foreign key avoids a design bug where only `invoice_no` is checked without the tenant scope.

### 5.3. Identification Is Distinct from Ordering and Relationships

- `PRIMARY KEY` does not automatically determine which row is "newest." To display chronologically, use `ORDER BY created_at`, adding a secondary key for tie-breaking when needed.
- `PRIMARY KEY` does not make relationships valid if `FOREIGN KEY` is missing. For example, an `orders.customer_id` could be invalid if stored without checking the reference.
- `PRIMARY KEY` does not prove a row has valid business content. Two customers with different `customer_id` values can still be the same real person if the registration flow allows duplicates.
- `PRIMARY KEY` also does not guarantee uniqueness of a JOIN result set: a customer with many orders will appear in multiple rows when joined with `orders`.

## 6. What Does PRIMARY KEY Guarantee Under Concurrent Writes?

Suppose two connections execute concurrently:

```sql
-- Connection A:
INSERT INTO demo_students (student_id, full_name)
VALUES (10, 'Hà');

-- Connection B:
INSERT INTO demo_students (student_id, full_name)
VALUES (10, 'Huy');
```

The DBMS must protect the uniqueness constraint. Depending on timing and transaction state, one session may have to **wait** for the other to finish; once a conflict is confirmed, the violating operation is rejected. There cannot be two committed rows with the same `PRIMARY KEY` as long as the constraint is valid and enforced.

### 6.1. Why Checking with SELECT Before INSERT Is Not Enough

An error-prone pattern:

```text
Connection A: SELECT ... WHERE id = 10  → not found
Connection B: SELECT ... WHERE id = 10  → not found
Connection A: INSERT id = 10            → succeeds
Connection B: INSERT id = 10            → conflict
```

Both sessions can see "not found" at the moment of the `SELECT`. Therefore, **existence checks in the application only help UX or business validation; they do not replace uniqueness constraints in the database**. The system must handle duplicate-key errors as a normal condition that can happen under contention.

In PostgreSQL, when business requirements allow skipping a duplicate insert, you can use:

```sql
INSERT INTO demo_students (student_id, full_name)
VALUES (10, 'Hà')
ON CONFLICT (student_id) DO NOTHING;
```

`ON CONFLICT` is only appropriate when the desired conflict behavior has been defined. Do not use `DO NOTHING` blindly for every error because it can hide business bugs. If you want to update an existing record, `DO UPDATE` must define which columns are updated, data ownership, and how to prevent unintended overwrites.

### 6.2. Auto-Generated Keys Do Not Mean "Contiguous, Gap-Free"

With `BIGINT GENERATED ... AS IDENTITY` in PostgreSQL:

- New numbers are usually allocated via a sequence so sessions do not have to compute `MAX(id) + 1` themselves.
- **Gaps** can occur due to transaction rollbacks, insert conflicts, pre-allocation, or administrative operations.
- IDs do not necessarily reflect exact commit order, business time, or priority.
- Allocation or value-reset operations do not guarantee the key increases strictly by 1 forever or is never reused under all administrative scenarios.

**Do not use auto-generated primary keys as legally contiguous invoice numbers** if regulations require a gap-free sequence. Those requirements need a dedicated business numbering mechanism, transaction controls, and appropriate operational procedures.

## 7. Choosing a Data Type for a Primary Key

Choosing a key type affects index size, foreign keys, data import/export, and ID generation.

| Type / Identifier Strategy | Advantages | Limitations and Considerations |
| --- | --- | --- |
| `INTEGER` | Compact, simple | Finite numeric range; may exhaust early if the table grows large |
| `BIGINT` + identity | Compact, easy to JOIN; common for transactional data | Consider sequences, cross-system scopes, and sequential ID exposure |
| `UUID` | Can be generated distributedly, reducing reliance on a central allocator | 16 bytes per UUID value; index and insertion order differ from BIGINT, requires choosing a UUID generation strategy |
| Business code as `TEXT` | Easy to read and inspect visually | Can be long, subject to rule changes, collation/casing differences; changes complicate FKs |
| Composite key | Directly expresses uniqueness scope | Child tables must carry all components; indexes and JOINs are usually wider |

Example specifying an application-generated UUID:

```sql
CREATE TABLE external_events (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

In this example, the application or an external source supplies `event_id`. The UUID generation mechanism, UUID version, and collision policy must be determined separately. UUIDs are designed for low collision probability under a proper generation scheme, yet **`PRIMARY KEY` remains the final safeguard in the table**; UUID does not eliminate the need for the constraint.

When migrating a multi-node system or supporting offline data ingestion, a distributedly generated identifier may fit better than a local sequence ID. Conversely, if a single DBMS manages a large transactional table, `BIGINT` is usually simple and efficient. The decision depends on scale, deployment, security posture, and access patterns.

## 8. Primary Keys and Indexes: Related but Distinct

In PostgreSQL, creating a `PRIMARY KEY` normally creates a **unique B-tree index** automatically to support duplicate checking and key lookups:

```sql
CREATE TABLE example_items (
    item_id BIGINT PRIMARY KEY,
    description TEXT NOT NULL
);

-- PostgreSQL creates an index supporting the PRIMARY KEY on item_id.
```

However, a **constraint** and an **index** are not identical concepts:

- The `PRIMARY KEY` constraint states data correctness (unique, non-NULL).
- The index is the structure the DBMS uses to enforce checks and search efficiently.
- Not every query uses the primary key index; the optimizer may choose a table scan when cheaper.
- An index does not automatically cover every other filter predicate: you need to check query patterns and execution plans.

Example:

```sql
SELECT item_id, description
FROM example_items
WHERE item_id = 42;
```

An index on `item_id` is a good access path when the table is large enough and the condition selects few rows. However:

```sql
SELECT item_id, description
FROM example_items
ORDER BY description;
```

The primary key index on `item_id` does not satisfy sorting by `description`. You need to evaluate the plan, statistics, and appropriate index if this query matters.

### 8.1. Composite Keys and Leftmost Index Prefix

With `PRIMARY KEY (order_id, line_no)` in PostgreSQL, the B-tree index created from the primary key can be useful for lookups like:

```sql
SELECT *
FROM order_items
WHERE order_id = 500
ORDER BY line_no;
```

The two columns in key order support finding the rows belonging to an order and potentially returning them ordered by `line_no`. However, a query with only `WHERE line_no = 1` across the entire table will not necessarily use the same index efficiently without a predicate on the leading column `order_id`; the planner may choose another plan. Choose the **column order of a composite key** based on both identification semantics and query needs, or add a secondary index when workload actually demands it.

**`PRIMARY KEY` does not guarantee output ordering without `ORDER BY`.** Even if data happens to be stored or read via an index at a given moment, SQL makes no guarantee about the return order of a `SELECT` without `ORDER BY`.

### 8.2. Impact on Data Writes

When inserting or updating key values, the DBMS must maintain the index structure and check for duplicates. Wider keys can increase index storage and update overhead, especially when many foreign keys and secondary indexes reference or include them. Do not change a primary key based on a single isolated query; evaluate total read/write workload, JOIN patterns, and migration steps.

## 9. Identifier Stability Over Time

`PRIMARY KEY` **does not by itself forbid updating key values**. However, changing a primary key can affect every child row referencing it.

```sql
-- Merely illustrates that key values can be updated:
-- UPDATE customers SET customer_id = 9001 WHERE customer_id = 1001;
```

If orders reference `customer_id` and the foreign key has no cascading update policy, the DBMS can block operations that would break referential integrity. You can configure `ON UPDATE CASCADE` if business rules require it and the impact has been evaluated, but **making the key stable by design is usually simpler**.

A meaningful business code can change by year or policy. An email address, phone number, or username can change; using it directly as the primary key across millions of child rows increases cost. A stable surrogate key decouples **record identity** from **mutable attributes**.

On the other hand, do not introduce a surrogate key and then neglect real candidate keys. For instance, two `order_items` rows with the same `(order_id, line_no)` but different new IDs would still violate the rule "each order line has one position." When switching to a surrogate key, keep `UNIQUE(order_id, line_no)` if that is a business invariant.

## 10. Common Identifier Design Mistakes

### 10.1. Using a Person's Name or Product Name as a Key

Names can duplicate, change, and depend on language and input formatting. Using a name as a key removes the ability to represent two people with the same name. Choose a key that guarantees uniqueness within the right data scope; names are ordinary attributes unless the business domain promises otherwise.

### 10.2. Manually Computing MAX(id) + 1

```sql
-- Avoid this pattern of generating IDs when multiple sessions insert concurrently:
SELECT COALESCE(MAX(student_id), 0) + 1
FROM demo_students;
```

Two sessions can compute the same new number before either inserts. Use identity/sequences, UUIDs, or a coordinated ID allocator. Keep `PRIMARY KEY` as the final protection against collisions.

### 10.3. Assuming Every `id` Is Globally Unique

`product_id = 10` only identifies a row in the `products` table; it does not automatically distinguish products across another database or environment. When ingesting data from multiple sources, design identification scopes, ID mappings, or keys such as `(source_system, source_id)`.

### 10.4. Leaving Business Identifier Columns Without UNIQUE

Having `user_id PRIMARY KEY` without any uniqueness constraint on an account code that the business requires to have a single record will allow two different `user_id` values to share the same account code. That is not a flaw of `PRIMARY KEY`; it is a **missing constraint on another candidate key**.

### 10.5. Believing UI Duplicate Checks Are Enough

Form and API checks are useful for fast error reporting, but concurrent connections or data scripts can bypass those checks. Constraints at the DBMS level are what protect consistency at the storage layer.

### 10.6. Confusing Joining on a PRIMARY KEY with Always Getting a One-to-One Join

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

One customer can have many orders, so the customer row repeats in the JOIN result. The primary key only guarantees `customers.customer_id` is unique **within the `customers` table**; it does not make a JOIN result unique per `customer_id`. To get one row per customer, define `GROUP BY`, `EXISTS`, or an order-selection rule.

## 11. Adding a PRIMARY KEY to an Existing Table with Data

When an old table has no `PRIMARY KEY`, you should not immediately run `ALTER TABLE ... ADD PRIMARY KEY` without checking existing data. First find out **whether the intended key column contains `NULL`s or duplicate values**:

```sql
-- Example assuming a legacy_orders table has a legacy_id column.

-- Count NULL values:
SELECT COUNT(*) AS missing_ids
FROM legacy_orders
WHERE legacy_id IS NULL;

-- Find duplicate values:
SELECT legacy_id, COUNT(*) AS occurrences
FROM legacy_orders
WHERE legacy_id IS NOT NULL
GROUP BY legacy_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, legacy_id;
```

These two queries illustrate what to run against your actual source table; `legacy_orders` was not created in the hands-on examples above.

If duplicates or `NULL`s exist, you must determine **how to merge or reassign identifiers** based on business rules. Never arbitrarily delete duplicate rows because they may be referenced elsewhere or represent distinct transactions. Also check child tables, foreign keys, external integrations, and applications reading those IDs.

### 11.1. A Principle-Level Migration Process

1. **Choose the target identifier:** which key satisfies non-NULL, uniqueness, stability, and clear scope?
2. **Audit existing data:** detect `NULL`s, duplicate keys, invalid types, and references to legacy codes.
3. **Prepare backward-compatible changes:** add columns or ID generation mechanisms if needed; ensure old and new application versions can safely coexist during transition.
4. **Backfill data:** populate missing codes in a controlled way, maintain old-to-new mappings, and reconcile relationships.
5. **Prevent new bad data:** update write paths, add temporary constraints, or use appropriate synchronization during transition.
6. **Apply the required PRIMARY KEY and FOREIGN KEY constraints:** use DBMS-appropriate DDL procedures, measuring lock duration and system impact.
7. **Switch applications to the new key and monitor:** verify referential integrity, duplicate-key errors, and performance; drop old structures only after confirming no consumers remain.

Adding a `PRIMARY KEY` can build an index, scan the data, and lock the table depending on the DBMS, version, and size. PostgreSQL has techniques for preparing a unique index concurrently in some scenarios and then attaching the constraint, though conditions around `NOT NULL`, index validity, and locking must be studied for each migration. A script that finishes quickly on a 100-row table is not guaranteed to run safely on a table with hundreds of millions of rows.

### 11.2. Do Not Delete and Re-Issue IDs by Default

Assigning fresh sequential IDs across an entire table can break links, URLs, audit trails, caches, and references outside the database. If you must change keys, you need explicit mappings, child table updates, and coordinated application releases. A key is an **identification contract**, so changing it must be treated as a data and integration interface migration, not just editing one line of DDL.

## 12. PRIMARY KEY in Common Relational Models

| Model | Suggested Primary Key | Reason |
| --- | --- | --- |
| Customer | `customer_id` | Independent, stable identifier; email can change |
| Product | `product_id`, with `sku UNIQUE` | Separates storage ID from business code |
| Order | `order_id` | Easy to reference from line items, payments, shipping |
| Order line item | `(order_id, line_no)` | Line position is unique within the scope of an order |
| Many-to-many junction table | `(student_id, course_id)` | Each enrollment pair appears at most once |
| Customer one-to-one settings | `customer_id` as both PK and FK | At most one settings row per customer |
| Per-tenant invoice | `(tenant_id, invoice_no)` or surrogate PK + composite UNIQUE | Invoice number only needs to be unique within a tenant |

Many-to-many junction table example:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_name TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, course_id)
);
```

Each student can take many courses; each course has many students. The composite primary key prevents the same `(student_id, course_id)` pair from being enrolled twice if business rules allow only one current enrollment. If you need to store a history of multiple retakes of the same course, the model must add an identifier for **each enrollment attempt** and different business constraints, rather than forcing the data into a composite key that no longer fits.

## 13. Practice Exercises

### Exercise 1 — Choosing an Appropriate Key

Given an employee table with `employee_no`, `full_name`, `email`, `department`:

- `full_name` can have duplicates.
- `email` can change.
- `employee_no` is issued by the organization, immutable, and unique within the organization.

Identify the candidate keys and an appropriate primary key. If multiple organizations share one database and can issue overlapping `employee_no` values, which column must be added to represent the proper scope? Compare `(organization_id, employee_no)` against a separately generated `employee_id` plus `UNIQUE(organization_id, employee_no)`.

### Exercise 2 — Distinguishing UNIQUE and PRIMARY KEY

Given the table:

```sql
CREATE TABLE demo_members (
    member_id BIGINT PRIMARY KEY,
    phone TEXT UNIQUE
);
```

Predict what happens if:

1. Two rows have different `member_id` values and both have `phone = NULL` in PostgreSQL.
2. Two rows have the same `member_id` and two different phone numbers.
3. Two rows have different `member_id` values but the same non-null phone number.

To require every member to have a phone number, what constraint must be added? If the same phone number can be shared by multiple members, is `UNIQUE(phone)` still business-accurate?

### Exercise 3 — Designing a Composite Key

An order contains multiple lines. Each line is numbered starting from 1 within an order. Write DDL using `PRIMARY KEY(order_id, line_no)` and explain why `line_no` cannot be the `PRIMARY KEY` on its own. Write a `SELECT` query to retrieve the lines of an order in line-number order.

### Exercise 4 — Simulating Concurrent Writes

Two sessions both check that a new SKU code does not exist yet, and then both `INSERT`. Explain why a `SELECT` result before `INSERT` is not enough to guarantee no duplicates. Which constraint must exist in the database? When receiving a duplicate-key error, what response should the application return, or under what policy could `ON CONFLICT` be used?

### Exercise 5 — Keys and Many-to-Many Relationships

A student can enroll in many courses, but cannot enroll twice in the same course in the current state. Using the `enrollments` table above, explain why `(student_id, course_id)` is an appropriate key. If requirements expand to store multiple retakes, how must the key and model change?

### Exercise 6 — Distinguishing Identification from Chronological Order

A transaction table has `transaction_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY` and `created_at TIMESTAMPTZ`. Can you conclude that a larger `transaction_id` was **definitely** committed later or created on a later date? Why or why not? Write a `SELECT` to return transactions by creation time and add a tie-breaker key for equal timestamps.

Hint:

```sql
SELECT transaction_id, created_at
FROM transactions
ORDER BY created_at DESC, transaction_id DESC;
```

This query uses a hypothetical `transactions` table; the `ORDER BY` requirement is independent of how IDs are generated.

## 14. Design Checklist for Choosing a PRIMARY KEY

Before creating a table, ask yourself:

1. **What entity is being identified?** A person, an order, an order line, or an enrollment?
2. **What is the uniqueness scope?** One table, one tenant, one source system, or multiple environments?
3. **Can the key be NULL or duplicated?** If yes, it is not yet suitable as a `PRIMARY KEY`.
4. **Is the key stable?** Can names, emails, and business codes change over time?
5. **How will other tables reference it?** Is a single-column key simpler than a composite key, and does it preserve business uniqueness rules?
6. **What UNIQUE constraints are needed beyond PRIMARY KEY?** A surrogate ID does not automatically forbid duplicate emails, SKUs, or per-tenant invoice numbers.
7. **How is the identifier generated under concurrent writes?** Use an appropriate ID generation mechanism and always let the DBMS enforce the constraint.
8. **Is a migration from legacy data required?** Assess duplicates, `NULL`s, foreign keys, and operational impact before adding the constraint.

## 15. Conclusion

**`PRIMARY KEY` is the official identification contract of a table:** a row has one defined primary key value that does not duplicate any other existing row in the table. It can be a single column or a combination of columns; in PostgreSQL, the DBMS typically creates a unique B-tree index to support constraint enforcement.

A primary key does not solve every data rule. `UNIQUE` protects additional identifiers; `FOREIGN KEY` protects links; `NOT NULL` and `CHECK` protect presence and value domains. An auto-generated key supplies IDs, but does not replace business uniqueness rules, does not guarantee contiguous numbers, and does not prove chronological order.

When designing, **choose the record grain and uniqueness scope first, and only then decide column names and ID types**. A stable, semantically accurate primary key enforced at the database layer keeps updates accurate, references consistent, and concurrent writes safe.
