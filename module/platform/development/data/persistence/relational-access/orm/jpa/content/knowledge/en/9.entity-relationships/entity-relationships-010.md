# Verifying Relationship Models with SQL and Real Data

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Entity Relationships

A JPA model may look reasonable when reading annotations like `@ManyToOne`, `@OneToMany`, and `@JoinColumn`, yet you can only confirm it works properly by cross-checking against the **actual schema**, **written data rows**, **SQL executed by the provider**, and **transactional behavior**. For example, declaring "an order belongs to a customer" is not enough to know whether the foreign key column is populated correctly, whether the database requires the customer to exist, or whether a query accidentally duplicates orders.

This lesson builds a customer–order–order-line–product model, moving from JPA annotations to DDL, sample data, JOIN queries, constraints, relationship updates, cascades, and integration tests. The goal is to build a habit of **verifying through observable evidence**, rather than guessing from annotation names.

## 1. Learning Objectives

After this lesson, you will be able to:

- Translate an entity relationship into corresponding **foreign key columns, primary keys, unique constraints, and join tables**.
- Distinguish **cardinality** (1–1, 1–N, N–N), **optionality**, **owning side**, **cascade**, and **fetch strategy**.
- Prepare sample datasets covering normal cases, missing children, and multiple child records.
- Use SQL `JOIN`, `LEFT JOIN`, `COUNT`, `GROUP BY`, and foreign key conditions to inspect relationships.
- Verify that persisted entities populate FKs properly and that relationship changes update FKs as expected.
- Reproduce and explain FK, `NOT NULL`, `UNIQUE`, referenced-record deletion, and orphan removal errors.
- Spot redundant queries, N+1, row multiplication, and discrepancies between SQL row counts and entity counts in the persistence context.
- Write integration tests checking the **real database**, avoiding conclusions drawn solely from in-memory object graphs.
- Distinguish what JPA describes from what database constraints actually enforce.

## 2. Start by Cross-Checking Three Layers

When verifying an association, inspect all three layers together:

```text
LAYER 1 — JAVA / JPA MODEL
Customer  1 ------ * PurchaseOrder
                     1 ------ * OrderLine
                                  * ------ 1 Product

    @OneToMany / @ManyToOne / @JoinColumn
                 |
                 v
LAYER 2 — DATABASE SCHEMA
customers(id PK)
purchase_orders(id PK, customer_id FK)
order_lines(id PK, order_id FK, product_id FK)
products(id PK)
                 |
                 v
LAYER 3 — DATA AND EXECUTED SQL
purchase_orders.customer_id = customers.id
order_lines.order_id = purchase_orders.id
order_lines.product_id = products.id

INSERT / UPDATE / DELETE / SELECT / JOIN
```

Layer 1 represents **mapping intent**. Layer 2 determines which rules the database enforces. Layer 3 reveals which rows are actually created, which queries run, and whether outcomes match business rules.

A bug can surface at any layer: Java references the wrong object, mapping specifies the wrong FK column, schema lacks constraints, data imported by another tool is invalid, or hand-written queries join on wrong keys.

### 2.1. Reading Relationships with Concrete Questions

| Question | Where to check? |
|---|---|
| Must an order belong to a customer? | `optional` on the association, FK `NOT NULL`, validation, and actual data |
| Which side determines `customer_id`? | `@JoinColumn`/owning side, actual SQL `INSERT/UPDATE` |
| Does deleting a customer delete its orders? | JPA cascade, `remove` behavior, and schema FK `ON DELETE` |
| Does fetching 100 orders load customers? | Fetch strategy, JPQL, SQL logs/metrics, persistence context |
| Can two orders share the same customer? | Cardinality, sample data, and constraints; a plain FK is not inherently unique |
| Can an order exist with zero order lines? | Collection optionality, business rules, and test data |
| Are two Java entities the same record? | PK, persistence context, and query results from a fresh context |

**A single annotation cannot answer every question.** For instance, `@ManyToOne(optional = false)` describes a mandatory association at the JPA layer, yet protecting data even when another application writes raw SQL requires `NOT NULL` and `FOREIGN KEY` in the database.

## 3. Running Model: Customers, Orders, and Products

Consider a simple sales system:

- A `Customer` can create **many** `PurchaseOrder`s.
- A `PurchaseOrder` belongs to **exactly one** `Customer`.
- A `PurchaseOrder` can have **many** `OrderLine`s, including zero lines while in draft state.
- Each `OrderLine` belongs to **exactly one** `PurchaseOrder` and references **exactly one** `Product`.
- A `Product` can appear in many `OrderLine`s.

