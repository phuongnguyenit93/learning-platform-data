# Evaluating Pagination When Queries Use JOIN and DISTINCT

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** DTOs and Pagination

Pagination allows an application to retrieve slices of a dataset instead of loading all results at once. For a simple query selecting only a root entity, limiting records with `setFirstResult()` and `setMaxResults()` is straightforward. However, when a query includes a `JOIN`, especially a **one-to-many** or **many-to-many** relationship, the number of SQL rows can far exceed the number of entities the application intends to display.

Adding `DISTINCT` sometimes resolves entity duplication, but it **does not guarantee** that every combination of `JOIN`, `JOIN FETCH`, `ORDER BY`, and pagination will be correct or efficient. The most important question is identifying **what unit is being paginated**:

- A SQL row after JOIN?
- A root entity (`PurchaseOrder`)?
- A DTO row containing values from both parent and child?
- A data group after `GROUP BY`?
- Or an aggregate whose child collection must be loaded completely?

This lesson helps you evaluate a query properly before passing it into `Page`, `Slice`, offset pagination, or keyset pagination. The examples use Jakarta Persistence (JPA), JPQL, illustrative SQL, and Spring Data JPA. They are organized around business cases for an order list, searching orders by SKU, and a detail screen that also requires order lines.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **SQL result rows**, **unique root entities**, and **DTO rows**.
2. Explain why a `JOIN` across a collection produces multiple rows for the same entity.
3. Distinguish between a regular `JOIN` and a `JOIN FETCH` in terms of purpose and association-loading outcome.
4. Describe `DISTINCT` in SQL and `SELECT DISTINCT entity` in JPQL.
5. Identify situations where `DISTINCT` does not deduplicate by the root entity key, especially when a projection contains child fields.
6. Explain why paginating over SQL rows and then deduplicating entities can produce **underfilled pages, root entities repeated across pages, or missing children**.
7. Understand the limitations of `setFirstResult()`/`setMaxResults()` when using a collection fetch join.
8. Build consistent data queries and `COUNT(DISTINCT ...)` queries.
9. Use `EXISTS` when you only need to check “has at least one matching child,” avoiding unnecessary row multiplication.
10. Write the **two-step strategy: fetch the root IDs for a page first, then load the graph for those IDs**.
11. Understand why `WHERE id IN :ids` does not automatically preserve the order of the IDs.
12. Use DTO projections for list views that do not require the entire entity graph.
13. Choose `Page` or `Slice` in Spring Data JPA based on whether total page count is needed.
14. Design a stable `ORDER BY` with a unique tie-breaker to avoid non-deterministic results when multiple records share the same sort value.
15. Recognize the problem when sorting by a collection property, such as an order having multiple SKUs.
16. Distinguish between offset pagination and keyset/seek pagination, along with the impact of concurrently changing data.
17. Measure SQL statements, row counts, memory, query plans, and correctness rather than looking only at JPQL row counts.
18. Design tests with data containing one parent, multiple children, no children, and multiple children matching the same filter.

## 2. Three Result Layers to Distinguish

Consider this model:

```text
PurchaseOrder
    |
    +-- OrderLine A
    +-- OrderLine B
    +-- OrderLine C
```

With a SQL JOIN:

```sql
SELECT o.id, o.order_number, l.id, l.sku
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
WHERE o.id = 1001;
```

The database may return:

| order_id | order_number | line_id | sku |
|---:|---|---:|---|
| 1001 | ORD-1001 | 501 | SKU-A |
| 1001 | ORD-1001 | 502 | SKU-B |
| 1001 | ORD-1001 | 503 | SKU-C |

Here we have:

- **3 SQL rows**.
- **1 unique root Order**, ID = 1001.
- **3 distinct OrderLines**.
- If the projection is `(orderId, sku)`, there are **3 distinct DTO rows**.

Saying “the query returns three records” is not precise enough when designing pagination. You must know **three of what**.

### 2.1. A Root Entity Differs from a JOIN Row

`PurchaseOrder#1001` has the same primary key across all three SQL rows. JPA maintains an identity map, so the same root ID within a persistence context represents the same managed entity identity. However, a JPQL query without `DISTINCT` and with a to-many `JOIN` can still return **multiple positions in the result list pointing to that same entity instance**.

For example:

```text
Result List:
  [Order#1001, Order#1001, Order#1001]
```

This is different from JPA creating three independent managed Order instances. The list may repeat **references to the same instance**, while the persistence context preserves entity identity.

### 2.2. A DTO Row Is Its Own Unit

If the query selects:

```jpql
SELECT NEW demo.dto.OrderLineRow(
    o.id,
    o.orderNumber,
    l.sku
)
FROM PurchaseOrder o
JOIN o.lines l
```

each child row creates a separate projection. Two DTO rows sharing the same `orderId` but with different SKUs are **not duplicate records** in the semantics of the projection.

Therefore, before adding `DISTINCT`, determine whether the DTO represents an **Order** or an **OrderLine**.

### 2.3. A Group After GROUP BY Is Also Its Own Unit

If the query is:

```jpql
SELECT o.id, COUNT(l)
FROM PurchaseOrder o
LEFT JOIN o.lines l
GROUP BY o.id
```

then each result row represents **one Order group**, not one JOIN row. Pagination can apply to these groups if `ORDER BY` and `COUNT` are designed properly.

---

## 3. Sample Dataset Illustrating Pagination Bugs

Suppose the `purchase_orders` table has five orders:

| Order ID | Order Number | Created At |
|---:|---|---|
| 1001 | ORD-1001 | 2026-11-01 09:00 |
| 1002 | ORD-1002 | 2026-11-02 09:00 |
| 1003 | ORD-1003 | 2026-11-03 09:00 |
| 1004 | ORD-1004 | 2026-11-04 09:00 |
| 1005 | ORD-1005 | 2026-11-05 09:00 |

Order lines:

| Line ID | Order ID | SKU | Quantity |
|---:|---:|---|---:|
| 501 | 1001 | A-01 | 2 |
| 502 | 1001 | B-01 | 1 |
| 503 | 1001 | C-01 | 4 |
| 504 | 1002 | B-02 | 3 |
| 505 | 1004 | A-02 | 1 |
| 506 | 1004 | A-03 | 2 |
| 507 | 1005 | C-02 | 1 |

**Order 1003 has no Lines.** This record is crucial for testing the difference between `JOIN` and `LEFT JOIN`.

If you join the two tables ordered by Order ID, Line ID:

```sql
SELECT
    o.id AS order_id,
    l.id AS line_id
FROM purchase_orders o
LEFT JOIN order_lines l
    ON l.order_id = o.id
ORDER BY o.id ASC, l.id ASC;
```

the result has eight SQL rows:

| SQL Position | order_id | line_id |
|---:|---:|---:|
| 1 | 1001 | 501 |
| 2 | 1001 | 502 |
| 3 | 1001 | 503 |
| 4 | 1002 | 504 |
| 5 | 1003 | NULL |
| 6 | 1004 | 505 |
| 7 | 1004 | 506 |
| 8 | 1005 | 507 |

Yet there are only **5 unique Orders**.

---

## 4. Fundamental Error: LIMIT/OFFSET Splits SQL Rows, Not Automatically Root Entities

Suppose you want a page size of 2, meaning **each page displays at most two Orders**.

A plain SQL JOIN query with direct pagination:

```sql
SELECT
    o.id AS order_id,
    l.id AS line_id
FROM purchase_orders o
LEFT JOIN order_lines l
    ON l.order_id = o.id
ORDER BY o.id, l.id
LIMIT 2 OFFSET 0;
```

First SQL page:

```text
(1001, 501)
(1001, 502)
```

If Java turns those rows into unique Orders using a Map/Set after the query, the page contains only:

```text
[Order#1001]
```

Even though the requested page size is 2, you only get **1 root Order**.

Second SQL page:

```sql
LIMIT 2 OFFSET 2
```

produces:

```text
(1001, 503)
(1002, 504)
```

after deduplicating within the page:

```text
[Order#1001, Order#1002]
```

Order#1001 appears on **both pages**.

This is a common cause of three bugs:

1. **Pages have fewer root items** than the requested page size.
2. **A root entity appears repeatedly across multiple pages**.
3. **Incorrect total page statistics** if SQL rows are counted instead of root Orders.

### 4.1. Why Is Deduplicating in Java After Pagination Not Enough?

Because `LIMIT/OFFSET` was already applied to **the result rows before the deduplication step in Java**. The truncated portion of data is already absent from the current query; Java cannot “guess” which other Orders should fill the page without executing additional queries.

Do not use:

```java
List<PurchaseOrder> raw = query
    .setFirstResult(page * size)
    .setMaxResults(size)
    .getResultList();

List<PurchaseOrder> unique =
    raw.stream().distinct().toList();
```

as a “general solution” for to-many JOIN pagination. It only deduplicates **after page boundaries have already been determined incorrectly**.

### 4.2. Lesson on Order of Operations

A visual comparison:

```text
WRONG FOR ROOT PAGINATION:

JOIN parent-child
    |
    v
SQL rows multiplied
    |
    v
LIMIT/OFFSET on SQL rows
    |
    v
Java DISTINCT by root
    |
    v
Underfilled pages / repeated roots

CORRECT FOR THE INTENTION:

Filter eligible roots
    |
    v
Ensure each root has one logical position
    |
    v
Stable ORDER BY
    |
    v
LIMIT/OFFSET on roots
    |
    v
Fetch graph/DTO if needed
```

---

## 5. To-One JOIN Differs from To-Many JOIN

Not every JOIN increases the number of root rows.

### 5.1. JOIN Over ManyToOne

