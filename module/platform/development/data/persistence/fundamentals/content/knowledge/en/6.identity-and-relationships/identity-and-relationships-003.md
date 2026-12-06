# Single Keys, Composite Keys, and Uniqueness Scope

## Learning Objectives

After this lesson, you can:

1. Distinguish **primary keys**, **candidate keys**, **unique constraints**, and **foreign keys**.
2. Explain when to choose a **single-column key** versus a **composite key**, including identifying a record using multiple business attributes.
3. Precisely define the **uniqueness scope** of data: table-wide, per tenant, per parent entity, per time period, or only for active records.
4. Design relationships in a multi-tenant Java application so the database can prevent child records from mistakenly referencing entities in another tenant.
5. Predict how column order in a composite key impacts queries, indexes, foreign key size, and schema evolution.
6. Handle key conflicts properly when two creation requests occur concurrently, including database enforcement and Java error handling.

This lesson belongs to the **Identity and Relationships** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module: learning how to design durable data persistence for Java, from data modeling, schemas, queries, and indexes to transactions, isolation, concurrency control, security, and schema evolution. Examples use **PostgreSQL** so the SQL can run on a concrete DBMS; modeling principles apply broadly, though syntax and constraint enforcement vary across systems.

## 1. A Record Can Have Multiple Ways of Being Identified

Consider a sales system serving multiple stores (tenants):

| Attribute | Illustrative Value | Business Rule |
| --- | --- | --- |
| `id` | `92015` | Internal identifier of an order, unique in the orders table |
| `tenant_id` | `a081…` | Store owning the order |
| `order_number` | `SO-2026-0215` | Only needs to be unique **within one store** |
| `customer_id` | `c4de…` | Customer associated with the order |
| `created_at` | `2026-11-21T09:20:00Z` | Creation time, may coincide across orders |

Two different stores can both issue order number `SO-2026-0215`. This does not violate the rule because the **uniqueness scope** is the pair `(tenant_id, order_number)`. Meanwhile, the application can use `id` alone for internal lookups.

Separate four concepts:

- **Primary Key (PRIMARY KEY)**: a column or group of columns the database uses to uniquely identify each row. Primary key components must be non-`NULL`.
- **Candidate Key**: a minimal set of attributes capable of uniquely identifying a row under the data rules. In relational design, multiple candidate keys may exist; one is selected as the primary key.
- **Additional Unique Key (UNIQUE)**: protects the non-duplication rule for a column or combination of columns other than the primary key; `NULL` handling varies by DBMS.
- **Foreign Key (FOREIGN KEY)**: constrains a value or tuple in a child table to match a referenced key in a parent table, subject to declared `NULL` policy and update/delete actions.

A table can have only **one PRIMARY KEY constraint**, yet it can have many `UNIQUE` and `FOREIGN KEY` constraints. A primary key may consist of **multiple columns**: the term "primary key" does not imply it is always a single-column key.

## 2. Single-Column Keys: One Column as Row Identity

A single-column key (*single-column key*) uses just one attribute to identify a row:

```sql
CREATE TABLE tenants (
    id   uuid PRIMARY KEY,
    name text NOT NULL
);
```

Each tenant has one unique `id`. Single-column keys are often easy to pass through APIs, hold in Java objects, and reference from other tables:

```sql
CREATE TABLE products (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    sku       text NOT NULL,
    name      text NOT NULL
);
```

`products.id` is a single-column primary key, yet this key alone **does not express** the rule "SKUs must not duplicate within the same tenant." If the business requires that rule, we must add:

```sql
ALTER TABLE products
ADD CONSTRAINT uq_products_tenant_sku UNIQUE (tenant_id, sku);
```

Thus, a `products` record is both identified by `id` and unique on `(tenant_id, sku)`. The two mechanisms serve two distinct needs: a stable internal ID for relationships, and a business-scoped SKU.

### When Single-Column Keys Fit Well

Single-column keys are a common choice when:

