# Separating Count Queries from Page Content Queries

> **Module:** Data Persistence Relational Access ORM JPA  
> **Chapter:** DTOs and Pagination

When building a list API, an application typically needs to return a subset of records in a specific order, such as the 20 most recent orders. Some interfaces also need information like "how many orders exist in total?", "how many pages are there?", or "which page am I on?" These two needs give rise to **two queries with distinct goals**:

1. **Page content query** (*content/data query*): selects the exact records and columns to display, applies filters, sorts, and limits rows to a single page.
2. **Count query** (*count query*): computes the number of **logical elements** matching the same criteria, without returning element details, without sorting, and often without joins that exist solely for display.

Separating the two queries lets the application control pagination semantics clearly, optimize each purpose independently, and avoid very common mistakes such as counting joined rows instead of root entities, putting `FETCH JOIN` inside a count query, counting with filters inconsistent with the page, or running an expensive `COUNT` when the UI only needs to know "is there a next page?"

Keep one rule in mind from the start: **the two queries do not need to look identical syntactically, yet they must agree semantically on the set of elements being counted and displayed.** If each row in the page content represents one order, the total count must also be the number of **orders**, not order lines, customers, or joined combinations.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the distinct responsibilities of content queries and count queries in a paginated API.
2. Design two queries sharing the same filters yet differing in `SELECT`, `ORDER BY`, `FETCH`, and pagination.
3. Understand the relationship between `pageIndex`, `pageSize`, `totalElements`, and `totalPages`.
4. Use `TypedQuery.setFirstResult()`/`setMaxResults()` to retrieve page content and `COUNT` to compute totals.
5. Use DTO projections to retrieve only needed values in the content query.
6. Distinguish `COUNT(o)`, `COUNT(l)`, and `COUNT(DISTINCT o.id)` when using to-many `JOIN`s.
7. Use `EXISTS` to filter roots by children without multiplying root result rows.
8. Understand why a count query should not retain `ORDER BY` or `JOIN FETCH` from the content query.
9. Handle count queries when the content query uses `GROUP BY` or `HAVING`.
10. Declare `@Query(value=..., countQuery=...)` in Spring Data JPA.
11. Distinguish `Page<T>`, `Slice<T>`, and `List<T>` in terms of counting requirements.
12. Implement the page-IDs-then-fetch-graph strategy when root collections are required.
13. Evaluate `COUNT` cost and choose to omit or defer counting when unnecessary.
14. Recognize the impact of concurrent updates and transaction isolation on total counts.
15. Sort deterministically with a unique tie-breaker and recognize the limits of offset pagination.
16. Write tests ensuring total counts match filtered and joined data accurately.

## 2. Define a "Page Element" Before Writing SQL

Before discussing `COUNT`, answer: **What does one element in the page result represent?**

Consider the relationships:

```text
Customer 1 -------- N PurchaseOrder
PurchaseOrder 1 --- N OrderLine
```

An API can return:

- **Order list:** each element is a `PurchaseOrder`.
- **Order line list:** each element is an `OrderLine`.
- **Customer summary:** each element is a `Customer` with their order count.
- **Order–SKU tuple:** each element is a pair `(Order, SKU)`.
- **Monthly report:** each element is a monthly group.

With `JOIN`, the SQL row count can exceed the `Order` count. For example:

```text
Order#1001:
  Line#501
  Line#502
  Line#503

JOIN Order + Line:
  (1001,501)
  (1001,502)
  (1001,503)
```

One `Order` yields three joined rows yet remains **one element** if the API displays a list of `Orders`. Conversely, if the API displays individual `Lines`, three rows are three valid elements.

### 2.1. Content and Count Must Use the Same Data Grain

| List Type | One Content Element | Correct Count |
|---|---|---|
| Order list | One `Order` | Number of `Orders` matching filter |
| Line list | One `Line` | Number of `Lines` matching filter |
| Customer list | One `Customer` | Number of `Customers` matching filter |
| SKU per Order list | One `(Order, SKU)` pair | Unique pairs matching projection |
| Monthly report | One monthly group | Number of monthly groups |
| Report by Order and status | One `(Order, status)` group | Number of corresponding groups |

**Separating queries** does not mean mechanically changing `SELECT o` to `SELECT COUNT(o)`. It is a **data contract design step**, especially when `JOIN`s and aggregations are present.

## 3. What Does a Page Result Contain?

A typical page contains:

```json
{
  "content": [
    {"id": 1005, "orderNumber": "ORD-1005"},
    {"id": 1004, "orderNumber": "ORD-1004"}
  ],
  "pageIndex": 0,
  "pageSize": 2,
  "totalElements": 5,
  "totalPages": 3,
  "hasNext": true
}
```

Meaning:

- `content`: actual items on the page.
- `pageIndex`: page number, usually 0-based in backend APIs.
- `pageSize`: maximum items requested per page.
- `totalElements`: total items **matching the filter**, not just the count on the current page.
- `totalPages`: number of pages required to traverse all items at the selected page size.
- `hasNext`: whether a next page exists per current metadata.

With `totalElements=5` and `pageSize=2`:

```text
Page 0: 2 elements
Page 1: 2 elements
Page 2: 1 element

totalPages = ceil(5 / 2) = 3
```

### 3.1. Pagination Formulas

With 0-based page index:

```text
offset = pageIndex * pageSize
limit  = pageSize
```

Example page 2, size 20:

```text
offset = 2 * 20 = 40
limit  = 20
```

When total is 0, total pages is typically 0 by convention. When total is 41 and size 20, there are 3 pages.

### 3.2. Computing totalPages in Java

```java
public static long totalPages(long totalElements, int pageSize) {
    if (totalElements < 0 || pageSize <= 0) {
        throw new IllegalArgumentException("Invalid pagination");
    }

    if (totalElements == 0) {
        return 0L;
    }

    // Avoid adding (pageSize - 1) to totalElements, which could overflow.
    return 1L + (totalElements - 1L) / pageSize;
}
```

`COUNT` in JPQL typically returns `Long`. Do not cast total record counts to `int` when a system could exceed `Integer.MAX_VALUE`.

## 4. Running Example Model

We build a simple sales domain:

```text
Customer
  id: Long
  displayName: String

PurchaseOrder
  id: Long
  orderNumber: String
  createdAt: LocalDateTime
  status: OrderStatus
  customer: Customer
  lines: List<OrderLine>

OrderLine
  id: Long
  order: PurchaseOrder
  sku: String
  quantity: int
```

### 4.1. Customer Entity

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

    protected Customer() {}

    public Customer(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
}
```

### 4.2. Order Status

```java
package demo.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

### 4.3. PurchaseOrder Entity

```java
package demo.domain;

import jakarta.persistence.*;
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

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(
            String orderNumber,
            LocalDateTime createdAt,
            OrderStatus status,
            Customer customer) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.status = Objects.requireNonNull(status);
        this.customer = Objects.requireNonNull(customer);
    }

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public OrderStatus getStatus() { return status; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

### 4.4. OrderLine Entity

```java
package demo.domain;

import jakarta.persistence.*;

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

    protected OrderLine() {}

    public OrderLine(PurchaseOrder order, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }
        this.order = order;
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
```

The model does not enable cascade persist; when seeding data, persist `Customer` and `Order` before persisting each `Line`, or add cascading per business rules. Omitting cascade does not affect how the read queries in this lesson are written.

### 4.5. Illustrative Schema

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(80) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(60) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

Illustrative DDL for a DBMS supporting this identity syntax. In production, adjust migrations, indexes, constraints, and types for your target DBMS.

### 4.6. Sample Data

| Order ID | Order number | Status | Customer | Lines |
|---:|---|---|---|---|
| 1001 | ORD-1001 | PAID | An | A-01, A-02, B-01 |
| 1002 | ORD-1002 | NEW | An | B-02 |
| 1003 | ORD-1003 | PAID | Binh | None |
| 1004 | ORD-1004 | PAID | Chi | A-03, A-04 |
| 1005 | ORD-1005 | CANCELLED | Chi | C-01 |

Assume `createdAt` increases with ID for easy reading. Filtering `status = PAID` gives **3 `Orders`**: 1001, 1003, and 1004. Adding a filter for at least one `Line` with SKU starting with `A` leaves **2 `Orders`**: 1001 and 1004, even though they have **4 `Lines` starting with `A`**.

---

## 5. Minimal Page Content Query

Requirement: get newest `PAID` `Orders`, at most 2 `Orders` per page.

JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :paid
ORDER BY o.createdAt DESC, o.id DESC
```

Java:

```java
int pageIndex = 0;
int pageSize = 2;

List<PurchaseOrder> content = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.status = :paid
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class)
    .setParameter("paid", OrderStatus.PAID)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

In the sample data, page 0 is expected to hold Orders 1004 and 1003; page 1 holds Order 1001.

### 5.1. Limitation of the Short Snippet

`pageIndex * pageSize` is computed as `int`. If a client passes large numbers, the multiplication can overflow before reaching JPA. In real applications, validate `pageSize` and compute offset as `long` before casting to `int`, as shown in the service example later.

### 5.2. What Does the Content Query Focus On?

The content query is responsible for:

- Selecting the right entity or DTO.
- Filtering by business criteria.
- Defining an explicit order.
- Limiting page elements.
- Providing an adequate fetch plan.
- Avoiding unintended root row multiplication.

It **does not have to** compute `totalElements`. Total count requires its own logical counting query.

---

## 6. Minimal Count Query

Count `PAID` `Orders`:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :paid
```