Suppose each `PurchaseOrder` belongs to exactly one `Customer`:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Query:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.displayName LIKE :namePrefix
ORDER BY o.id
```

With intact data and one unique Customer per Order, this JOIN typically produces **one row per matching Order**. Its cardinality is **many Orders → one Customer**; a to-one JOIN by itself does not multiply an Order into multiple rows.

Things you still need to check include:

- `INNER JOIN` can exclude Orders without a Customer if the mapping allows nulls.
- Conditions on Customer can filter out Orders.
- Adding another to-many JOIN in the same query will still cause row multiplication.
- Special provider configurations or queries may alter the generated SQL, even if logical result cardinality does not change.

### 5.2. JOIN Over OneToMany

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :skuPrefix
ORDER BY o.id
```

An Order with multiple matching Lines will appear multiple times at the SQL row level. For example, Order#1004 has two lines, `A-02` and `A-03`, both matching the prefix `A-%`.

### 5.3. JOIN Over ManyToMany

Many-to-many relationships also commonly multiply root rows:

```text
Article#1
   +-- Tag#A
   +-- Tag#B
   +-- Tag#C
```

A query that JOINs tags and filters by multiple Tags can return Article#1 across multiple rows. The root pagination issue is similar to `OneToMany`.

### 5.4. LEFT JOIN Does Not Guarantee One Row per Root

`LEFT JOIN` preserves a parent when there is no matching child, but if the parent has multiple children, it still produces multiple rows. You cannot fix multiplication simply by changing `JOIN` to `LEFT JOIN`.

---

## 6. Minimal Entity Mapping for Examples

The examples use Jakarta Persistence and Java with the entities `Customer`, `PurchaseOrder`, and `OrderLine`.

### 6.1. Customer

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    protected Customer() {
    }

    public Customer(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

### 6.2. PurchaseOrder

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, length = 40)
    private String orderNumber;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            String orderNumber,
            LocalDateTime createdAt,
            Customer customer) {

        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.customer = Objects.requireNonNull(customer);
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line);
        lines.add(line);
    }
}
```

### 6.3. OrderLine

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false, length = 60)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(PurchaseOrder order, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        this.order = order;
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

**Note:** This is a simplified model for JPQL examples. When creating test data, persist `Customer` first, persist `PurchaseOrder` referencing the managed `Customer`, and then persist each `OrderLine`. `PurchaseOrder.addLine()` only adds the `OrderLine` to the collection; the owning-side FK is `OrderLine.order`. There is no `PERSIST` cascade, so adding to the list **does not automatically persist the Line**.

### 6.4. Corresponding Schema

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(60) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);

CREATE INDEX idx_orders_created_id
    ON purchase_orders(created_at, id);

CREATE INDEX idx_lines_order_id
    ON order_lines(order_id);

CREATE INDEX idx_lines_sku_order
    ON order_lines(sku, order_id);
```

This DDL is illustrative; some DBMSs use different `IDENTITY` syntax. Indexes should be evaluated on real workloads rather than assuming every proposed index is optimal out of the box.

---

## 7. DISTINCT in SQL: Deduplicating Across All Selected Columns

SQL `DISTINCT` applies to **the combination of all selected expressions**.

For example:

```sql
SELECT DISTINCT o.id, o.order_number
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
WHERE l.sku LIKE 'A-%'
ORDER BY o.id;
```

With the sample data, two Orders match:

```text
1001, ORD-1001
1004, ORD-1004
```

Even though Order#1004 has two matching Lines, the `(id, order_number)` pair is identical, so SQL `DISTINCT` can eliminate the duplicate.

### 7.1. Adding a Child Field to SELECT Changes the Distinct Unit

Change the query to:

```sql
SELECT DISTINCT
    o.id,
    o.order_number,
    l.sku
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
WHERE l.sku LIKE 'A-%'
ORDER BY o.id, l.sku;
```

Result:

| order_id | order_number | sku |
|---:|---|---|
| 1001 | ORD-1001 | A-01 |
| 1004 | ORD-1004 | A-02 |
| 1004 | ORD-1004 | A-03 |

`DISTINCT` does not collapse the two rows of Order#1004 because `l.sku` differs.

**Core point:** SQL `DISTINCT` does not mean “select unique rows by the primary key of the first table” when the projection contains distinct values from a child table.

### 7.2. DISTINCT Does Not Turn a Child Projection into a Parent Projection

If the API wants a list of Orders, a projection containing `l.sku` at the per-Line level has the wrong data granularity. Adding `DISTINCT` will not fix that data model. You must choose:

- One row per Order.
- One row per OrderLine.
- Or one row per Order with children aggregated or loaded separately.

---

## 8. DISTINCT in JPQL with Root Entities

JPQL provides the syntax:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :skuPrefix
ORDER BY o.id
```

With `SELECT DISTINCT o`, the goal is to return **non-duplicate `PurchaseOrder` entities in the query result**. The provider handles entity identity when materializing results; the SQL may use `DISTINCT` or the provider may perform appropriate deduplication.

### 8.1. Why Is JPQL SELECT DISTINCT Entity Useful?

An Order with two matching Lines should appear only once in a list of Orders. `SELECT DISTINCT o` expresses this intent at the JPQL level.

Do not confuse this with:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
```

In the query without `DISTINCT`, the result list can contain multiple positions referring to the same root entity.

### 8.2. JPQL DISTINCT Is Not a Performance Silver Bullet

Even when the result list returns unique root entities:

- The SQL JOIN can still generate many intermediate rows.
- The provider/database still has to process joins, filters, sorting, and distinct operations.
- The query may require temporary sorting/hashing for `DISTINCT`.
- Fetching other associations can still emit secondary SQL.
- Pagination still needs to be evaluated against the actual SQL plan, especially with collection fetch joins.

### 8.3. Hibernate and DISTINCT Handling

Some Hibernate versions optimize or alter how SQL `DISTINCT` is emitted or how duplicate roots from fetch joins are removed. You should not depend on a property/hint of one exact Hibernate version if the problem requires portable Jakarta Persistence.

**Conclusion on standard compliance:** `SELECT DISTINCT entity` describes the semantic requirement that results be unique; however, it is not enough to guarantee a specific SQL plan or guarantee that a collection fetch join paginates properly.

---

## 9. DISTINCT on a DTO Projection Is Not Like Entity DISTINCT

Consider a DTO containing Order and Line fields:

```java
package demo.dto;

public record OrderSkuRow(
    Long orderId,
    String orderNumber,
    String sku
) {}
```

JPQL:

```jpql
SELECT DISTINCT NEW demo.dto.OrderSkuRow(
    o.id,
    o.orderNumber,
    l.sku
)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :skuPrefix
```

When SKUs differ, the DTOs differ. Order#1004 still produces two rows: `A-02` and `A-03`. If there are duplicate SKUs with different quantities and the DTO does not select `quantity`, `DISTINCT` can collapse them into a single row based on the selected values—which in turn may lose detail.

### 9.1. Define DTO Granularity Clearly

| DTO | One Row Represents | DISTINCT By What? |
|---|---|---|
| `OrderListRow(id, number)` | One Order | ID and number |
| `OrderSkuRow(id, number, sku)` | One Order/SKU pair | ID, number, SKU |
| `OrderLineRow(orderId, lineId, sku)` | One Line | Line ID and selected values |
| `OrderStatsRow(orderId, count, total)` | One Order group | Aggregated result per Order |

If a screen displays 20 Orders per page, a DTO containing per-row child SKUs is usually the wrong granularity.

### 9.2. Do Not Rely on DTO equals() to Fix Pagination

A Java `record` implements `equals()` based on component values. However, calling `stream().distinct()` after SQL `LIMIT/OFFSET` does not fix page boundaries. It only filters further within the already truncated row set.

---

## 10. When Can SELECT DISTINCT Root + Pagination Be Appropriate?

A JPQL example that filters Orders by a child **without fetching the collection**:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
ORDER BY o.createdAt DESC, o.id DESC
```

You can write:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    JOIN o.lines l
    WHERE l.sku LIKE :prefix
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class)
    .setParameter("prefix", "A-%")
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

There is no `JOIN FETCH o.lines` here. The provider can push `DISTINCT` down to SQL, and pagination aligns with the number of root entities in clear query shapes like this.

**However:** you still must inspect the emitted SQL, especially when the query has complex projections, `ORDER BY` expressions outside the root, multiple JOINs, or provider extensions. If pagination correctness is critical, you should still prefer avoiding root row multiplication right in the predicate, such as using `EXISTS`.

### 10.1. Does Every JOIN Need DISTINCT?

No.

- A to-one JOIN does not multiply roots on its own if the foreign key points to exactly one entity.
- `EXISTS` filters by children without creating duplicate roots.
- A `GROUP BY` aggregate query already produces one row per group.
- A query selecting only scalar values without multiplication does not need `DISTINCT`.

Adding `DISTINCT` unconditionally can make a query harder to optimize without improving correctness.

---

## 11. JOIN FETCH Differs from Regular JOIN

Regular JPQL JOIN:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

The purpose is to use the `lines` association to **filter, match, or compute**. It does not require the provider to initialize all of `o.lines` like a fetch join.

JPQL JOIN FETCH:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

The purpose is to request **loading the `lines` association along with the root** for the use case. If an Order has three Lines, the SQL join can produce three rows to construct one Order with a collection of three Lines.

### 11.1. Regular JOIN Can Be Used with Pagination

If the JOIN only filters and root results are properly deduplicated, the database can paginate the root set.

### 11.2. Collection JOIN FETCH Changes the Problem

When fetching a to-many collection, the provider must assemble **the complete set of children per the fetch plan** for each root. A `LIMIT/OFFSET` on SQL rows can cut through the middle of a root's children, resulting in an **incomplete** collection.

That is a more serious problem than a page merely having too few Orders.

### 11.3. Why Can't You Simply Put LIMIT on a Fetch Join SQL Query?

For example, Order#1001 has three Lines, yet SQL `LIMIT 2` brings back only the first two Lines. If the provider marks the collection as loaded, the application may think the Order has only two Lines when the database actually has three.

Providers need to prevent that kind of corruption; hence applying pagination with a collection fetch join triggers different limitations or handling strategies.

---

## 12. Collection FETCH JOIN Plus Pagination: Special Caution Required

In JPA, applying `setFirstResult()` or `setMaxResults()` to a query with a collection fetch join **does not have portable, guaranteed behavior like ordinary root pagination**. You must read your provider's rules and verify in practice.

Example:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.id
    """,
    PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

**Do not use this query as the default strategy for a production pagination API.**

### 12.1. Behaviors You May Encounter

Depending on provider/version/configuration:

1. The query is rejected or logs a warning.
2. The provider loads many SQL rows and then **paginates in memory** by root entities.
3. The provider uses specialized handling to prevent truncated collections, potentially at high SQL/memory cost.
4. Database/provider-specific extensions attempt to paginate using another strategy.

There is no general guarantee that SQL will always apply `LIMIT 20` on the exact root set of Orders while keeping collections complete.

### 12.2. Why Is In-Memory Pagination Dangerous?

Suppose there are 500,000 Orders averaging 10 Lines each. If the provider must load large numbers of rows before paginating in Java:

```text
Database may have to process up to
millions of joined rows

