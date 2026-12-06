# Foundational Normalization and Reducing Data Redundancy

## Learning Objectives

After this lesson, you can:

1. Explain why repeating the same **business fact** across multiple rows causes update, insertion, and deletion anomalies.
2. Read a data table and identify **functional dependencies**, **candidate keys**, and entity boundaries.
3. Apply **First Normal Form (1NF), Second Normal Form (2NF), and Third Normal Form (3NF)** in practical scenarios; recognize when to consider Boyce–Codd Normal Form (BCNF).
4. Decompose tables into relations that join back accurately, protecting integrity with **PRIMARY KEY, UNIQUE, FOREIGN KEY, NOT NULL, and CHECK**.
5. Design Java repositories querying normalized data via JOINs, avoiding both data bugs and unnecessary N+1 queries.
6. Distinguish **harmful data duplication** from **historical snapshots or intentional read projections**, and know how to govern each choice.
7. Plan schema migrations with live data, transactions, indexes, monitoring, and recoverability.

This lesson belongs to the **Schemas and Constraints** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The focus is foundational persistent storage design for Java applications: choosing data models, defining persistence boundaries, organizing tables, optimizing queries, and ensuring transactional and schema-change correctness. Examples use PostgreSQL for SQL illustration; normalization concepts belong to the relational model and should be applied in line with actual DBMS capabilities.

## 1. Why Normalize?

Suppose every product line in an order is stored together in one large table:

| tenant_id | order_no | line_no | ordered_at | customer_code | customer_name | product_sku | product_name | quantity | sold_unit_price |
| --- | --- | ---: | --- | --- | --- | --- | --- | ---: | ---: |
| T1 | SO-100 | 1 | 2026-11-20 | C01 | An Phat | P10 | Office Desk | 1 | 1500000 |
| T1 | SO-100 | 2 | 2026-11-20 | C01 | An Phat | P20 | Office Chair | 2 | 650000 |
| T1 | SO-101 | 1 | 2026-11-21 | C01 | An Phat | P10 | Office Desk | 1 | 1500000 |
| T2 | SO-100 | 1 | 2026-11-21 | C01 | Minh Duc | P10 | Meeting Table | 1 | 2400000 |

This table can still be useful as a report export, yet it is risky as the **sole source holding all master information**.

- **Update anomaly:** customer `C01` in tenant `T1` changes their name. Because the customer name lives on many order lines, missing even one row leaves a single customer with multiple conflicting current names.
- **Insert anomaly:** you want to add product `P30` to the catalog before any order exists. If all information lives only inside order lines, adding a product depends on a non-existent order.
- **Delete anomaly:** deleting the last order line referencing `P20` can simultaneously erase the only record of that product.
- **Storage and transfer waste:** customer name, product name, and order timestamp repeat across every order line. Write load and validation effort scale with the number of copies.

**Normalization** organizes relations around data meaning and dependencies to curb these anomalies. A more important goal than "splitting tables into small pieces" is ensuring **each fact is managed consistently at the place responsible for owning it**.

Not every identical value across tables is harmful duplication. For example, an order line's `sold_unit_price` is the **unit price at the time of sale**, whereas the catalog price is the **current price**: two pieces of information with different temporal meanings that may both need to be stored.

## 2. Core Concepts: Keys and Functional Dependencies

### 2.1. Keys Identifying a Row

A **superkey** is a set of attributes that distinguishes every row in a relation. A **candidate key** is a minimal superkey: removing any attribute breaks uniqueness. One candidate key is chosen as the **PRIMARY KEY**, and remaining candidate keys can be protected with `UNIQUE`.

In the raw order-lines table, if the business rule is "each line is uniquely numbered within an order of a tenant," then:

```text
(tenant_id, order_no, line_no) -> exact order line
```

That is a meaningful composite key. `order_no` alone is not globally unique because both tenants `T1` and `T2` can issue `SO-100`.

If a global surrogate `order_id` is added later, **the uniqueness rule for `(tenant_id, order_no)` still needs its own constraint**. Adding an ID does not automatically protect business keys.

### 2.2. Functional Dependencies

The notation `X → Y` means: under the data rules, **two rows sharing the same X value must share the same Y value**. This is a semantic constraint on the data, not merely an accidental correlation across a few current sample rows.

Assumed dependencies in our example:

```text
(tenant_id, order_no)          -> ordered_at, customer_code
(tenant_id, customer_code)     -> customer_name
(tenant_id, product_sku)       -> product_name
(tenant_id, order_no, line_no) -> product_sku, quantity, sold_unit_price
```

These hold only if the business confirms: customer codes are never reused for another customer in the same tenant, product SKUs are unique per tenant, order time is an attribute of the **order**, and each line has one selling unit price.

If customer codes can change, or the same SKU is reused across eras, consider more stable IDs and effective-dated models. Never force a functional dependency just because sample rows "seem to line up."

### 2.3. Dependencies Do Not Disappear by Renaming Columns

Renaming `customer_name` to `display_name`, adding an auto-increment `id`, or stuffing all columns into JSON solves nothing if many rows still keep independent copies of the **current customer name**. You must adjust **where data is owned, constrained, and updated**.

## 3. First Normal Form (1NF): Every Attribute Has a Defined Domain

At a foundational level, 1NF requires a relation to consist of rows whose attributes hold values from defined domains, rather than treating "repeating column groups" or "arbitrary lists inside one cell" as independent sub-columns of the same relation.

Example hard-to-query design:

```text
orders:
order_no | product_1 | qty_1 | product_2 | qty_2 | product_3 | qty_3
SO-100   | P10       | 1     | P20       | 2     | NULL      | NULL
```

Questions arise immediately: what if an order has 4 lines? How many columns must we search to find every order containing `P10`? Where does the FK to products go? A cleaner shape is a one-to-many relation:

```text
orders(order_id, order_no, ...)
order_lines(order_id, line_no, product_id, quantity, ...)
```

Each product line becomes a row with an explicit key, eliminating the need to keep adding `product_4`, `qty_4` for future orders.

**Note on "atomicity":** atomicity depends on the **data domain and required operations**. An address string, phone number, or JSON value does not automatically violate 1NF simply because it can be split into parts. However, if the application frequently filters, joins, constrains, and updates internal components independently, structured columns/tables offer far better control. Avoid treating "1NF bans JSON/arrays everywhere" as a mechanical rule across all DBMSs.

## 4. Second Normal Form (2NF): No Dependency on Part of a Candidate Key

**2NF** requires being in 1NF and having every non-prime attribute depend **fully on every complete candidate key**, rather than on a proper subset of a composite candidate key.

Given the raw table's candidate key:

```text
(tenant_id, order_no, line_no)
```

order timestamp `ordered_at` and `customer_code` depend only on:

```text
(tenant_id, order_no)
```

In other words, a **portion** of the composite key already determines the order header fields. Storing them repeatedly in every product line creates a *partial dependency* and update anomalies.

Decompose into:

```text
orders:
  (tenant_id, order_no) -> ordered_at, customer_code

order_lines:
  (tenant_id, order_no, line_no) -> product_sku, quantity, sold_unit_price
```

When an order has ten lines, `ordered_at` is stored once in the header table, not ten times. Order lines retain only line-specific data and the referencing order key.

**A subtle misconception:** if a table has a single-column candidate key, it cannot violate 2NF by depending on *a non-empty proper part of a single key*, yet it can still violate 3NF. Adding a `row_id` surrogate PK therefore does not automatically normalize inherent business dependencies. When analyzing normal forms, examine **all true candidate keys**, not just a later-added technical PK.

## 5. Third Normal Form (3NF): Eliminating Transitive Dependencies That Cause Redundancy

**3NF** goes further: facts about one entity should not be duplicated inside another entity merely because the two are linked.

After separating `orders` and `order_lines`, suppose `orders` still holds:

```text
tenant_id | order_no | customer_code | customer_name
```

The rules:

```text
(tenant_id, order_no)      -> customer_code
(tenant_id, customer_code) -> customer_name
```

show that customer name is determined **transitively through the customer**. If customer name represents a customer's current information, let `customers` manage it and keep only the customer reference key in `orders`.

Similarly, `product_name` belongs in the `products` catalog when it represents the **current product name**; `order_lines` stores only `product_id`.

The resulting model:

```mermaid
erDiagram
    TENANTS ||--o{ CUSTOMERS : "owns"
    TENANTS ||--o{ PRODUCTS : "owns"
    TENANTS ||--o{ ORDERS : "owns"
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_LINES : "contains"
    PRODUCTS ||--o{ ORDER_LINES : "appears in"

    CUSTOMERS {
        uuid customer_id PK
        uuid tenant_id FK
        text customer_code
        text customer_name
    }

    PRODUCTS {
        uuid product_id PK
        uuid tenant_id FK
        text sku
        text product_name
        decimal catalog_unit_price
    }

    ORDERS {
        bigint order_id PK
        uuid tenant_id FK
        uuid customer_id FK
        text order_no
        timestamp ordered_at
    }

    ORDER_LINES {
        bigint order_id PK
        integer line_no PK
        uuid tenant_id FK
        uuid product_id FK
        integer quantity
        decimal sold_unit_price
    }
```

**More precisely:** a relation is in 3NF if for every non-trivial functional dependency `X → A`, at least one holds: `X` is a superkey, or `A` is a **prime attribute** (appearing in at least one candidate key). The mnemonic "the key, the whole key, and nothing but the key" is handy for simple schemas, yet cannot replace the formal definition when candidate keys overlap.

**BCNF** is stricter: for every non-trivial functional dependency `X → Y`, `X` must be a superkey. BCNF helps when 3NF leaves anomalies across overlapping candidate keys. Some BCNF decompositions make it harder to preserve all functional dependencies directly with per-table constraints; at the foundational level, prioritize identifying rules, clean join reconstruction, and enforceable constraints before pushing normalization to extremes.

## 6. Normalized PostgreSQL Schema

Below is an illustrative schema featuring stable technical keys, tenant-scoped business key uniqueness, and composite foreign keys blocking cross-tenant links.

```sql
CREATE TABLE tenants (
    tenant_id uuid PRIMARY KEY,
    tenant_name text NOT NULL
);

CREATE TABLE customers (
    customer_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants(tenant_id),
    customer_code text NOT NULL,
    customer_name text NOT NULL,
    CONSTRAINT uq_customer_code_per_tenant
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_customer_identity_per_tenant
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE products (
    product_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants(tenant_id),
    sku text NOT NULL,
    product_name text NOT NULL,
    catalog_unit_price numeric(18,2) NOT NULL
        CHECK (catalog_unit_price >= 0),
    CONSTRAINT uq_product_sku_per_tenant
        UNIQUE (tenant_id, sku),
    CONSTRAINT uq_product_identity_per_tenant
        UNIQUE (tenant_id, product_id)
);

CREATE TABLE orders (
    order_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants(tenant_id),
    order_no text NOT NULL,
    customer_id uuid NOT NULL,
    ordered_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_order_no_per_tenant
        UNIQUE (tenant_id, order_no),
    CONSTRAINT uq_order_identity_per_tenant
        UNIQUE (tenant_id, order_id),
    CONSTRAINT fk_order_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);

CREATE TABLE order_lines (
    tenant_id uuid NOT NULL,
    order_id bigint NOT NULL,
    line_no integer NOT NULL CHECK (line_no > 0),
    product_id uuid NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    sold_unit_price numeric(18,2) NOT NULL
        CHECK (sold_unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_line_order_same_tenant
        FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id),
    CONSTRAINT fk_line_product_same_tenant
        FOREIGN KEY (tenant_id, product_id)
        REFERENCES products (tenant_id, product_id)
);

CREATE INDEX idx_orders_tenant_ordered
    ON orders (tenant_id, ordered_at DESC, order_id DESC);

CREATE INDEX idx_orders_tenant_customer
    ON orders (tenant_id, customer_id);

CREATE INDEX idx_lines_tenant_product
    ON order_lines (tenant_id, product_id);
```

This schema illustrates one concrete approach, **not the only formula**.

- `orders.order_id` is a single-column PK for internal references. `UNIQUE (tenant_id, order_no)` preserves the uniqueness scope of business order numbers.
- `customers` and `products` hold current names in one place. `orders` holds only `customer_id`; `order_lines` holds only `product_id`.
- `order_lines.quantity` and `order_lines.sold_unit_price` belong exclusively to the transaction that occurred, rather than being derived from today's catalog state.
- `order_lines.tenant_id` appears redundant alongside `orders.tenant_id`, yet is retained to **directly constrain** that both the order and the product belong to the line's tenant. The `UNIQUE (tenant_id, id)` constraints on parent tables, though redundant for uniqueness since `id` is already PK, are required by PostgreSQL for composite foreign keys.
- `PRIMARY KEY (order_id, line_no)` ensures one order cannot have two lines with the same sequence number. Orders from other tenants can reuse the same `line_no` without conflict.
- PostgreSQL creates indexes backing PK and UNIQUE constraints, yet **does not automatically create all indexes on child FK referencing columns**. Indexes added for query patterns or FK checks should be measured; extra indexes also add write overhead.