Java:

```java
Long totalElements = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.status = :paid
    """,
    Long.class)
    .setParameter("paid", OrderStatus.PAID)
    .getSingleResult();
```

In the sample data, `totalElements = 3`.

**Notice the intentional differences** from the content query:

| Component | Content Query | Count Query |
|---|---|---|
| `SELECT` | `o` or DTO fields | `COUNT(o)` |
| `FROM` | Root `PurchaseOrder` | Same root |
| `WHERE` | `o.status = :paid` | Keep same conditions |
| `ORDER BY` | Yes, to define page order | Not needed |
| `setFirstResult` | Yes | No |
| `setMaxResults` | Yes | No |
| Fetch associations | Per screen needs | No fetching for display |
| Return value | `List<PurchaseOrder>`/DTO | `Long` |

If someone copies the entire content query and merely swaps the `SELECT` keyword, unnecessary `JOIN`s or `ORDER BY` clauses remain in the count query, causing wasted work or syntax errors.

### 6.1. Why Does COUNT Not Need ORDER BY?

`COUNT` returns a single number. Sorting `Orders` before counting does not alter the sum. In some DBMSs, `ORDER BY` is invalid in a scalar-only aggregate query or performs wasted work.

### 6.2. Why Does COUNT Not Apply LIMIT/OFFSET?

`totalElements` is the count of elements matching the filter **across the entire set**, not the elements on the current page.

If you count only the 20 paginated elements, `totalElements` will never exceed 20 and `totalPages` will be wrong.

### 6.3. Why Does COUNT Not Need to SELECT DTO Attributes?

To count `Orders`, the database does not need to send `orderNumber`, `createdAt`, or `customerName` to Java. The count query transfers less data and can use a different execution plan from the content query.

---

## 7. Separating Two Queries While Preserving Identical Filters

A page contract has two invariants:

1. **Content:** contains only elements belonging to the result set under the business filter.
2. **Count:** equals the size of that **exact same logical set**, at the observed snapshot.

Suppose the content query filters by:

```jpql
WHERE o.status = :paid
  AND o.createdAt >= :fromTime
  AND o.customer.id = :customerId
```

Count must apply **the equivalent of all three conditions**, never accidentally omitting one.

Wrong:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :paid
```

This counts orders from other customers or before `fromTime`.

Right:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :paid
  AND o.createdAt >= :fromTime
  AND o.customer.id = :customerId
```

### 7.1. Same Semantics Does Not Require Identical Syntax

For example, the content query has:

```jpql
JOIN o.customer c
WHERE c.id = :customerId
```

Count may express this equivalently:

```jpql
WHERE o.customer.id = :customerId
```

provided the semantics for optional/null associations, joins, and filters remain equivalent.

Specifically with `LEFT JOIN` or nullable associations, switching a `JOIN` to path navigation can alter the result set. Never "optimize" by dropping a `JOIN` without proving both queries remain equivalent.

### 7.2. Tenant, Soft-Delete, and Authorization Are Mandatory Filters

If the content query returns only `Orders` for the current tenant:

```jpql
WHERE o.tenantId = :tenantId
  AND o.deleted = false
```

the count query must respect that exact logic. Filtering content by permissions while letting count total across all tenants is broken.

Count mismatches not only break the UI but can also **leak the existence or scale of unauthorized data**.

---

## 8. A Paged DTO for Read Lists

Lists usually do not need full managed entities. Use a DTO containing only displayed columns.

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

Content query:

```jpql
SELECT NEW demo.dto.OrderListRow(
    o.id,
    o.orderNumber,
    o.createdAt,
    c.displayName
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :paid
ORDER BY o.createdAt DESC, o.id DESC
```

Java:

```java
List<OrderListRow> rows = em.createQuery(
    """
    SELECT NEW demo.dto.OrderListRow(
        o.id, o.orderNumber, o.createdAt, c.displayName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.status = :paid
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    OrderListRow.class)
    .setParameter("paid", OrderStatus.PAID)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

Count query:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :paid
```

### 8.1. Why Can COUNT Drop the Customer JOIN?

In the current model, `PurchaseOrder.customer` is to-one, `optional=false`, and the DB enforces a `NOT NULL` FK. The content query joins `Customer` only to read `displayName`. Since every valid `Order` has a `Customer`, this `JOIN` does not filter out any roots when filtering solely by `o.status`. Thus count can omit the `Customer` `JOIN`.

If the relation were optional and the content query used an `INNER JOIN` dropping `Orders` without a `Customer`, dropping the `JOIN` in count would **break equivalence**. Either switch content to `LEFT JOIN` if `Orders` without a `Customer` should be kept, or retain the `Customer` existence condition in count.

### 8.2. DTO Constructor Must Match Types

`SELECT NEW` requires a class/record with a constructor matching arguments `Long`, `String`, `LocalDateTime`, `String`. Do not mix types from `CASE`/aggregates causing mismatches, and do not use primitives for nullable fields if the constructor does not handle them.

### 8.3. Count Does Not Instantiate Entities or DTOs

The count query returns neither managed `PurchaseOrder` nor `OrderListRow`. It returns a `Long` scalar. Separating them avoids loading/hydrating objects unneeded for computing totals.

---

## 9. To-One JOIN vs To-Many JOIN Have Different Effects

### 9.1. To-One JOIN Usually Does Not Multiply Roots

`PurchaseOrder.customer` is `@ManyToOne`: each `Order` has one `Customer`. Query:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.displayName LIKE :namePrefix
```

in a valid relational model matches at most one customer row per `Order` (though it may filter out non-matching `Orders`). Therefore count can usually be:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.displayName LIKE :namePrefix
```

without needing `DISTINCT` just because of the to-one `JOIN`.

### 9.2. To-Many JOIN Can Multiply Roots

`PurchaseOrder.lines` is `@OneToMany`. Query:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :skuPrefix
```

If Order #1001 has two matching `Lines` `A-01` and `A-02`, Order #1001 may appear multiple times in the query result list (or SQL rows), even though JPA preserves the identity of the same root instance.

### 9.3. Content Query with DISTINCT Root

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :skuPrefix
ORDER BY o.createdAt DESC, o.id DESC
```

When the API wants each `Order` once, `DISTINCT o` expresses root uniqueness.

Yet the count must respect that data grain, rather than counting joined rows.

---

## 10. COUNT(DISTINCT) with To-Many JOINs

Sample data:

```text
Order#1001: A-01, A-02, B-01
Order#1004: A-03, A-04
```

With prefix `A-%`:

```text
Matching JOIN rows:
  (Order#1001, A-01)
  (Order#1001, A-02)
  (Order#1004, A-03)
  (Order#1004, A-04)

JOIN row count = 4
Root Order count = 2
```

Wrong count:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :skuPrefix
```

Logically returns 4.

Correct count by `Orders`:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :skuPrefix
```

Returns 2.

### 10.1. COUNT(o), COUNT(l), COUNT(DISTINCT o.id)

| Expression | With Order–Line JOIN | What Unit Is Counted? |
|---|---|---|
| `COUNT(o)` | Joined rows with non-null `Order` | Can repeat roots |
| `COUNT(l)` | Non-null `Lines` across joined rows | Matching `Lines` |
| `COUNT(DISTINCT o.id)` | Unique `Order` IDs | Number of `Orders` |
| `COUNT(o)` with `EXISTS` instead of `JOIN` | Once per `Order` | Number of `Orders` |

If the API returns one row per `Line`, counting `Lines` is right; using `COUNT DISTINCT Order` would **count the wrong data grain**. Choose the formula matching the content query's contract.

### 10.2. LEFT JOIN Has Traps Too

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
LEFT JOIN o.lines l
```

An `Order` with three `Lines` can appear three times; an `Order` with zero `Lines` still yields one row with `l` `NULL` and gets counted by `COUNT(o)`. The sum is not the number of `Orders`.

In contrast:

```jpql
SELECT COUNT(l)
FROM PurchaseOrder o
LEFT JOIN o.lines l
```

does not count `NULL` `Lines`, returning the count of joined `Lines`, not `Orders`.

### 10.3. COUNT DISTINCT Can Be Slower Than Regular COUNT

To deduplicate IDs, the database may need hashing/sorting/unique scans across many joined rows. On large tables, this can be costly. When only child existence is checked, `EXISTS` keeps query semantics clear and avoids join multiplication at the logical level.

---

## 11. EXISTS: Filtering Roots by Children Without Multiplying Root Rows

Requirement:

> Retrieve each `Order` once if it has **at least one `OrderLine`** whose SKU starts with `A-`.

Content query:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :skuPrefix
)
ORDER BY o.createdAt DESC, o.id DESC
```

Count query:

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

Here each root `Order` is evaluated once in the outer query. An `Order` with ten matching `Lines` **does not multiply the root**.

### 11.1. Why Does EXISTS Express the Problem Better?

`EXISTS` returns `TRUE` when the subquery finds at least one row. For "has any matching `Line`," what matters is existence, not the count of `Lines`.

Contrast:

```text
JOIN + DISTINCT:
  produces joined result set per Line
  then deduplicates Orders

EXISTS:
  asks per Order whether a matching Line exists
  never produces a row per Line
```

The database optimizer may transform `EXISTS` into a semi-join or another plan. Do not claim `EXISTS` is **always** faster than `JOIN DISTINCT` on every DBMS. However, it makes **filter semantics** readable and consistent with counting.