Provider/application:
  materializes or scans large volumes of data
  deduplicates roots
  selects 20 Orders for the page

Final API response:
  returns only 20 Orders
```

A small response does not mean the query was cheap. Memory, GC, network bandwidth, and database load can all be huge.

### 12.3. Hibernate-Specific Warning and Fail-Fast Configuration

Hibernate ORM can warn when a collection fetch is combined with pagination and provides a setting to treat this situation as an error, commonly known as:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

This is a **Hibernate configuration property**, not a standard Jakarta Persistence property. Its exact name/support mode should be verified against your actual Hibernate version.

In critical projects, fail-fast is valuable because it catches dangerous queries instead of silently paginating in memory.

### 12.4. Adding DISTINCT Does Not Solve the Root Cause

`SELECT DISTINCT o LEFT JOIN FETCH o.lines` still has to fetch child rows to build the collection. When the SQL `SELECT` includes distinct Line columns, SQL `DISTINCT` across all columns does not collapse those rows. Thus `DISTINCT` does not turn a collection fetch join into safe `LIMIT`-based root pagination.

---

## 13. Common Correct Approach: Paginate IDs First, Fetch Collection Afterward

A practical solution cleanly separates **deciding which roots belong on the page** from **loading the children of the selected roots**.

```text
STEP 1: Determine root IDs in order
  - Filter
  - No root multiplication, or DISTINCT at the right granularity
  - Stable ORDER BY
  - LIMIT/OFFSET or keyset

          [1005, 1004, 1003, 1002]

STEP 2: Load full associations for the 4 IDs
  - WHERE o.id IN :pageIds
  - LEFT JOIN FETCH o.lines
  - Do not apply pagination to the collection fetch

STEP 3: Restore the ID order from Step 1
  - Map by ID
  - Iterate pageIds to build the final list
```

### 13.1. Step 1: Select IDs Only

Example listing all Orders:

```jpql
SELECT o.id
FROM PurchaseOrder o
ORDER BY o.createdAt DESC, o.id DESC
```

Java:

```java
List<Long> ids = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    Long.class)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

The page result contains only Order IDs. With no to-many JOIN, each Order corresponds to one row.

### 13.2. Step 2: Fetch Collections for Exactly Those IDs

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

Java:

```java
List<PurchaseOrder> fetched = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    WHERE o.id IN :ids
    """,
    PurchaseOrder.class)
    .setParameter("ids", ids)
    .getResultList();
```

**No `setFirstResult`/`setMaxResults` in Step 2.** The root set size was already bounded in Step 1.

### 13.3. Step 3: Restore Ordering

`IN :ids` **does not guarantee** that the database returns rows in the order of the Java List of IDs. For example, page IDs might be `[1005,1004,1003]`, while the fetch query returns `[1003,1005,1004]`.

```java
Map<Long, PurchaseOrder> byId = new HashMap<>();

for (PurchaseOrder order : fetched) {
    byId.put(order.getId(), order);
}

List<PurchaseOrder> ordered = new ArrayList<>();

for (Long id : ids) {
    PurchaseOrder order = byId.get(id);

    if (order != null) {
        ordered.add(order);
    }
}
```

Import `java.util.Map`, `HashMap`, `ArrayList`, `List`. Restoring order by IDs is essential if the API must preserve the page's `ORDER BY`.

### 13.4. Do Not Assume Two Queries Always See the Same Snapshot

If another transaction deletes, inserts, or modifies Orders between Step 1 and Step 2, the fetch result can differ from the initial ID list. For example, Order#1004 could be deleted after its ID was selected, making `byId.get(1004)` null.

If strong consistency is required, you must design transaction isolation, snapshot consistency, and a policy for concurrent mutations. The two-step pattern ensures **the right pagination granularity**, but does not automatically turn separate queries into an immutable snapshot across all databases.

---

## 14. Two-Step Strategy When Filtering by OrderLine Properties

A common API requirement:

> Return each Order once if it has **at least one Line** whose SKU starts with `A-`, sorted by creation time.

One JOIN approach:

```jpql
SELECT DISTINCT o.id
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :skuPrefix
ORDER BY o.createdAt DESC, o.id DESC
```

Step 1 can use `DISTINCT` to deduplicate IDs. However, a clearer way to express this is `EXISTS`.

### 14.1. IDs Step Using EXISTS

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :skuPrefix
)
ORDER BY o.createdAt DESC, o.id DESC
```

Logically this is a **semi-join**: it only asks whether at least one matching Line exists. An Order with two or twenty matching Lines still appears **only once** in the root query.

### 14.2. Illustrative SQL

```sql
SELECT o.id
FROM purchase_orders o
WHERE EXISTS (
    SELECT 1
    FROM order_lines l
    WHERE l.order_id = o.id
      AND l.sku LIKE 'A-%'
)
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20 OFFSET 0;
```

Depending on the optimizer, the database may turn `EXISTS` into a semi-join or another plan. Do not assume `EXISTS` is always faster than `JOIN DISTINCT`, but it **accurately models child-existence filtering** and avoids generating separate result tuples at the logical level.

### 14.3. Corresponding Count Query

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :skuPrefix
)
```

In this query, each Order is evaluated once; `COUNT(DISTINCT o.id)` is not needed just to compensate for multiplication because `EXISTS` does not multiply roots.

### 14.4. When Multiple Conditions Must Apply to the Same Child

If the requirement is:

> Find Orders that have at least one Line with **SKU A** and **quantity >= 2** on the same line.

`EXISTS` should place both conditions in the **same subquery**:

```jpql
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :skuPrefix
      AND l.quantity >= :minQuantity
)
```

Do not split them into two `EXISTS` clauses if the business rule requires **a single Line to satisfy both conditions simultaneously**. Two separate `EXISTS` clauses can be satisfied by two different Lines.

---

## 15. Total Record Count: COUNT(*) Differs from COUNT(DISTINCT root)

A `Page`-style API typically needs:

- Page content.
- Total number of matching root Orders.
- Total number of pages.
- A flag indicating whether there is a next page.

If the data query has a to-many JOIN:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

wrong count query:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

With the `A-%` sample data:

```text
Matched Line rows:
  Order#1001 - A-01
  Order#1004 - A-02
  Order#1004 - A-03

COUNT(o) = 3
Actual Orders = 2
```

### 15.1. COUNT(DISTINCT o.id)

A count query with the right root granularity:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

The result is 2.

You may also write:

```jpql
SELECT COUNT(DISTINCT o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

in contexts/providers that support counting distinct entities; using `o.id` generally makes the identifier-key intent clearer, especially when matching SQL `COUNT(DISTINCT primary_key)`.

### 15.2. Do Not Write COUNT by DTO Row Wrongly

If the data query returns each Order once, the count must count Orders. If the data query returns each OrderLine once, the count must count Lines. Do not blindly choose `COUNT(DISTINCT root)` for every API just because there is a JOIN.

**A correct count must have the same unit as the page content.**

### 15.3. Difference Between COUNT(*), COUNT(l), and COUNT(DISTINCT o.id)

| Expression | With To-Many JOIN and Multiple Lines | Meaning |
|---|---|---|
| `COUNT(o)` | Can exceed the number of Orders | Counts JOIN rows that have a root |
| `COUNT(l)` | Counts non-null Lines in the group/query | May equal the number of matching child rows |
| `COUNT(DISTINCT o.id)` | Counts unique Orders | Suitable for root pagination |
| `COUNT(o)` with EXISTS | Once per Order | Suitable when filtering only via EXISTS |

With `LEFT JOIN`, `COUNT(o)` also counts parent rows with no child, whereas `COUNT(l)` ignores NULL children. Understand the semantics clearly before choosing.

---

## 16. Count Queries Must Keep Exact Filters

Suppose the data query is:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
JOIN o.customer c
WHERE l.sku LIKE :skuPrefix
  AND c.displayName LIKE :customerPrefix
  AND o.createdAt >= :fromDate
```

The count query must keep the **exact same effective conditions**:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
JOIN o.customer c
WHERE l.sku LIKE :skuPrefix
  AND c.displayName LIKE :customerPrefix
  AND o.createdAt >= :fromDate
```

If you drop `customerPrefix` or `fromDate` in the count query, `totalElements` will be wrong even when page content is correct.

### 16.1. Do Not Use FETCH JOIN in a Count Query

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

is not an appropriate design. `FETCH` loads associations on selected entities; `COUNT` does not select a root entity to populate with associations.

Use a regular `JOIN` if needed for predicates, or omit the `JOIN` if the count does not depend on children.

### 16.2. Do Not Include Unnecessary ORDER BY in a Count Query

Counting total records needs no sorting. An `ORDER BY` in a count query serves no result purpose and may be invalid or cause unnecessary database work.

### 16.3. Keep the Same Access Control Policies

If a list is only permitted to show Orders belonging to one tenant/customer, the count query must carry the **same tenant filter**. An inaccurate `totalElements` is not merely a UX bug; it can leak information about data outside the user's authorization scope.

---

## 17. LEFT JOIN, WHERE, and ON Clauses: Risk of Dropping Roots

Suppose you want **all Orders**, along with Lines whose SKU starts with `A-` if any exist.

This query:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN o.lines l
WHERE l.sku LIKE :prefix
```