- The entity has an identity independent of mutable business attributes such as name, import code, or email address.
- Many other tables need to reference it, and you want to keep foreign keys small and simple.
- The DBMS or ORM works smoothly with single-column IDs.
- You anticipate changing business coding schemes without wanting to rewrite every relationship.

However, **a single-column key is not synonymous with an auto-incrementing number**. A single column can hold `bigint`, `uuid`, a code string, or another type. Comparing value-generation mechanisms (sequence, UUID, Snowflake) is a separate decision from **whether one or multiple columns form the key**.

### Limitations

If you pick a technical ID and omit other uniqueness rules, data can still become invalid at the business level: two customers in the same tenant with the same membership code, two invoice lines with the same sequence number, or two users sharing a username where uniqueness is required. The primary key **does not automatically protect** those rules.

## 3. Composite Keys: Multiple Columns Identifying One Row

A composite key (*composite key*) uses two or more attributes in a single key constraint. A natural case is order lines belonging to an order whose line numbers are unique only **within that order**.

```sql
CREATE TABLE order_lines (
    order_id   bigint NOT NULL,
    line_no    integer NOT NULL CHECK (line_no > 0),
    product_id bigint NOT NULL REFERENCES products(id),
    quantity   integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

In the table above, `line_no = 1` can appear in many orders, but the **pair** `(order_id, line_no)` cannot repeat. To make the example a complete runnable schema, a later section creates the `orders` table and adds the corresponding foreign key.

Valid data:

```text
order_id | line_no | product_id
---------+---------+-----------
92015    | 1       | 501
92015    | 2       | 502
92016    | 1       | 503
```

Invalid data:

```text
order_id | line_no | product_id
---------+---------+-----------
92015    | 1       | 501
92015    | 1       | 504    <-- duplicates composite key (92015, 1)
```

Another composite key might appear in a sensor measurement table: `(device_id, measured_at, sequence_no)`, if the system establishes that one device can record multiple readings at the same timestamp and `sequence_no` distinguishes them within that timestamp. However, if devices can resend records or adjust timestamps, clarify key stability before using it as a long-term identifier.

### Natural Composite Keys and Technical Composite Keys

A composite key may use business data, such as `(country_code, tax_number)`, or combine a technical key with scope, such as `(tenant_id, customer_id)`. A composite key is not necessarily a "natural key," and a single-column key is not necessarily a "surrogate key."

- A **natural key** comes from business meaning, such as a product code guaranteed unique within a catalog.
- A **surrogate key** is a system-issued identifier representing the entity, largely insulated from business changes.

If a component of a natural key is mutable or long, using it as part of the PK incurs costs for updating foreign keys and relationships. You can keep a single surrogate PK and add `UNIQUE` on the business key instead of forcing every child table to reference the natural key.

## 4. Uniqueness Scope: Ask "Unique Where?" Before Writing SQL

A vague requirement like "product codes must not duplicate" is not enough to design a constraint. Clarify whether the code is unique **across the whole platform**, **within a tenant**, **within a catalog**, or **only among active records**.

| Rule | Typical Constraint | Example |
| --- | --- | --- |
| Code used once across the whole table | `UNIQUE (external_id)` | External reconciliation code with a global namespace |
| Code unique only within a tenant | `UNIQUE (tenant_id, sku)` | Two stores may share an SKU |
| Sequence number unique under a parent entity | `PRIMARY KEY (order_id, line_no)` | Each order has line 1, line 2… |
| Code unique only among active records | Filtered/partial unique index | Allows reusing a name after soft-delete |
| Unique within a period | `UNIQUE (tenant_id, accounting_period, invoice_number)` | Document numbering by period, if permitted by business rules |

With a composite key, **individual columns do not need to be unique**, but the entire tuple of values must be unique. For example:

```sql
UNIQUE (tenant_id, sku)
```

allows two tenants to both have SKU `ABC-01`, while blocking two rows with the same `(tenant_id, sku)` in the table.

Do not assume that `UNIQUE (tenant_id, sku)` implies either `tenant_id` or `sku` is unique on its own. Those are different constraints.

### Distinguishing "System-Wide Unique" from "Unique Within One Database"

If the application writes to **two independent databases**, having `UNIQUE (external_id)` in each database **does not guarantee** both will avoid issuing the same ID. You need a shared identifier space, a coordinated ID allocator, or an identification scheme that includes region/source.

In partitioned or sharded systems, unique constraints may only be enforced within a partition/shard or must include the partition key. For instance, on PostgreSQL partitioned tables, a `UNIQUE`/`PRIMARY KEY` on a partitioned parent table must include all partition key columns under PostgreSQL's rules. You cannot infer from `UNIQUE` syntax alone that any distributed design provides cluster-wide uniqueness checks.

## 5. Complete PostgreSQL Design for a Multi-Tenant System

Suppose an order management application has three requirements:

1. A customer has a unique internal ID; the customer code is unique only within a tenant.
2. An order number is unique only within a tenant; the customer attached to an order must **belong to that exact tenant**.
3. Order lines have sequence numbers unique only within one order.

To prevent cross-tenant assignment via database constraints, we use a **composite foreign key**, even though the customer table has a single-column primary key.

```sql
CREATE TABLE tenants (
    id   uuid PRIMARY KEY,
    name text NOT NULL
);