### 11.2. Use Identical Predicates in Data and Count

If the condition is:

```jpql
l.sku LIKE :skuPrefix
AND l.quantity >= :minimumQuantity
```

both content and count must apply both predicates inside the same `EXISTS` subquery if the business requires a single `Line` to satisfy both simultaneously.

Never put `quantity` in one query and omit it in the other.

### 11.3. NOT EXISTS

Finding `Orders` with zero `Lines`:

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

Corresponding count:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
)
```

No to-many `JOIN` is needed just to check for an empty child set.

---

## 12. Do Not Copy JOIN FETCH into the Count Query

A detail-screen content query might use:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

Here `JOIN FETCH` instructs loading associations of the selected root entities.

The count query **must not be written as**:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

because `FETCH` is tied to populating associations on returned root entities, while `COUNT(o)` returns only a number. This can be an invalid query or trigger a provider error.

Simple count when there is no filter on `Lines`:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
```

Count when filtering roots by `Lines`:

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

### 12.1. Fetch Plans Are the Responsibility of Content, Not Count

Content may require:

- `JOIN FETCH` for an association.
- JPA Entity Graph.
- DTO projection.
- `Customer` columns.
- Child data from a second query.

Count usually only needs to determine **which roots pass the filter**; it does not materialize display associations.

### 12.2. Static EAGER Mappings Can Still Affect Performance

Static `EAGER` associations can force entity-returning queries to load extra data. A scalar aggregate count typically does not construct full entity graphs like content queries do. Separating count avoids unrelated mapping/fetch overhead, though the core cost of count remains DB scans/joins/filters.

---

## 13. Collection Fetch Join + Pagination: Not a Safe Default Content Query

Example:

```java
List<PurchaseOrder> page = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

One `Order` with many `Lines` produces multiple SQL rows. If `LIMIT`/`OFFSET` is applied directly to rows, the provider risks cutting a single `Order`'s collection in half. JPA providers have different restrictions/strategies; Hibernate may log a warning and paginate in memory or fail fast depending on configuration.

**Separating the count query alone is not enough** if the content query still unsafely paginates a collection fetch join.

### 13.1. Two Separate Problems

| Problem | Symptom | Resolution |
|---|---|---|
| Inflated count from to-many `JOIN` | `totalElements` exceeds root count | `COUNT DISTINCT` or `EXISTS` |
| Content paginating collection fetch join | Slow page, huge SQL row count, warning/in-memory paging | Page root IDs first, then fetch graph |

Both bugs can occur together. Fixing `COUNT DISTINCT` does not automatically fix collection pagination.

### 13.2. Do Not Treat DISTINCT as a Silver Bullet

`DISTINCT` can remove duplicate roots from the final result, yet it does not merge distinct `(Order, Line)` rows into one SQL row when fetching a collection; the database/provider still has to process all child rows.

---

## 14. Three Queries When You Need Root Pages with Full Collections

When an API needs **root content**, **all `Lines` belonging to roots on the page**, and **`totalElements`**, a clean design consists of:

1. **Count query:** counts roots matching the filter.
2. **Page IDs query:** retrieves exact root IDs for the page in deterministic order.
3. **Fetch query:** loads `Orders` and `Lines` for those IDs, **with no pagination on the collection `JOIN FETCH`**.

Diagram:

```text
BUSINESS FILTER
       |
       +-- COUNT(root) or COUNT DISTINCT(root.id)
       |       |
       |       +--> totalElements
       |
       +-- SELECT root.id
               WHERE same filters
               ORDER BY deterministic
               LIMIT/OFFSET
                       |
                       +--> pageIds
                               |
                               v
                     SELECT DISTINCT root
                     JOIN FETCH associations
                     WHERE root.id IN :ids
                               |
                               v
                    Restore pageIds order
                               |
                               v
                         content DTO
```

### 14.1. Page IDs

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :paid
ORDER BY o.createdAt DESC, o.id DESC
```

Java:

```java
List<Long> ids = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.status = :paid
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    Long.class)
    .setParameter("paid", OrderStatus.PAID)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

This is a root page query **with no row multiplication** because there is no to-many `JOIN`.

### 14.2. Fetch by IDs

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

Java:

```java
List<PurchaseOrder> fetched = ids.isEmpty()
    ? List.of()
    : em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        JOIN FETCH o.customer
        LEFT JOIN FETCH o.lines
        WHERE o.id IN :ids
        """,
        PurchaseOrder.class)
        .setParameter("ids", ids)
        .getResultList();
```

**Never call `setFirstResult` or `setMaxResults` on this fetch query**. The size of the root set is already bounded by `ids`.

### 14.3. Restoring Root Order

`WHERE o.id IN :ids` does not guarantee results arrive in the order of the Java `List` `ids`. You can use:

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

In real code, import `java.util.Map`, `HashMap`, `List`, `ArrayList`.

### 14.4. Two Read Queries Can Observe Mutated Data

If another transaction deletes an `Order` after the IDs step and before the fetch step, `byId.get(id)` may miss it. The two-step plan handles **cardinality** well, yet does not create an immutable snapshot on its own; use appropriate isolation/policies if strong consistency is required.

### 14.5. Page Size Must Not Be Unbounded

An excessively long `ids` list generates too many bind parameters and huge graphs. Applications should cap page size, e.g., 20–100 depending on use case, metrics, and association sizes, rather than letting clients request tens of thousands of roots with all their children.

---

## 15. Complete EntityManager Service: DTO Content and Total Count

The example below lists `Orders` by status using a simple DTO, **without fetching collections**.

### 15.1. Result DTO

```java
package demo.dto;

import java.util.List;

public record PageResult<T>(
    List<T> content,
    int pageIndex,
    int pageSize,
    long totalElements
) {
    public PageResult {
        if (pageIndex < 0 || pageSize <= 0 || totalElements < 0) {
            throw new IllegalArgumentException("Invalid page metadata");
        }
        content = List.copyOf(content);
    }

    public long totalPages() {
        return totalElements == 0
            ? 0
            : 1 + (totalElements - 1) / pageSize;
    }

    public boolean hasNext() {
        return ((long) pageIndex + 1L) < totalPages();
    }
}
```

### 15.2. Page Reading Service

```java
package demo.service;

import demo.domain.OrderStatus;
import demo.dto.OrderListRow;
import demo.dto.PageResult;

import jakarta.persistence.EntityManager;
import java.util.List;
import java.util.Objects;

public final class OrderPageQueryService {

    public PageResult<OrderListRow> findByStatus(
            EntityManager em,
            OrderStatus status,
            int pageIndex,
            int pageSize) {

        Objects.requireNonNull(em);
        Objects.requireNonNull(status);

        if (pageIndex < 0 || pageSize <= 0 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid page request");
        }

        long offsetLong = (long) pageIndex * pageSize;

        if (offsetLong > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Offset too large");
        }

        // Query 1: count root Orders only.
        Long total = em.createQuery(
            """
            SELECT COUNT(o)
            FROM PurchaseOrder o
            WHERE o.status = :status
            """,
            Long.class)
            .setParameter("status", status)
            .getSingleResult();

        // Query 2: fetch only columns needed for display.
        List<OrderListRow> rows = em.createQuery(
            """
            SELECT NEW demo.dto.OrderListRow(
                o.id,
                o.orderNumber,
                o.createdAt,
                c.displayName
            )
            FROM PurchaseOrder o
            JOIN o.customer c
            WHERE o.status = :status
            ORDER BY o.createdAt DESC, o.id DESC
            """,
            OrderListRow.class)
            .setParameter("status", status)
            .setFirstResult((int) offsetLong)
            .setMaxResults(pageSize)
            .getResultList();

        return new PageResult<>(
            rows, pageIndex, pageSize, total);
    }
}
```

**Important assumption:** every `Order` has a required, valid `Customer`, so joining `Customer` in the content query drops no roots compared to count. If the mapping allows missing `Customer`s, adjust both content and count semantics accordingly.

### 15.3. Why Doesn't the Code Return Early When Count Is 0?

You can choose to skip the content query when `total=0` in systems that accept those semantics. However, if a concurrent insert occurs between count and content, running content can yield a different result. The snippet executes both queries consistently in structure without claiming they share a snapshot.

In production, you might consider:

- Count first and skip content if total is 0.
- Content first and count afterward when needed.
- Using `Slice` without counting.
- Using an appropriate snapshot transaction/isolation level.

The choice depends on consistency and performance requirements.

---

## 16. Count First or Content First?

There is no single universally right order for every application.

### 16.1. Count First

```text
COUNT -> CONTENT -> RESPONSE
```

Pros:

- Determines total count immediately.
- If total is 0, content query can be skipped per policy.
- Easy to construct `PageResult`.

Cons:

- A very heavy count delays fetching the initial records.
- Data may change between count and content.
- On deep out-of-range pages, skipping content can be optimized if appropriate.

### 16.2. Content First

```text
CONTENT -> COUNT -> RESPONSE
```

Pros:

- Obtains items to return early.
- In some UIs, if only knowing whether another page exists matters, count can be omitted entirely.
- Frameworks may optimize away count based on the number of received items.

Cons:

- If exact `totalElements` is required, count must still run.
- You cannot infer exact total from a full page without knowing whether subsequent pages exist.
- Data may change before count runs.

### 16.3. Do Not Infer Total Using Unfounded Formulas

Wrong:

```java
long total = pageIndex * pageSize + content.size();
```

This formula only gives a **lower bound** assuming a valid page, not the full total if subsequent pages exist. In specific cases guaranteed to have no further pages (such as a partially filled final page under a query with accurate cardinality), total might be inferred under strict conditions; never turn that into a general rule.

If the content query has a to-many `JOIN` causing elements to be deduplicated after pagination, even a "non-full page" does not prove it is the last page.

---

## 17. Spring Data JPA: Page<T> and Two Queries

Spring Data JPA provides `Pageable` and `Page<T>`:

```java
Pageable request = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
```

A repository can return:

```java
Page<PurchaseOrder> page =
    repository.findByStatus(OrderStatus.PAID, request);
```

`Page` typically holds content and total metadata. Spring Data has mechanisms to generate/execute the count query or optimize away counting depending on query type, content size, and framework version. **Do not assume a `Page` method always emits exactly two SQL statements in every situation**. Additionally, lazy associations can emit extra SQL when mapping entities to responses.

### 17.1. Simple Derived Query

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByStatus(
        OrderStatus status,
        Pageable pageable
    );
}
```

For simple derived queries, Spring Data can usually build matching content and count queries.

### 17.2. When Explicit @Query Is Needed

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            SELECT o
            FROM PurchaseOrder o
            WHERE o.status = :status
            """,
        countQuery = """
            SELECT COUNT(o)
            FROM PurchaseOrder o
            WHERE o.status = :status
            """
    )
    Page<PurchaseOrder> findPageByStatus(
        @Param("status") OrderStatus status,
        Pageable pageable
    );
}
```

Required imports:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
```