does not keep Orders without matching Lines, because `l.sku` is NULL on unmatched rows and the `WHERE` predicate is not TRUE. It effectively acts as a filter keeping only Orders that have a matching Line.

If you want to keep Orders without matching Lines, you need a design like:

```jpql
SELECT o, l
FROM PurchaseOrder o
LEFT JOIN o.lines l
    ON l.sku LIKE :prefix
```

However, this query returns **`(Order, Line)` pairs**, and an Order with multiple matching Lines still produces multiple rows.

### 17.1. Filtering via WHERE vs Keeping All Roots Are Different Requirements

- “Only fetch Orders that have Line A” → `EXISTS`/INNER JOIN to filter roots.
- “Fetch all Orders, plus info on Line A if present” → appropriate `LEFT JOIN`/DTO, considering cardinality.
- “Fetch Orders and all their Lines, even though a Line condition selects which Orders qualify” → two-step IDs filtered by `EXISTS`, then fetch all Lines.

Clarify the business rule before picking `JOIN` or `DISTINCT`.

### 17.2. Do Not Treat a Filtered Fetched Collection as Complete

Some providers have extensions allowing conditions directly on a fetch join or fetch-join alias—for example, loading only Lines matching a SKU. That can make `order.lines` appear loaded while **containing only a subset of the Lines**, contradicting the usual semantics of the association.

If you need the full collection of Orders that satisfy a child condition, it is safer to:

1. Select root IDs using `EXISTS` with the condition.
2. Fetch all `o.lines` for those IDs in a separate query.

If you only need matching Lines for a DTO response, build a dedicated DTO/projection for filtered Lines rather than marking an entity collection as “fully” loaded.

---

## 18. Stable ORDER BY Is Required for Correct Pagination

Suppose you sort by `createdAt DESC`:

```jpql
ORDER BY o.createdAt DESC
```

If two Orders share the same `createdAt`, their relative order is **not uniquely determined** by this `ORDER BY`. The database may return them in different orders across runs or when the SQL plan changes.

### 18.1. Add a Unique Tie-Breaker

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

Because `id` is unique, it establishes a deterministic order within the result set at a point in time. For root pagination, a stable tie-breaker reduces the risk of skipped or repeated items when multiple records share the same date.

### 18.2. DISTINCT Plus ORDER BY on a Child

A business-ambiguous query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
ORDER BY l.sku
```

An Order has multiple SKUs. Which SKU should it be sorted by?

```text
Order#1001: A-01, B-01, C-01
Order#1004: A-02, A-03
```

There is no well-defined unique sort key per Order. In addition, some databases restrict `ORDER BY` with `SELECT DISTINCT` if the `ORDER BY` expression is not in the select list. Thus the query may be rejected, generate non-portable SQL, or yield unexpected ordering.

### 18.3. Define an Aggregate Sort Key

If the business requirement is:

> Sort each Order by its smallest SKU.

Express it explicitly with an aggregate:

```jpql
SELECT o.id, MIN(l.sku)
FROM PurchaseOrder o
LEFT JOIN o.lines l
GROUP BY o.id
ORDER BY MIN(l.sku), o.id
```

If the requirement is “largest SKU,” use `MAX(l.sku)`. If you want to sort by the newest Line timestamp, use `MAX(l.createdAt)` in a model that has `createdAt`.

**There is no single default order** when sorting roots by a collection property; you must define an explicit aggregation or child-selection rule.

---

## 19. GROUP BY: One Row per Root, but Calculations Must Be Right

Suppose an Order list screen needs the number of Lines:

```jpql
SELECT
    o.id,
    o.orderNumber,
    COUNT(l)
FROM PurchaseOrder o
LEFT JOIN o.lines l
GROUP BY o.id, o.orderNumber
ORDER BY o.id
```

The query creates **one group per Order**, so each projection row is an Order and its Line count.

### 19.1. No Need for DISTINCT When GROUP BY Already Matches the Granularity

If there is only one row/group per root, adding `DISTINCT` brings no new semantics. Before adding it, check whether the fields in `GROUP BY` could actually split one Order into multiple groups.

### 19.2. GROUP BY Missing Required Fields

If a DTO selects:

```text
orderId, orderNumber, customerName, COUNT(lines)
```

then the `GROUP BY` must include the corresponding state-valued path expressions for all non-aggregate selected fields according to JPQL/provider rules.

For example:

```jpql
SELECT
    o.id,
    o.orderNumber,
    c.displayName,
    COUNT(l)
FROM PurchaseOrder o
JOIN o.customer c
LEFT JOIN o.lines l
GROUP BY o.id, o.orderNumber, c.displayName
ORDER BY o.id
```

Do not rely on one SQL dialect allowing grouping solely by primary key and assume all JPQL providers are portable.

### 19.3. Grouping Across Multiple Collections Easily Multiplies Aggregates

If an Order simultaneously JOINs `lines` and `payments`:

```text
Order#1001:
  3 Lines
  2 Payments

JOINing both collections:
  can produce 3 × 2 = 6 rows
```

`COUNT(l)` can be multiplied, and `SUM(payment.amount)` can be double-counted. `COUNT(DISTINCT l.id)` only fixes part of the counting issue and does not automatically fix sums of money.

Solutions include independent aggregate queries, appropriate subqueries, database views, or DTOs assembled from multiple queries. Do not treat `DISTINCT` as a cure-all for join multiplication.

---

## 20. Designing a List DTO with One Row per Order

An Order list screen might only need:

- Order ID.
- Order number.
- CreatedAt.
- Customer name.

Definition:

```java
package demo.dto;

import java.time.LocalDateTime;

public record OrderListRow(
    Long id,
    String orderNumber,
    LocalDateTime createdAt,
    String customerName
) {}
```

JPQL:

```jpql
SELECT NEW demo.dto.OrderListRow(
    o.id,
    o.orderNumber,
    o.createdAt,
    c.displayName
)
FROM PurchaseOrder o
JOIN o.customer c
ORDER BY o.createdAt DESC, o.id DESC
```

Because `o.customer` is a to-one relationship, the query can return one row per Order without JOINing Lines or using `DISTINCT`.

### 20.1. Why Are DTO Projections Beneficial?

- Fetch only the data needed for display.
- Avoid materializing the full entity graph and lazy collections.
- Avoid serializing JPA proxies.
- Make data granularity explicit: one DTO per Order.
- Make stable root-based pagination easy.
- Reduce the risk of combining collection fetch joins with pagination.

However, DTOs do not automatically solve to-many JOINs if the projection still selects child fields. You must still design for the **right cardinality**.

### 20.2. DTOs Do Not Always Need SELECT DISTINCT

In the to-one projection above, if mapping/database constraints ensure each Order has exactly one Customer, each Order is already one row. `DISTINCT` can add overhead without eliminating any duplicates.

---

## 21. DTOs for Collections: Choosing How to Return Data

An Order detail API might want:

```text
Order:
  id
  orderNumber
  lines:
    - sku, quantity
    - sku, quantity
```

There are three primary approaches.

### 21.1. Approach A — Fetch the Graph After Paginating IDs

Select the right root IDs, then `LEFT JOIN FETCH o.lines` for those IDs, and map managed entities into DTOs inside the transaction/context.

Well suited when the number of Orders per page is small and each Order has a moderate collection size.

### 21.2. Approach B — Query Flat OrderLine Rows and Group in Java

Step 1 fetches the root Order list page (one row/root). Step 2 queries:

```jpql
SELECT NEW demo.dto.OrderLineRow(
    l.order.id,
    l.id,
    l.sku,
    l.quantity
)
FROM OrderLine l
WHERE l.order.id IN :ids
ORDER BY l.order.id, l.id
```

Assuming the DTO:

```java
public record OrderLineRow(
    Long orderId,
    Long lineId,
    String sku,
    int quantity
) {}
```

Group the Lines by `orderId` and attach them to `OrderDetailsRow` in Java. This approach avoids materializing entity collection graphs and lets you control exact child columns.

### 21.3. Approach C — Database-Specific Aggregation

Some databases support JSON aggregation or array aggregation to return a list of Lines on a single Order row. This can be effective in reporting, but it is **SQL/dialect-specific** rather than a general portable JPQL pattern.

When choosing an approach, base your decision on child counts, caching needs, pagination, serialization, and portability.

---

## 22. Complete Example: Two-Step Root IDs Then OrderDetails DTO

Let us build a service with the contract:

> Return at most `pageSize` Orders ordered by `createdAt DESC, id DESC`, each Order with its full Lines, without paginating over SQL JOIN rows.

DTOs:

```java
package demo.dto;

import java.util.List;

public record OrderLineView(
    Long id,
    String sku,
    int quantity
) {}

public record OrderDetailsView(
    Long id,
    String orderNumber,
    String customerName,
    List<OrderLineView> lines
) {}
```

These two records should be placed in separate source files if both are public top-level Java types.

### 22.1. Java Service Using EntityManager

```java
package demo.service;

import demo.domain.OrderLine;
import demo.domain.PurchaseOrder;
import demo.dto.OrderDetailsView;
import demo.dto.OrderLineView;