### 3.1. Concise ER Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ PURCHASE_ORDERS : places
    PURCHASE_ORDERS ||--o{ ORDER_LINES : contains
    PRODUCTS ||--o{ ORDER_LINES : referenced_by

    CUSTOMERS {
        bigint id PK
        varchar full_name
    }
    PRODUCTS {
        bigint id PK
        varchar sku UK
        varchar display_name
    }
    PURCHASE_ORDERS {
        bigint id PK
        bigint customer_id FK
        varchar status
    }
    ORDER_LINES {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
```

The notation `||--o{` indicates one side has exactly one referenced object while the other side can have 0 or many objects. The diagram is a semantic model; the **actual SQL structure** in the next section defines concrete constraints.

### 3.2. Verification DDL

SQL example close to H2/PostgreSQL, using explicitly assigned IDs in this lesson so sample data has fixed numbers easy to verify. Production systems can substitute `IDENTITY`, `SEQUENCE`, or a suitable generator.

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(32) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    CONSTRAINT chk_order_lines_quantity CHECK (quantity > 0),
    CONSTRAINT chk_order_lines_price CHECK (unit_price >= 0),
    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT fk_line_product
        FOREIGN KEY (product_id) REFERENCES products(id)
);
```

In this example:

- PK ensures every row has a unique identifier.
- FK prevents an order from referencing a non-existent customer; similarly for order lines.
- `NOT NULL` enforces mandatory associations at the column level.
- `UNIQUE` prevents two products from sharing the same SKU.
- `CHECK` protects basic order-line values even against non-JPA SQL writes.
- There is no `UNIQUE (customer_id)` in `purchase_orders` because a customer can have multiple orders.
- There is no `ON DELETE CASCADE` on FKs; thus the database typically rejects deleting a parent that still has referencing children. This is a **schema decision**, independent of JPA cascades.

To verify a running system, inspect DDL or metadata of the **real database**, not just migration files in the repository. An unapplied migration or out-of-band schema edit can cause database state to diverge from source code.

## 4. Sample Data Good Enough to Catch Bugs

Pick data covering important edge cases: two customers, one customer with two orders, one order with multiple lines, one order with no lines, and one product used across multiple orders.

### 4.1. SQL Seed Data

```sql
INSERT INTO customers (id, full_name) VALUES
    (1, 'An'),
    (2, 'Binh');

INSERT INTO products (id, sku, display_name) VALUES
    (10, 'PEN-001',  'Pen'),
    (11, 'NOTE-01',  'Notebook'),
    (12, 'BAG-001',  'Bag');

INSERT INTO purchase_orders (id, customer_id, status) VALUES
    (100, 1, 'NEW'),
    (101, 1, 'DRAFT'),
    (102, 2, 'NEW');

INSERT INTO order_lines
    (id, order_id, product_id, quantity, unit_price)
VALUES
    (1000, 100, 10, 2, 15.00),
    (1001, 100, 11, 1, 40.00),
    (1002, 102, 10, 3, 15.00);
```

If the database does not support multi-row `INSERT ... VALUES (...), (...)`, split into separate INSERT statements. Run sample data in an **isolated test database** and reset/recreate between scenarios so results are repeatable.

### 4.2. Expected Relationships

| Record | Expected relationship |
|---|---|
| `Customer 1 (An)` | Has 2 orders: 100 and 101 |
| `Customer 2 (Binh)` | Has 1 order: 102 |
| `Order 100` | Belongs to customer 1, has 2 lines: 1000 and 1001 |
| `Order 101` | Belongs to customer 1, **has no lines** |
| `Order 102` | Belongs to customer 2, has 1 line: 1002 |
| `Product 10 (PEN-001)` | Appears in two order lines: 1000 and 1002 |
| `Product 11 (NOTE-01)` | Appears in line 1001 |
| `Product 12 (BAG-001)` | Not yet referenced in any line |

This dataset allows verifying not only linked cases, but also **no children**, **multiple children**, **reusing the same product**, and **needing LEFT JOIN to retain all records**.

### 4.3. Initial Verification Queries

```sql
SELECT id, customer_id, status
FROM purchase_orders
ORDER BY id;

SELECT id, order_id, product_id, quantity, unit_price
FROM order_lines
ORDER BY id;
```

Results must match the newly INSERTed values. If not, investigate transactions, schema, test fixtures, or which database is connected before evaluating JPA mappings.

## 5. JPA Mapping: Which Side Owns the Foreign Key?

In JPA, the **owning side** of a relationship determines how the association maps for database writes. In a bidirectional one-to-many relationship, the `@ManyToOne` side usually holds the FK.

### 5.1. Customer

```java
package demo.jpa;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Customer(Long id, String fullName) {
        this.id = Objects.requireNonNull(id);
        this.fullName = Objects.requireNonNull(fullName);
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public List<PurchaseOrder> getOrders() {
        return orders;
    }
}
```

`mappedBy = "customer"` specifies **the Java property name `customer`** on class `PurchaseOrder`. It does not refer to the `customer_id` column name in the database. `Customer.orders` is the inverse side in this bidirectional mapping.

### 5.2. PurchaseOrder

```java
package demo.jpa;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "status", nullable = false, length = 20)
    private String status;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Long id, Customer customer, String status) {
        this.id = Objects.requireNonNull(id);
        this.customer = Objects.requireNonNull(customer);
        this.status = Objects.requireNonNull(status);
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public void assignCustomer(Customer replacement) {
        this.customer = Objects.requireNonNull(replacement);
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line);
        line.assignOrder(this);
        lines.add(line);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.assignOrder(null);
        }
    }
}
```

In this example:

- `PurchaseOrder.customer` is the owning side of FK `purchase_orders.customer_id`.
- `PurchaseOrder.lines` is the inverse side of FK `order_lines.order_id`.
- `CascadeType.PERSIST` from order to line persists new lines when persisting the order; it **does not** mean the database FK auto-cascades.
- `orphanRemoval = true` indicates that a line removed from the lifecycle-owning relationship is deleted by JPA in an appropriate context.
- `removeLine()` removes the line from the collection and clears the Java reference to keep the object graph consistent. For a managed line, orphan removal schedules deletion; do not keep mutating/reattaching an entity marked for deletion as if its lifecycle were untouched.
- For `Customer`'s order list, the sample code omits bidirectional sync helpers; if in-memory updates to `Customer.orders` are needed, design helpers for both sides. **Changing `PurchaseOrder.customer` alone updates the FK via the owning side**; collections already loaded in the context might not reflect that change until properly managed/refreshed.

### 5.3. Product and OrderLine

```java
package demo.jpa;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 32)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    protected Product() {}

    public Product(Long id, String sku, String displayName) {
        this.id = Objects.requireNonNull(id);
        this.sku = Objects.requireNonNull(sku);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public Long getId() {
        return id;
    }
}
```

```java
package demo.jpa;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 12,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected OrderLine() {}

    public OrderLine(Long id, Product product,
                     int quantity, BigDecimal unitPrice) {
        this.id = Objects.requireNonNull(id);
        this.product = Objects.requireNonNull(product);
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.quantity = quantity;
        this.unitPrice = Objects.requireNonNull(unitPrice);
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }
    }

    void assignOrder(PurchaseOrder order) {
        this.order = order;
    }

    public Long getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public Product getProduct() {
        return product;
    }
}
```

For the relationship from line to product, `OrderLine.product` writes the `order_lines.product_id` column. One product can participate in many lines; therefore, do not put `UNIQUE (product_id)` on the line table.

**Note on examples:** the four classes above use pre-assigned IDs to match the DDL and sample dataset, so they **do not** carry `@GeneratedValue`. In projects using auto-generated keys, declare generators compatible with the schema; do not arbitrarily mix two identity strategies on the same table.

## 6. Verifying Each Relationship Type via SQL JOINs

### 6.1. Many Orders Belong to One Customer

```sql
SELECT
    o.id AS order_id,
    c.id AS customer_id,
    c.full_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
ORDER BY o.id;
```

Expected result:

| order_id | customer_id | full_name |
|---:|---:|---|
| 100 | 1 | An |
| 101 | 1 | An |
| 102 | 2 | Binh |

Check: **each order matches exactly one customer**. If a join produces multiple customers for one order, keys or join conditions are likely wrong. If orders vanish under an inner join, there may be orphaned data, nullable FKs, or unapplied constraints.

### 6.2. Checking One-to-Many with COUNT

```sql
SELECT
    c.id AS customer_id,
    c.full_name,
    COUNT(o.id) AS order_count
FROM customers c
LEFT JOIN purchase_orders o ON o.customer_id = c.id
GROUP BY c.id, c.full_name
ORDER BY c.id;
```

Result:

| customer_id | full_name | order_count |
|---:|---|---:|
| 1 | An | 2 |
| 2 | Binh | 1 |

`COUNT(o.id)` counts actual matching orders. `COUNT(*)` with `LEFT JOIN` would return `1` for a customer **with no orders**, because a result row still exists with null `o` columns. Thus, choose the count expression matching your intent.

### 6.3. Orders Can Have Zero Lines

```sql
SELECT
    o.id AS order_id,
    COUNT(ol.id) AS line_count
FROM purchase_orders o
LEFT JOIN order_lines ol ON ol.order_id = o.id
GROUP BY o.id
ORDER BY o.id;
```

Result:

| order_id | line_count |
|---:|---:|
| 100 | 2 |
| 101 | 0 |
| 102 | 1 |

`LEFT JOIN` preserves order 101 even with zero lines. With `INNER JOIN`, order 101 disappears. **This is a crucial distinction between "having no children" and "missing the parent record".**

### 6.4. Checking Lines Join to the Right Product

```sql
SELECT
    ol.id AS line_id,
    ol.order_id,
    p.sku,
    ol.quantity,
    ol.unit_price,
    ol.quantity * ol.unit_price AS line_total
FROM order_lines ol
JOIN products p ON p.id = ol.product_id
ORDER BY ol.id;
```

Expected result:

| line_id | order_id | sku | quantity | unit_price | line_total |
|---:|---:|---|---:|---:|---:|
| 1000 | 100 | PEN-001 | 2 | 15.00 | 30.00 |
| 1001 | 100 | NOTE-01 | 1 | 40.00 | 40.00 |
| 1002 | 102 | PEN-001 | 3 | 15.00 | 45.00 |

In real systems, use appropriate decimal arithmetic types for money and define currency/rounding rules in the domain. The table above only checks quantity × unit price on the illustrative data.

### 6.5. Order Totals and the Zero-Line Case

```sql
SELECT
    o.id AS order_id,
    COALESCE(SUM(ol.quantity * ol.unit_price), 0) AS total
FROM purchase_orders o
LEFT JOIN order_lines ol ON ol.order_id = o.id
GROUP BY o.id
ORDER BY o.id;
```

Result:

| order_id | total |
|---:|---:|
| 100 | 70.00 |
| 101 | 0.00 |
| 102 | 45.00 |

With zero lines, `SUM(...)` returns `NULL`, so `COALESCE` displays `0` if that matches display rules. Do not confuse an aggregate `NULL` with the order row not existing.

## 7. Reading JOIN Results Correctly: The Row Multiplication Issue

A very common mistake is assuming the SQL row count after a JOIN equals the parent entity count.

With sample data:

```sql
SELECT o.id AS order_id, ol.id AS line_id
FROM purchase_orders o
LEFT JOIN order_lines ol ON ol.order_id = o.id
ORDER BY o.id, ol.id;
```

Result:

| order_id | line_id |
|---:|---:|
| 100 | 1000 |
| 100 | 1001 |
| 101 | `NULL` |
| 102 | 1002 |

**There are 4 SQL rows yet only 3 orders.** Order 100 repeats across two rows because it has two lines.

### 7.1. Wrong Counts After Joining a Collection

Example:

```sql
SELECT
    c.id AS customer_id,
    COUNT(o.id) AS count_maybe_wrong
FROM customers c
JOIN purchase_orders o ON o.customer_id = c.id
LEFT JOIN order_lines ol ON ol.order_id = o.id
GROUP BY c.id
ORDER BY c.id;
```

For customer 1, `COUNT(o.id)` can evaluate to **3** because order 100 appears twice and order 101 appears once. Yet customer 1 has only **2 orders**.

If the intent is counting unique orders:

```sql
SELECT
    c.id AS customer_id,
    COUNT(DISTINCT o.id) AS order_count
FROM customers c
JOIN purchase_orders o ON o.customer_id = c.id
LEFT JOIN order_lines ol ON ol.order_id = o.id
GROUP BY c.id
ORDER BY c.id;
```

`COUNT(DISTINCT o.id)` returns 2 for customer 1 and 1 for customer 2.

### 7.2. JPQL and Entity Identity

JPQL can use `DISTINCT` when querying entities across collections:

```java
List<PurchaseOrder> orders = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines",
    PurchaseOrder.class
).getResultList();
```

The goal is avoiding duplicate references to the same root entity per expected semantics. However, providers/versions may handle deduplication in SQL or Java differently. Even when the Java list holds only 3 entities, the SQL JOIN may still return 4 rows before the ORM assembles the object graph.

**Do not treat `DISTINCT` as a default silver bullet for performance problems.** Across multiple collections, JOINs can multiply row counts dramatically; with pagination, collection fetch joins can prevent the provider from paginating cleanly in SQL. When a page of orders is needed, usually paginate order IDs first then load associations as needed, or use DTO projections.

## 8. WHERE and ON Can Change the Meaning of a LEFT JOIN

Suppose you want to list **all orders**, while showing which lines contain product 10.

Query:

```sql
SELECT o.id, ol.id AS matching_line_id
FROM purchase_orders o
LEFT JOIN order_lines ol
    ON ol.order_id = o.id
   AND ol.product_id = 10
ORDER BY o.id, ol.id;
```

This keeps all three orders, even orders lacking product 10 lines. Conversely:

```sql
SELECT o.id, ol.id AS matching_line_id
FROM purchase_orders o
LEFT JOIN order_lines ol ON ol.order_id = o.id
WHERE ol.product_id = 10
ORDER BY o.id, ol.id;
```

The condition in `WHERE` filters out rows where `ol` is null, making the result behave like an inner join for that predicate. Only orders containing a line with product 10 appear.

This is an important verification skill: when seeing "missing orders" in results, do not jump to blaming the `@OneToMany` mapping. Check whether filter conditions sit in `ON` or `WHERE` and whether they inadvertently discard parent records without children.

## 9. Verifying Persistence: How Does Java Modify FKs?

A new object graph **is not committed data**. To know an association was saved properly, create it inside a transaction, commit, and read it back from the database or a fresh persistence context.

### 9.1. Persisting a New Order and Line

Example using `EntityManager` with a `RESOURCE_LOCAL` persistence unit and existing customer/product rows in the database:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = em.find(Customer.class, 1L);
    Product product = em.find(Product.class, 10L);

    if (customer == null || product == null) {
        throw new IllegalStateException("Missing reference data");
    }

    PurchaseOrder order =
        new PurchaseOrder(103L, customer, "NEW");

    OrderLine line =
        new OrderLine(
            1003L,
            product,
            1,
            new BigDecimal("15.00")
        );

    order.addLine(line);
    em.persist(order);  // CascadeType.PERSIST registers the new line.

    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
} finally {
    em.close();
}
```

This snippet assumes `emf`, `jakarta.persistence.*`, and `java.math.BigDecimal` imports are present. The link is established on `OrderLine.order` via `order.addLine(line)`. After commit, verify directly:

```sql
SELECT id, customer_id, status
FROM purchase_orders
WHERE id = 103;

SELECT id, order_id, product_id, quantity, unit_price
FROM order_lines
WHERE id = 1003;
```

Expected result:

```text
purchase_orders:
    id = 103, customer_id = 1, status = 'NEW'

order_lines:
    id = 1003, order_id = 103, product_id = 10,
    quantity = 1, unit_price = 15.00
```

Seeing `order.getLines().size() == 1` **before commit** only confirms the Java collection contains the element. It does not prove the FK was written, the transaction succeeded, or the row exists in the database.

### 9.2. Why Is Updating Only the Inverse Side Insufficient?

In a bidirectional relationship:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

`mappedBy` marks the inverse side. The value `order_lines.order_id` is represented by:

```java
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

Semantically flawed model example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 100L);
OrderLine line = new OrderLine(
    1004L, product, 2, new BigDecimal("15.00")
);

// Only added to collection, forgot to set line.order:
order.getLines().add(line);
```

If code subsequently persists the line, `order_id` may be missing and violate `NOT NULL`, or the provider may not establish the association as expected. The right approach is operating through a helper that updates the owning side:

```java
order.addLine(line);
```

In real datasets, inspect `order_lines.order_id` directly after commit. The table is the final proof of persisted relationships.

### 9.3. Changing an Order's Customer

To transfer order 100 from customer 1 to customer 2:

```java
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);

Customer newCustomer =
    em.find(Customer.class, 2L);

order.assignCustomer(newCustomer);
tx.commit();
```

Because `PurchaseOrder.customer` is the owning side, the provider can issue SQL essentially like:

```sql
UPDATE purchase_orders
SET customer_id = 2
WHERE id = 100;
```

After commit, run:

```sql
SELECT id, customer_id
FROM purchase_orders
WHERE id = 100;
```

to confirm `customer_id = 2`. If `Customer.orders` was already loaded in the persistence context, the inverse-side collection does not automatically update in memory just because `assignCustomer` changed the FK; you need bidirectional sync helpers or reload state in an appropriate verification context.

**Note:** this is an experimental mutation; if running against seed data with further tests ahead, roll back or re-seed test data afterward.

## 10. Proving Database Constraints Actually Work

JPA annotations provide metadata; database constraints validate operations sent via JDBC or other SQL paths. The following failing queries should be run **in a test database**, each in its own transaction so they do not interfere with other results.

### 10.1. Non-Existent Foreign Key

```sql
INSERT INTO purchase_orders (id, customer_id, status)
VALUES (200, 999, 'NEW');
```

If FK `fk_order_customer` is properly created and enforced, the database rejects this because customer ID 999 does not exist.

Similarly:

```sql
INSERT INTO order_lines
    (id, order_id, product_id, quantity, unit_price)
VALUES
    (2000, 100, 999, 1, 10.00);
```

must be rejected because product 999 does not exist.

### 10.2. NOT NULL Protects Mandatory Associations

```sql
INSERT INTO purchase_orders (id, customer_id, status)
VALUES (201, NULL, 'NEW');
```

Must be rejected due to `customer_id NOT NULL`. If the DB accepts it, the running schema may differ from expected DDL or the constraint is disabled.

### 10.3. Unique Protects Business Codes

```sql
INSERT INTO products (id, sku, display_name)
VALUES (20, 'PEN-001', 'Another pen');
```

Must be rejected because product SKU `PEN-001` already exists. If you only check SKU in the service before insert, two concurrent transactions can both read "does not exist". A database unique constraint is essential to protect data under contention.

### 10.4. CHECK Protects Quantities and Unit Prices

```sql
INSERT INTO order_lines
    (id, order_id, product_id, quantity, unit_price)
VALUES
    (2001, 100, 10, 0, 15.00);
```

Must violate `CHECK (quantity > 0)`. Similarly, a negative price violates `chk_order_lines_price`.

### 10.5. Deleting a Referenced Parent

```sql
DELETE FROM customers WHERE id = 1;
```

With the sample data, customer 1 has two orders. Because the DDL **did not** declare `ON DELETE CASCADE`, the database typically rejects deleting due to existing FKs from `purchase_orders`.

If the application calls `em.remove(customer)` with matching cascade, JPA can proactively delete children before the parent. That is an **ORM-layer cascade mechanism**; it is not identical to database `ON DELETE CASCADE`. Define lifecycle policy before enabling either.

### 10.6. Constraint Verification Table

| Test operation | Constraint under test | Expected outcome |
|---|---|---|
| Order referencing customer 999 | FK `purchase_orders.customer_id` | Rejected |
| Order with `customer_id = NULL` | `NOT NULL` | Rejected |
| Line referencing product 999 | FK `order_lines.product_id` | Rejected |
| Product with duplicate SKU | `UNIQUE(products.sku)` | Rejected |
| Line with `quantity = 0` | `CHECK(quantity > 0)` | Rejected |
| Delete customer with orders | FK from order to customer | Rejected without valid child-deletion handling |
| Order 101 without lines | No minimum-one-line constraint in this schema | Allowed |

Do not write tests matching only a single provider-specific exception class across all DBs. With SQL errors, failure timing may be `persist()`, `flush()`, or `commit()`; exception wrapping also depends on the JPA provider and transaction manager.

## 11. Cascade, orphanRemoval, and ON DELETE Are Three Separate Issues

Seeing a parent-child association, many assume deleting the parent automatically deletes children. That is only true when **the lifecycle is configured accordingly**.

### 11.1. JPA Cascade

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

`CascadeType.PERSIST` lets persist propagate from a new order to new lines when properly managed; it **does not** mean `remove(order)` deletes lines. With full `CascadeType.ALL`, operations like persist/remove/merge can propagate to children per specification and configuration. Only use cascade types matching domain lifecycle ownership.

### 11.2. Orphan Removal

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines;
```

If `OrderLine` is lifecycle-owned by `PurchaseOrder` and validly removed from the association, the provider can schedule `DELETE` for the child row. This differs from "setting `order_id` to NULL": in the sample schema, the FK column is `NOT NULL`, so leaving an orphaned line makes no business sense.

Verify with two data snapshots:

```sql
-- Before operation:
SELECT id, order_id FROM order_lines WHERE id = 1000;

-- After removeLine(...) and commit:
SELECT id, order_id FROM order_lines WHERE id = 1000;
```

If orphan removal ran, the corresponding line record no longer exists. If only the Java collection changed while the row remains, check owning side, transactions, flush, and entity state.

### 11.3. Database ON DELETE CASCADE

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

This directs the **database** to delete child rows when a parent row is deleted via matching SQL. It differs from JPA cascade/remove: managed entities in the persistence context might not automatically update for deletions executed directly by the DB. When using DB cascade, understand interactions with caching and the persistence context.

| Mechanism | Who executes it? | Situation |
|---|---|---|
| `CascadeType.PERSIST` | JPA provider | Persists parent and registers child persistence |
| `CascadeType.REMOVE` | JPA provider | Deletes parent, propagates remove to children |
| `orphanRemoval = true` | JPA provider | Child removed from lifecycle-owning relationship |
| `ON DELETE CASCADE` | Database | Parent DELETE makes database delete related FK rows |
| Default non-cascading FK | Database | Blocks parent deletion while referencing children exist |

Do not enable all of them just because they all relate to deletion. A domain may require keeping historical orders even if a customer becomes inactive; in that case, avoid unconditional delete cascades from customer to order.

## 12. Verifying OneToOne and ManyToMany Relationships

The primary model uses `@ManyToOne`/`@OneToMany`. The other two relationship types need separate cross-checking against constraints/schema.

### 12.1. OneToOne: FK Alone Is Not Enough

Suppose each order has at most one delivery detail record:

```sql
CREATE TABLE order_delivery_details (
    order_id BIGINT PRIMARY KEY,
    recipient_name VARCHAR(150) NOT NULL,
    CONSTRAINT fk_delivery_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

`order_id` is both the PK of `order_delivery_details` and an FK to `purchase_orders`. Because `order_id` is the PK, **there cannot be two delivery details for the same order**.

Illustrative mapping:

```java
@Entity
@Table(name = "order_delivery_details")
public class OrderDeliveryDetail {

    @Id
    private Long orderId;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    @Column(name = "recipient_name", nullable = false)
    private String recipientName;

    protected OrderDeliveryDetail() {}

    public OrderDeliveryDetail(PurchaseOrder order, String name) {
        this.order = java.util.Objects.requireNonNull(order);
        this.recipientName = java.util.Objects.requireNonNull(name);
    }
}
```

`@MapsId` expresses that the detail's ID derives from the order's ID. On the inverse side, `PurchaseOrder` can have `@OneToOne(mappedBy = "order")` if reverse navigation is needed.

If using a separate FK column `order_id` without a unique constraint, the database can hold **multiple** details referencing one order even though Java says `@OneToOne`. Check with:

```sql
SELECT order_id, COUNT(*) AS detail_count
FROM order_delivery_details
GROUP BY order_id
HAVING COUNT(*) > 1;
```

With `order_id` as PK, this result must be empty. One-to-one must be protected by **matching PK or UNIQUE** in the database.

### 12.2. ManyToMany: The Join Table Is Real Data

Suppose a product has many shared tags, and each tag can belong to many products:

```sql
CREATE TABLE tags (
    code VARCHAR(32) PRIMARY KEY,
    label VARCHAR(100) NOT NULL
);

CREATE TABLE product_tags (
    product_id BIGINT NOT NULL,
    tag_code VARCHAR(32) NOT NULL,
    PRIMARY KEY (product_id, tag_code),
    FOREIGN KEY (product_id) REFERENCES products(id),
    FOREIGN KEY (tag_code) REFERENCES tags(code)
);
```

Mapping on the owning side `Product`:

```java
@ManyToMany
@JoinTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_code")
)
private Set<Tag> tags = new HashSet<>();
```

`Tag` side if reverse navigation is needed:

```java
@ManyToMany(mappedBy = "tags")
private Set<Product> products = new HashSet<>();
```

In real code, you need a `Tag` entity with `@Id` mapping `code`, plus `jakarta.persistence.*`, `java.util.Set`, and `java.util.HashSet` imports.

Verify via SQL:

```sql
INSERT INTO tags (code, label) VALUES
    ('OFFICE', 'Office'),
    ('POPULAR', 'Popular');