The query pair clearly specifies:

- `value`: the set of `Orders` for retrieving the page.
- `countQuery`: total `Orders` matching the same status.

### 17.3. DTO Projection with countQuery

```java
@Query(
    value = """
        SELECT NEW demo.dto.OrderListRow(
            o.id, o.orderNumber, o.createdAt, c.displayName
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        WHERE o.status = :status
        """,
    countQuery = """
        SELECT COUNT(o)
        FROM PurchaseOrder o
        WHERE o.status = :status
        """
)
Page<OrderListRow> findOrderRows(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

`Pageable` supplies limits and sorting; callers should sort by mapped properties with a unique tie-breaker. With complex JPQL constructor expressions, verify how Spring Data applies dynamic sorting on the actual query, especially with aliases or computed sorts.

### 17.4. When Should You Declare countQuery Explicitly?

Consider an explicit `countQuery` whenever the content query has:

- Collection `JOIN`s.
- `DISTINCT`.
- `GROUP BY`/`HAVING`.
- Complex DTO constructor projections.
- `JOIN FETCH` or `@EntityGraph`.
- Complex subqueries.
- Native SQL.
- Permission/tenant/soft-delete predicates that are tricky to derive automatically.

Spring Data can derive counts for many queries, yet you should not treat that as an automatic guarantee for complex JPQL.

---

## 18. Spring Data JPA with EXISTS and Matching countQuery

Query filtering `Orders` with at least one SKU `A` `Line`:

```java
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
Page<PurchaseOrder> findByLineSku(
    @Param("prefix") String prefix,
    Pageable pageable
);
```

Call:

```java
Pageable pageable = PageRequest.of(
    0, 20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<PurchaseOrder> page =
    repository.findByLineSku("A-%", pageable);
```

With the sample data, total `Orders` matching the prefix is **2**, not 4 `Lines`.

### 18.1. Comparing with JOIN DISTINCT

If the content query is:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

the corresponding count query is:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
```

Do not use `COUNT(o)` with a to-many `JOIN` when an `Order` can have multiple matching `Lines`.

### 18.2. COUNT DISTINCT Root Differs from COUNT DISTINCT Child

`COUNT(DISTINCT l.id)` counts distinct `Lines`. If the API `Page` is `Orders`, that is still the wrong unit. Replace `l.id` with `o.id` or use `EXISTS` to count roots.

---

## 19. Page vs Slice: Not Every UI Needs a Count

In Spring Data:

- `Page<T>` provides total element count and total page count.
- `Slice<T>` focuses on a slice of results and whether a next slice exists, usually **requiring no full count query**.
- `List<T>` with `Pageable` retrieves only content, with no total metadata.

### 19.1. When to Use Page

The UI needs:

```text
Page 3 / 125
Total 2,489 orders
```

Here counting delivers real value, even with extra cost.

### 19.2. When to Use Slice

A "Load more" UI only needs to know:

```text
Received 20 Orders.
Are there more?
```

A common strategy is querying **`pageSize + 1`** elements:

```java
List<OrderListRow> fetched = query
    .setFirstResult(offset)
    .setMaxResults(pageSize + 1)
    .getResultList();

boolean hasNext = fetched.size() > pageSize;

List<OrderListRow> content = hasNext
    ? fetched.subList(0, pageSize)
    : fetched;
```

This commonly determines `hasNext` without `COUNT(*)`, yet is only valid when the query returns **exactly one row per logical element**. If a to-many `JOIN` duplicates roots, fetching `size+1` SQL rows can still give a wrong conclusion.

### 19.3. Spring Slice Example

```java
Slice<PurchaseOrder> findByStatus(
    OrderStatus status,
    Pageable pageable
);
```

Spring Data executes an appropriate strategy to determine `hasNext`. Do not expect `Slice` to expose `getTotalElements()` or `getTotalPages()` like `Page`.

### 19.4. Why Not Always Run COUNT?

A count query over a large table with complex filters and joins can be very resource-intensive, especially when users do not need an exact total. **Do not do extra work just because a framework API makes it convenient**; choose the matching contract.

---

## 20. Applications Must Paginate with Deterministic ORDER BY

Content query:

```jpql
SELECT o
FROM PurchaseOrder o
ORDER BY o.createdAt DESC
```

if multiple `Orders` share `createdAt`, their relative order is not fully determined. This can cause duplicates/omissions when switching pages or when execution plans change.

Add a unique tie-breaker:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

### 20.1. Does the Count Query Need This ORDER BY?

**No.** Count returns a single number and needs no ordering.

Separating the two queries lets:

- Content keep `ORDER BY createdAt DESC, id DESC`.
- Count drop `ORDER BY` completely.

### 20.2. Unique Sort Keys Do Not Create Snapshots Between Requests

If a new `Order` is inserted at the top of the list between fetching page 0 and page 1, offsets can shift, causing an `Order` to appear on both pages. This is a risk of offset pagination over mutating data, **distinct from a wrong count query**.

To reduce drift on continuously mutating feeds, consider keyset/seek pagination or a snapshot policy depending on requirements.

### 20.3. Count Must Match the Filter, Not the Cursor

With offset `Page`, total count covers the entire filtered set. With keyset cursor APIs, many designs omit `totalElements`; if you still return a total, define clearly whether count represents the full filtered set or only items remaining after the cursor. Never conflate the two concepts.

---

## 21. COUNT Queries with GROUP BY and HAVING

This is trickier because the content query no longer returns individual root entities, but **groups**.

Example:

> List customers along with their order count, keeping only customers with at least 2 `Orders`.

Content query:

```jpql
SELECT
    c.id,
    c.displayName,
    COUNT(o)
FROM Customer c
LEFT JOIN PurchaseOrder o ON o.customer = c
GROUP BY c.id, c.displayName
HAVING COUNT(o) >= :minimumOrders
ORDER BY COUNT(o) DESC, c.id ASC
```

Each row here represents **one `Customer` group**, not one `Order`.

### 21.1. Do Not Use Simple COUNT(o) to Count Groups

Wrong:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
```

This counts total `Orders`, not `Customers` meeting the threshold.

Wrong for group count:

```jpql
SELECT COUNT(c)
FROM Customer c
```

This counts all `Customers`, including those failing `minimumOrders`.

### 21.2. A Portable Way: Correlated Subquery in WHERE

Given the mapping from `Order` to `Customer` above:

```jpql
SELECT COUNT(c)
FROM Customer c
WHERE (
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.customer = c
) >= :minimumOrders
```

This counts `Customers` satisfying "at least `minimumOrders` `Orders`," matching the groups returned by the content query.

**Note:** JPQL subqueries in `WHERE` and `HAVING` are valid tools; do not assume subqueries in `FROM` work under standard JPQL.

### 21.3. Count May Still Be Expensive

Correlated aggregates per `Customer` can generate heavy execution plans on some DBMSs. The optimizer may rewrite them, yet performance must be measured. For complex reports, a native SQL query counting groups via a derived table or a reporting view may be preferable, accepting DBMS coupling.

### 21.4. When Content Has Multiple GROUP BY Keys

For example, grouping by `(customer, year)` or `(orderStatus, month)`. Now one `Customer` can yield multiple groups. Count must count **the groups**, not merely `COUNT DISTINCT Customer`.

Options:

- Use native SQL with a subquery/CTE to count rows of the grouped result.
- Design a summary table / report view.
- Write a dedicated query describing exact group qualification.
- Fetch all group keys to count in memory only when the dataset is small and the cost is accepted.

Never call `getResultList().size()` over an entire large report just to fake a count when the database can do it efficiently.

---

## 22. HAVING in Content, Different WHERE in Count

`WHERE` filters rows before grouping. `HAVING` filters groups after aggregation.

Example:

```jpql
SELECT c.id, COUNT(o)
FROM Customer c
LEFT JOIN PurchaseOrder o ON o.customer = c
WHERE c.active = true
GROUP BY c.id
HAVING COUNT(o) >= 2
```

(`c.active` is a hypothetical attribute in an extended model; the minimal entity earlier did not declare this field.)

The matching count must:

1. Consider only active `Customers`.
2. Count only `Customers` having at least two `Orders` under the same conditions.

```jpql
SELECT COUNT(c)
FROM Customer c
WHERE c.active = true
  AND (
      SELECT COUNT(o)
      FROM PurchaseOrder o
      WHERE o.customer = c
  ) >= 2
```

If content groups by both `Customer` and another attribute, redesign the formula. This is not an automatic recipe for every `GROUP BY`, but illustrates **translating group conditions into conditions identifying eligible roots/groups**.

---

## 23. DISTINCT in Content: Count Must Preserve Unique Meaning

A content query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity >= :minQuantity
```

returns unique `Orders`. Valid count:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity >= :minQuantity
```

Yet if the content projection is:

```jpql
SELECT DISTINCT o.id, l.sku
FROM PurchaseOrder o
JOIN o.lines l
```

then each `(orderId, sku)` tuple is an element. `COUNT(DISTINCT o.id)` will **not count the tuples**.

### 23.1. DISTINCT Applies Across the Full Projection

SQL `DISTINCT` operates over all expressions in `SELECT`. For a DTO with `o.id` and `l.sku`, the same `Order` with two distinct SKUs still produces two rows.

### 23.2. Multi-Column DISTINCT Can Be Hard to Express in JPQL Count

Some DBMSs support `COUNT(DISTINCT (a, b))` or specialized syntax; not every variant is portable across JPQL. If an API paginates multi-column combinations, design the count query using grouping/derived tables or an appropriate vendor-specific solution.

### 23.3. Do Not Select Root Entities for Content If You Actually Want Tuples

Define clear DTOs and logical keys. Count must match the DTO grain, not default to the root entity.

---

## 24. COUNT on Multi-Collection JOINs: Risk of Row Multiplication

Suppose an `Order` has two collections:

```text
Order#1001:
  3 Lines
  2 Payments
```

A query joining both:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
JOIN o.payments p
```

can produce 3 × 2 = 6 rows for the same `Order`.

When content only wants each `Order` once:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
JOIN o.payments p
```

can count unique roots, yet the database still has to execute joins to evaluate filters.

### 24.1. EXISTS for Multiple Independent Conditions

If business rules require:

> The `Order` must have **at least one `Line` A** and **at least one successful `Payment`**.

You can use two `EXISTS` clauses:

```jpql
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :prefix
)
AND EXISTS (
    SELECT p.id
    FROM Payment p
    WHERE p.order = o
      AND p.status = :successful
)
```

This example uses an **extended model with a `Payment` entity**. When two conditions apply independently to two collections, two `EXISTS` clauses express "at least one in each collection" and avoid multiplying rows just to filter roots.

### 24.2. DISTINCT Does Not Fix Every Aggregate

If content also wants `SUM(p.amount)`, joining `Lines` and `Payments` can repeat every payment multiple times. `COUNT(DISTINCT o.id)` fixes only **root counts**, not over-summed amounts in content.

Control the data grain of each aggregate: separate aggregates, separate queries, CTEs/native SQL, or intentional DTO composition.

---

## 25. LEFT JOIN and Filter Predicates: Count Very Easily Diverges from Content

A common query:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN o.lines l
WHERE l.sku LIKE :prefix
```