import jakarta.persistence.EntityManager;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class OrderPageReader {

    public List<OrderDetailsView> readPage(
            EntityManager em,
            int pageIndex,
            int pageSize) {

        if (pageIndex < 0 || pageSize <= 0) {
            throw new IllegalArgumentException(
                "Invalid page request");
        }

        long first = (long) pageIndex * pageSize;

        if (first > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Offset exceeds JPA pagination range");
        }

        // 1. Page IDs: one row per Order.
        List<Long> ids = em.createQuery(
            """
            SELECT o.id
            FROM PurchaseOrder o
            ORDER BY o.createdAt DESC, o.id DESC
            """,
            Long.class)
            .setFirstResult((int) first)
            .setMaxResults(pageSize)
            .getResultList();

        if (ids.isEmpty()) {
            return List.of();
        }

        // 2. Fetch all Lines of the Orders on the page.
        List<PurchaseOrder> fetched = em.createQuery(
            """
            SELECT DISTINCT o
            FROM PurchaseOrder o
            LEFT JOIN FETCH o.lines
            WHERE o.id IN :ids
            """,
            PurchaseOrder.class)
            .setParameter("ids", ids)
            .getResultList();

        // 3. Index by primary key; IN does not preserve ordering.
        Map<Long, PurchaseOrder> byId = new HashMap<>();

        for (PurchaseOrder order : fetched) {
            byId.put(order.getId(), order);
        }

        // 4. Return DTOs in the original page ID order.
        List<OrderDetailsView> result = new ArrayList<>();

        for (Long id : ids) {
            PurchaseOrder order = byId.get(id);

            if (order == null) {
                // Possible concurrent delete between the two steps.
                continue;
            }

            List<OrderLineView> lineViews = new ArrayList<>();

            for (OrderLine line : order.getLines()) {
                lineViews.add(new OrderLineView(
                    line.getId(),
                    line.getSku(),
                    line.getQuantity()
                ));
            }

            result.add(new OrderDetailsView(
                order.getId(),
                order.getOrderNumber(),
                order.getCustomer().getDisplayName(),
                lineViews
            ));
        }

        return result;
    }
}
```

**Important note about the code:** `PurchaseOrder.customer` is mapped as `LAZY`; the call `getCustomer().getDisplayName()` can trigger extra `SELECT` statements. If the screen needs the Customer name for every Order, expand the Step 2 fetch plan—for instance, by adding `JOIN FETCH o.customer` (to-one) or purposefully loading/projecting Customers. Measure SQL to avoid N+1 where you thought you had already optimized.

### 22.2. Optimizing the Fetch Step: To-One Plus One To-Many

The Step 2 query can be written as:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

In a model where Customer is required, `JOIN FETCH o.customer` fits well. This combines one to-one and one to-many without pagination in Step 2. Still, SQL row counts grow with the number of Lines, so page size and collection size should remain appropriately bounded.

### 22.3. Ordering Lines Inside the Collection

The Step 2 query does not automatically guarantee the ordering of `order.lines`. If the API needs sorting by Line ID or SKU, you can:

- Declare `@OrderBy("id ASC")` or an appropriate ordering mapping.
- Sort `lineViews` in Java using explicit rules.
- Use a child DTO query with an explicit `ORDER BY`.

**Root Order ordering and Line ordering are two independent orderings.**

### 22.4. Why Not Call Paginated JOIN FETCH Directly?

Because root pagination is already resolved in the IDs query. The fetch query does not suffer `LIMIT` on joined rows, avoiding truncated collections when SQL returns only two rows of an Order that has three Lines.

---

## 23. Completing with totalElements

If the API also needs the total number of Orders, include a count query **counting roots**:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
```

With an SKU filter using `EXISTS`:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :prefix
)
```

If using a to-many JOIN:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

### 23.1. What Does a Page Result Contain?

An application structure:

```java
public record PageResult<T>(
    List<T> content,
    int pageIndex,
    int pageSize,
    long totalElements
) {
    public long totalPages() {
        if (totalElements == 0) {
            return 0;
        }
        return (totalElements + pageSize - 1) / pageSize;
    }
}
```

With `pageSize > 0`, this formula rounds up to get total pages. For extremely large counts, you can write an overflow-safe variant or use `(totalElements / pageSize) + ...`; this example focuses on pagination semantics.

### 23.2. COUNT Is a Separate Query

In most designs, page content and total count are fetched in separate statements. The two queries can see different snapshots if concurrent writes occur and isolation permits.

Therefore, `totalElements` reflects the count at the **observed point in time/state**, not an absolute guarantee that every subsequent page will preserve that exact total.

---

## 24. Spring Data JPA: Page and Explicit countQuery

Spring Data JPA helps implement pagination with `Pageable` and `Page<T>`, but the framework cannot automatically infer every semantic detail of `JOIN`, `DISTINCT`, `GROUP BY`, and fetch joins.

### 24.1. Query Returning Root Entities by Child Filter

A repository method:

```java
package demo.repository;