INSERT INTO product_tags (product_id, tag_code) VALUES
    (10, 'OFFICE'),
    (10, 'POPULAR'),
    (11, 'OFFICE');

SELECT p.sku, t.code
FROM products p
JOIN product_tags pt ON pt.product_id = p.id
JOIN tags t ON t.code = pt.tag_code
ORDER BY p.id, t.code;
```

The result must contain three link pairs. **The join table is where membership is expressed**, not a single FK column on `products` or `tags`. `PRIMARY KEY (product_id, tag_code)` prevents duplicate links in the database; `Set` in Java prevents duplicates per element `equals()/hashCode()` in memory.

Do not default to `CascadeType.REMOVE` from product to shared tags: deleting a product should not delete tags still used by other products. When the join table gains its own attributes such as tagging timestamp or actor, consider turning the relationship into an intermediate entity.

### 12.3. Table for Identifying Correct Structures

| JPA relationship | Common database structure | What to verify |
|---|---|---|
| `@ManyToOne` | FK on source table | Correct FK column, parent exists, optionality |
| `@OneToMany(mappedBy=...)` | Same FK on many side, no new FK on parent | Owning side writes FK properly; collection loads all children |
| `@OneToOne` | FK with unique constraint or shared PK | One owner cannot point to multiple details |
| `@ManyToMany` | Join table with two FKs | Accurate link pairs, no unintended duplication |
| `@ElementCollection` | Collection table or value columns per mapping | Elements lack independent entity identity |

## 13. Inspect the Running Schema, Not Just Annotations

To confirm the database truly has FKs, PKs, uniques, and not-nulls, first inspect table metadata. Many databases support parts of the `INFORMATION_SCHEMA` standard:

```sql
SELECT
    table_name,
    constraint_name,
    constraint_type