Despite the `LEFT JOIN`, the `WHERE` predicate on `l.sku` eliminates rows where `l` is `NULL`. Thus `Orders` without matching `Lines` do not appear.

If the count query drops the `JOIN`:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
```

it counts `Orders` failing the prefix too, breaking semantics.

### 25.1. Use EXISTS When Only Orders with Matching Lines Are Needed

Content:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :prefix
)
```

Count uses the same `EXISTS`.

### 25.2. If You Want to Keep Orders Without Children

You can use `LEFT JOIN` with the condition in `ON` depending on the use case:

```jpql
SELECT o, l
FROM PurchaseOrder o
LEFT JOIN o.lines l ON l.sku LIKE :prefix
```

However, this returns **`(Order, Line)` pairs** and can yield multiple rows per `Order`. Do not use this as default root pagination when an `Order` can match multiple `Lines`.

### 25.3. Nulls and Optional Associations

When rewriting count from content, never arbitrarily switch `LEFT JOIN` to `JOIN` or drop an optional join without verifying whether it drops roots. The logical set of elements in both queries must stay aligned.

---

## 26. Count Queries with Optional Search Conditions

An API may accept:

```text
status: PAID or null (no filter)
customerNamePrefix: String or null
createdFrom: LocalDateTime or null
skuPrefix: String or null
```

One JPQL pattern is:

```jpql
WHERE (:status IS NULL OR o.status = :status)
  AND (:createdFrom IS NULL OR o.createdAt >= :createdFrom)
```

Yet with many parameters, the "null parameter or predicate" pattern can hinder query optimization. When optional conditions grow alongside `JOIN`/`EXISTS`, building dynamic predicates cleanly via Criteria API, `Specification`, or a query builder is usually preferable.

### 26.1. Do Not Just Copy-Paste Long WHERE Strings and Edit Manually

If content and count queries each maintain separate long `WHERE` strings, a requirement change often updates one and misses the other.

Centralize business predicates in a builder function and apply the same logic to both root contexts.

### 26.2. Do Not Share Predicate Objects Across Two CriteriaQuery Roots

In the Criteria API, `Predicate`s are tied to a specific query's `Root`/`Join`. Never build predicates from the data query and attach those same objects to the count query's root.

Reuse the **predicate-building logic**, creating fresh predicates per query's root.

---

## 27. Criteria API: Building Content and Count with Shared Filter Logic

Suppose we filter `Orders` by `status` and creation timestamp.

Helper taking the appropriate `Root` and `CriteriaBuilder`:

```java
private static Predicate[] predicates(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        OrderStatus status,
        LocalDateTime fromTime) {

    List<Predicate> filters = new ArrayList<>();

    if (status != null) {
        filters.add(
            cb.equal(root.get("status"), status));
    }

    if (fromTime != null) {
        filters.add(
            cb.greaterThanOrEqualTo(
                root.get("createdAt"), fromTime));
    }

    return filters.toArray(Predicate[]::new);
}
```

Imports:

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;
import jakarta.persistence.criteria.Predicate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
```

### 27.1. Content Query

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);

dataQuery
    .select(dataRoot)
    .where(predicates(
        cb, dataRoot, status, fromTime))
    .orderBy(
        cb.desc(dataRoot.get("createdAt")),
        cb.desc(dataRoot.get("id"))
    );

List<PurchaseOrder> content =
    em.createQuery(dataQuery)
        .setFirstResult(offset)
        .setMaxResults(pageSize)
        .getResultList();
```

### 27.2. Count Query

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery
    .select(cb.count(countRoot))
    .where(predicates(
        cb, countRoot, status, fromTime));

Long total = em.createQuery(countQuery)
    .getSingleResult();
```

### 27.3. Why Is This Clean?

- Shared business filter logic.
- Two separate Criteria roots constructed independently.
- Count has no `ORDER BY`.
- If content adds a display-only association fetch, count does not inherit it.
- Easily extensible with `cb.exists(subquery)` for child filters.

### 27.4. Watch Out When the Helper Adds JOINs

If the helper creates a to-many `JOIN` for filtering, count may still need `cb.countDistinct(countRoot.get("id"))` or should be rewritten with `EXISTS`. Reusing predicates alone does not make count automatically accurate.

---

## 28. Spring Data Specifications and Count

Spring Data JPA `Specification<T>` helps reuse query predicates. However, a specification that both builds predicates and **calls `root.fetch(...)`** or mutates `query.orderBy(...)` can break when the framework invokes it for count.

Mental model:

```text
Specification for filtering:
   status == PAID
   createdAt >= fromTime
   tenantId == currentTenant
   EXISTS Line SKU prefix

Content query:
   uses filter + sort + fetch plan/DTO

Count query:
   uses filter + count root
   omits display-only fetch associations
```

### 28.1. Do Not Put Unchecked Fetch Joins in Shared Specifications

An anti-pattern:

```java
return (root, query, cb) -> {
    root.fetch("lines", JoinType.LEFT);
    return cb.equal(root.get("status"), status);
};
```

When the specification is used to build the count query, `fetch` can render the count query invalid. Some code checks `query.getResultType()` and skips `fetch` when it is `Long`; this couples tightly to implementation/lifecycle and becomes brittle to maintain.

It is cleaner to separate **filter specifications** from **data query fetch plans**, using entity graphs, projections, or custom queries when needed.

### 28.2. Separate Count Specification

Some Spring Data JPA versions provide APIs allowing a different count specification from the content specification. If used, both specifications must remain equivalent on **filters**, even if they differ in fetches/joins used for projection.

API names and overloads vary across Spring Data versions; consult your project's version documentation before adopting them.

---

## 29. Native SQL: Content and Count Must Have Clear Contracts

In Spring Data JPA, native queries can declare a separate `countQuery`.

```java
@Query(
    value = """
        SELECT o.id, o.order_number, o.created_at
        FROM purchase_orders o
        WHERE o.order_status = :status
        ORDER BY o.created_at DESC, o.id DESC
        """,
    countQuery = """
        SELECT COUNT(*)
        FROM purchase_orders o
        WHERE o.order_status = :status
        """,
    nativeQuery = true
)
Page<OrderNativeView> findNativePage(
    @Param("status") String status,
    Pageable pageable
);
```

`OrderNativeView` here is a placeholder interface projection with matching getters/aliases; the snippet illustrates native `value`/`countQuery` structure, not a complete repository with defined projections.

### 29.1. Native SQL Can Help with Grouped Counts

If the content query is a grouped report:

```sql
SELECT
    o.customer_id,
    EXTRACT(YEAR FROM o.created_at) AS year_bucket,
    COUNT(*) AS order_count