CREATE TABLE customers (
    id            uuid PRIMARY KEY,
    tenant_id     uuid NOT NULL REFERENCES tenants(id),
    customer_code text NOT NULL,
    full_name     text NOT NULL,

    CONSTRAINT uq_customers_tenant_code
        UNIQUE (tenant_id, customer_code),

    -- Needed for the composite foreign key from orders.
    CONSTRAINT uq_customers_tenant_id
        UNIQUE (tenant_id, id)
);

CREATE TABLE orders (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    uuid NOT NULL REFERENCES tenants(id),
    customer_id  uuid NOT NULL,
    order_number text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT uq_orders_tenant_number
        UNIQUE (tenant_id, order_number),

    CONSTRAINT fk_orders_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, id)
);

CREATE TABLE order_lines (
    order_id   bigint NOT NULL REFERENCES orders(id),
    line_no    integer NOT NULL CHECK (line_no > 0),
    product_id bigint NOT NULL,
    quantity   integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(18, 2) NOT NULL CHECK (unit_price >= 0),

    PRIMARY KEY (order_id, line_no)
);

CREATE INDEX idx_orders_tenant_created
    ON orders (tenant_id, created_at DESC, id DESC);
```

**Note:** this is a standalone example focusing on key constraints. `order_lines.product_id` does not declare a foreign key because the example omits a `products` table; real systems should declare that relationship if order lines must reference a product catalog.

### Why Do Composite Foreign Keys Matter?

If you only write:

```sql
FOREIGN KEY (customer_id) REFERENCES customers(id)
```

the database verifies that `customer_id` exists, but does not verify that `orders.tenant_id` matches `customers.tenant_id`. A Java bug could save an order for tenant A pointing to a customer belonging to tenant B. With:

```sql
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customers (tenant_id, id)
```

the tuple `(tenant_id, customer_id)` must exist in `customers`; cross-tenant references are rejected by the database.

The `customers` table has `PRIMARY KEY (id)`; however, PostgreSQL requires a unique or primary key matching **the columns referenced by a composite foreign key**. Therefore, the table declares `UNIQUE (tenant_id, id)`. This constraint is somewhat redundant in terms of **uniqueness** because `id` is already unique; its purpose is to support **the tenant-scoped relationship constraint**.

This choice has a cost: an extra unique index, additional data in the composite FK, and slightly more complex schema updates. The benefit is that cross-tenant relationship errors are blocked at the persistence layer, even if data is written by another application or ingestion job.

**Security boundary:** FK constraints protect relational integrity only; they **do not replace authentication and authorization**. APIs must still verify the user's permission to access the tenant and resource before reading or writing. Row-Level Security can be added where appropriate for the architecture and access control requirements.

### Queries Matching Usage Requirements

```sql
-- Look up an order by order number within the right tenant.
SELECT id, customer_id, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND order_number = :order_number;