FROM information_schema.table_constraints
WHERE table_name IN (
    'customers',
    'products',
    'purchase_orders',
    'order_lines'
)
ORDER BY table_name, constraint_type, constraint_name;
```

Schema naming/organization, letter casing, and metadata completeness vary by database. For column lists per constraint, also inspect `information_schema.key_column_usage`, `referential_constraints`, or database-specific catalogs.

For example, in PostgreSQL check table definitions with `psql` (`\d purchase_orders`) or inspect applied DDL/migrations. In MySQL/MariaDB use `SHOW CREATE TABLE purchase_orders`; in Oracle/SQL Server query the corresponding catalogs.

**What must be verified is not just constraint names.** Confirm it points from the **right source column** to the **right target column**, has intended `NOT NULL`/`UNIQUE`, and is enabled/enforced.

### 13.1. Checking for Orphans with Data Queries

If data was imported before creating FKs or the database ever disabled constraints, look for existing orphaned rows:

```sql
SELECT
    o.id,
    o.customer_id
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE c.id IS NULL;
```

With our sample schema enforcing FKs and NOT NULL, the result must be empty.

Similarly for lines:

```sql
SELECT
    ol.id,
    ol.order_id,
    ol.product_id
FROM order_lines ol
LEFT JOIN purchase_orders o ON o.id = ol.order_id
LEFT JOIN products p ON p.id = ol.product_id
WHERE o.id IS NULL OR p.id IS NULL;
```

If rows are returned, current data or constraints violate the assumed model. Do not just fix JPA mappings and ignore legacy data; establish a consistent backfill/cleanup/migration plan.

### 13.2. Check Nulls and Uniqueness Too

```sql
SELECT *
FROM purchase_orders
WHERE customer_id IS NULL;
```

And:

```sql
SELECT sku, COUNT(*) AS n
FROM products
GROUP BY sku
HAVING COUNT(*) > 1;
```

If the database lacks constraints yet current data happens to be clean, those queries still return empty results. Thus you must **combine schema inspection and data queries**; either one alone is insufficient to confirm the model is protected.

## 14. Relation Between SQL Logs and Real Outcomes

A JPA provider can generate valid SQL for the mapping that does not necessarily look like what a reader guesses from Java code.

Example access:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 100L);
Customer customer = order.getCustomer();
String name = customer.getFullName();
```