FROM purchase_orders o
GROUP BY o.customer_id, EXTRACT(YEAR FROM o.created_at)
HAVING COUNT(*) >= 2
ORDER BY year_bucket DESC, o.customer_id ASC
LIMIT ? OFFSET ?;
```

A derived-table count query:

```sql
SELECT COUNT(*)
FROM (
    SELECT
        o.customer_id,
        EXTRACT(YEAR FROM o.created_at)
    FROM purchase_orders o
    GROUP BY o.customer_id, EXTRACT(YEAR FROM o.created_at)
    HAVING COUNT(*) >= 2
) grouped_rows;
```

counts **the number of groups**, not `Orders`.

However, year extraction syntax, derived tables, and pagination differ across DBMSs, so this is illustrative SQL, not portable JPQL. For large reports, consider reporting views or materialized aggregations suited to your platform.

### 29.2. Never Concatenate Raw Input into SQL

Whether using JPQL or native queries, bind parameters. Never construct `WHERE status = '...userInput...'` via string concatenation.

---

## 30. Why Can a Count Query Be Slower Than a Content Query?

Many assume `COUNT(*)` is always lightweight. In practice:

- The content query with `LIMIT 20` can stop early after finding 20 matching items via an index.
- The count query must determine **the exact total matching the filter**, potentially examining huge numbers of rows.
- With `COUNT(DISTINCT)`, the database must deduplicate keys.
- With complex `EXISTS`/subqueries, the optimizer may traverse multiple indexes/tables.
- With text search conditions lacking effective index support, count can cost nearly a full scan of the data range.
- With complex permission/tenant predicates, count must evaluate extra conditions.
- Under transaction isolation or concurrent writes, the database may incur MVCC/locking overhead depending on engine.

### 30.1. An Observed Example

```text
CONTENT:
  ORDER BY created_at DESC
  LIMIT 20
  -> can use index and stop early after 20 roots

COUNT:
  WHERE status='PAID'
  -> must know total count of all PAID Orders
  -> may scan many index entries/rows
```

This is an optimization possibility, not a fixed rule across all DBMSs.

### 30.2. Count Can Become the API Bottleneck

An endpoint returning 20 small DTOs might take 50 ms for content yet 900 ms for count. Total API latency becomes dominated by count, even when the user only asked for page one.

### 30.3. Do Not Blindly Optimize by Dropping Filters

A faster count that drops `status`, `tenantId`, or a business condition is **wrong**. Valid optimizations must preserve semantics or explicitly revise the API contract.

---

## 31. Optimizing Count Queries Based on Actual Needs

### 31.1. Drop Display-Only Projection JOINs

If the data query joins `Customer` solely to display the name and the relation is mandatory, count may need only the `Order` root and business filters.

### 31.2. Replace To-Many JOIN with EXISTS

If the query only checks whether a root has matching children, `EXISTS` avoids duplicate joined rows and removes the need for `COUNT DISTINCT`.

### 31.3. Omit ORDER BY from Count

Order does not affect totals.

### 31.4. Use Appropriate Indexes

Example:

```sql
CREATE INDEX idx_orders_status_created_id
ON purchase_orders(order_status, created_at, id);

CREATE INDEX idx_lines_order_sku
ON order_lines(order_id, sku);
```

Indexes can assist filtering, sorting, or `EXISTS`, though effectiveness depends on column order, distribution, `LIKE` patterns, DBMS optimizer, and workload. With `LIKE '%text%'`, B-tree indexes generally cannot help the way prefix searches do.

### 31.5. Inspect Query Plans

Measure on the real DB using `EXPLAIN`/execution plans, checking:

- Scan types.
- Rows read vs rows returned.
- Sorts/hashes/temp space.
- Join order.
- Cardinality estimates.
- Database and network time.
- Cache hit rate.
- Query count per request.

### 31.6. Omit Total Count When the UI Does Not Use It

If the UI only needs "Load more," consider `Slice` or cursors. Do not return `totalElements` as a fake 0; define a separate response schema without a total field when not computed.

---

## 32. Can "Approximate Counts" Replace Exact Counts?

Some databases expose estimated row counts from statistics or metadata. However, those estimates usually **fail to reflect exact filter, `JOIN`, tenant, and permission predicates**.

If an application uses approximations:

- State explicitly that it is an estimate.
- Do not populate `Page.totalElements` as if exact unless the contract explicitly permits it.
- Do not use estimates for business logic, billing, or access checks.
- Define TTL/caching policies and update mechanisms.

When exact totals are required, run a properly filtered count in an appropriate snapshot. When only "roughly 1 million records" is needed, design a distinct API contract for estimated counts.

### 32.1. Cached Counts

For slowly changing datasets or dashboards not needing real-time counts, you can cache counts per common filter. Ensure cache keys include tenant/role/status/date filters; define invalidation and stale-data tolerance.

### 32.2. Never Cache a System-Wide Count and Reuse It Across Filters

A single total across all `Orders` cannot serve as `totalElements` for queries filtered by `Customer` or tenant. That violates semantics.

---

## 33. Two Queries Do Not Automatically Guarantee a Consistent Snapshot

Suppose count runs at T1:

```text
COUNT(PAID Orders) = 100
```

Between T1 and T2, another transaction commits a new `PAID` `Order`.

Content query runs at T2:

```text
SELECT PAID Orders ORDER BY ... LIMIT 20
```

It may see the new `Order`. Now `content` and `totalElements` reflect two different points in time.

### 33.1. When Is This Acceptable?

For ordinary search lists, minor drift between total and content is usually acceptable. UIs naturally handle continuously changing data, especially as users click to the next page seconds later.

### 33.2. When Is Strong Consistency Required?

Examples:

- Exporting point-in-time audit reports.
- Batch processing an exact object set.
- Generating business reconciliation snapshots.
- Workflows requiring count and content over the exact same record set.

Here, use transaction isolation with suitable snapshots, snapshot markers, report jobs, or persist a list of IDs at a point in time.

### 33.3. @Transactional(readOnly=true) Does Not Mean Fixed Snapshot

Spring `@Transactional(readOnly = true)` provides a transaction boundary and read-only hint, yet **does not automatically set isolation to snapshot/serializable**. On databases defaulting to `READ COMMITTED`, two statements inside the same transaction can still see different committed changes depending on the DBMS.

To guarantee snapshots, understand your database's specific isolation levels and MVCC/locking behavior.

### 33.4. Count and Content Should Not Drive Critical Mutations

`totalElements=10` does not mean exactly 10 rows remain when a write transaction starts. For business logic needing atomicity, rely on constraints, locks, transactions, and checks at write time rather than metadata from a read page.

---

## 34. Offset Pagination and Duplicate Records Across Requests

Even when both count and content are written accurately, offset pagination over mutating data carries risks.

Suppose:

```text
At T1:
Orders: [105, 104, 103, 102, 101]
Page 0 size 2: [105, 104]
```

A new Order #106 is inserted at the top before the client loads page 1.

```text
At T2:
Orders: [106, 105, 104, 103, 102, 101]
Page 1 OFFSET 2: [104, 103]
```

Order #104 repeats across both pages. This is **not a count query bug**. It is an inherent consequence of position-based pagination over a mutating set.

### 34.1. Keyset/Seek Pagination

With order:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

you can fetch the next page after cursor `(lastCreatedAt, lastId)`:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
  AND (
      o.createdAt < :lastCreatedAt
      OR (
          o.createdAt = :lastCreatedAt
          AND o.id < :lastId
      )
  )
ORDER BY o.createdAt DESC, o.id DESC
```

Use `setMaxResults(pageSize + 1)` to determine `hasNext` without running a count.

### 34.2. Keyset Does Not Solve All Concurrency Issues

If sort keys mutate, a record can still shift between fetches. Cursors also require policies for `NULL` sort keys, mixed `ASC`/`DESC` directions, and filter changes. When immutable snapshots are required, use a dedicated snapshot mechanism.

### 34.3. Count and Keyset Do Not Have to Go Together

Many cursor-based APIs return:

```text
items
nextCursor
hasNext
```

without `totalElements`. This is a deliberate choice to avoid expensive counts, not a missing feature.

---

## 35. Reading totalElements from Page Does Not Mean Count Always Ran

Some Spring Data JPA optimizations can infer the total in certain cases from the received content size, or skip count when sufficient evidence exists. This policy depends on framework version and query results.

### 35.1. Do Not Assert SQL Statement Count Equals Exactly Two

A test:

```java
assertEquals(2, sqlStatementsCount);
```

claiming "Spring Data `Page` always executes one `SELECT` and one `COUNT`" can be overly brittle. If the ORM loads `EAGER` associations, fires lazy `SELECT`s, or the framework skips count as an optimization, statement counts vary.

Check core invariants instead:

- `content` holds the right items.
- `totalElements` matches the right data grain.
- `totalPages` is accurate.
- No uncontrolled collection fetch pagination occurs.
- Count SQL contains no display-only `JOIN`/fetch clauses.