-- Fetch the 20 newest orders of a tenant, breaking timestamp ties.
SELECT id, order_number, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Fetch the lines of an order in sequence order.
SELECT line_no, product_id, quantity, unit_price
FROM order_lines
WHERE order_id = :order_id
ORDER BY line_no;
```

`:tenant_id`, `:order_number`, and `:order_id` are **named parameter** placeholders for readability; plain JDBC uses `?` instead, while libraries supporting named parameters bind these names. Never concatenate user parameters directly into SQL statements.

The first read path leverages the unique index `(tenant_id, order_number)`; the second read path has its own index `(tenant_id, created_at DESC, id DESC)`. A unique index on order number does not automatically optimize "the 20 newest orders."

## 6. How Does Column Order in a Composite Key Affect Things?

In systems using B-tree indexes, column order in a key is a data-access decision. For example:

```sql
CREATE INDEX idx_orders_customer_time
    ON orders (customer_id, created_at DESC);
```

This index is usually helpful for:

```sql
SELECT id
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 10;
```

Yet it cannot be assumed optimal for:

```sql
SELECT id
FROM orders
WHERE created_at >= :from_time
ORDER BY created_at;
```

because there is no predicate on the leading column `customer_id`. PostgreSQL can occasionally choose index scans or other optimizations in special cases, but cost depends on the data and planner; inspect `EXPLAIN (ANALYZE, BUFFERS)` in a test environment to see actual plans.

Remember to distinguish:

- **`PRIMARY KEY (a, b)` and `PRIMARY KEY (b, a)`** both express uniqueness of the value pair, but produce different key/index orderings and affect how queries use the index.
- **`UNIQUE (tenant_id, sku)`** creates an index serving the uniqueness rule; it does not guarantee that index optimizes every filter on `sku` alone.
- In PostgreSQL, declaring a primary key normally creates a unique B-tree index, yet it does not mean physical table rows are perpetually kept in primary key order.
- In wide-column stores like Cassandra, partition keys and clustering keys govern routing and data ordering under a different model. Do not blindly apply PostgreSQL B-tree rules to every persistence engine.

If a composite key has too many columns or wide columns, indexes and foreign keys containing them consume more space and raise write costs. This is a reason to consider a single internal ID alongside unique constraints for business rules, rather than turning every business field into the primary key.

## 7. Uniqueness Rules When Columns Contain NULL

`PRIMARY KEY` does not allow `NULL` in any component. `UNIQUE` behaves differently: by default in PostgreSQL, two rows with `NULL` in a unique column can coexist because `NULL` values are not treated as equal when checking the constraint.

Example:

```sql
CREATE TABLE contacts (
    id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email   text UNIQUE
);

INSERT INTO contacts (email) VALUES (NULL);
INSERT INTO contacts (email) VALUES (NULL); -- PostgreSQL default: valid
```

If business rules require "at most one row may lack an email," you must declare a different rule. PostgreSQL 15+ supports `UNIQUE NULLS NOT DISTINCT` when you want `NULL` treated as equal for uniqueness checks. On other databases, syntax and `NULL` behavior may differ, so never port constraints across engines without checking.

With a composite key `UNIQUE (tenant_id, external_code)`, if `external_code` allows `NULL`, rows in the same tenant with `NULL` in that column can still appear multiple times under PostgreSQL's default behavior. When a code is mandatory, the simplest measure is declaring `external_code NOT NULL`.

## 8. Uniqueness Scope with Soft-Delete and String Normalization

### Only Active Records Retain Unique Names

Suppose a tenant can soft-delete an account and then reuse its display username. Setting:

```sql
UNIQUE (tenant_id, username)
```

across **all** rows retains names of deleted records too, failing the reuse requirement. PostgreSQL supports a *partial unique index*:

```sql
CREATE TABLE member_accounts (
    id         uuid PRIMARY KEY,
    tenant_id  uuid NOT NULL REFERENCES tenants(id),
    username   text NOT NULL,
    deleted_at timestamptz
);