With multi-tenant data, even after foreign keys prevent cross-tenant customer or product links, the Java/API layer must still **authenticate users and verify authorization** on the tenant and record. Integrity constraints do not replace access control.

### 6.1. Comparing Constraint Responsibilities

| Constraint | What Does It Protect? | What Does It Not Automatically Protect? |
| --- | --- | --- |
| `PRIMARY KEY (order_id, line_no)` | Uniqueness and non-NULL for line key pairs | Which customer may view the order |
| `UNIQUE (tenant_id, order_no)` | No duplicate order numbers within a tenant | That all tenants follow the same order-number format |
| `FOREIGN KEY (tenant_id, customer_id)` | Attached customer exists in the exact same tenant | Whether the order has been paid |
| `NOT NULL` | Required field carries a value | Whether the value is business-accurate |
| `CHECK (quantity > 0)` | Quantity is a positive integer | Whether inventory has enough stock to sell |
| Transaction | Group of changes with DB commit/rollback boundary | Automatic consistency across independent databases |

To keep inventory non-negative when multiple transactions buy concurrently, add appropriate concurrency controls (conditional updates, row locks, transactions, and conflict handling). Schema normalization alone does not solve race conditions.

## 7. Reassembling Data Properly with JOINs

After splitting tables, an order-details screen combines related facts:

```sql
SELECT
    o.order_id,
    o.order_no,
    o.ordered_at,
    c.customer_name,
    l.line_no,
    p.sku,
    p.product_name,
    l.quantity,
    l.sold_unit_price
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
JOIN order_lines AS l
  ON l.tenant_id = o.tenant_id
 AND l.order_id = o.order_id
JOIN products AS p
  ON p.tenant_id = l.tenant_id
 AND p.product_id = l.product_id
WHERE o.tenant_id = ?
  AND o.order_no = ?
ORDER BY l.line_no;
```

The `?` placeholders belong to **JDBC** and must be bound via prepared statements. JOIN conditions include `tenant_id` so query paths reflect tenant scope too. `JOIN` excludes orders with zero lines; if the UI must display empty orders, consider `LEFT JOIN` and matching read-mapping logic.