### 35.2. Total-Inference Optimizations Are Dangerous When Results Are Deduplicated After Pagination

If a content query joins to-many and the provider/Java deduplicates after SQL `LIMIT`, a page can return fewer than `pageSize` items **even when it is not the last page**. Inferring total just because content is short would be wrong. Therefore, ensure the content query has accurate cardinality before relying on any count-skipping heuristic.

---

## 36. Designing a Shared Filter Model

One way to prevent filter drift between count and content is encapsulating business criteria in a dedicated object.

```java
public record OrderSearch(
    OrderStatus status,
    Long customerId,
    LocalDateTime createdFrom,
    String skuPrefix
) {}
```

Then build a helper generating predicates from `OrderSearch`:

```text
OrderSearch
    |
    +-- build predicates for data root
    |
    +-- build predicates for count root
```

Design properties:

1. Same input filter object.
2. Each query gets its own `Root`/`Join`.
3. Mandatory conditions like tenant/soft-delete are never dropped.
4. Data query adds its own sort and projection.
5. Count query uses `COUNT` and omits sort/fetch.
6. Test datasets verify both query builders produce identical root qualification.

### 36.1. Avoid Repeated String Concatenation

Manually concatenating JPQL strings in multiple places easily drifts out of sync. For long queries, consider Criteria, `Specification`, QueryDSL, or a project-standard repository abstraction.

### 36.2. Do Not Turn a Predicate Object into Shared State Across Queries

Criteria API predicates reference a concrete `Root`/`Join`. When building a count query with a different `Root`, construct fresh predicates from the shared logic; never attach a predicate object from an earlier query across contexts.

### 36.3. Test Both Data and Count Queries

Testing the filter builder once is insufficient if content and count follow separate code paths. Create datasets covering edge cases and verify in tests that count's total matches the unique root set of an unpaginated content query.

---

## 37. Common Pitfalls When Separating Queries

| Symptom | Cause | Fix |
|---|---|---|
| `totalElements` exceeds actual `Orders` | To-many `JOIN` multiplies rows | `COUNT DISTINCT` root or `EXISTS` |
| `totalElements` is smaller than matching `Orders` | Count omits `JOIN`/optional condition | Keep equivalent root qualification |
| Count disagrees with content under `LEFT JOIN` | `WHERE`/`ON` changes semantics | Analyze null-extended rows |
| Spring throws error on count query with fetch | Copied `JOIN FETCH` into `COUNT` | Drop `FETCH`; keep regular `JOIN` only for filtering |
| Count query is unexpectedly slow | Unneeded `JOIN`/sort/distinct or large scan | `EXPLAIN`, rewrite predicates, index |
| Page has fewer items yet more data exists | Paginated SQL `JOIN` rows then deduplicated | Page root IDs / `EXISTS` / proper `DISTINCT` root |
| `Pageable` on collection fetch runs slowly | In-memory pagination or huge SQL rows | Two-step IDs then fetch |
| Data and count differ on status/date filter | Out-of-sync copy-pasted `WHERE` | Reuse filter model/builder |
| Total count omits tenant filter | Authorization logic bug | Apply mandatory filters to both |
| DTO constructor mismatch | Wrong projection types | Match constructor types |
| `COUNT` returns `Long` yet code casts `Integer` | Misunderstood result type | Use `Long` |
| Grouped report count is wrong | Counted source rows instead of groups | Count groups with equivalent query |
| Duplicates across pages despite no `JOIN` | Offset drift from concurrent inserts | Keyset/snapshot policy |
| Count and content differ instantaneously | Two SQL queries observed different snapshots | Appropriate transaction/isolation |
| `COUNT` runs even though UI only needs "Load more" | Wrongly chose `Page` | Use `Slice`/cursor |
| Dropping to-one `JOIN` from count breaks accuracy | Content filtered/dropped roots via that `JOIN` | Prove equivalence before dropping |
| `IN :ids` returns random order | No corresponding `ORDER BY` | Map by ID and restore order |
| `COUNT DISTINCT` does not fix wrong `SUM` | Joining multiple collections inflates aggregates | Separate aggregates per data grain |
| Cached count returns wrong tenant's data | Cache key lacks filter/tenant | Design cache keys and invalidation |
| Deep pages are slow | Large offset skips many rows | Keyset/matching index |

---

## 38. Lab A — Two Basic Queries

1. Seed five `Orders` matching the sample data.
2. Filter `status=PAID`.
3. Write content query with page size 2, sorted by `createdAt DESC, id DESC`.
4. Write count query using only `COUNT(o)`.
5. Run page 0; observe Orders 1004 and 1003.
6. Run page 1; observe Order 1001.
7. Verify `totalElements=3` and `totalPages=2`.
8. Remove `ORDER BY` from count query and explain why.
9. Do not apply `setMaxResults(2)` to count.
10. Switch status to `CANCELLED`; verify `total=1`.

## 39. Lab B — DTOs and Dropping JOIN from Count

1. Create `OrderListRow` with `id`, `number`, `createdAt`, `customerName`.
2. Content query joins to-one `Customer` to select `displayName`.
3. Count query runs solely over `PurchaseOrder` with the status filter.
4. Verify total is accurate when every `Order` has a required `Customer`.
5. Simulate an optional `Customer` model in a test project.
6. Use `INNER JOIN` in content and compare with count omitting the `JOIN`.
7. Switch content to `LEFT JOIN` if `Orders` without `Customer` should be retained.
8. Rewrite count to match the new semantics.
9. Explain why "dropping `JOIN` from count" is not always valid.

## 40. Lab C — JOIN DISTINCT and COUNT DISTINCT

1. Seed Order #1001 with two `A` `Lines` and Order #1004 with two `A` `Lines`.
2. Write content query joining `Lines` with prefix `A-%`.
3. Count rows without `DISTINCT`.
4. Add `SELECT DISTINCT o`.
5. Run `COUNT(o)` with the `JOIN`.
6. Run `COUNT(DISTINCT o.id)`.
7. Compare 4 `JOIN` rows against 2 `Orders`.
8. Explain why `COUNT DISTINCT` is correct for a root page.
9. Change content projection to `(o.id, l.sku)` and explain why root count is no longer the tuple count.

## 41. Lab D — EXISTS Instead of JOIN

1. Write query fetching `Orders` with at least one `A` `Line` using `JOIN DISTINCT`.
2. Rewrite query using `EXISTS`.
3. Execute on the same data and compare `Order` ID sets.
4. Write `COUNT(o)` count query using the same `EXISTS`.
5. Add 100 more `A` `Lines` to one `Order`.
6. Confirm count still counts the `Order` once.
7. Record execution plans and rows processed.
8. Do not conclude `EXISTS` is always faster than `JOIN`; analyze indexes and data distribution.
9. Add a `quantity` condition on **the same `Line`** and verify both data and count.

## 42. Lab E — Spring Data @Query countQuery

1. Write a repository method returning `Page<PurchaseOrder>`.
2. Declare `value` JPQL using `EXISTS`.
3. Declare matching `countQuery`.
4. Call with `PageRequest.of(0, 2, Sort...)`.
5. Check `getContent`, `getTotalElements`, and `getTotalPages`.
6. Intentionally omit a filter from `countQuery` in the test project.
7. Observe wrong metadata, then fix it.
8. Try a DTO constructor projection with a simple `countQuery`.
9. Inspect SQL logs and note that statement counts depend on framework/provider.

## 43. Lab F — Page, Slice, and List

1. Build an endpoint returning `Page<OrderListRow>` with `totalElements`.
2. Build a "Load more" endpoint returning `Slice<OrderListRow>`.
3. Compare API response fields.
4. Run across multi-page datasets and check `hasNext`.
5. When implementing `Slice` manually, use `pageSize+1` over a one-row-per-root query.
6. Never infer `hasNext` from SQL rows multiplied by a `JOIN`.
7. Measure `Page` count query cost on a large dataset.
8. Explain when total count is not worth computing.
9. Observe whether the count query is skipped by the framework in optimization scenarios.

## 44. Lab G — Grouped Report

1. Extend `Customer`–`Order` with at least two customers having 3 `Orders`, one with 1 `Order`, and one with 0 `Orders`.
2. Write grouped content query `GROUP BY Customer`, `HAVING COUNT(o) >= 2`.
3. Identify each content row as a `Customer` group.
4. Test `COUNT(o)` on `Order` and observe it is not the group count.
5. Write correlated subquery counting `Customers` meeting the order threshold.
6. Run with matching filters and compare.
7. Extend grouping to `(customer, status)` and explain why `COUNT Customers` is no longer enough.
8. Consider native SQL derived-table count for complex grouped reports.

## 45. Lab H — Content with Collections

1. Seed multiple `Orders`, each having 0 to 10 `Lines`.
2. Run content query with `LEFT JOIN FETCH o.lines` plus pagination.
3. Observe warnings or pagination behavior per provider.
4. Write a proper standalone count query.
5. Demonstrate that fixing count does not automatically fix collection fetch pagination.
6. Implement three steps: count roots, page root IDs, fetch collections by IDs.
7. Restore root order from page IDs.
8. Verify every `Order` has its complete collection.
9. Measure SQL rows and memory compared to paginated `JOIN FETCH`.

## 46. Lab I — Criteria API