CREATE UNIQUE INDEX uq_member_active_username
    ON member_accounts (tenant_id, lower(username))
    WHERE deleted_at IS NULL;
```

This index ensures that within the same tenant, only one **non-soft-deleted** account holds a given lowercase username via `lower`. Rows where `deleted_at IS NOT NULL` are excluded from the index, so they can share names with one another or with an active account.

There are trade-offs to anticipate:

- Restoring an old account may fail if a new account has claimed the name.
- `lower` does not solve every Unicode variant, whitespace issue, or business-equivalent name. You must specify normalization rules and appropriate collations.
- Partial unique indexes are a PostgreSQL-specific feature; ORMs or other databases may declare them differently.
- Soft deletion does not mean data has been physically erased; retention and deletion plans must match real requirements.

### Separating Display and Matching

The username shown to users can preserve original casing, while a normalized column or expression is used for matching. However, all creation and update paths must share the same policy. If Java normalizes one way while the database compares another way, the unique constraint may fail to reflect product rules.

## 9. Avoiding Race Conditions During Duplicate Checks

A common mistake is pre-checking in Java:

```text
Request A: SELECT ... WHERE tenant_id = T AND order_number = N  -> not found
Request B: SELECT ... WHERE tenant_id = T AND order_number = N  -> not found
Request A: INSERT (T, N)
Request B: INSERT (T, N)
```

Both requests observe "not found" before writing. Relying solely on application checks allows both to insert duplicates. **A database UNIQUE constraint** is the decisive mechanism to stop this when writes go through a database enforcing shared constraints.

### Safe Implementation with PostgreSQL

The database already has `uq_orders_tenant_number`. You can handle conflicts directly on that key:

```sql
INSERT INTO orders (tenant_id, customer_id, order_number)
VALUES (:tenant_id, :customer_id, :order_number)
ON CONFLICT (tenant_id, order_number) DO NOTHING
RETURNING id;
```

If the insert succeeds, the statement returns the new ID. If the order number already exists in that tenant, the statement returns no rows. **Do not assume** the existing order shares the exact same payload or originated from the same creation request; a clear business contract is needed before returning the existing record.

Java JDBC illustrates handling the result; transactions and access control are managed by the caller:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public final class OrderWriter {
    public static final class DuplicateOrderNumberException
            extends RuntimeException {
        public DuplicateOrderNumberException() {
            super("Order number already exists in this tenant");
        }
    }

    public long insert(Connection connection, UUID tenantId,
                       UUID customerId, String orderNumber)
            throws SQLException {
        String sql = """
            INSERT INTO orders (tenant_id, customer_id, order_number)
            VALUES (?, ?, ?)
            ON CONFLICT (tenant_id, order_number) DO NOTHING
            RETURNING id
            """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, tenantId);
            statement.setObject(2, customerId);
            statement.setString(3, orderNumber);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new DuplicateOrderNumberException();
                }
                return rows.getLong("id");
            }
        }
    }
}
```

The example uses **Java 17+** and PostgreSQL syntax. This approach blocks **duplicate order numbers**, not full idempotency: if a client retries after a timeout, the order number may collide even though the request data might differ from the existing record. If business rules require "create at most once," use a stable `idempotency_key` with a properly scoped unique constraint, store the transaction outcome, and handle retries consistently.

If an operation updates multiple tables, a unique constraint does not replace wrapping related changes in a transaction. In Java, let the service/transaction-management layer control commit, rollback, and error handling; receiving an ID from a statement does not prove the transaction has committed.

### Errors and Isolation Levels

On direct inserts with duplicate keys, PostgreSQL typically raises SQLSTATE `23505` (*unique_violation*); invalid foreign keys typically raise `23503` (*foreign_key_violation*). Java can classify errors to return appropriate business responses, but it needs to know **which constraint** failed: a single SQLSTATE does not tell whether the error was the order number, customer code, or another unique index.