Illustrative Java repository (Java 17+, PostgreSQL JDBC driver, `Connection` passed from a lifecycle-managing layer):

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class OrderDetailsRepository {
    public record OrderLineView(
            long orderId,
            String orderNo,
            String customerName,
            int lineNo,
            String sku,
            String productName,
            int quantity,
            BigDecimal soldUnitPrice) {}

    public List<OrderLineView> findLines(
            Connection connection, UUID tenantId, String orderNo)
            throws SQLException {

        String sql = """
            SELECT o.order_id, o.order_no, c.customer_name,
                   l.line_no, p.sku, p.product_name,
                   l.quantity, l.sold_unit_price
            FROM orders o
            JOIN customers c
              ON c.tenant_id = o.tenant_id
             AND c.customer_id = o.customer_id
            JOIN order_lines l
              ON l.tenant_id = o.tenant_id
             AND l.order_id = o.order_id
            JOIN products p
              ON p.tenant_id = l.tenant_id
             AND p.product_id = l.product_id
            WHERE o.tenant_id = ? AND o.order_no = ?
            ORDER BY l.line_no
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, tenantId);
            ps.setString(2, orderNo);

            try (ResultSet rs = ps.executeQuery()) {
                List<OrderLineView> rows = new ArrayList<>();
                while (rs.next()) {
                    rows.add(new OrderLineView(
                        rs.getLong("order_id"),
                        rs.getString("order_no"),
                        rs.getString("customer_name"),
                        rs.getInt("line_no"),
                        rs.getString("sku"),
                        rs.getString("product_name"),
                        rs.getInt("quantity"),
                        rs.getBigDecimal("sold_unit_price")));
                }
                return rows;
            }
        }
    }
}
```

This **reads normalized data** in a single SQL query instead of:

1. Fetching the order.
2. Looping over lines to query each product.
3. Looping again to fetch customer names or related fields.

The second pattern causes **N+1 queries**: one initial query triggers many tiny follow-up queries, each paying network latency. ORMs like JPA/Hibernate can also suffer N+1 issues if lazy loading and read screens are overlooked. Solve them with proper JOINs, batch fetching, projections, or dedicated queries; normalization does not mean issuing one database round-trip per entity.

Inspect execution plans with `EXPLAIN (ANALYZE, BUFFERS)` in test environments using representative data. Indexes for order-number lookup and order lines help this query, and not all multi-table JOINs are slow; cost depends on row counts, selectivity, statistics, and the database planner.

## 8. Normalization Does Not Mean "Never Duplicate Data"

A practical principle: **whenever data is copied, clarify whether the copy represents the exact same fact or a distinct fact in time or state**.

### 8.1. Historical Snapshots Are Independent Business Facts

A product catalog may raise a price from 1,500,000 to 1,700,000. An order already paid at 1,500,000 cannot be recalculated at the new price.

```text
products.catalog_unit_price  = 1.700.000  (current price)
order_lines.sold_unit_price  = 1.500.000  (transaction price)
```

These are **two distinct facts**, not a normalization mistake to remove. Likewise, an invoice may need to retain the shipping address, buyer name, or tax rate *at issuance time*. When accurate history is required, model snapshots or effective-dated version tables rather than relying solely on current state.

### 8.2. Aggregated Data or Intentionally Replicated Read Tables

An admin dashboard querying statistics across millions of orders frequently may need:

- Daily summary tables of sales counts/amounts per tenant.
- Materialized views or projection tables updated from an event stream.
- Caches for infrequently changing reference data.
- A separate analytics store for heavy aggregations or complex reporting.

When doing so, establish the **authoritative source**, acceptable staleness, update strategy, retries, idempotency, and *reconciliation* jobs. Know whether copies are transactionally consistent immediately or **eventually consistent**.

### 8.3. Deciding Based on Measurements

| Priority | Default Foundational Design | When to Consider Replication? |
| --- | --- | --- |
| Correctness and maintainability | Normalize source data, enforce DB constraints | When read paths exhibit measured performance issues |
| Single-order detail screen | JOIN master and line tables | When SLAs miss even after query/index tuning |
| Monthly reports over large datasets | May use summary queries or analytics store | Summary tables / materialized views often fit |
| Data requiring frozen history | Store snapshots with independent meaning | Do not treat snapshots as redundant duplicates to purge |
| Very high write load, distributed data | Evaluate storage model and transaction boundaries | Query-tailored projections, accepting consistency trade-offs |

**Conversely, over-normalization also has costs.** Splitting every minor attribute into its own table multiplies JOINs, complicates schemas, and increases operational overhead without eliminating real anomalies. Choose normalization depth based on **data dependencies and usage patterns**, not table count.

## 9. Correctness of Table Decomposition

After splitting a table into multiple relations, check two criteria:

1. **Lossless join:** joining back on the proper keys must reconstruct the original meaningful tuples without generating spurious "phantom" rows or losing valid combinations.
2. **Dependency preservation:** important rules can be enforced via constraints on the decomposed relations where possible, avoiding multi-table JOINs on every check.

For example, separating `orders` from `order_lines` relies on `(tenant_id, order_no) → ordered_at, customer_code`. Storing proper linking keys and FKs lets line items accurately trace back to header information.

A **wrong** split stores only `customer_name` on order lines and joins by name to locate the customer. Two customers can share a name, causing the JOIN to fabricate false matches. Always use stable keys like `customer_id` and referential constraints.

Another mistake is omitting `tenant_id` when codes are only unique per tenant: joining on `order_no` alone could match tenant `T1`'s order with tenant `T2`'s order lines. Join predicates must align with the designed keys and uniqueness scopes.

**Constraints do not invent business rules out of thin air.** For instance, `FOREIGN KEY` guarantees a referenced row exists, yet does not prove historical sale prices are valid, warehouse stock is sufficient, or each order is paid exactly once.

## 10. Many-to-Many Relationships and Normalization

A many-to-many relationship, such as students and courses, typically uses a **junction table**:

```sql
CREATE TABLE students (
    student_id uuid PRIMARY KEY,
    full_name text NOT NULL
);

CREATE TABLE courses (
    course_id uuid PRIMARY KEY,
    title text NOT NULL
);

CREATE TABLE enrollments (
    student_id uuid NOT NULL REFERENCES students(student_id),
    course_id uuid NOT NULL REFERENCES courses(course_id),
    enrolled_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, course_id)
);
```

`enrollments` represents the **fact "this student enrolled in this course"**; `enrolled_at` belongs to that relationship. Never create `course_1`, `course_2` columns in `students` or pack comma-separated course IDs into a single column, forfeiting direct FKs.

If students can enroll in the same course multiple times across different terms, `(student_id, course_id)` is **no longer sufficient** as the key. Add `term_id` or `enrollment_id` per business rules, and add a unique constraint to block duplicates within the same term.

Key design depends on data semantics; never pick keys from a few sample records alone.

## 11. Normalization, Transactions, and Concurrency Control

Splitting tables means a single business operation must write to **multiple tables**. For example, creating an order header and three lines:

```text
BEGIN
  INSERT orders ... RETURNING order_id
  INSERT order_lines (line_no = 1) ...
  INSERT order_lines (line_no = 2) ...
  INSERT order_lines (line_no = 3) ...
COMMIT
```

In PostgreSQL, these writes belong in **one transaction** whenever the business forbids persisting a partial order missing some lines. If an error occurs before commit, roll back rather than persisting half an operation.

In JDBC, a transaction coordinator should manage `Connection`, `setAutoCommit(false)`, `commit()`, `rollback()`, and proper resource closing; repositories simply run assigned data-access statements. A standalone method returning `order_id` does not mean the transaction committed.

These constraints remain vital for correctness under concurrent writes:

- `UNIQUE (tenant_id, order_no)` blocks two requests creating the same order number in a tenant even when both read "not found."
- `FOREIGN KEY` prevents references to non-existent customers or products within the declared scope.
- `CHECK` rejects invalid row-level values, such as negative quantities.
- Invariants involving **multiple rows**, such as "stock cannot go negative" or "only one seat sold," still need locking/transactions/conditional updates or specialized constraints. Normalization does not replace them.

If a client times out after sending a create request, the transaction may or may not have committed; never spawn endless new records on retry. Use a stable **idempotency key**, unique constraints, and a consistent response strategy to prevent duplicating business intent. This is write-path design responsibility regardless of table count.

## 12. Migrating from a Raw Table to a Normalized Schema

A live system cannot simply drop the old table and build new ones. Proceed in phases:

1. **Confirm true dependencies:** clarify tenant scope, product keys, customer codes, order numbers, historical snapshots, and which fields may mutate.
2. **Audit data quality:** look for one customer code with multiple names, duplicate line numbers, conflicting product SKUs, or missing foreign keys.
3. **Create new tables and constraints:** deploy schemas with PK/UNIQUE/FK/CHECK; plan indexes and validation timing.
4. **Backfill with reconciliation:** load tenants, customers, and products first; map to stable IDs; then load orders and lines. Never blindly merge two distinct entities just because display names match.
5. **Switch write paths:** you may need a compatibility/dual-write period or change-event stream; define the source of truth, ordering, and recovery rules clearly.
6. **Switch read paths:** move repositories/APIs to JOIN the new tables; measure latency and query counts; test orders with many lines and historical records.
7. **Verify before retiring legacy paths:** compare order counts, line counts, order totals, missing keys, and tenant mismatches. Complete backups, rollback plans, and cutover before dropping legacy tables.

**Do not compare row counts alone.** Two schemas can share identical order counts while having wrong customer mappings, wrong prices, or missing order lines. Verify business invariants at multiple levels with explicit discrepancy thresholds and investigation procedures.

Adding `UNIQUE` can fail on legacy duplicates. Adding `FOREIGN KEY` can fail on orphan records. On large tables, building indexes or validating constraints can affect queries/locks depending on the DBMS. Use online DDL capabilities where supported, test under representative load, and monitor performance post-cutover.

## 13. Common Misconceptions

| Misconception | Problem | Accurate Understanding |
| --- | --- | --- |
| "Fewer tables are always faster" | Wide tables duplicate facts and invite update anomalies | Check query patterns, sizes, and constraints first |
| "Normalization means putting every column in its own table" | Creates complex JOINs without solving real dependencies | Split by keys, dependencies, and entity semantics |
| "A primary key provides full integrity" | Leaves business codes and cross-tenant links unprotected | Add appropriate UNIQUE, FK, CHECK, NOT NULL |
| "Current price should replace sold price" | Corrupts order history | Store transaction snapshots or price versions |
| "JOINs are always slow" | Depends on indexes, selectivity, and execution plans | Benchmark and tune reads before replicating data |
| "Unique constraints replace idempotency" | Newly generated IDs/codes can still represent retried requests | Design idempotency keys and retry contracts |
| "Checking duplicates in Java is enough" | Two transactions can both pass the check | Enforce unique constraints at the DB and handle errors |
| "1NF forbids JSON in all cases" | Confuses domain attributes with query requirements | Pick types based on data model and rules to enforce |
| "All data duplication is wrong" | Loses essential historical snapshots or read projections | Distinguish independent snapshots from replicated views |

## 14. Applied Exercises

### Exercise 1 — Identifying Dependencies

A table contains:

```text
school_id, class_code, class_name,
student_id, student_name, enrollment_year,
teacher_id, teacher_name
```

Assume:

- `(school_id, class_code)` identifies a class within a school.
- `student_id` identifies a student system-wide.
- A student can attend multiple classes across years.
- The teacher assigned to a class can change from year to year.

Answer:

1. Which functional dependencies must be confirmed before decomposing tables?
2. Which attributes belong to student, class, teacher, and the **enrollment/assignment relationship**?
3. If each student can enroll at most once per class per year, what unique constraint fits?
4. Why does storing only `teacher_name` in the class table make teacher changes hard to manage?
5. If you must know who taught a class **last year**, should you use a snapshot or an effective-dated assignment table?

**Hint:** consider `students(student_id, student_name)`, `classes(class_id, school_id, class_code, class_name)`, `teachers(teacher_id, teacher_name)`, `enrollments(student_id, class_id, enrollment_year)`, and a class/year teacher-assignment relation. If rules allow, add `UNIQUE (student_id, class_id, enrollment_year)`. Historical rules should be modeled over time instead of overwriting teacher names or IDs and losing past records.

### Exercise 2 — Fixing an Order Table Design

Input table:

```text
order_no | customer_email | customer_name | sku_list | qty_list | current_price_list
```

Requirements:

- A customer can place many orders.
- The same email can appear across multiple tenants.
- A product's current price can change after purchase.
- An order can contain many products; each product can appear in many orders.

Propose tables and keys. Then explain how to prevent four bugs: cross-tenant email collisions, historical price drift, deleting an order erasing a customer, and two requests creating the same order number.

**Suggested answer:** separate `customers`, `products`, `orders`, `order_lines`, and `tenants` as needed. Use `UNIQUE (tenant_id, email)` if email is required and normalized per policy, `UNIQUE (tenant_id, order_no)` for order numbers, and FKs for relationships. Order lines preserve `sold_unit_price`; transactions and uniqueness checks stop concurrent bad writes. If emails can collide or change in practice, choose a stable customer ID as the referencing key rather than keying on email.

### Self-Check Questions

1. Is a table with a single-column PK holding both `customer_id` and current `customer_name` automatically in 3NF? Why or why not?
2. Given PK `(order_id, line_no)`, `ordered_at` depends only on `order_id`. Which normal form does that directly relate to?
3. Why does joining two tables by display name fail to guarantee faithful reconstruction of source data?
4. Why does `UNIQUE (tenant_id, order_no)` differ from `UNIQUE (order_no)`?
5. Why is storing `sold_unit_price` on an order line not necessarily harmful duplication?
6. When should you consider a summary table instead of adding more JOINs to a system-wide report?

## 15. Pre-Freeze Schema Checklist

- Functional dependencies come from **confirmed business rules**, not guesses from a handful of sample rows.
- Every table has appropriate keys; one-to-many and many-to-many relationships are modeled cleanly.
- Columns holding current state are clearly separated from historical snapshots or versions.
- PK, UNIQUE, FK, NOT NULL, and CHECK protect invariants enforceable in the database.
- Tenant scope, NULL semantics, and referential delete/update policies are explicitly defined.
- Common read paths have suitable JOINs, indexes, and pagination; Java/ORM N+1 pitfalls are addressed.
- Multi-table write paths run in transactions with proper business boundaries, error handling, and retry/idempotency where needed.
- Replicated read data has an authoritative source, update rules, lag monitoring, and reconciliation.
- Schema changes include backfill plans, historical data validation, compatible rollout, and rollback plans.

**Core takeaway:** normalization places each fact in its rightful home so updating a customer, product, or order does not require chasing uncontrolled copies. Paired with well-designed constraints, transactions, and queries, it forms the foundation for Java applications to keep persistent data consistent and maintainable.