With `fetch = FetchType.LAZY`, the provider may load the order first and then load the customer when accessing its property; if the customer is already in the persistence context, no extra SQL may be needed. If the association is eagerly fetched, the provider may use a join or multiple queries depending on provider and query.

### 14.1. Enabling Hibernate Logs in Learning Environments

Example properties:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.generate_statistics=true
```

In Hibernate 6 logging systems, common categories are:

```properties
# Exact key syntax depends on the logging framework:
org.hibernate.SQL=DEBUG
org.hibernate.orm.jdbc.bind=TRACE
```

Actual Spring Boot/Logback/Log4j configs use framework-specific prefixes and syntax. Enable bind parameter logging only in test/dev environments when appropriate, as queries can contain sensitive data and logs can grow large.

Observe all of these:

1. Which tables/columns/JOIN conditions appear in executed SQL.
2. Which bind parameter values are sent when verifying FKs.
3. SQL statement count and JDBC call count.
4. Real data post-commit from a fresh context/connection.
5. Whether constraint errors surface at `persist()`, `flush()`, or `commit()`.

**SQL logs are evidence of sent commands; post-commit SELECTs are evidence of persisted state.** Both types of evidence complement each other.

### 14.2. How Does N+1 Happen?

```java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder o : orders) {
    System.out.println(o.getCustomer().getFullName());
}
```

One query loads the order list, followed potentially by extra queries loading customers not yet in the persistence context. In our sample data, since 3 orders reference only 2 customers, customer loads may be reused and extra queries need not equal order count. On large datasets, this is a common source of N+1.

When a use case needs the customer for every order, you can use:

```java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "join fetch o.customer " +
    "order by o.id",
    PurchaseOrder.class
).getResultList();
```

Compare SQL logs and results of both versions. `JOIN FETCH` does not change domain cardinality; it only instructs loading the association data in that query.

### 14.3. Observing N+1 Without First-Level Cache Masking It

If the same context previously called `find` on all customers, the loop above might not issue extra SELECTs. That does not prove the query is free of N+1 risk.

To make experiments readable:

- Create an isolated dataset and a **fresh EntityManager** for each scenario.
- Do not preload customers in the same context.
- Run one operation, recording SQL counts/metrics.
- Close the context and open a fresh one for the next scenario.
- Compare under identical datasets and query conditions.

Persistence context memory, second-level cache, batch fetching, and provider settings can all alter query counts. When benchmarking, explicitly record which cache/batch mechanisms are enabled.

## 15. Persistence Context Can Skew Verification Conclusions

JPA manages entities via the persistence context and first-level cache. That is helpful during business execution, yet can mislead interpretation of test outcomes.

### 15.1. In-Memory Objects Differ from DB Data

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 100L);
Customer customer2 = em.find(Customer.class, 2L);

order.assignCustomer(customer2);

// Here the Java object already points to customer2,
// yet the transaction may not have flushed/committed.
```