Reading at higher isolation levels can help with complex rules, yet you should not replace key constraints with "read-then-write" without analyzing race conditions. For exclusivity rules spanning multiple records, transactions, locks, exclusion constraints, or appropriate coordination algorithms may be required.

## 10. Composite Keys and Persistence Boundaries in Java

A composite key often appears in the Java layer as a **value object**:

```java
import java.util.UUID;

public record CustomerWithinTenantId(UUID tenantId, UUID customerId) {
    public CustomerWithinTenantId {
        if (tenantId == null || customerId == null) {
            throw new IllegalArgumentException("Key parts must not be null");
        }
    }
}
```

The application can pass both values into the repository to fetch the customer in the right tenant:

```sql
SELECT id, tenant_id, full_name
FROM customers
WHERE tenant_id = :tenant_id
  AND id = :customer_id;
```

Keeping `tenantId` in the repository contract makes query scope explicit and reduces the risk of accidentally issuing unscoped queries. However, **accepting a tenant ID from a client does not suffice for authorization**: the tenant ID must be determined or verified against the authenticated identity and access policy.

When using an ORM like JPA/Hibernate, a composite key can be represented with `@EmbeddedId` or `@IdClass`, yet `@ManyToOne`, `@JoinColumns`, immutability, `equals/hashCode`, and API serialization must be designed carefully. Avoid picking composite keys simply because ORM syntax supports them; choose based on data rules and real queries.

## 11. Trade-offs and Design Decisions

| Approach | Advantages | Costs and Risks | Use When |
| --- | --- | --- | --- |
| Single PK with technical ID | Compact FKs, easy to change business attributes | Requires extra UNIQUE constraints to protect business rules | Entities have stable identity and many relationships |
| Composite PK from business attributes | Expresses identification scope directly in the key | Wide FKs; changing one component affects child tables | Component values are stable and natural identification rules are clear |
| Single PK + composite UNIQUE | Separates technical identity from business uniqueness | Extra index, extra constraint to maintain | Order numbers/SKUs are unique per tenant while IDs must remain stable |
| Single PK + composite UNIQUE + composite FK | Convenient FKs while preventing cross-scope links | Extra unique index for composite FK target; longer schema | Multi-tenant data must enforce same-tenant relationships in the DB |

A sound decision follows **query paths and write paths**. For example, picking `PRIMARY KEY (tenant_id, id)` solely because "there is a tenant" is not always optimal: if `id` is already table-wide unique, a composite key can widen FKs and force queries filtering by `id` alone to add another index or access path. Conversely, tenant composite keys can be very helpful for partitioning, routing, and relationship enforcement when those are primary system drivers.

From an operations standpoint, check index size, write latency when adding multiple unique indexes, foreign key maintainability, parent delete/update effects, and compatibility with sharding/replication strategies. Strong constraints inside one database do not automatically provide the same behavior across independent data stores.

## 12. Changing Keys and Uniqueness Scopes After Data Exists

Switching from `UNIQUE (email)` to `UNIQUE (tenant_id, email)`, or from a single PK to a composite PK, is a **business-semantics change**, not merely editing one line of DDL.

A rollout process should consider:

1. **Finalize new rules**: specify namespace, `NULL` values, case sensitivity, soft-delete handling, and validity predicates.
2. **Audit existing data**: find duplicate values under the new rule and cross-tenant relationship mismatches; agree on data cleanup steps.
3. **Plan dependencies**: identify FKs, indexes, queries, ORM mappings, APIs, caches, events, and external systems using the old key.
4. **Create constraints and indexes safely**: choose low-disruption approaches on large tables, validation timing, and DDL locking/write overhead.
5. **Deploy compatible application code**: migrate write/read paths in phases; drop legacy constraints/keys only after all consumers have transitioned.
6. **Verify and recover**: run reconciliation queries, test with realistic data, monitor duplicate/FK errors, and prepare backups and rollback plans.