import demo.domain.PurchaseOrder;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            SELECT o
            FROM PurchaseOrder o
            WHERE EXISTS (
                SELECT l.id
                FROM OrderLine l
                WHERE l.order = o
                  AND l.sku LIKE :prefix
            )
            """,
        countQuery = """
            SELECT COUNT(o)
            FROM PurchaseOrder o
            WHERE EXISTS (
                SELECT l.id
                FROM OrderLine l
                WHERE l.order = o
                  AND l.sku LIKE :prefix
            )
            """
    )
    Page<PurchaseOrder> findOrdersHavingSku(
        @Param("prefix") String prefix,
        Pageable pageable
    );
}
```

Because `EXISTS` does not create duplicate root results, `COUNT(o)` in the count query is appropriate.

Invocation:

```java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<PurchaseOrder> page =
    repository.findOrdersHavingSku("A-%", pageable);
```

Import Spring Data's `PageRequest` and `Sort`. Sort keys are **persistent properties** of the entity and are translated into the query by Spring Data accordingly.

### 24.2. When Using JOIN DISTINCT

If the data query is:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

the corresponding count query generally needs:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

Do not leave an auto-derived count query unchecked in complex JPQL cases. Spring Data can generate count queries for many queries, but complex `JOIN`/`DISTINCT`/`GROUP BY` queries should be verified or given an explicit `countQuery`.

### 24.3. Why Not Use a Collection Fetch Join @Query for Page?

A method like:

```java
@Query("""
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    """)
Page<PurchaseOrder> findAllWithLines(Pageable pageable);
```

carries risks of in-memory pagination, provider warnings/errors, or an invalid count query. Do not treat `Pageable` as a tool that automatically fixes fetch-join cardinality.

Replace it with the page-IDs/projections strategy, or fetch a `Page<DTO>` without materializing a to-many collection and load children by IDs afterward.

### 24.4. Does Spring @EntityGraph Solve This Automatically?

No. If you use `@EntityGraph(attributePaths="lines")` to fetch a collection in a query taking `Pageable`, the to-many fetch cardinality problem must still be addressed. An entity graph declares a fetch plan; it **does not turn a collection into a to-one association**.

---

## 25. Page and Slice in Spring Data JPA

`Page<T>` typically provides:

- `getContent()`.
- `getNumber()`.
- `getSize()`.
- `getTotalElements()`.
- `getTotalPages()`.
- Whether a next page exists.

`Slice<T>` focuses on the content of one chunk and **whether a next chunk exists**, generally without needing the total record count, allowing it to avoid the count query where appropriate.

### 25.1. When to Choose Page?

- The UI needs exact page counts like 1/20.
- The API must report `totalElements`.
- A report needs the current total root count.
- The cost of the count query is acceptable.

### 25.2. When to Choose Slice?

- “Load more” UIs.
- `totalElements` is not needed.
- The count query is very expensive.
- You only need to know whether more data exists in the current order.

### 25.3. Slice Does Not Automatically Fix JOIN Multiplication

If a `Slice` query joins a to-many association and returns multiple SQL rows per root, the framework still needs content to represent **unique roots** with the expected semantics. Dropping `totalCount` does not fix duplicate roots on a page or collection fetch-join pagination.

A good `Slice` still relies on a query returning **one row per root** or an ID-paging strategy.

---

## 26. Criteria API: Distinct Root and countDistinct

You are not restricted to string JPQL; you can use the JPA Criteria API.

### 26.1. Data Query by OrderLine

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, OrderLine> lines =
    root.join("lines");

cq.select(root)
  .distinct(true)
  .where(cb.like(lines.get("sku"), "A-%"))
  .orderBy(
      cb.desc(root.get("createdAt")),
      cb.desc(root.get("id"))
  );

List<PurchaseOrder> orders = em.createQuery(cq)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

Import `jakarta.persistence.criteria.CriteriaBuilder`, `CriteriaQuery`, `Root`, `Join`. In production applications, a static metamodel can replace string field names for refactoring safety.

### 26.2. Corresponding Count Query

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

Join<PurchaseOrder, OrderLine> countLines =
    countRoot.join("lines");

countQuery.select(
    cb.countDistinct(countRoot.get("id"))
);

countQuery.where(
    cb.like(countLines.get("sku"), "A-%")
);

Long total = em.createQuery(countQuery).getSingleResult();
```

As with JPQL, the data query and count query must share the same predicate/filter semantics.

### 26.3. A Criteria Join Is Not Automatically a Fetch Join

`root.join("lines")` is a join for building predicates or results. If you want to fetch the association, the Criteria API provides `root.fetch("lines", JoinType.LEFT)`, but **collection fetch plus pagination still has the same limitations as JPQL JOIN FETCH**.

Do not use the Criteria API as a way to bypass cardinality rules.

---

## 27. EXISTS Instead of JOIN When Only Filtering Roots

This is a very useful principle:

> If the application only needs to know whether a root has **at least one matching child**, an `EXISTS` query usually expresses the requirement more clearly than `JOIN + DISTINCT`.

### 27.1. Using JOIN

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity >= :minQuantity
```

### 27.2. Using EXISTS

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.quantity >= :minQuantity
)
```

In terms of root qualification, both approaches can yield the same set of Orders under matching assumptions. However, `EXISTS` avoids requiring intermediate results to contain one row per matching Line at the logical model level.

### 27.3. NOT EXISTS for Missing-Child Cases

To find Orders **without any Lines**:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
)
ORDER BY o.id
```

Order#1003 in the sample data will match.

An alternative uses `LEFT JOIN` + `IS NULL`:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN o.lines l
WHERE l.id IS NULL
```

Be careful, however, when adding join conditions or multiple associations. `NOT EXISTS` usually expresses “has no children” more cleanly.

---

## 28. One Root with Multiple Matching Children: Tricky Cases

Suppose you search for Orders with SKU A and sort by creation time descending. Order#1004 has two A Lines. With `EXISTS`, Order#1004 occupies only one position in the list.

But what if the requirement is:

> Fetch Orders that have at least two SKU A Lines.

Use an aggregate/`HAVING` or an appropriate correlated subquery:

```jpql
SELECT o.id, COUNT(l)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
GROUP BY o.id
HAVING COUNT(l) >= :minimumMatches
ORDER BY o.id
```

The query returns one row per qualifying root group. If you need a list of Orders, you can paginate IDs over the qualifying root set and then fetch Orders/Lines.

### 28.1. COUNT DISTINCT Child When Multiple Joins Exist

If a query joins another association causing Line rows to be multiplied, `COUNT(l)` may no longer reflect the number of unique Lines. When the business logic requires counting distinct Lines:

```jpql
COUNT(DISTINCT l.id)
```

Still, you must understand the source of multiplication. `COUNT DISTINCT` does not automatically fix money `SUM`s or broken filters.

### 28.2. One Root Row with Multiple Child Sort Values

If sorting by a child property, you must choose a rule:

- `MIN(l.sku)`.
- `MAX(l.sku)`.
- `MAX(l.createdAt)` if the child has a timestamp.
- Count of matching children `COUNT(l)`.
- Or a business-defined “representative child.”

No `DISTINCT` automatically decides “which child value to use to sort the root.”

---

## 29. Keyset/Seek Pagination: Avoiding Large Offsets

Offset pagination typically uses:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 200000;
```

The database may have to scan, sort, or skip a large number of root rows before returning a deep page. With large datasets, performance and stability under concurrent inserts/deletes can become problematic.

Keyset pagination uses the last values of the previous page as a cursor.

### 29.1. Example with a Unique Sort Key

Ordering:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

Suppose the last record of the page is:

```text
createdAt = 2026-11-04T09:00
id        = 1004
```

Next page:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE
    o.createdAt < :lastCreatedAt
    OR (
        o.createdAt = :lastCreatedAt
        AND o.id < :lastId
    )
ORDER BY o.createdAt DESC, o.id DESC
```

Use `setMaxResults(pageSize)`, with no large `OFFSET`. The `(createdAt, id)` pair pinpoints where to resume in descending order.

### 29.2. Combining with Child Filters

Combine with `EXISTS`:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :prefix
)
AND (
    o.createdAt < :lastCreatedAt
    OR (
        o.createdAt = :lastCreatedAt
        AND o.id < :lastId
    )
)
ORDER BY o.createdAt DESC, o.id DESC
```

This query still produces **one row per Order**, which works cleanly with keyset pagination. The graph-fetch step by IDs follows the same two-step strategy.

### 29.3. Watch Out for NULLs and Sort Directions

If the sort key can be NULL, `<`/`>` comparisons follow three-valued logic. You must define NULL placement, normalization, or an appropriate keyset predicate. If sorting mixes `ASC` and `DESC` directions, the cursor condition must adapt accordingly.

### 29.4. Keyset Does Not Create an Immutable Snapshot

If data changes between two requests, keyset pagination can be more stable than offset pagination for certain inserts/deletes before the cursor, but it does not guarantee an absolute snapshot—especially if sort keys on existing records are updated.

When you need to traverse all data as of a fixed point in time, use an appropriate snapshot/version/policy or a dedicated export job.

---

## 30. Offset Pagination: Risk of Data Changing Between Pages

Suppose page size is 2, ordered by ID:

```text
Initial: [105, 104, 103, 102, 101]

Page 0 OFFSET 0:
  [105, 104]
```

Between requests, a new Order ID 106 is created and placed at the top:

```text
New: [106, 105, 104, 103, 102, 101]
```

Page 1 OFFSET 2:

```text
[104, 103]
```

Order#104 is repeated even though the query has no JOIN. This is an **inherent problem of offset pagination on changing data**, distinct from join multiplication bugs.

### 30.1. Two Types of Duplication to Distinguish

| Duplication Type | Cause | Mitigation |
|---|---|---|
| Root duplication from to-many JOIN | One root creates multiple SQL rows before pagination | Proper root DISTINCT, EXISTS, 2-step page IDs |
| Root duplication from data changing between requests | OFFSET relies on positions shifted by inserts/deletes/updates | Keyset cursor, appropriate snapshot/policy |

Fixing the JOIN does not simultaneously eliminate pagination drift caused by concurrent writes.

---

## 31. DISTINCT and ORDER BY: SQL/JPQL Constraints

A query with `DISTINCT` sometimes triggers a database error:

```text
ORDER BY expression must appear in select list
```

or an equivalent SQL dialect restriction. This typically happens when `ORDER BY` uses an expression incompatible with the `DISTINCT` column set.

For example:

```sql
SELECT DISTINCT o.id, o.order_number
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
ORDER BY l.sku;
```

Why is it hard for the DB to decide? Order#1001 has multiple different `l.sku` values. Picking a single unique row per `o.id` does not define which `l.sku` to sort by.

### 31.1. Do Not Add a Child Column to SELECT Just to Silence the Error

If you add `l.sku` to satisfy the `ORDER BY` rule, `DISTINCT` will deduplicate by `(o.id, orderNumber, l.sku)`, and the root will be duplicated again.

Instead, fix the **sort semantics**:

```sql
SELECT o.id, MIN(l.sku) AS sort_sku
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
GROUP BY o.id
ORDER BY MIN(l.sku), o.id;
```

Or sort by unique root properties, or separate the root page query from the child query.

### 31.2. DISTINCT Also Has Database Cost

`DISTINCT` may use a hash aggregate or sort/unique operation, requiring memory/temp space and processing many rows. If the to-many join dataset is large, this cost can be substantial.

Do not sprinkle `DISTINCT` as an “insurance” keyword into every query. Verify why duplicates occur and what granularity you want to deduplicate on.

---

## 32. Two-Step Fetch Must Handle IN-List Limits

Step 2 uses:

```jpql
WHERE o.id IN :ids
```

For page sizes of 20–100 this is usually simple. However, an overly large page can run into:

- Bind parameter count or SQL length limits.
- Suboptimal query plans for very long `IN` lists.
- High memory usage when fetching thousands of roots and collections.
- Overly heavy API responses.
- Transport/serialization limits.

### 32.1. Why Should Page Size Be Bounded?

If clients can freely request `pageSize=100000`, the two-step strategy can still overload the server. Configure a maximum page size suited to the use case.

### 32.2. Is Chunking the IN List Always Safe?

You can split IDs into smaller batches for fetching, provided you:

- Keep the root ID set and page order unchanged.
- Do not accidentally return duplicate entities.
- Collect results by ID and re-sort them.
- Uphold the transaction/consistency policy.
- Account for the increased query count.

Do not split down to one query per Order when batching is possible; doing so would recreate N+1.

---

## 33. Multiple Collection Fetches: A Different Problem Beyond DISTINCT

Suppose `PurchaseOrder` also has a `payments` collection:

```text
Order#1001:
  lines    = 20
  payments = 10
```

Query fetching both:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.payments
WHERE o.id IN :ids
```

The SQL JOIN can produce **20 × 10 = 200 rows for one Order**. Across many roots, row counts explode quickly.

Certain Hibernate mappings also restrict fetching multiple bag collections simultaneously (`MultipleBagFetchException` in relevant cases), which is a provider-specific detail.

**Even after paginating IDs first, the fetch step can still be too heavy if it fetches multiple to-many collections at once.**

Alternatives:

1. Fetch the root and one primary collection.
2. Fetch the second collection in a batch query by IDs.
3. Use separate child DTO queries.
4. Avoid one giant JOIN creating Cartesian multiplication.

`DISTINCT` only deduplicates roots in the final result; it does not eliminate the cost of processing all row combinations.

---

## 34. N+1 Can Still Appear After Fixing Pagination

If you have already paginated IDs and fetched Orders and Lines, yet the DTO builder calls:

```java
order.getCustomer().getDisplayName();
```

while `Customer` is `LAZY` and unfetched, each Order with a different Customer can trigger an extra `SELECT`.

### 34.1. Combine One To-One and One To-Many When Appropriate

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

There is no direct pagination in this step. Fetching the to-one `Customer` does not multiply roots according to mapping cardinality; fetching `Lines` multiplies rows by collection size, though the number of roots is already bounded.

### 34.2. Do Not Turn Every Association Into EAGER

Changing static mappings to `EAGER` can make unrelated queries over-fetch. For list APIs, consider DTO projections; for detail APIs, choose an explicit fetch plan.

### 34.3. SQL Logs Are the Source of Verification

A flow with “only two JPQL statements” can still emit many SQL `SELECT`s due to lazy associations accessed during DTO mapping. Measure the entire use case up until the response is built, not just the two `createQuery` calls.

---

## 35. Aggregating DTOs via Multiple Queries

Another design avoids fetch joins altogether:

**Query 1:** Paginate one DTO per Order:

```jpql
SELECT NEW demo.dto.OrderListRow(
    o.id,
    o.orderNumber,
    o.createdAt,
    c.displayName
)
FROM PurchaseOrder o
JOIN o.customer c
ORDER BY o.createdAt DESC, o.id DESC
```

**Query 2:** Fetch Lines for the IDs present on the page:

```jpql
SELECT NEW demo.dto.OrderLineRow(
    l.order.id,
    l.id,
    l.sku,
    l.quantity
)
FROM OrderLine l
WHERE l.order.id IN :ids
ORDER BY l.order.id, l.id
```

Then group in Java:

```java
Map<Long, List<OrderLineRow>> linesByOrder = new HashMap<>();

for (OrderLineRow line : lineRows) {
    linesByOrder
        .computeIfAbsent(
            line.orderId(),
            ignored -> new ArrayList<>()
        )
        .add(line);
}
```

Advantages of this approach:

- No need for a managed entity graph on a read screen.
- Selects exact columns.
- Avoids pagination over collection fetch joins.
- Cleanly groups children under roots.
- Controls parent and child ordering independently.

Limitations:

- At least two SQL queries.
- Must assemble DTOs with nested lines manually.
- Must manage consistency if data changes between queries.
- If the API needs to mutate a managed graph, a DTO read model does not replace the write transaction model.

**Fewer queries does not automatically mean better performance.**

---

## 36. Testing Pagination Correctness

When `JOIN`/`DISTINCT` is involved, tests must not only verify that “the page returns data” or “the SQL runs.”

### 36.1. Minimum Test Dataset

Must include:

1. Parent with zero children.
2. Parent with exactly one child.
3. Parent with multiple children.
4. Parent with multiple children **all matching the filter**.
5. Parent with children where **no child matches the filter**.
6. Two parents sharing the same sort value.
7. A parent with children matching different conditions.
8. Enough roots to span at least three pages.

### 36.2. Key Invariants

If the problem specifies one row per Order:

- An Order never appears multiple times on the same page.
- An Order never appears on two different pages when the dataset is static and order is unchanged.
- Combining all pages yields the exact set of qualifying root Orders.
- Total elements equals the number of matching Orders, not the number of Lines.
- Page size is counted in **Orders**, not joined rows.
- Order matches `ORDER BY` with a unique tie-breaker.
- Parents without children are excluded only when business rules actually require it.
- If collections are returned, each Order's collection is complete per the fetch contract, not truncated by `LIMIT`.
- Queries do not load disproportionate amounts of data for small pages.

### 36.3. Do Not Test Only with One Line per Order

If every Order has only one Line, a to-many JOIN does not multiply rows and tests create a false sense of security. Include Orders with at least three Lines and a page size smaller than the Line count to surface pagination bugs.

---

## 37. Lab A — Reproduce Underfilled Pages / Repeated Roots

1. Create the dataset from Section 3.
2. Run the SQL `LEFT JOIN` between Order and Line.
3. Record the eight SQL rows and five unique Orders.
4. Paginate the SQL with size 2.
5. Note page 0 contains two rows of Order#1001.
6. Note page 1 contains Order#1001 and Order#1002.
7. Try deduplicating in Java after pagination.
8. Explain why page 0 only has one root left and Order#1001 still repeats across pages.
9. Compare against a query paginating IDs by Order ID.
10. Conclude that the bug comes from the order **JOIN → LIMIT/OFFSET → Java DISTINCT**.

## 38. Lab B — SQL DISTINCT by Projection

Run two SQL queries:

```sql
SELECT DISTINCT o.id, o.order_number
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
WHERE l.sku LIKE 'A-%';
```

and:

```sql
SELECT DISTINCT o.id, o.order_number, l.sku
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
WHERE l.sku LIKE 'A-%';
```

Tasks:

1. Count the SQL rows of each query.
2. Explain why Order#1004 appears once in the first query.
3. Explain why Order#1004 appears twice in the second query.
4. Identify the data granularity of each projection.
5. Conclude why adding `DISTINCT` does not guarantee one row per Order.

## 39. Lab C — JPQL DISTINCT and countDistinct

1. Run `SELECT o FROM PurchaseOrder o JOIN o.lines l WHERE ...`.
2. Record the result list size and the number of distinct Order IDs.
3. Add `SELECT DISTINCT o`.
4. Run `COUNT(o)` over the same JOIN.
5. Run `COUNT(DISTINCT o.id)`.
6. Compare the Page total against the true root count.
7. Inspect the SQL generated by the provider; do not assume all providers use the same `DISTINCT` strategy.
8. Explain when `DISTINCT` can be avoided using `EXISTS`.

## 40. Lab D — JOIN FETCH and Pagination

1. Create 100 Orders, each having 3–20 Lines.
2. Run `LEFT JOIN FETCH o.lines` with pagination size 10.
3. Enable SQL logging and provider warnings.
4. Observe whether an in-memory pagination warning appears.
5. If using Hibernate, try the fail-fast setting for collection fetch pagination in a test project.
6. Never alter production data just to provoke an error.
7. Switch to the page-IDs-then-fetch-collection strategy.
8. Compare SQL row counts, returned Order counts, memory, and execution time.
9. Verify every Order has complete Lines matching the underlying data.

## 41. Lab E — EXISTS Instead of JOIN DISTINCT

Problem: “Orders having at least one Line whose SKU starts with A.”

1. Write the `JOIN DISTINCT` query.
2. Write the `EXISTS` query.
3. Run both queries on the same dataset.
4. Compare the resulting Order ID sets.
5. Compare the corresponding counts: `COUNT DISTINCT` for JOIN and `COUNT(o)` for EXISTS.
6. Inspect execution plans on the target database.
7. Test an Order having 50 matching Lines.
8. Explain why `EXISTS` still logically represents one entry per root.
9. Try `NOT EXISTS` to find Orders without Lines.

## 42. Lab F — Two-Step Strategy and IN Ordering

1. Query page IDs ordered by `createdAt DESC, id DESC`.
2. Fetch Orders and Lines with `WHERE o.id IN :ids`.
3. Record the actual result order returned by the fetch query.
4. Build `Map<Long, PurchaseOrder>`.
5. Iterate through the initial IDs to restore order.
6. Map to DTOs.
7. Compare the result against the expected API page.
8. Test an empty-IDs page and confirm no invalid `IN ()` query runs.
9. Test an excessively large page size to see why page size limits are necessary.
10. Add `JOIN FETCH o.customer` if the DTO requires Customer name.

## 43. Lab G — Spring Data Page and Slice

1. Write a `Page<PurchaseOrder>` repository method using `EXISTS`.
2. Declare an explicit `countQuery`.
3. Call `PageRequest.of(0, 2, Sort...)`.
4. Verify `getContent()`, `getTotalElements()`, `getTotalPages()`.
5. Switch the data query to `JOIN DISTINCT` and `countQuery` to `COUNT DISTINCT`.
6. Intentionally use a regular count in a test to observe `totalElements` becoming wrong.
7. Try `Slice<PurchaseOrder>` when `totalElements` is not needed.
8. Explain why `Slice` does not fix duplicate roots caused by `JOIN`.
9. Do not combine collection fetch joins with `Pageable` without evaluating the provider.

## 44. Lab H — Sorting by Child

1. Create an Order with Lines having SKUs `A-01`, `B-01`, and `C-01`.
2. Try `SELECT DISTINCT o JOIN o.lines l ORDER BY l.sku`.
3. Explain why there is no single SKU belonging to the root.
4. Define the requirement explicitly: “sort by smallest SKU.”
5. Write `GROUP BY o.id ORDER BY MIN(l.sku), o.id`.
6. Run it against an Order with no Lines.
7. Check `NULL` ordering in `ORDER BY` on your DBMS.
8. Decide the policy for whether “Orders with no Lines appear first or last.”
9. If cross-DBMS consistency is required, use a `CASE` sort rank or explicit normalization.

## 45. Lab I — Offset and Keyset Under Changing Data

1. Create 30 Orders sorted by `createdAt DESC, id DESC`.
2. Fetch page 0 using offset.
3. Insert a new Order positioned before the first page.
4. Fetch page 1 using offset.
5. Observe the risk of duplicate or missing roots.
6. Repeat using a keyset cursor `(createdAt, id)`.
7. Compare results under the insert scenario.
8. Try updating the sort key of an Order between two requests.
9. Explain why keyset reduces certain drift risks without creating an immutable snapshot.

## 46. Lab J — Multiple Collections

1. Extend `PurchaseOrder` with `payments` or `shipments`.
2. Create 10 Lines and 5 Payments for one Order.
3. Fetch join both collections in a trial query.
4. Record the intermediate SQL row count.
5. Identify the risk of Cartesian multiplication.
6. If Hibernate throws an error for fetching multiple bag collections, note that this is a specific provider/mapping constraint.
7. Split into independent queries.
8. Compare memory, SQL rows, and total time.
9. Do not use `DISTINCT` and assume those 50 SQL rows disappeared before the database had to process them.

---

## 47. Checklist Before Deploying JOIN + DISTINCT Pagination to Production

| Question | What to Verify |
|---|---|
| What is the unit of one page element? | Order, Line, DTO tuple, or group |
| Can one root generate multiple rows via JOIN? | Check to-many cardinality |
| Is there a collection JOIN FETCH? | Be cautious with `setFirstResult`/`setMaxResults` |
| What is DISTINCT deduplicating over? | Root entity or the entire SELECT tuple |
| Are child fields present in the DTO projection? | May produce one DTO per child |
| Does the count query count the right unit? | COUNT DISTINCT root or EXISTS |
| Is a child filter used only for filtering roots? | EXISTS may be more appropriate than JOIN |
| Does WHERE strip null rows from LEFT JOIN? | Check ON vs WHERE |
| Is ORDER BY unique/stable? | Add an ID tie-breaker |
| Does it sort by a collection property? | Define MIN/MAX/COUNT or chosen child |
| Are multiple collections being fetched? | Risk of Cartesian explosion |
| Is SQL LIMIT applied on top of a fetch join? | Can truncate collections or trigger in-memory pagination |
| Are full children required? | Page IDs first then fetch graph or query child DTOs |
| Does fetch query with IN preserve order? | No; restore order using page IDs |
| Is page size bounded? | Prevent huge IN lists and oversized graphs |
| Is totalElements needed? | Page vs Slice |
| Does the count query apply the same permission/tenant filters? | Avoid miscounts and data leaks |
| Can data change between two queries? | Isolation/snapshot policy |
| Can data change between pages? | Offset drift / keyset |
| Can lazy to-one cause N+1 during DTO mapping? | Ensure proper fetch plan |
| Benchmarked against a real DB? | EXPLAIN, SQL count, rows, time, memory |
| Tested parents with 0/1/n children? | Required to surface bugs |
| Checked JPA/provider version behavior? | Do not blindly rely on Hibernate-specific behavior |

---

## 48. Common Mistakes

### 48.1. “Once DISTINCT Is Added, Collection JOIN FETCH Paginates Safely”

No. Root `DISTINCT` does not fully solve SQL `LIMIT/OFFSET` cutting across children and does not eliminate the cost of materializing joined rows.

### 48.2. “Requesting Page Size 20 Guarantees 20 Orders Returned”

Not if the query paginates SQL rows and deduplicates in Java. You may get only 1–19 unique roots even though plenty of eligible Orders exist.

### 48.3. “DISTINCT Means Unique by the First Table”

SQL `DISTINCT` inspects the entire projection. If `SELECT` includes differing child fields, one Order still yields multiple result tuples.

### 48.4. “Counting with COUNT(o) Is Always Right”

Wrong with a to-many JOIN producing multiple matches per root. If the page contains Orders, you generally need `COUNT DISTINCT` root or an `EXISTS`-based count.

### 48.5. “Spring Data Automatically Generates the Right Count for Every JOIN”

Do not assume so. For complex queries, review/define `countQuery` and verify the results.

### 48.6. “LEFT JOIN Always Keeps Every Parent”

Not if `WHERE` has a predicate on the child that eliminates null-extended rows. Distinguish filtering roots from displaying optional children.

### 48.7. “JOIN FETCH Only Makes SQL Faster Than JOIN”

`JOIN FETCH` alters the association's fetch plan/lifecycle during entity loading, not just SQL optimization. It can be very expensive on large collections.

### 48.8. “A Regular JOIN Also Automatically Fetches the Collection”

No. A regular `JOIN` can be used for filtering while the association remains unloaded per the fetch plan.

### 48.9. “Writing ORDER BY l.sku with DISTINCT o Gives Correct Order Sorting”

An Order has many SKUs. You must define a unique sort key per Order; adding `DISTINCT` does not pick a child for sorting automatically.

### 48.10. “IN :ids Preserves the Order of the IDs List”

SQL makes no such guarantee without an explicit `ORDER BY`. You typically need to reorder in Java.

### 48.11. “Splitting Into Two Steps Eliminates All N+1”

N+1 can still happen on other `LAZY` to-one associations during DTO mapping. Check the complete fetch plan.

### 48.12. “Two Steps Automatically Guarantee a Consistent Snapshot”

No. Transaction isolation and concurrent writes still matter.

### 48.13. “One SQL Query Is Always Better Than Two SQL Queries”

Not necessarily. One giant JOIN query can cost far more than two small queries: one for page IDs and one to fetch the page's children.

### 48.14. “Large Page Sizes Scale Throughput Infinitely”

No. Graph size, parameter limits, serializers, memory, and DB rows can grow dramatically.

### 48.15. “Slice Drops COUNT So Every Problem Disappears”

`Slice` avoids total element counting in some use cases; duplicate roots and collection fetch pagination still need separate handling.

### 48.16. “COUNT DISTINCT Also Fixes SUM When Joining Multiple Collections”

No. Sums can still be inflated by join multiplication; aggregates must be designed at the proper data granularity.

### 48.17. “Testing One Child per Parent Is Enough”

No. Tests must include multiple matching children, parents with zero children, and multiple pages to expose cardinality bugs.

---

## 49. Summary of Solution Choices

| Problem | Appropriate Approach |
|---|---|
| Paginate Orders without children | Query root with a stable `ORDER BY` |
| Paginate Orders needing Customer name (to-one) | To-one JOIN + DTO projection or explicit fetch plan |
| Filter Orders having a matching Line | `EXISTS` + root pagination |
| Filter Orders via to-many JOIN | `SELECT DISTINCT` root + `COUNT DISTINCT`, measure SQL |
| Paginate Orders and all their Lines | Paginate IDs first, fetch Lines by IDs afterward |
| Paginate Orders with nested Line DTOs | Paginate root DTOs then query Line DTOs by IDs |
| Paginate Orders with multiple collections | Avoid fetching all to-many collections in one JOIN |
| Page requiring `totalElements` | `COUNT` at root granularity; `Page` |
| Only need “load more” | `Slice` or keyset, not necessarily `COUNT` |
| Sort by child | Define `MIN`/`MAX`/`COUNT`/representative child |
| Deep pages, large dataset | Consider keyset and an index on the sort key |
| Continuously changing data | Understand offset drift, snapshot/consistency policy |
| `JOIN FETCH` + `Pageable` query | Avoid as default; check provider limits |
| Simple list API | Prefer DTO projection over oversized entity graphs |

### Decision Diagram

```text
                    PAGINATION NEEDED
                           |
                           v
               What is one element?
                           |
             +-------------+-------------+
             |                           |
        ROOT ENTITY                  CHILD / DTO ROW
             |                           |
             v                           v
   JOIN over to-many?            Can paginate directly
             |                   by DTO row unit
        +----+----+
        |         |
       No        Yes
        |         |
        v         v
    Stable root  JOIN only to filter root?
    query         |
              +---+---+
              |       |
             Yes      No, need children
              |       |
              v       v
          Use EXISTS   Page IDs first
          or DISTINCT     |
          root + COUNT    v
              |       Fetch children/DTOs
              |       for page IDs
              |           |
              +-----+-----+
                    |
                    v
             Stable ORDER BY
             + count if needed
                    |
                    v
              MEASURE SQL AND TEST
```

## 50. Review Questions

1. Why does an Order with three Lines produce three SQL rows on a `JOIN`?
2. Are a SQL row, a managed entity instance, and a DTO row the same thing?
3. Why can a `List<PurchaseOrder>` contain multiple slots pointing to the same managed Order?
4. Which columns does SQL `DISTINCT` deduplicate across?
5. Why does adding `l.sku` to `SELECT DISTINCT` allow an Order to appear multiple times?
6. How does `SELECT DISTINCT o` differ from `SELECT DISTINCT NEW OrderSkuRow(...)` in terms of granularity?
7. Why can paginating SQL rows first and deduplicating in Java produce underfilled pages?
8. Why can an Order appear on two pages even when the dataset has not changed?
9. Does a to-one JOIN always multiply root rows?
10. Does a to-many `LEFT JOIN` always return one row per parent?
11. How does a regular `JOIN` differ from a `JOIN FETCH`?
12. Why does direct pagination over a collection fetch join have portability issues?
13. Why might Hibernate paginate a collection fetch in memory?
14. Why does `DISTINCT` not automatically make a collection fetch join safe with `LIMIT`?
15. When filtering roots by a child, how does `EXISTS` differ from `JOIN DISTINCT`?
16. If an Order has 20 matching Lines, how many logical root positions does `EXISTS` produce?
17. How does `COUNT(o)` over a Lines JOIN differ from `COUNT(DISTINCT o.id)`?
18. Why must the count query carry the same filters and access control as the data query?
19. Should `FETCH JOIN` be used inside a count query?
20. When is `COUNT(o)` with `EXISTS` sufficient?
21. Why can `LEFT JOIN ... WHERE l.sku LIKE :prefix` exclude Orders with no Lines?
22. When is `JOIN ON` needed instead of `WHERE`?
23. Why does sorting `DISTINCT` roots by `l.sku` lack a unique meaning?
24. How do you sort Orders by their children's smallest SKU?
25. Why should `ORDER BY` include `id` as a tie-breaker?
26. What steps make up the fetch-IDs-then-fetch-graph strategy?
27. Why does `WHERE id IN :ids` not preserve the order of the IDs List?
28. Do two queries always see the exact same snapshot?
29. Why can fetching a `LAZY` Customer in a DTO builder still cause N+1?
30. Why can fetching multiple collections cause a Cartesian explosion?
31. How does `Page` differ from `Slice` in total record information?
32. Does `Slice` fix duplicate roots caused by `JOIN`?
33. When using Spring Data, when should you define an explicit `countQuery`?
34. Does Criteria `distinct(true)` make collection fetch pagination portable?
35. When should you use a DTO projection instead of an entity graph?
36. When should you query child DTOs separately and group them in Java?
37. What risk does offset pagination have when a new Order is inserted between two requests?
38. Which issues does keyset pagination with `(createdAt, id)` solve?
39. Does keyset pagination guarantee an immutable snapshot?
40. Why can an API with page size 20 still read millions of SQL rows?
41. What test data is required to expose `JOIN` + pagination bugs?
42. Why can't you rely solely on SQL query count to conclude performance?
43. How does joining multiple collections affect `COUNT` and `SUM`?
44. When `totalElements` is wrong, do you inspect `JOIN`, `DISTINCT`, or `WHERE` first?
45. If an API returns one row per Line instead of per Order, is `COUNT DISTINCT` root still appropriate?

---

## 51. Final Takeaways

```text
To-many JOIN:
    1 root --> N SQL rows

DISTINCT entity:
    expresses root uniqueness
    but does not automatically solve all pagination/fetch problems

Collection JOIN FETCH + LIMIT/OFFSET:
    can truncate collections, emit warnings/errors,
    or force the provider to paginate in memory

STABLE APPROACH FOR ROOT PAGES:
    1. Identify eligible roots
    2. Select one row per root
       (EXISTS or DISTINCT at the right granularity)
    3. Stable ORDER BY with unique tie-breaker
    4. Paginate root IDs / root DTOs
    5. Fetch children for those IDs if truly needed
    6. Restore root ID ordering
    7. COUNT roots accurately if totals are needed
    8. Inspect SQL and test multi-child datasets
```

**Core principle:** Do not judge a paginated query merely by whether it has `JOIN` or `DISTINCT`. Determine **the unit of one page element**, **whether the JOIN multiplies root rows**, **what values DISTINCT deduplicates on**, and **whether pagination happens before or after root uniqueness is guaranteed**. For collection fetching, the more reliable approach is usually **paginate IDs first, load the graph afterward**; for filtering by children, `EXISTS` typically expresses the intent directly; for list screens, DTO projections control loaded data. Finally, always add a stable ordering and measure against a real provider/database, because pagination correctness and SQL performance are two requirements that must be verified independently.