At this exact point, `order.getCustomer().getId()` equaling `2` is insufficient to assert the database has `customer_id = 2`. To verify commit, complete the transaction successfully and read from a new context.

### 15.2. Flush Differs from Commit

```java
tx.begin();

PurchaseOrder order = em.find(PurchaseOrder.class, 100L);
order.assignCustomer(em.find(Customer.class, 2L));

em.flush();    // SQL UPDATE may have executed inside the transaction.
tx.rollback(); // Changes are undone.
```

A query executed within the same transaction after flush may see uncommitted updates. Yet the database in another transaction might not see them depending on isolation level. **Post-rollback data is the durable outcome needed to evaluate failed transactions.**

### 15.3. Direct SQL Writes Can Make Managed Entities Stale

Suppose `em` loaded order 100, and another tool updates `purchase_orders.customer_id` directly. The managed object may still retain the previously read state.

During verification, use `em.refresh(order)` when appropriate or close and reopen a context to read actual state. Do not call `em.find()` repeatedly inside the same persistence context to prove the database changed; the second call can immediately return the already-managed object.

### 15.4. Transaction Isolation and Concurrent Data

With concurrent transactions, a SELECT can see different data depending on `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, or database settings. When an integration test checks "post-commit" data, ensure the write transaction committed successfully and the new read transaction has an appropriate scope/isolation.

## 16. Integration Testing: Confirming Relations at the Database Layer

Unit tests calling `order.addLine(line)` can test Java helpers, yet proving FKs work properly requires **integration tests that actually persist and read back**.

### 16.1. Sample Test Scenarios

For the model in Section 5, valuable scenarios include:

| Scenario | Operation | What to verify in the database |
|---|---|---|
| Create order | Persist order attached to Customer 1 | Row `purchase_orders.customer_id = 1` |
| Create lines via cascade | Persist order with 2 lines | Both rows have the right `order_id` |
| Change customer | Change owning side and commit | `customer_id` column updated |
| Remove line with orphan removal | Detach child from collection, commit | Line row deleted |
| Customer without orders | Create standalone customer | `LEFT JOIN + COUNT(o.id) = 0` |
| Invalid FK | Reference non-existent ID | Database rejects |
| One-to-one | Try creating two details for same order | PK/UNIQUE rejects second record |
| Many-to-many | Add/remove product tags | Join table reflects link pairs |
| Fetching | Load order list and customers | SQL/metrics match fetch plan |

### 16.2. Illustrative JUnit Example Checking Data Post-Commit

Assume the test fixture provides `EntityManagerFactory emf` and seeded customer 1 and product 10. Code uses Java/JUnit 5 structure:

```java
@Test
void persistingOrderWritesForeignKeys() {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Customer customer = em.find(Customer.class, 1L);
        Product product = em.find(Product.class, 10L);

        PurchaseOrder order =
            new PurchaseOrder(300L, customer, "NEW");
        order.addLine(new OrderLine(
            3000L, product, 2, new BigDecimal("15.00")
        ));

        em.persist(order);
        em.getTransaction().commit();
    } catch (RuntimeException error) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw error;
    } finally {
        em.close();
    }

    // Use a fresh EM to avoid merely reading the old context's object graph.
    EntityManager verify = emf.createEntityManager();
    try {
        Object[] row = (Object[]) verify.createNativeQuery(
            "SELECT o.customer_id, l.product_id " +
            "FROM purchase_orders o " +
            "JOIN order_lines l ON l.order_id = o.id " +
            "WHERE o.id = :orderId"
        )
        .setParameter("orderId", 300L)
        .getSingleResult();

        assertEquals(1L, ((Number) row[0]).longValue());
        assertEquals(10L, ((Number) row[1]).longValue());
    } finally {
        verify.close();
    }
}
```

The example assumes imports for JUnit `@Test`, `assertEquals`, JPA, and `BigDecimal`. Because a test fixture may run multiple times, use an isolated database or reset data to avoid ID 300/3000 collisions; also create `emf` for the right persistence unit and close it after the suite.

This is a **proposed test pattern**, not an observed test run result. In Spring Data JPA applications, test transactions may auto-rollback by default; to verify **committed** data from a fresh context/transaction, configure test boundaries properly so the write transaction actually commits before verification.

### 16.3. Testing Constraint Violations in an Isolated Transaction

To verify an FK, run a fresh transaction and roll back on error:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    em.createNativeQuery(
        "INSERT INTO purchase_orders (id, customer_id, status) " +
        "VALUES (:id, :customerId, :status)"
    )
    .setParameter("id", 301L)
    .setParameter("customerId", 999L)
    .setParameter("status", "NEW")
    .executeUpdate();

    em.getTransaction().commit();

    throw new AssertionError(
        "Expected foreign-key violation was not raised");
} catch (jakarta.persistence.PersistenceException expected) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    // In real tests, inspect the specific SQL/constraint cause.
} finally {
    em.close();
}
```

This snippet illustrates a testing direction, not a complete exception-testing harness. Depending on database/provider, exceptions may be wrapped or thrown at commit, so real tests should use proper assertion utilities, isolate transactions, and ensure unexpected exceptions are not swallowed. If a constraint can be deferred, push the transaction to the point where it is actually checked.

**A good integration test must answer "What did SQL write?"** rather than just "What did the Java object return?".

## 17. Building Valuable Verification Datasets

A dataset with one parent and one child is too simplistic. Many mapping bugs still pass tests:

- `INNER JOIN` hides bugs if every parent has a child.
- A composite key missing one component hides bugs if the remaining value happens to be unique.
- `@OneToOne` missing UNIQUE hides bugs until two children reference the same parent.
- N+1 is hard to spot when querying only one entity.
- Wrong cascade remove is hard to detect without shared data or historical children.

Organize datasets around these cases:

| Data pattern | Purpose |
|---|---|
| Parent without children | Verify optionality and LEFT JOIN |
| Parent with one child | Verify basic mapping |
| Parent with multiple children | Verify 1–N and JOIN row multiplication |
| Two parents referencing the same shared entity | Verify N–1, product/tag relationships, and dangerous cascades |
| Child referencing non-existent ID | Verify FK |
| Two rows with duplicate business keys | Verify UNIQUE |
| NULL FK field | Verify NOT NULL |
| Multi-tenant/composite-key data (if applicable) | Verify full key components and access scoping |
| Sufficiently large dataset | Verify query plans, indexes, N+1, and pagination |

Every test suite should have clear seed data, expected rows, and cleanup. When testing constraint-breaking cases, run on a resettable test database, never on production data.

## 18. Relational Schemas and Migrations: Limits of Annotations

JPA can generate/adjust schemas in some providers, yet for systems with real data, schemas should be managed via migrations. For example, changing an annotation from:

```java
@JoinColumn(name = "customer_id")
```

to:

```java
@JoinColumn(name = "buyer_id")
```

does not ensure the old `customer_id` column was migrated, data was copied to `buyer_id`, old FKs/indexes were replaced with new constraints, and applications are compatible.

A verification workflow for a relationship change should include:

1. Read the business model: cardinality, optionality, ownership, and lifecycle.
2. Update JPA mappings.
3. Write corresponding DDL migrations.
4. Plan how existing data will be migrated/backfilled.
5. Run migrations on a test database with representative data.
6. Inspect actual metadata/constraints.
7. Run SQL queries verifying FK values and relationship row counts.
8. Run integration tests for CRUD, cascade, deletion, and queries.
9. Check SQL/EXPLAIN if changes affect performance.

**Renaming a Java field does not automatically rename a SQL column**, and vice versa. Mappings and migrations must express one consistent model together.

### 18.1. Watching `show_sql` Alone Is Not Enough

A successful `INSERT` on a test database missing an FK can still create bad reference rows. Therefore, in pipelines verify **constraints exist** and **tests intentionally violating constraints are rejected**.

### 18.2. Sequence of Changes When a Relationship Becomes Mandatory

Suppose `purchase_orders.customer_id` was previously nullable, and business rules now require NOT NULL. A data-safe migration needs to:

- Find existing rows with `customer_id IS NULL`.
- Apply a rule to fix/backfill bad data.
- Add `NOT NULL` and the appropriate FK once data is valid.
- Update `optional=false`/`nullable=false` and validation.
- Verify creating an order without a customer is rejected.

Do not just edit annotations hoping the database cleans up existing data on its own.

## 19. Verifying Relationship Performance with Real SQL

A **data-correct** model may still fall short on performance. When evaluating, start from emitted SQL and processed row counts.

### 19.1. Indexes for FKs

In many DBMSs, target-table PKs are indexed, yet **indexes on source-table FK columns are not always created automatically**. For queries frequently fetching orders by customer or lines by order, consider:

```sql
CREATE INDEX idx_orders_customer_id
    ON purchase_orders(customer_id);

CREATE INDEX idx_order_lines_order_id
    ON order_lines(order_id);

CREATE INDEX idx_order_lines_product_id
    ON order_lines(product_id);
```

Indexes improve certain queries/FK checks yet carry storage and write overhead. Measure on real workloads and data volumes rather than adding indexes blindly just because a column is an FK.

### 19.2. EXPLAINing JOIN Plans

Example:

```sql
EXPLAIN
SELECT o.id, c.full_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE c.id = 1;
```

`EXPLAIN` syntax and plan metrics depend on the database. On sample data with just three orders, the database may pick a sequential/table scan despite an index, which is not necessarily wrong. Evaluate with representative data volumes.

### 19.3. Measuring SQL Count of a Use Case

A screen showing "20 latest orders with customer and total amount" can be implemented in multiple ways:

- Query orders then lazily access customer/lines.
- `JOIN FETCH` customer and lines.
- Two queries: paginate orders, then fetch lines and compute totals.
- DTO projection or direct aggregate SQL.

Each approach differs in query count, JOIN row count, and mapping cost. Record at least: SQL count, total time, rows read, entities created in the persistence context, and extra query count. Do not infer performance from a `fetch = LAZY` or `EAGER` annotation alone.

### 19.4. Paginating When Joining One-to-Many

If the query:

```java
"select o from PurchaseOrder o left join fetch o.lines"
```

is paginated with `setMaxResults(20)`, some providers may paginate in memory or emit warnings because a collection JOIN yields multiple SQL rows per order. For accurate, efficient pagination, typically paginate by order IDs first then load related data, or use suitable aggregates/projections.

Do not conclude a pagination approach works until you verify order counts, deterministic ordering, and actual SQL.

## 20. Diagnostic Workflow When JPA Outcomes Do Not Match Expectations

When encountering bugs like "order missing customer", "duplicated list items", "incomplete child deletion", or "N+1", follow this flow:

```text
1. Clarify business expectation
   |
   v
2. Sketch PK, FK, cardinality, optionality
   |
   v
3. Inspect actual schema: columns, FKs, UNIQUE, NOT NULL
   |
   v
4. SELECT relevant rows directly
   |
   v
5. JOIN in SQL to verify true row counts
   |
   v
6. Cross-check @JoinColumn / mappedBy / @JoinTable mappings
   |
   v
7. Check transaction and EntityManager state
   |
   v
8. Inspect provider-emitted SQL, bind values, query counts
   |
   v
9. Reproduce with minimal test dataset
   |
   v
10. Fix at the right layer, then re-verify DB and object graph
```

### 20.1. Example: "Order Has Lines in Java, Yet DB Has None"

Check sequentially:

- Did `order.getLines()` contain the line before persist?
- Did `line.getOrder()` point to order, or was only the inverse collection modified?
- Is there an appropriate `CascadeType.PERSIST` if persisting lines through order?
- Did the transaction commit successfully?
- Did the log show `INSERT INTO order_lines`?
- Does `order_lines.order_id` in the DB match the order's PK?
- Did the verification query open a fresh EM after commit?

### 20.2. Example: "Fetched Three Orders Yet Query Returned Four Rows"

Check:

- Is there a JOIN to `order_lines`?
- Does Order 100 have two lines?
- Are results counting **SQL rows** or **distinct root entities**?
- Is `COUNT(o.id)` multiplied by a collection JOIN?
- Are `COUNT(DISTINCT o.id)` or appropriate aggregate/pagination queries used for the requirement?

### 20.3. Example: "Deleting Order Fails with Foreign Key Error"

Check:

- Does the database have the `order_lines.order_id` FK?
- Has a line lifecycle policy been chosen?
- Are `CascadeType.REMOVE`, `orphanRemoval`, or `ON DELETE CASCADE` used consistently with rules?
- Did the app forget to delete lines still referencing the order?
- Is there an incomplete transaction/flush?
- If using DB cascade, does the current persistence context/cache still hold stale managed lines?