Be especially careful when **widening uniqueness scope**: for example, dropping `UNIQUE (email)` to allow the same email across different tenants. That is valid if the business intends it, yet every API that previously looked up by `email` alone must now include `tenant_id` or handle multiple results.

Conversely, **narrowing scope** (from allowed across tenants to globally unique) can immediately be blocked by existing data. Duplicates must be resolved before enforcing the new constraint.

## 13. Applied Exercises

### Scenario A — Multi-Campus Education Platform

Each campus has multiple classes. A student can take multiple classes, but cannot enroll twice in the same class during the same semester. Class code `A1` may exist at two campuses.

Propose constraints for:

1. Table `classes` with its own `id`, `campus_id`, and `class_code`.
2. Table `enrollments` containing `student_id`, `class_id`, `semester_id`.
3. If the student and class must belong to the same campus, what columns/constraints must be added so the database prevents cross-campus enrollment?
4. If re-enrolling is allowed after soft-deleting an old record, how should the uniqueness scope change for active records?

**Hints:** `classes` can use PK `id` and `UNIQUE (campus_id, class_code)`. If each student can enroll once per class/semester, use `UNIQUE (student_id, class_id, semester_id)` or that composite PK when components are stable and meet relationship needs. The same-campus rule can use `(campus_id, class_id)` and `(campus_id, student_id)` as composite FKs pointing to parent tables with matching unique keys. Soft-delete typically needs a partial unique index with `WHERE deleted_at IS NULL` on engines supporting it, and restoration conflicts must be evaluated.

### Scenario B — Concurrent Seat Booking

Two requests simultaneously book seat 12 on trip 51. The system currently checks with `SELECT` before calling `INSERT` and occasionally creates two tickets.

1. What is the minimal uniqueness rule if each seat can be sold only once per trip?
2. If a seat can be "temporarily held" and then expire, does the key rule need to change?
3. Why does making the ticket ID harder to guess not solve the seat contention?

**Hints:** for a record representing a confirmed seat on a trip, you can use `UNIQUE (trip_id, seat_no)`. If multiple booking states exist (held, cancelled, expired, sold), you must model the full lifecycle and enforce "only one active ticket" with appropriate transactions and constraints; Java conditions alone cannot guarantee this under concurrent writes. The ticket ID is an identity, not a business key preventing two people from claiming the same seat.

### Self-Check Questions

- Why does `PRIMARY KEY (tenant_id, order_number)` allow two tenants to share the same order number?
- If `customers.id` is already the PK, why is `UNIQUE (tenant_id, id)` sometimes declared as well?
- Why are `UNIQUE (email)` and `UNIQUE (tenant_id, email)` not interchangeable?
- What exception can a nullable `external_code` column create under a default unique constraint?
- Why is a duplicate-checking `SELECT` before `INSERT` insufficient under concurrent load?
- When consolidating data from multiple databases into one, are local unique constraints enough to prove IDs do not collide globally?

## 14. Checklist Before Shipping a Design

- Every entity has a clear identification rule: key components do not mutate arbitrarily and are enforced at the storage layer.
- Every "must not duplicate" field has an exact **scope**: table-wide, per tenant, per parent, per period, or active records only.
- Multi-tenant relationships are checked in Java services and, where required regardless of write path, constrained in the database using appropriate foreign keys.
- Column order in composite keys/indexes has been verified against frequent `WHERE`/`ORDER BY` clauses and measured on realistic data.
- Nullable columns, string normalization, and soft-delete policies are explicitly defined.
- Concurrent creation races are handled via data constraints and transactions; APIs return conflict responses and support idempotency where needed.
- Changing keys or uniqueness scope has a migration plan, reconciliation checks, backup/restore testing, and compatibility with affected APIs and consumers.

**Core takeaway:** single or composite keys are merely the **shape of the identifier**. Business rules must also define **within what scope it is unique**, and relationships must enforce **which records are allowed to reference which records**. When those three properties are faithfully represented in both the schema and Java write paths, persistence gains the foundation to preserve data integrity across application bugs, concurrent updates, and system evolution.