1. Create a filter object holding `status`, `fromTime`.
2. Write a helper accepting `CriteriaBuilder`, `Root` and returning predicates.
3. Build content query with `orderBy` and pagination.
4. Build count query with its own `Root` and no `orderBy`.
5. Verify consistency between the two queries.
6. Add a to-many `JOIN` to the filter.
7. Fix count with `countDistinct` or `EXISTS`.
8. Verify the helper never reuses `Predicate` objects across queries.
9. Test with all filters null.
10. Add a mandatory tenant filter to both queries.

## 47. Lab J — Concurrency and Count–Content Drift

1. Open two `EntityManager`s against a test DB.
2. EM A executes count of `PAID` `Orders`.
3. EM B inserts a `PAID` `Order` and commits.
4. EM A executes the content query in a context allowing observation of the new commit.
5. Record the mismatch between `total` and `content`.
6. Experiment with different transaction isolation levels if supported by the DB.
7. Do not treat `@Transactional(readOnly=true)` as a snapshot guarantee.
8. Distinguish snapshot mismatch from `JOIN` multiplication.
9. Propose a "total at query time" contract or snapshot job depending on business needs.

## 48. Lab K — EXPLAIN and Optimizing Count

1. Seed large volumes of `Orders` and `Lines`.
2. Add suitable indexes for `status`, `createdAt`, `order_id`, `sku`.
3. Measure content query with limit 20.
4. Measure count with identical filters.
5. Measure count using `JOIN DISTINCT`.
6. Measure count using `EXISTS`.
7. Compare execution plans, rows scanned, and sort/hash costs.
8. Do not compare only single-run Java execution times.
9. Re-run under skewed data distributions.
10. Decide whether `Slice` should replace `Page` for this UI.

---

## 49. Pre-Deployment Checklist

| Question | What to Confirm |
|---|---|
| Is one content element an entity, DTO tuple, or group? | Define data grain |
| Does `totalElements` count that exact same grain? | Do not confuse root with child |
| Do data and count share all mandatory filters? | Status, tenant, soft-delete, permissions |
| Are there optional filters? | Identical null/date/search logic |
| Is there a to-many `JOIN` in content? | Requires `DISTINCT` or `EXISTS`/root paging |
| Does count have a to-many `JOIN`? | `COUNT DISTINCT` root if needed |
| Can `EXISTS` replace a filter-only `JOIN`? | Reduces duplicate logic |
| Does data join to-one just to display a name? | Count can drop it if eligibility stays identical |
| Could `LEFT JOIN`/`INNER JOIN` drop roots? | Never drop `JOIN`s carelessly |
| Is there a `FETCH JOIN` in count? | No |
| Is there an `ORDER BY` in count? | Remove if unneeded |
| Are `GROUP BY`/`HAVING` used? | Count groups, not source rows |
| Is data sorting deterministic? | Add ID tie-breaker |
| Is collection fetch join combined with `Pageable`? | Consider root IDs first |
| Are only needed DTO fields loaded? | Select only required columns |
| Is page size capped? | Prevent oversized offsets/graphs |
| Can offset overflow? | Compute in `long`, validate |
| Does the UI really need `totalElements`? | `Page` vs `Slice`/cursor |
| Is `COUNT` too expensive? | `EXPLAIN`, indexes, query rewrite |
| Are there concurrent writes? | Snapshot/consistency policy |
| Are cached counts keyed properly? | Avoid cross-tenant leaks |
| Are 0/1/n `Line` cases tested? | Catch duplicate cases |
| Are multiple groups tested? | Verify grouped result counts |
| Have SQL logs and query plans been checked? | Evaluate real execution |
| Have framework/provider versions been verified? | Do not rely on non-portable behavior |

---

## 50. Review Questions

1. Why does a `Page` API usually need both a content query and a count query?
2. Which units can a single page element represent?
3. Why does the SQL row count after a `JOIN` not always equal the number of `Orders`?
4. In what aspects must a content query and a count query stay consistent?
5. Must both queries have the same `SELECT` clause?
6. Why does a count query not need `ORDER BY`?
7. Why should a count query not contain `JOIN FETCH`?
8. Why does a count query not apply `setFirstResult`/`setMaxResults` like content?
9. Which Java type does JPQL `COUNT` usually return?
10. When is `COUNT(o)` on the `Order` root accurate?
11. When does a to-many `JOIN` cause `COUNT(o)` to overcount?
12. How does `COUNT(DISTINCT o.id)` differ in meaning from `COUNT(l)`?
13. Why is `COUNT(DISTINCT o.id)` wrong for a page showing one row per `OrderLine`?
14. How does `EXISTS` help filter roots by children?
15. If an `Order` has 100 matching `Lines`, by how much does `EXISTS` increase the root count?
16. When must `COUNT` retain the `Customer` `JOIN`?
17. Why is omitting a tenant filter from the count query a severe bug?
18. How do DTO projections affect what data is fetched?
19. Why can a display-only to-one `JOIN` be dropped from count in some models?
20. Why must the count query count groups if content uses `GROUP BY`?
21. Why does `COUNT(Customer)` not always count rows grouped by `(Customer, Month)`?
22. When can a correlated count subquery solve grouped counts?
23. What does a native SQL derived-table count solve?
24. When does Spring Data JPA use `countQuery`?
25. How does `Page` differ from `Slice`?
26. Does a `Page` method always execute exactly one `COUNT` SQL query?
27. When is a `pageSize+1` query sufficient for `hasNext`?
28. Why is `pageSize+1` wrong if the query has a root-multiplying to-many `JOIN`?
29. Why does content need an `ORDER BY` with a unique tie-breaker?
30. When can offset pagination repeat an `Order` across requests?
31. Does keyset pagination require `totalElements`?
32. Why can a count query be slower than a `LIMIT 20` content query?
33. Why does an index not automatically guarantee a fast `COUNT`?
34. Why does fixing `COUNT` alone not fix collection fetch join pagination?
35. What steps make up the count + page IDs + fetch graph strategy?
36. Why does `WHERE id IN :ids` not preserve order automatically?
37. Do two `SELECT` statements in the same read-only transaction always see the same snapshot?
38. When is strong consistency between count and content required?
39. Why must the Criteria API still construct separate roots and predicates for count?
40. If a `Specification` calls `root.fetch("lines")`, why can the count query fail?
41. In native queries, which projection must count match?
42. When joining two collections, does `COUNT DISTINCT` automatically fix an inflated `SUM` of money?
43. Which parent/child test cases should be written?
44. In a "Load more" UI, how do you avoid an expensive count?
45. Why can an approximate count never silently replace an exact `totalElements`?

---

## 51. Summary Reference Table

| Need | Content Query | Count Query |
|---|---|---|
| List of `Orders` by status | `SELECT o ... WHERE status ... ORDER BY ...` + pagination | `SELECT COUNT(o) ... WHERE status ...` |
| DTO list with `Customer` name | `SELECT NEW ... JOIN o.customer` | `COUNT(o)` if `Customer` `JOIN` does not change root set |
| Filter `Orders` by `Lines` using `JOIN` | `SELECT DISTINCT o JOIN o.lines ...` | `COUNT(DISTINCT o.id) JOIN ...` |
| Filter `Orders` by `Lines` using `EXISTS` | `SELECT o WHERE EXISTS(...)` | `COUNT(o) WHERE EXISTS(...)` |
| List of `Orders` with full `Lines` | Page IDs then fetch associations | Independent root count |
| Dashboard one row per `Customer` | `GROUP BY Customer` | Count `Customers` meeting group condition |
| Dashboard per `(Customer, Month)` group | `GROUP BY` multiple keys | Count corresponding groups |
| No total needed, only `hasNext` | `LIMIT pageSize+1` at one row/root | Can omit |
| Page with total pages | Select content in deterministic order | Exact count per contract |
| Keyset/cursor feed | Seek after cursor | Usually no count needed |

### Decision Flow

```text
            API NEEDS A LIST
                    |
                    v
        What is the unit of one item?
          /                    \
       ROOT                    DTO/GROUP
        |                         |
        v                         v
    To-many JOIN?          Define data grain
       /    \              and group/tuple count
      /      \
    No       Yes
     |        |
     |        +-- Filter child only?
     |               |
     |            Prefer EXISTS
     |            or DISTINCT root
     |               |
     |               v
     |           Proper root COUNT
     |
     v
  CONTENT QUERY
   - SELECT entity/DTO
   - WHERE business filters
   - Deterministic ORDER BY
   - LIMIT/OFFSET or cursor
        |
        +----------------------+
                               |
                       UI needs total?
                         /      \
                       Yes      No
                       |          |
                       v          v
                  COUNT QUERY     Slice / cursor
                  - same filter   - hasNext
                  - right grain   - no COUNT needed
                  - no ORDER BY
                  - no FETCH
                       |
                       v
                   PAGE RESPONSE
```

**Closing principle:** a page content query must **select, sort, and bound specific elements**; a count query must **compute the number of logical elements matching the same filters**. Therefore, **separate their responsibilities**: never carry `FETCH JOIN`, `ORDER BY`, display projection fields, or pagination from the data query into the count query mechanically; at the same time, never drop predicates that affect element eligibility. With to-many `JOIN`s, use `COUNT DISTINCT` on the root or `EXISTS`; with grouped reports, count groups; and when the UI does not need a total, consider `Slice`/cursors to avoid unnecessary expensive counts. Always test multi-child fixtures and measure SQL on a real database to ensure both **correctness** and **performance** across both queries.