Each step yields concrete evidence, isolating **mapping**, **schema**, **lifecycle**, or **query** issues rather than guessing annotation edits.

## 21. Comprehensive Practice Lab

Build a Java application using the four entities from Section 5 and a test database containing the dataset from Section 4. Use Jakarta Persistence API and a suitable provider. Start from migration-created DDL, then complete these parts:

### Part A — Verifying the Static Model

1. Draw an ER diagram from the JPA classes.
2. Match every `@JoinColumn` against FK names in the schema.
3. Identify owning side/inverse side for each relationship.
4. Check which columns are `NOT NULL`, `UNIQUE`, and which tables hold FKs.
5. Run metadata queries to confirm constraints actually exist.

### Part B — Verifying Data

1. Seed customers, products, orders, and lines.
2. Run `JOIN` to fetch orders with customers; note the 3 expected rows.
3. Run `LEFT JOIN` and `COUNT(ol.id)`; observe order 101 having 0 lines.
4. Compute total per order; verify 70.00, 0.00, 45.00.
5. Join order–line and explain why there are 4 SQL rows for 3 orders.

### Part C — Verifying Updates and Lifecycles

1. Persist a new order and two lines in one transaction.
2. Commit, open a fresh context, and SELECT actual FKs.
3. Change an order's customer via the owning side, commit, and read back.
4. Remove a line from an orphan-removal collection; confirm the row is deleted.
5. Try deleting a customer with orders; observe the FK constraint.
6. Roll back after `flush`; use a fresh context to confirm data was not committed.

### Part D — Verifying Performance

1. Load an order list and access customer inside a loop.
2. Record query count and compare with `JOIN FETCH`.
3. Join to the `lines` collection and count distinct orders.
4. Inspect query plans when filtering by customer ID.
5. Observe index impact as dataset size grows.

### Part E — Extending Relationship Types

1. Create table `order_delivery_details` with shared PK and FK to order; verify one-to-one behavior.
2. Create `tags` and `product_tags`; verify many-to-many links and key-pair uniqueness.
3. Attempt an association update solely on the inverse side and explain why it is insufficient.
4. Compare JPA cascade against `ON DELETE CASCADE` in the test database.

Result tracking table:

| Scenario | Expectation | SQL/rows/constraints to observe |
|---|---|---|
| Read order–customer | Each order has exactly one customer | `customer_id` FK and JOIN |
| Read order–line | Order 101 has 0 lines | `LEFT JOIN` |
| Persist new order | FK right after commit | `INSERT` and SELECT from fresh context |
| Change customer | FK changes | `UPDATE purchase_orders` |
| Remove orphan line | Line disappears | `DELETE order_lines` |
| Duplicate SKU | No extra product created | UNIQUE |
| Delete parent with children | Depends on deletion policy | FK / cascade |
| Load 100 orders with association | No unintended extra queries | SQL count/metrics |
| Paginate across collection JOIN | Order count and order accurate | SQL and pagination output |

You do not need to memorize every SQL string a provider generates. You need to understand the **database semantics** of each relationship, know how to verify with concrete data, and explain observed differences.

## 22. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Having `@OneToMany` means the parent table has an FK column." | In bidirectional `mappedBy`, the FK usually sits on the many-side table. |
| "`mappedBy` specifies a database column name." | `mappedBy` specifies the Java association property name on the owning side. |
| "Adding child to collection guarantees the DB writes the FK." | Must update owning side and perform appropriate persistence/transaction steps. |
| "`optional=false` protects all data in the DB by itself." | Real `NOT NULL`/FK constraints and validation are needed. |
| "`@OneToOne` stops two rows from referencing one parent in the DB." | Database needs matching UNIQUE or shared PK. |
| "`@ManyToMany` needs no link table." | Many-to-many in RDBMS typically needs a join table with two FKs. |
| "Equal entities in Java prove data is saved." | Must commit and verify from a fresh context/transaction. |
| "`flush()` means data is committed." | Flush sends changes inside the transaction; rollback can still undo them. |
| "4 JOIN rows mean 4 orders." | One order with multiple lines can span multiple SQL rows. |
| "`COUNT(*)` after LEFT JOIN is always child count." | A parent with zero children still produces a row; count a non-null child column. |
| "LEFT JOIN always keeps parent even if WHERE filters child." | WHERE predicates on child can eliminate null rows and drop parents. |
| "`CascadeType.REMOVE` and `ON DELETE CASCADE` are identical." | One acts at the ORM layer, one at the database; impact on persistence context differs. |
| "`LAZY` guarantees no N+1." | Lazy can lead to many SELECTs when accessing relations in loops. |
| "If H2 passes, production DB is identical." | Dialects, constraints, isolation, indexes, and execution plans can differ. |
| "Right annotations are enough." | Schema, data, SQL, transactions, and domain rules must all align. |

## 23. Self-Check Questions

1. In `Customer`–`PurchaseOrder`, which table holds the FK column and which Java field is the owning side?
2. If `Customer.orders` contains an order yet `PurchaseOrder.customer` is unassigned, why might SQL fail to save the link?
3. Why does `LEFT JOIN` with `COUNT(ol.id)` display orders lacking order lines, whereas `INNER JOIN` does not?
4. Why can an order with two lines make `COUNT(o.id)` inaccurate after joining and grouping?
5. To enforce `@OneToOne` in the database, what extra property does the FK need?
6. If tags are shared by many products, which FKs and constraints should the join table have?
7. How does `orphanRemoval=true` differ from `ON DELETE CASCADE`?
8. When a test calls `persist` and `flush`, why are explicit commit or rollback steps still needed?
9. When re-reading an entity inside the same persistence context, why can you not be sure a SQL SELECT executed?
10. Why might N+1 not show up when testing one order, yet appear on a 100-order screen?
11. If a JOIN query is correct yet data has orphaned FKs, which layer should you inspect?
12. When changing a mapped field from `customer_id` to `buyer_id`, what tasks beyond editing annotations must be performed?

## 24. Core Takeaways

```text
JPA intent:
    @ManyToOne / @OneToMany / @OneToOne / @ManyToMany
    @JoinColumn / @JoinTable / mappedBy
             |
             v
Schema evidence:
    PRIMARY KEY
    FOREIGN KEY
    NOT NULL
    UNIQUE
    CHECK
             |
             v
Data evidence:
    SELECT written FKs
    JOIN on the right columns
    COUNT(DISTINCT ...) when needed
    LEFT JOIN for childless parents
             |
             v
Lifecycle evidence:
    persist / dirty checking / remove
    flush / commit / rollback
    fresh context post-commit
             |
             v
Operational evidence:
    SQL logs, bind parameters, query counts
    execution plans, indexes, pagination
```

**Core principle:** a JPA relationship is only fully verified when the object model, schema constraints, and post-transaction data all express the exact same business rule. Start with PKs/FKs and a small dataset with edge cases, write independent SQL to confirm cardinality, and only then evaluate object graphs, cascades, fetching, and performance produced by the JPA provider.
