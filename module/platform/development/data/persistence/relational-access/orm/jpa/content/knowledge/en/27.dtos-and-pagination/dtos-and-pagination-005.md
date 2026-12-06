# Designing Deterministic Ordering with a Unique Tie-Breaker in JPA DTOs and Pagination

In an API returning an order list, most developers know to paginate using `Pageable`, `setFirstResult()`, and `setMaxResults()`. However, **correct pagination is not just setting `LIMIT` and `OFFSET`**: the database must know a **complete, uniquely deterministic order** for every record.

A very familiar example:

```sql
SELECT id, order_code, created_at
FROM purchase_orders
ORDER BY created_at DESC
LIMIT 20 OFFSET 20;
```

This SQL statement *has* an `ORDER BY`, yet **lacks a deterministic order** if multiple orders share the same `created_at`. The database is permitted to return rows tied on the timestamp column in varying orders. When splitting across pages, the same row can reappear or a row can be skipped even when the data has not changed at all.

A clearer design:

```sql
SELECT id, order_code, created_at
FROM purchase_orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 20;
```

Here `id` is the unique primary key of `purchase_orders`, so the pair `(created_at, id)` defines a **total ordering** for every result row.

> **Core principle:** Every paginated query requires a consistent ordering that is ultimately **resolved by a unique tie-breaker**. In many entity queries, `ORDER BY createdAt DESC, id DESC` is a simple and effective pattern. When a result is no longer one row per entity, choose a unique key for **the exact unit of output**.

The topic **"Designing Deterministic Ordering with a Unique Tie-Breaker"** belongs to the **DTOs and Pagination** chapter in the **Data Persistence Relational Access ORM JPA** module. This lesson presents SQL, JPQL, Criteria API, Spring Data JPA, DTO projections, `OFFSET` pagination, keyset/cursor pagination, indexing, `NULL` handling, `DISTINCT`/`JOIN`, concurrency, and real-world testing scenarios.

---

## 1. What Does "Deterministic Ordering" Mean?

In a read query, two concepts are easily confused.

**Deterministic Ordering Within a Static Data State (*deterministic ordering*)**

If rows and sort keys do not change, the same query with a complete `ORDER BY` must arrange rows in a deterministic sequence. A **unique tie-breaker** breaks every tie among primary sort keys.

**Stability When Data Mutates Between Calls (*cross-request consistency*)**

Even a complete `ORDER BY` does not prevent another transaction from `INSERT`ing, `DELETE`ing, or `UPDATE`ing rows between page 1 and page 2. The result set has changed, so `OFFSET` can shift record positions. Keyset pagination mitigates certain issues, yet does not automatically provide a snapshot across HTTP requests.

Therefore:

- `ORDER BY created_at DESC`: usually **insufficient** to determine order.
- `ORDER BY created_at DESC, id DESC`: determines order when `id` is unique.
- Complete `ORDER BY` with `OFFSET`: accurate on a static data state, yet still prone to page shifting under concurrent writes.
- Complete `ORDER BY` with keyset/cursor: usually better for lists where new data arrives continuously, though sort key mutations and isolation still matter.

**A unique tie-breaker is essential for deterministic sorting, not a transactional lock guaranteeing snapshots.**

## 2. Real-World Problem: Multiple Records Sharing the Same Timestamp

Suppose the orders are:

| ID | Order Code | created_at |
|---:|---|---|
| 105 | O-105 | 2026-04-10 09:00:00 |
| 104 | O-104 | 2026-04-10 09:00:00 |
| 103 | O-103 | 2026-04-10 09:00:00 |
| 102 | O-102 | 2026-04-10 09:00:00 |
| 101 | O-101 | 2026-04-09 17:00:00 |
| 100 | O-100 | 2026-04-09 16:00:00 |

If you only write:

```sql
ORDER BY created_at DESC
```

IDs 105, 104, 103, and 102 are **tied on the sort criterion**. The database is allowed to order them arbitrarily within the `2026-04-10 09:00:00` group.

For instance, one execution may produce:

```text
105, 103, 104, 102, 101, 100
```

another execution:

```text
102, 105, 104, 103, 101, 100
```

If each page holds 2 records:

- Page 1 request under the first order: `[105, 103]`.
- Page 2 request under the second order, `OFFSET 2`: `[104, 103]`.

**ID 103 is duplicated**, while ID 102 risks never appearing as the client continues paging under different scenarios.

This is an **`ORDER BY` semantics bug**, independent of whether you use Hibernate, Spring Data, or JDBC.

### Adding ID as a Tie-Breaker

```sql
ORDER BY created_at DESC, id DESC
```

produces:

```text
105, 104, 103, 102, 101, 100
```

On an unchanging dataset:

- Page 1: `[105, 104]`.
- Page 2: `[103, 102]`.
- Page 3: `[101, 100]`.

All rows sharing `created_at` are ordered by `id`, so no two distinct rows share the same sort key tuple.

## 3. Primary Sort Keys and Unique Tie-Breaker

A sort plan typically takes the form:

```text
[Business Criterion] + [Secondary Criterion] + [Final Unique Key]
```

Example:

```sql
ORDER BY priority DESC, created_at ASC, id ASC;
```

Meaning:

1. Highest priority first.
2. Within the same priority, earliest created order first.
3. If both `priority` and `created_at` match, smaller ID first.

**The unique tie-breaker** does not have to be displayed to users. It can be an internal ID included solely in `ORDER BY` or the cursor to guarantee ordering.

### A Simple Mathematical Rule

If rows have keys:

```text
K(row) = (priority, createdAt, id)
```

and `id` is unique across the entire paginated result set, then no two distinct rows can have **the exact same tuple `K`**.

If the final column is not unique, e.g. `customer_id`, two orders for the same customer can still share both `createdAt` and `customer_id`. Thus:

```sql
ORDER BY created_at DESC, customer_id DESC
```

**does not guarantee total order** among orders belonging to the same customer.

## 4. Why Doesn't the Database Sort by PRIMARY KEY by Default?

A table having a primary key `id` does not mean:

```sql
SELECT *
FROM purchase_orders;
```

will always return rows ordered by ID.

Similarly, the query:

```sql
SELECT *
FROM purchase_orders
WHERE status = 'PAID'
ORDER BY created_at DESC;
```

does not automatically append `id` to the sort criteria just because `id` is the primary key.

Some databases have index structures or physical storage layouts that make results **appear** sorted by ID during small tests. However:

- The query planner can switch plans.
- Parallel execution can reorder tied rows.
- Indexes can change after a migration.
- Statistics, vacuum, reindex, or page splits can alter behavior.
- Different `OFFSET`/`LIMIT` values can trigger different plans.

**Do not rely on "I observed the DB always returns it right" as a sorting contract.** Only an explicit `ORDER BY` defines ordering.

## 5. Sample Entity: PurchaseOrder

To illustrate JPA, we use the entity:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public OrderStatus getStatus() { return status; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
```

Enum:

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

Customer:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Customer() {}

    public String getDisplayName() { return displayName; }
}
```

Abbreviated DDL:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(60) NOT NULL,
    order_code VARCHAR(60) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(19,2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    customer_id BIGINT NOT NULL REFERENCES customers(id)
);
```

In this lesson, `PurchaseOrder.id` is **globally unique** as the table's primary key. If a system uses a composite primary key `(tenant_id, local_id)`, adjust the tie-breaker to match the composite key or ensure queries always filter to a single tenant.

## 6. How Does OFFSET Pagination Work?

In PostgreSQL/MySQL SQL:

```sql
SELECT id, order_code, created_at
FROM purchase_orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
```

This means skipping the first 40 rows **after sorting**, then taking at most 20 rows.

In JPA, the portable pagination approach is:

```java
TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.tenantId = :tenantId
    order by o.createdAt desc, o.id desc
    """,
    PurchaseOrder.class
);

List<PurchaseOrder> page = query
    .setParameter("tenantId", tenantId)
    .setFirstResult(40)
    .setMaxResults(20)
    .getResultList();
```

`setFirstResult(40)` represents `OFFSET`; `setMaxResults(20)` represents page size. The provider emits SQL syntax matching the dialect.

Important point: **JPA does not automatically append a unique tie-breaker** when those two methods are called. The query author is responsible for providing a complete `ORDER BY`.

### OFFSET Formula

With 0-based page numbering:

```text
offset = pageIndex × pageSize
```

Example:

| pageIndex | pageSize | offset |
|---:|---:|---:|
| 0 | 20 | 0 |
| 1 | 20 | 20 |
| 2 | 20 | 40 |
| 3 | 50 | 150 |

Validate `pageIndex >= 0`, `pageSize > 0`, and cap `pageSize`. When an API accepts large integers, computing `offset` can overflow; `Math.multiplyExact(pageIndex, pageSize)` catches overflow in Java when both are `int`, though it does not solve the performance cost of very large `OFFSET`s.

## 7. Deterministic Ordering Is Not Just Having an ORDER BY

Three queries:

```sql
-- A: no ORDER BY
SELECT * FROM purchase_orders LIMIT 20 OFFSET 20;

-- B: has ORDER BY, yet tie-breaker is missing
SELECT * FROM purchase_orders
ORDER BY created_at DESC LIMIT 20 OFFSET 20;

-- C: total order if id is unique
SELECT * FROM purchase_orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 20;
```

| Query | Explicit Order? | Unique Tie-Breaker? | Deterministic on Static Data? |
|---|---|---|---|
| A | No | No | Not guaranteed |
| B | Yes, but incomplete | No | Not guaranteed among tied timestamps |
| C | Yes | Yes | Yes, by the sort keys |

Do not assume `ORDER BY created_at DESC` is always enough because timestamps have high precision. Two transactions or a batch `INSERT` can still assign the exact same timestamp down to the second, millisecond, or microsecond.

Nor does an auto-incrementing ID **replace** `createdAt` in sorting when business rules require chronological display. ID is solely the tie-breaker unless business rules specify ID as the primary order.

## 8. Choosing a Tie-Breaker: ID, UUID, Composite Key

A good tie-breaker must be:

1. **Unique** across the paginated row set.
2. **Consistently orderable** by the database.
3. **Value-stable** while pages are being read, ideally immutable.
4. **Properly indexed** if the query runs at high frequency/volume.
5. Free of sensitive meaning that public APIs should not reveal.

### Long Primary Key

```sql
ORDER BY created_at DESC, id DESC
```

This is the most common example.

### UUID

If `id` is a UUID, it is still **unique** and can serve as a tie-breaker if the database/dialect supports deterministic UUID comparison and sorting:

```sql
ORDER BY created_at DESC, id DESC
```

A random UUID does not reflect creation time. Still, it breaks ties; just never assume a larger UUID represents a newer order.

### Composite Key

Suppose IDs are only unique within a tenant and the primary key is `(tenant_id, local_id)`.

If a query filters to a single tenant:

```sql
WHERE tenant_id = ?
ORDER BY created_at DESC, local_id DESC;
```

then `local_id` is unique **within the filtered set**, sufficient to break ties.

If a query spans multiple tenants:

```sql
ORDER BY created_at DESC, tenant_id ASC, local_id DESC;
```

and the tuple `(tenant_id, local_id)` must truly be unique.

Do not use `local_id` alone to break ties in a multi-tenant query if IDs can repeat across tenants.

## 9. Total Order Must Match the **Result Unit**

For the query:

```sql
SELECT o.id, o.created_at
FROM purchase_orders o
ORDER BY o.created_at DESC, o.id DESC;
```

one result row corresponds to one `PurchaseOrder`.

However:

```sql
SELECT o.id, l.id AS line_id
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
ORDER BY o.created_at DESC, o.id DESC;
```

an order can have **multiple result rows** because each `OrderLine` differs. `o.id` is not unique across **the joined rows**.

If paginating by `OrderLine` rows, the complete sort key can be:

```sql
ORDER BY o.created_at DESC, o.id DESC, l.id DESC;
```

If paginating by **orders**, simply adding `l.id` does not solve the problem: you must select one row per order or paginate order IDs first.

**The unique tie-breaker must be unique at the exact grain of the final paginated results**, not just on one table inside a `JOIN`.

## 10. DTO Projection in JPQL

A list API does not need to return managed entities. Define a DTO:

```java
package com.example.orders.dto;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderSummaryDto(
    Long id,
    String orderCode,
    LocalDateTime createdAt,
    BigDecimal totalAmount,
    String customerName
) {}
```

JPQL:

```java
TypedQuery<OrderSummaryDto> query = em.createQuery(
    """
    select new com.example.orders.dto.OrderSummaryDto(
        o.id,
        o.orderCode,
        o.createdAt,
        o.totalAmount,
        c.displayName
    )
    from PurchaseOrder o
    join o.customer c
    where o.tenantId = :tenant
      and o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    OrderSummaryDto.class
);

List<OrderSummaryDto> items = query
    .setParameter("tenant", tenantId)
    .setParameter("status", OrderStatus.PAID)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

Characteristics:

- `SELECT NEW` constructs DTOs via constructor without hydrating the full `PurchaseOrder` object graph.
- `ORDER BY o.createdAt DESC, o.id DESC` sorts **result rows** before pagination.
- The DTO includes both `createdAt` and `id`, convenient for building cursors if keyset pagination is chosen.
- Each order has one `Customer`, so the to-one `JOIN` does not multiply rows like a collection.
- `where o.tenantId = :tenant` is an illustrative data-protection predicate; `tenantId` must come from a trusted auth context.

Another DTO projection containing only `orderCode` and `totalAmount` **can still `ORDER BY o.id`** in JPQL in many contexts, yet `DISTINCT`, grouping, or SQL dialects may restrict ordering by expressions absent from `SELECT`. For cursors, include sort keys in the internal row projection to build accurate tokens.

## 11. Why Do DTOs Carry IDs Even When the UI Does Not Display Them?

A list page might display only:

```text
Order code | Date | Customer | Amount
```

Yet the server needs IDs to break ties and build cursors.

You can create an internal DTO:

```java
public record OrderPageRow(
    Long id,
    String orderCode,
    LocalDateTime createdAt,
    String customerName,
    BigDecimal totalAmount
) {}
```

Then map to a public API response with only the appropriate fields:

```java
public record OrderItemResponse(
    String orderCode,
    LocalDateTime createdAt,
    String customerName,
    BigDecimal totalAmount
) {}
```

The server builds the cursor from `OrderPageRow.id` and `OrderPageRow.createdAt`. The client does not have to see the raw ID; the cursor can be an opaque token with integrity protection as needed.

**Data used for sorting, data returned by the API, and data used for authorization are three separate decisions.**

## 12. Criteria API with Tie-Breaker ORDER BY

Example dynamic query returning a DTO:

```java
import jakarta.persistence.*;
import jakarta.persistence.criteria.*;

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderSummaryDto> cq =
    cb.createQuery(OrderSummaryDto.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(cb.construct(
    OrderSummaryDto.class,
    order.<Long>get("id"),
    order.<String>get("orderCode"),
    order.<LocalDateTime>get("createdAt"),
    order.<BigDecimal>get("totalAmount"),
    customer.<String>get("displayName")
));

cq.where(
    cb.equal(order.get("tenantId"), tenantId),
    cb.equal(order.get("status"), OrderStatus.PAID)
);

cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);

List<OrderSummaryDto> page = em.createQuery(cq)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

**The order inside `cq.orderBy(...)` matters.** JPA applies the first criterion first; subsequent criteria only break ties among preceding criteria.

If accidentally swapped:

```java
cq.orderBy(
    cb.desc(order.get("id")),
    cb.desc(order.get("createdAt"))
);
```

the query has a deterministic order, yet **violates business ordering** if the requirement is "newest by `createdAt`."

## 13. Dynamic Criteria Queries Must Always End with a Unique Key

Suppose the UI allows sorting by:

- `createdAt`.
- `totalAmount`.
- `customerName`.

Append the unique tie-breaker to every branch:

```java
List<jakarta.persistence.criteria.Order> ordering =
    new ArrayList<>();

switch (sortField) {
    case "createdAt" ->
        ordering.add(cb.desc(root.get("createdAt")));

    case "totalAmount" ->
        ordering.add(cb.desc(root.get("totalAmount")));

    case "customerName" -> {
        Join<PurchaseOrder, Customer> customer =
            root.join("customer", JoinType.INNER);

        ordering.add(
            cb.asc(customer.get("displayName"))
        );
    }

    default ->
        throw new IllegalArgumentException(
            "Unsupported sort field"
        );
}

ordering.add(cb.desc(root.get("id")));

cq.orderBy(ordering);
```

This is a skeleton illustrating a Criteria query that already has `root` and `cq`, not a standalone runnable method. Import `java.util.ArrayList`, `java.util.List` when using it.

### An Important Detail

If the user has already chosen to sort by `id`, do not blindly append `id` a second time. Normalize the sort descriptor so that:

- `id` always appears **at least once**.
- `id` serves as the final tie-breaker if no earlier unique key exists.
- There are no conflicting directives like `id ASC` and `id DESC` in the same `ORDER BY`.
- For multi-column sorts, the user's business key order is preserved.

And remember: users may only select **whitelisted sort fields**; never pass arbitrary property names or SQL strings into queries.

## 14. Spring Data JPA: Pageable Does Not Automatically Guarantee Unique Sorting

A repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByStatusAndTenantId(
        OrderStatus status,
        String tenantId,
        Pageable pageable
    );
}
```

Caller:

```java
PageRequest.of(
    0,
    20,
    Sort.by(Sort.Direction.DESC, "createdAt")
);
```

sorts only by `createdAt`. Ties can still occur.

Simple fix:

```java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
```

Usage:

```java
Page<PurchaseOrder> page =
    repository.findByStatusAndTenantId(
        OrderStatus.PAID,
        tenantId,
        pageable
    );
```

`PageRequest` and `Sort` are in `org.springframework.data.domain`.

**Spring Data pagination passes `OFFSET`/`LIMIT`/`ORDER BY`**, yet does not automatically know which keys are domain-unique and does not define your sort policy for you.

## 15. Normalizing Incoming Pageable from Requests

If an API receives `sort=createdAt,desc`, the server should append a tie-breaker if missing.

An illustrative function:

```java
public Pageable stabilize(Pageable incoming) {
    int page = incoming.getPageNumber();
    int size = Math.min(incoming.getPageSize(), 100);

    Sort original = incoming.getSort();

    // In a real app, validate every field against a whitelist.
    boolean hasId = original.stream()
        .anyMatch(o -> o.getProperty().equals("id"));

    Sort stable = hasId
        ? original
        : original.and(Sort.by(Sort.Order.desc("id")));

    if (stable.isUnsorted()) {
        stable = Sort.by(Sort.Order.desc("id"));
    }

    return PageRequest.of(page, size, stable);
}
```

Notes:

- `Pageable` must actually be paged; handle `Pageable.unpaged()` separately because calling `getPageNumber()`/`getPageSize()` is inappropriate there.
- Enforce `size > 0` and authorize sort fields.
- If `original` already contains a domain-unique key other than ID, appending ID may be unnecessary, though adding a non-conflicting tie-breaker is often clearer.
- When `original` already has `id ASC`, do not append `id DESC`.
- If the API requires the tie-breaker direction to follow the primary direction, define that policy explicitly rather than guessing.
- When the sort list is empty, the function above adds `id DESC` for deterministic order. You may prefer defaulting to `createdAt DESC, id DESC` rather than ID alone.

This is a skeleton for a sort policy; **it does not replace permission checks and whitelisting**.

## 16. How Do Page, Slice, and List Relate to Ordering?

Spring Data offers these result types:

| Type | Meaning | Ordering Note |
|---|---|---|
| `List<T>` with `Pageable` | A bounded collection of items | Still needs complete sorting |
| `Slice<T>` | Page content and next-page flag | Still needs complete sorting |
| `Page<T>` | Content, total count, and page metadata | Still needs complete sorting |
| Cursor/keyset result | Continue from last page's keys | Requires consistent comparator/sort keys |

`Page<T>` does not fix missing tie-breakers just because it runs a total count. A count query can be completely accurate while content pages still duplicate or skip records due to incomplete ordering.

`Slice<T>` avoids running a total `COUNT`, yet also does not handle ordering among rows sharing `createdAt`.

## 17. Complete Example: Repository Returning Page<DTO>

DTO:

```java
package com.example.orders.dto;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderPageDto(
    Long id,
    String orderCode,
    LocalDateTime createdAt,
    BigDecimal totalAmount
) {}
```

Repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            select new com.example.orders.dto.OrderPageDto(
                o.id, o.orderCode, o.createdAt, o.totalAmount
            )
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and o.status = :status
            """,
        countQuery = """
            select count(o)
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and o.status = :status
            """
    )
    Page<OrderPageDto> findPage(
        @Param("tenantId") String tenantId,
        @Param("status") OrderStatus status,
        Pageable pageable
    );
}
```

Service:

```java
Pageable pageable = PageRequest.of(
    pageIndex,
    Math.min(pageSize, 100),
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<OrderPageDto> result = repository.findPage(
    authenticatedTenantId,
    OrderStatus.PAID,
    pageable
);
```

Here Spring Data generally applies `Pageable`'s sort onto the content query. Still, how sort merging, query rewriting, and JPQL constructor expressions are handled can depend on the Spring Data version; avoid declaring conflicting `ORDER BY` clauses in both the annotation and `Pageable`.

Benefits:

- Content query returns only the DTO fields.
- Count query fetches no associations.
- Service attaches an explicit, deterministic sort policy.
- Pagination metadata resides in `Page<OrderPageDto>`.

If to-many joins or `GROUP BY` are needed, the count query is no longer a simple `count(o)`; later sections analyze that closely.

## 18. Multi-Field Sorting and Priority Order

Suppose a table has `priority` and `createdAt`:

```sql
ORDER BY priority DESC, created_at ASC, id ASC;
```

Example with two rows having the same priority:

```text
priority=3, createdAt=08:00, id=20
priority=3, createdAt=08:00, id=21
```

because `id ASC`, ID 20 precedes 21.

When priorities differ, ID has no effect because `priority` already resolved the order.

### Left-to-Right Comparison Rule

A tuple:

```text
(priority, createdAt, id)
```

is compared from left to right. Subsequent components are evaluated only when preceding components are equal.

This forms the foundation for building **keyset predicates** in subsequent sections. With $n$ sort keys, the "after cursor" condition must faithfully reflect the `ASC`/`DESC` direction and precedence of every key.

## 19. Mixed Ascending and Descending Sort Directions

Example:

```sql
ORDER BY status ASC, created_at DESC, id ASC;
```

This is a valid order if ID is unique. However, you cannot build a cursor using only:

```sql
WHERE created_at < :lastCreatedAt
  AND id > :lastId
```

because `status` is the primary sort key. Nor can you use a simple tuple comparison `(status, created_at, id) > (...)` when `ASC`/`DESC` directions are mixed from left to right without appropriate transformations.

A complete keyset cursor must hold:

```text
lastStatus, lastCreatedAt, lastId
```

and the comparator must reflect:

1. `status ASC`;
2. within `status`, `createdAt DESC`;
3. if both `status` and `createdAt` match, `id ASC`.

Appending an ID at the end of `ORDER BY` is necessary, and **you must also include ID along with all preceding keys when building the cursor predicate**.

## 20. Must the Tie-Breaker's ASC/DESC Match the Primary Key?

No. Both examples produce a total order when ID is unique:

```sql
ORDER BY created_at DESC, id DESC;
ORDER BY created_at DESC, id ASC;
```

They differ only within groups sharing the same `createdAt`:

- `id DESC`: larger ID first.
- `id ASC`: smaller ID first.

Choose according to UX/domain and keep it consistent across:

- Content query.
- Cursor predicate.
- Indexes.
- Tests.
- Request/response contracts.
- Next/previous page links.

If an API initially uses `createdAt DESC, id DESC` and a later release switches to `createdAt DESC, id ASC`, old cursors become invalid. Version cursor/sort contracts when needed.

## 21. NULL Is Part of the Sorting Contract

If a sort field can be `NULL`, such as `paidAt`:

```sql
ORDER BY paid_at DESC, id DESC;
```

`NULL` placement depends on the DBMS/dialect if unspecified. PostgreSQL and other engines have different defaults for `ASC`/`DESC`.

If business rules require **NULLs last**, PostgreSQL offers:

```sql
ORDER BY paid_at DESC NULLS LAST, id DESC;
```

However, `NULLS LAST` is not identically supported across every dialect. A widely portable SQL technique is adding a `CASE`:

```sql
ORDER BY
    CASE WHEN paid_at IS NULL THEN 1 ELSE 0 END ASC,
    paid_at DESC,
    id DESC;
```

Meaning:

- Rows with non-null `paidAt` appear first.
- Rows with `paidAt NULL` appear afterward.
- Within each group, `id` breaks ties.

**`NULL` must be defined as part of the ordering**, especially for keyset pagination: SQL `<`/`>` against `NULL` yields `UNKNOWN`, so naive cursor predicates can drop the `NULL` group.

## 22. NULL in the Criteria API

Use Criteria `CASE` to place `NULL`s last:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

Expression<Integer> nullRank =
    cb.<Integer>selectCase()
      .when(cb.isNull(root.get("paidAt")), 1)
      .otherwise(0);

cq.orderBy(
    cb.asc(nullRank),
    cb.desc(root.get("paidAt")),
    cb.desc(root.get("id"))
);
```

This example assumes `PurchaseOrder` has a nullable temporal field `paidAt`; add the actual mapping for the code to compile.

For keyset pagination, build predicates handling:

1. `nullRank`;
2. `paidAt` when non-null;
3. `id`;
4. the case where the cursor lies inside the `NULL` group.

A simpler option for new use cases is **choosing a `NOT NULL` sort field** such as `createdAt`, if business semantics allow. Do not use an arbitrary sentinel like `COALESCE(paid_at, '1900-01-01')` if the sentinel might collide with valid data or distort types/indexes.

## 23. Collation and Sorting by Name

A customer list:

```sql
ORDER BY display_name ASC, id ASC;
```

has a unique ID at the end, so under a consistent collation rule, order is resolved even when multiple customers share a name.

However, text sorting also depends on:

- Database/column/query collation.
- Case and accent sensitivity rules.
- Unicode normalization.
- Collation version or DB environment changes.
- Expressions like `LOWER(name)` if the app wants case-insensitive sorting.

Example:

```sql
ORDER BY LOWER(display_name) ASC, id ASC;
```

If `"An"` and `"an"` share `LOWER(...)`, ID breaks the tie. If a name changes between page reads, the row can still shift; ID does not make the name immutable.

### When Using Cursors

The cursor must store the **actual sort value** used by the comparator, such as `LOWER(display_name)`, not just raw `displayName` if the DB compares differently from Java.

When collation changes, invalidate/expire cursors generated under the old comparator.

## 24. DISTINCT and Deterministic Ordering

Example query joining `OrderLine`:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity > :minQuantity
ORDER BY o.createdAt DESC, o.id DESC
```

Intent: each order appears once, only if it has at least one line meeting the quantity threshold.

Points to inspect:

- The to-many `JOIN` creates multiple SQL rows for the same order.
- `DISTINCT` expresses deduplicating root results, yet SQL/dialects/providers handle pagination, sorting, and projection differently.
- If `ORDER BY` uses `l.quantity`, an order with multiple quantities has no single sort value unless an aggregate or child selection rule is defined.

### Often Clearer When Only Checking Existence

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.quantity > :minQuantity
)
ORDER BY o.createdAt DESC, o.id DESC
```

Now the outer query logically has one row per `PurchaseOrder`, avoiding a to-many `JOIN` merely for an existence check.

**Adding ID to `ORDER BY` does not fix row multiplication caused by `JOIN`s.** First determine which entity each result row represents.

## 25. Why Are Collection JOIN FETCH and Pagination Dangerous?

A query:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.createdAt DESC, o.id DESC
```

with:

```java
query.setFirstResult(0);
query.setMaxResults(20);
```

has a complete `ORDER BY` yet still breaks: each order has multiple lines, so the SQL result set contains multiple rows per root.

The provider may:

- Paginate in memory after loading many rows.
- Warn or throw when paginating with a collection fetch.
- Use a specialized SQL strategy.
- Suffer severe performance issues.

**A unique tie-breaker resolves root rows with equal sort keys; it does not eliminate collection `JOIN` row multiplication.**

A common approach:

1. Query IDs of 20 orders by `createdAt DESC, id DESC`.
2. Run a second query to load associations for those exact IDs.
3. Reorder results to match the page IDs order.

## 26. Page IDs Then Fetch Entity Graph

Step A: paginate root IDs:

```java
List<Long> ids = em.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.tenantId = :tenant
      and o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("tenant", tenantId)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(pageIndex * pageSize)
.setMaxResults(pageSize)
.getResultList();
```

Step B: load full associations for the selected IDs:

```java
if (ids.isEmpty()) {
    return List.of();
}

EntityGraph<PurchaseOrder> detailGraph =
    em.createEntityGraph(PurchaseOrder.class);

detailGraph.addAttributeNodes("customer");
Subgraph<OrderLine> lineGraph =
    detailGraph.addSubgraph("lines");

List<PurchaseOrder> fetched = em.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    where o.id in :ids
      and o.tenantId = :tenant
    """,
    PurchaseOrder.class
)
.setParameter("ids", ids)
.setParameter("tenant", tenantId)
.setHint("jakarta.persistence.fetchgraph", detailGraph)
.getResultList();
```

Step C: reorder according to the paginated IDs:

```java
Map<Long, PurchaseOrder> byId = fetched.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

This snippet assumes it sits inside a method returning a `List`; import `java.util.*`, `java.util.function.Function`, `java.util.stream.Collectors`.

**Why reorder?**

```sql
WHERE id IN (105, 104, 103)
```

does not guarantee the database returns rows in the order of the `IN` parameters. The second query might return `[103, 105, 104]`. Without reordering, the API response loses the page order computed by Query A.

### Limitations

Two queries do not guarantee the same snapshot if data changes between them. For applications requiring strict consistency, use appropriate transaction isolation or dedicated snapshot/cursor mechanisms. Fetching a graph with multiple collections can still cause row multiplication even across a small set of IDs.

## 27. Aggregates/GROUP BY: Tie-Breaker Must Be Unique per Group

Example revenue report by customer:

```sql
SELECT
    c.id AS customer_id,
    c.display_name AS customer_name,
    SUM(o.total_amount) AS revenue
FROM customers c
JOIN purchase_orders o ON o.customer_id = c.id
GROUP BY c.id, c.display_name
ORDER BY revenue DESC, c.id ASC;
```

Here **each output row is a `Customer`**, not a `PurchaseOrder`. Therefore `c.id` is the proper tie-breaker, while `o.id` cannot simply be added to `ORDER BY` for a customer-level `GROUP BY` in standard SQL.

If grouping by date and status:

```sql
SELECT
    CAST(created_at AS DATE) AS report_day,
    status,
    COUNT(*) AS order_count
FROM purchase_orders
GROUP BY CAST(created_at AS DATE), status
ORDER BY order_count DESC, report_day ASC, status ASC;
```

the tuple `(report_day, status)` is the unique key of **each group**, since there is only one row per combination of group keys. Here there is no single entity `id` per group to append.

Rule:

- Entity page → usually entity ID.
- Customer aggregate page → `Customer` ID.
- Grouped report → full group key or a unique result key.
- `UNION`/subquery/complex projection → identify a unique key for **the final output row**.

## 28. ORDER BY a Field Absent from SELECT with DISTINCT

Some databases enforce restrictions on:

```sql
SELECT DISTINCT status
FROM purchase_orders
ORDER BY id DESC;
```

Because many IDs share the same `status`, no single ID corresponds to each deduplicated `status` row. Many SQL dialects reject `ORDER BY` expressions not included in `SELECT` on `DISTINCT` queries.

This is not merely syntax: **the result after `DISTINCT` has no meaningful ordering by the ID of an arbitrary collapsed row**.

If you want statuses ordered by a representative criterion, specify an aggregate:

```sql
SELECT
    status,
    MAX(id) AS latest_order_id
FROM purchase_orders
GROUP BY status
ORDER BY latest_order_id DESC, status ASC;
```

Here `status` is the group tie-breaker key; `latest_order_id` is the sort metric.

Do not blindly tack `id` onto `ORDER BY` in every query just to follow a rule of thumb. Check the query's result shape first.

---

## 29. What Limitations Does OFFSET Have Even with a Proper ORDER BY?

Suppose current order by `created_at DESC, id DESC` is:

```text
105, 104, 103, 102, 101, 100
```

Client fetches page 1 with `size=2`:

```text
[105, 104]
```

Immediately afterward, a transaction `INSERT`s a new order 106 ahead of 105:

```text
106, 105, 104, 103, 102, 101, 100
```

Client requests page 2 using `OFFSET 2`:

```text
[104, 103]
```

**104 is duplicated** even with a complete sort key. This is **positional shift from mutating data**, not a tie-breaker bug.

If a row on an earlier page is `DELETE`d, `OFFSET` can skip a row on a later page.

This demonstrates:

- Non-deterministic ordering causes duplicates/omissions **even on static data**.
- Concurrent `INSERT`/`DELETE` can cause duplicates/omissions with `OFFSET` **even with a total `ORDER BY`**.
- The two problems require two distinct layers of solutions.

Keyset/cursor pagination handles new rows appearing **ahead of the read boundary** particularly well when sort keys are immutable.

## 30. What Is Keyset Pagination?

Instead of asking:

> "Skip the first 40 rows."

keyset pagination asks:

> "Return 20 rows **after** the last key from the previous page."

With sort:

```sql
ORDER BY created_at DESC, id DESC
```

suppose the last item on page 1 is:

```text
created_at = 2026-04-10 09:00:00
id = 104
```

Page 2 should select rows whose key tuple is strictly smaller than this tuple in `DESC` order:

```sql
SELECT id, order_code, created_at
FROM purchase_orders
WHERE tenant_id = ?
  AND (
       created_at < ?
       OR (created_at = ? AND id < ?)
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

The `<` operator in both positions matches **`DESC`** (smaller values come later).

If a new row ID 106 is inserted ahead of the cursor, it does not affect the condition "after `(time, id)` of ID 104," avoiding shift bugs from new inserts at the top of the list.

**However**, if an existing row's `createdAt` is updated across the cursor boundary, or a new row is inserted behind the cursor, the result set can still change. Keyset is not a global snapshot.

## 31. A Unique Tie-Breaker Is a Natural Requirement for Cursors

If a cursor holds only `createdAt`:

```text
lastCreatedAt = 2026-04-10 09:00:00
```

and the next-page query runs:

```sql
WHERE created_at < :lastCreatedAt
ORDER BY created_at DESC
```

then **other orders sharing the exact `createdAt` of the previous page's last item are skipped**.

If changed to:

```sql
WHERE created_at <= :lastCreatedAt
```

then rows from the previous page sharing that timestamp can reappear.

You cannot fix this cleanly with a single `<`/`<=` operator when the sort key is **not unique**. You must store the tie-breaker too:

```text
cursor = (lastCreatedAt, lastId)
```

and predicate:

```sql
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND id < :lastId)
```

This is why a unique tie-breaker is especially critical in keyset/cursor pagination.

## 32. Deriving the Predicate for Two DESC Keys

`ORDER BY`:

```sql
ORDER BY created_at DESC, id DESC
```

Row `A` comes **after** cursor `C` when:

1. `A.createdAt < C.createdAt`; or
2. `A.createdAt = C.createdAt` **and** `A.id < C.id`.

Logical expression:

```text
(A.createdAt < C.createdAt)
OR
(A.createdAt = C.createdAt AND A.id < C.id)
```

Table:

| A.createdAt | A.id | Compared to cursor (09:00, 104) | On next page? |
|---|---:|---|---|
| 10:00 | 200 | Newer | No |
| 09:00 | 105 | Same time, larger ID | No |
| 09:00 | 104 | The cursor itself | No |
| 09:00 | 103 | Same time, smaller ID | Yes |
| 08:59 | 999 | Older | Yes |

**Strict** comparison excludes the cursor itself from the results.

If sorting is reversed to `createdAt ASC, id ASC`, the "after" condition flips to `>` for both fields.

## 33. JPQL Keyset Pagination

Example cursor with `LocalDateTime lastCreatedAt` and `Long lastId`.

```java
TypedQuery<OrderPageDto> query = em.createQuery(
    """
    select new com.example.orders.dto.OrderPageDto(
        o.id, o.orderCode, o.createdAt, o.totalAmount
    )
    from PurchaseOrder o
    where o.tenantId = :tenant
      and o.status = :status
      and (
           o.createdAt < :lastCreatedAt
           or (
               o.createdAt = :lastCreatedAt
               and o.id < :lastId
           )
      )
    order by o.createdAt desc, o.id desc
    """,
    OrderPageDto.class
);

List<OrderPageDto> nextItems = query
    .setParameter("tenant", tenantId)
    .setParameter("status", OrderStatus.PAID)
    .setParameter("lastCreatedAt", lastCreatedAt)
    .setParameter("lastId", lastId)
    .setMaxResults(20)
    .getResultList();
```

For the **first page**, no cursor predicate is needed; use a separate JPQL query with only the business filters and `ORDER BY`.

Avoid writing:

```jpql
(:lastCreatedAt IS NULL OR ...)
```

across every case unnecessarily, as native/JPQL typing and query plan optimization can become harder. Using separate variants for first page and subsequent pages is usually clearer and easier to test.

## 34. Criteria API Keyset Pagination

With `CriteriaBuilder`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderPageDto> cq =
    cb.createQuery(OrderPageDto.class);

Root<PurchaseOrder> o = cq.from(PurchaseOrder.class);

Predicate byTenant =
    cb.equal(o.get("tenantId"), tenantId);

Predicate byStatus =
    cb.equal(o.get("status"), OrderStatus.PAID);

Path<LocalDateTime> createdAt =
    o.<LocalDateTime>get("createdAt");

Path<Long> id =
    o.<Long>get("id");

Predicate beforeTimestamp =
    cb.lessThan(createdAt, lastCreatedAt);

Predicate sameTimestampSmallerId =
    cb.and(
        cb.equal(createdAt, lastCreatedAt),
        cb.lessThan(id, lastId)
    );

Predicate afterCursor =
    cb.or(beforeTimestamp, sameTimestampSmallerId);

cq.select(cb.construct(
    OrderPageDto.class,
    id,
    o.get("orderCode"),
    createdAt,
    o.get("totalAmount")
));

cq.where(byTenant, byStatus, afterCursor);

cq.orderBy(
    cb.desc(createdAt),
    cb.desc(id)
);

List<OrderPageDto> page = em.createQuery(cq)
    .setMaxResults(pageSize)
    .getResultList();
```

In this snippet, `OrderPageDto` has constructor `(Long, String, LocalDateTime, BigDecimal)` from earlier. Cap and validate positive `pageSize` in the service.

Reuse **the exact same `Path` expressions** for both `WHERE afterCursor` and `ORDER BY` to prevent spelling mistakes or mismatched sort keys.

## 35. Keyset for ASC and Mixed Directions

With:

```sql
ORDER BY total_amount ASC, id ASC
```

next-page predicate:

```sql
WHERE total_amount > :lastAmount
   OR (total_amount = :lastAmount AND id > :lastId)
```

With mixed directions:

```sql
ORDER BY created_at DESC, id ASC
```

next-page predicate:

```sql
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND id > :lastId)
```

Rules:

- `DESC` sort key → rows **after** have **smaller** values on that key when preceding keys tie.
- `ASC` sort key → rows **after** have **larger** values on that key.
- Reaching the second key means **all preceding keys must be equal**.
- The final key must make the entire tuple unique.

With three or more keys, the expression is a disjunction (`OR`) of lexicographic branches, never a single `AND` of all comparison operators.

## 36. Three Sort Keys in Keyset

`ORDER BY`:

```sql
ORDER BY priority DESC, created_at ASC, id ASC
```

Cursor:

```text
lastPriority, lastCreatedAt, lastId
```

Next-page predicate:

```sql
WHERE
    priority < :lastPriority

    OR (
        priority = :lastPriority
        AND created_at > :lastCreatedAt
    )

    OR (
        priority = :lastPriority
        AND created_at = :lastCreatedAt
        AND id > :lastId
    )
```

Each branch represents:

1. Strictly after on the first key.
2. Equal on the first key, strictly after on the second.
3. Equal on the first two keys, strictly after on ID.

This is **lexicographic comparison** over the chosen criteria.

If any key is nullable, add null-rank logic; the syntax above assumes all keys are `NOT NULL`.

### Avoid Wrong Logic

Wrong:

```sql
WHERE priority < :lastPriority
  AND created_at > :lastCreatedAt
  AND id > :lastId
```

This `AND` is far too restrictive. Many rows with smaller `priority` whose `createdAt` is not greater would be excluded, even though they follow the cursor in `ORDER BY`.

## 37. Is SQL Tuple Comparison a Cleaner Solution?

On databases supporting row-value comparisons, with all `DESC` and `NOT NULL` keys, you can sometimes write:

```sql
WHERE (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
```

This is convenient SQL syntax in certain dialects like PostgreSQL. However:

- Tuple comparison support varies by DBMS and version.
- Mixed `ASC`/`DESC` orders cannot be collapsed into one comparison without key transformations.
- `NULL` semantics are non-intuitive.
- Portable JPQL/Criteria should not rely on vendor-specific SQL tuple syntax.
- Query planner/index behavior still needs measurement.

In portable JPA, explicit `OR/AND` expressions are usually easier to adopt.

## 38. Cursor Pagination Fetching `pageSize + 1` to Compute hasNext

With `pageSize = 20`, query at most 21 rows:

```java
List<OrderPageDto> fetched = query
    .setMaxResults(pageSize + 1)
    .getResultList();

boolean hasNext = fetched.size() > pageSize;

List<OrderPageDto> items = hasNext
    ? fetched.subList(0, pageSize)
    : fetched;
```

If `hasNext == true`, return only 20 items to the client. Build the next-page cursor from the **last returned item**, not from the 21st item used to peek for `hasNext`.

```java
OrderPageDto last = items.get(items.size() - 1);

Cursor next = hasNext
    ? new Cursor(last.createdAt(), last.id())
    : null;
```

On an empty page, do not read `items.get(-1)`.

### Quantity Limits

Validate `pageSize > 0` and `pageSize <= MAX_PAGE_SIZE` before adding 1. Adding 1 also requires guarding against integer overflow if the API could ever receive `Integer.MAX_VALUE`.

## 39. What Should a Cursor Structure Contain?

A minimal internal cursor for `createdAt DESC, id DESC`:

```json
{
  "v": 1,
  "sort": "createdAt_desc_id_desc",
  "lastCreatedAt": "2026-04-10T09:00:00",
  "lastId": 104
}
```

In a real API, you may also need:

- A filter signature, so a cursor from `PAID` cannot be used on a `CANCELLED` query.
- Tenant/user scope tied to authorization.
- Cursor version for safe schema evolution.
- Expiry if limiting token lifetime.
- Direction `next`/`previous`.
- A consistency watermark or snapshot marker if required by product policy.

Clients should treat the cursor as an **opaque token**. Never blindly trust `lastId`/`lastCreatedAt` supplied by clients.

### Base64 Is Not Encryption or a Signature

Encoding JSON into URL-safe Base64 only aids transport; it does not prevent tampering. When cursors affect data access or performance, consider:

- Signing tokens with HMAC.
- Using authenticated encryption if the token contains sensitive data.
- Or storing cursors server-side and returning only a random lookup ID.

Even with signed tokens, the server **must still enforce tenant and authorization predicates from the security context**, never deriving permissions from cursor contents.

## 40. Cursors Must Preserve Exact Sort Key Precision

For example, a PostgreSQL `TIMESTAMP(6)` column has microseconds, yet the JSON serializer saves only seconds:

```text
DB:     2026-04-10 09:00:00.123456
Cursor: 2026-04-10T09:00:00
```

Next time the cursor binds with lost fractional seconds, `created_at = :lastCreatedAt` no longer matches the last row. Results may skip or duplicate rows within the same second.

Rules:

1. Cursors store the **exact sort key values after database/JPA mapping**.
2. Do not format timestamps for display and reuse them as cursors.
3. Preserve precision/scale used by database comparisons.
4. Standardize UTC/timezone policies across `Instant`, `OffsetDateTime`, or `LocalDateTime`.
5. For decimal sort fields, preserve `BigDecimal` value and DB scale.
6. Do not recompute sort expressions in Java if the DB uses a different collation/normalization.

UI display timestamps and keyset comparison timestamps can have **different formatting and precision requirements**.

## 41. Sorting by Mutable Fields

Keyset pagination works best when sort keys are **immutable or rarely change**.

With:

```sql
ORDER BY created_at DESC, id DESC
```

if `created_at` is creation time and never modified, cursors behave naturally.

But with:

```sql
ORDER BY updated_at DESC, id DESC
```

a row on a later page can be `UPDATE`d and jump ahead of the cursor. Clients continuing after the cursor will never see it in its old spot. Conversely, a row already seen on an earlier page updated to an older timestamp can reappear later.

**A unique tie-breaker does not pin a row's position when the primary sort key mutates.**

If the requirement is "visit every record at start time exactly once," use another strategy such as:

- A snapshot transaction suited to the usage scale.
- A materialized list/ID set captured at start time.
- An export job with an explicit watermark/consistency policy.
- Immutable sort keys with an upper bound to narrow the changing set.

Never hold a database transaction open across multiple user HTTP requests just to preserve a snapshot; that is operationally risky.

## 42. Watermarks for Continuously Growing Lists

Suppose the requirement is:

> "Traverse orders existing before the operation started."

You can add a timestamp or ID upper watermark:

```sql
WHERE created_at <= :snapshotCutoff
  AND (
       created_at < :lastCreatedAt
       OR (created_at = :lastCreatedAt AND id < :lastId)
  )
ORDER BY created_at DESC, id DESC
```

However, understand its limits:

- `created_at <= :snapshotCutoff` excludes rows with `createdAt` newer than the cutoff.
- It **does not stop** a late transaction from `INSERT`ing a backdated `createdAt` before the cutoff.
- It does not lock rows against `UPDATE`/`DELETE`.
- Timestamps might be client-assigned, not reflecting commit order.
- Auto-increment IDs do not strictly match commit order under concurrency.

Thus a watermark is a **conditional filter policy**, not equivalent to snapshot isolation. If strict consistency is required, use deliberate snapshot/materialization or transaction isolation mechanisms.

## 43. Backward Pagination with Cursors

With display order:

```sql
ORDER BY created_at DESC, id DESC
```

to fetch items **preceding** a cursor (closer to the top of the list), flip the comparison signs:

```sql
WHERE created_at > :firstCreatedAt
   OR (created_at = :firstCreatedAt AND id > :firstId)
```

Yet if you keep:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 20
```

the query returns the 20 items **farthest at the very top**, not the 20 items **closest to the cursor**.

Correct pattern:

1. Filter rows preceding the cursor using `>`.
2. Temporarily sort **`createdAt ASC, id ASC`** to fetch the 20 rows closest to the cursor.
3. Reverse the list in Java before returning, preserving the UI's `DESC` display order.

SQL:

```sql
SELECT id, created_at, order_code
FROM purchase_orders
WHERE created_at > :firstCreatedAt
   OR (
       created_at = :firstCreatedAt
       AND id > :firstId
   )
ORDER BY created_at ASC, id ASC
LIMIT 20;
```

After fetching, reverse the list so the client sees `createdAt DESC, id DESC` consistently with other pages.

The cursor for the previous page is typically built from the **first item** of the current page, not the last item.

## 44. Can You Jump Directly to Page 1000 with Keyset?

`OFFSET` supports a "page 1000" UI directly:

```sql
LIMIT 20 OFFSET 19980
```

though the database may have to process many rows before taking the final 20. Cost scales with `OFFSET` depth and the query plan.

Keyset is optimized for:

- Next.
- Previous.
- Infinite scroll.
- Resuming from a cursor.
- Walking a timeline or feed.

It does not natively support "jump to page 1000" without knowing the boundary cursor for that page. For random access, you need:

- `OFFSET` with reasonable caps.
- Dedicated bookmark/cursor indexes.
- Search/filtering UX to narrow the dataset.
- A domain-specific page-anchor model.

Do not replace every `Page` API with cursors simply because keyset is faster at deep offsets. Choose based on UX and workload.

## 45. OFFSET vs Keyset: Comparison

| Criterion | OFFSET Pagination | Keyset/Cursor Pagination |
|---|---|---|
| Jump by page number | Yes | Not directly |
| Needs total `ORDER BY` | Yes | Yes, critically important |
| Deep page performance | Can degrade | Usually good with matching index |
| `INSERT` at top of list | Prone to shifts and duplicates | Less affected when sort keys are immutable |
| `UPDATE` mutating sort key | Can shift/duplicate | Can still shift/duplicate |
| Requires total count | Optional, `Page` usually includes | Optional |
| Requires cursor state | No | Yes, boundary sort keys |
| Arbitrary multi-field sorting | Fairly easy with `Pageable` | Complex comparators/cursors |
| `NULL`/collation | Must be defined | Must be defined and encoded in cursor predicate |
| Combined with to-many `JOIN` | Must control duplicates | Must control duplicates |
| Cross-request snapshot | No | No |

Both **require a unique tie-breaker** so tied rows are never ordered non-deterministically.

## 46. Indexes Supporting Filters and ORDER BY

Example workload:

```sql
SELECT id, order_code, created_at
FROM purchase_orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

A candidate index (PostgreSQL/MySQL syntax depending on DB):

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON purchase_orders(
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

Rationale:

1. `tenant_id` and `status` are equality filters.
2. `created_at` and `id` match `ORDER BY`.
3. Keyset seek predicates can seek directly within the same index structure.
4. The database can scan an index range in order without sorting the entire result set.

Still, there is no guarantee the optimizer always picks the index:

- Filtered subset is too large/small or stats differ.
- DBMS has different index-order rules.
- Queries mix multiple sort directions.
- `INCLUDE` or covering columns differ.
- Index maintenance slows writes.
- The planner chooses a seq scan/hash/sort as cheaper.

**An index is an optimization candidate, not a substitute for `ORDER BY` or measuring query plans.**

## 47. Why Indexing Only `created_at` May Not Suffice

An index:

```sql
CREATE INDEX idx_orders_created
ON purchase_orders(created_at DESC);
```

can assist scanning by timestamp, yet the query also needs the tie-breaker `id DESC`. Depending on the DBMS, the primary key may be appended inside secondary indexes or may not match the desired scan direction.

If the workload is critical and the query plan shows an extra sort step, an index covering both keys can help:

```sql
CREATE INDEX idx_orders_created_id
ON purchase_orders(created_at DESC, id DESC);
```

Even so, avoid creating redundant indexes if existing ones already cover the workload. Check `EXPLAIN`, statistics, and DBMS specifics.

### Indexes Do Not Fix Broken Logic

Even an ideal index on `created_at` does not turn:

```sql
ORDER BY created_at DESC
```

into a total order per the SQL specification. The database might coincidentally return rows in ID order when walking the index, yet the query contract still lacks ID.

## 48. Multi-Criteria Spring Data Sort Requires Index Control

A request:

```text
sort=customerName,asc
sort=createdAt,desc
```

can produce:

```sql
ORDER BY c.display_name ASC, o.created_at DESC, o.id DESC
```

An index on `purchase_orders(created_at, id)` cannot satisfy the full sort order when the leading key is `customers.display_name` from a `JOIN`.

Options:

- Restrict sortable fields for high-traffic APIs.
- Create indexes on appropriate join/filter columns.
- Accept DB-side sorting on small pages with reasonable plans.
- Use a denormalized search/read model if business needs huge-scale arbitrary sorting.
- Use dedicated DTO/search infrastructure.
- Do not promise fast keyset pagination over arbitrary sort expressions.

Determinism and performance are **two distinct requirements**. Trailing ID guarantees correctness; indexes and query plans deliver performance.

## 49. To-One Join and Sorting by Customer Name

A DTO query:

```jpql
SELECT NEW com.example.orders.dto.OrderSummaryDto(
    o.id, o.orderCode, o.createdAt, o.totalAmount,
    c.displayName
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.tenantId = :tenantId
ORDER BY c.displayName ASC, o.id ASC
```

Because `Customer` is to-one, the query still produces one row per order, and `o.id` acts as a total tie-breaker.

Yet sorting by `c.displayName` raises considerations:

- If two customers share a name, `o.id` breaks the tie.
- If a name is updated between pages, orders can shift.
- If `Customer` is nullable and `LEFT JOIN` is used, define `NULL` rules.
- If DB collation/case-insensitive sorting is used, keyset cursors must match that exact expression/collation.
- With Spring Data dynamic sort, whitelist `customer.displayName` and ensure the corresponding `JOIN`/query exists.

If the UI actually wants to group by **`Customer`** and sort by `createdAt` within each customer, the ordering:

```sql
ORDER BY c.display_name ASC, c.id ASC, o.created_at DESC, o.id DESC
```

keeps a `Customer`'s orders together. That is a **different UX rule** and must be confirmed in requirements.

## 50. Grouped Results with HAVING and Cursors

Suppose we rank customers by total order value:

```jpql
SELECT NEW com.example.dto.CustomerRevenueDto(
    c.id,
    c.displayName,
    SUM(o.totalAmount)
)
FROM PurchaseOrder o
JOIN o.customer c
GROUP BY c.id, c.displayName
HAVING SUM(o.totalAmount) > :minRevenue
ORDER BY SUM(o.totalAmount) DESC, c.id ASC
```

Here the primary sort key is the **revenue aggregate**, and the tie-breaker is `Customer` ID. For keyset:

```text
lastRevenue, lastCustomerId
```

The "after" predicate must apply to the **groups** and aggregates, typically in `HAVING` or an outer query over the grouped result in native SQL, rather than mistakenly filtering individual `o.totalAmount` rows in `WHERE`.

Conceptual SQL:

```sql
WITH summary AS (
    SELECT
        c.id AS customer_id,
        SUM(o.total_amount) AS revenue
    FROM customers c
    JOIN purchase_orders o ON o.customer_id = c.id
    GROUP BY c.id
)
SELECT customer_id, revenue
FROM summary
WHERE revenue < :lastRevenue
   OR (
       revenue = :lastRevenue
       AND customer_id > :lastCustomerId
   )
ORDER BY revenue DESC, customer_id ASC
LIMIT 20;
```

The CTE here is native SQL with DBMS-dependent support. It illustrates aggregating **first**, then paginating by the aggregate result's keys.

**Do not use `PurchaseOrder` ID to break ties for `Customer` aggregate rows.** Use a unique key belonging to the returned group.

## 51. Deterministic Ordering with Many-to-Many Join Tables

Suppose a `Product` has many `Tags`, and we query:

```jpql
SELECT p
FROM Product p
JOIN p.tags t
WHERE t.name IN :names
ORDER BY p.name ASC, p.id ASC
```

If a `Product` matches two tags, the `JOIN` can return multiple rows for the same `Product`. Even `p.id` is equal across those duplicate rows.

To paginate by **products**:

- Use `SELECT DISTINCT p` while accounting for SQL distinct/pagination nuances.
- Or use `WHERE EXISTS` to check tag matches.
- Or paginate `Product` IDs in the first query, then fetch tags by IDs.
- Never treat duplicate joined rows as pagination units when the API expects one `Product` per item.

Key insight: **multiple relational rows do not mean a single entity should occupy multiple slots in an API list**. Determine the pagination unit before picking the tie-breaker.

## 52. Count Queries Must Be Separated from ORDER BY

For a `Page<OrderPageDto>` API:

- The content query needs a complete `ORDER BY`.
- The count query needs the count of items matching the filter.
- The count query needs no `ORDER BY`, `LIMIT`, or fetch graph.

Example:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
  AND o.status = :status
```

If the content query uses a to-many `JOIN` merely to check existence, `COUNT(o)` can overcount; use `COUNT(DISTINCT o.id)` or `EXISTS` per business semantics.

Adding `ORDER BY o.id` to `COUNT` does not stabilize pages; `COUNT` returns a single number, with no row list to sort.

## 53. Why Update Timestamps Are Rarely Ideal Tie-Breakers

Some systems use:

```sql
ORDER BY created_at DESC, updated_at DESC
```

assuming two timestamps are unique enough.

There is no guarantee:

- Batch updates can assign identical `updatedAt`.
- Timestamps have finite precision.
- Triggers can set identical values.
- Both `createdAt` and `updatedAt` can collide across rows.

Moreover, `updatedAt` **mutates** over time, making it poorly suited as a tie-breaker for stable cursors.

Append a final unique identifier:

```sql
ORDER BY created_at DESC, updated_at DESC, id DESC
```

to break ties. If business logic does not require `updatedAt`, omit it to reduce complexity and cursor state.

## 54. UUIDs and Ordering Unrelated to Creation Time

If an entity uses random UUIDs:

```java
@Id
private UUID id;
```

then:

```sql
ORDER BY created_at DESC, id DESC
```

still yields a total order on DBs supporting UUID ordering.

However:

- UUID v4 does not reflect creation time.
- Do not use `MAX(id)` as "newest order."
- UUID ordering can depend on type/storage/collation if stored as text.
- Cursors carrying UUIDs must serialize/deserialize the exact format.
- UUID index performance differs from `Long` and depends on generation strategy.

A tie-breaker only needs **uniqueness and deterministic ordering**, not temporal meaning.

## 55. Composite Primary Keys in JPA

A model with:

```java
@Embeddable
public class TenantOrderId
        implements java.io.Serializable {

    private String tenantId;
    private Long localId;

    // Constructor, equals/hashCode as required.
}
```

Entity:

```java
@Entity
public class TenantOrder {

    @EmbeddedId
    private TenantOrderId id;

    private LocalDateTime createdAt;
}
```

In Criteria:

```java
Root<TenantOrder> o = cq.from(TenantOrder.class);

cq.orderBy(
    cb.desc(o.get("createdAt")),
    cb.asc(o.get("id").get("tenantId")),
    cb.desc(o.get("id").get("localId"))
);
```

If filtering to exactly one tenant ID, `localId` suffices to break ties; if listing across tenants, include the `(tenantId, localId)` components.

**Do not assume an `@EmbeddedId` attribute can be used directly in `ORDER BY` as a single scalar across all providers/dialects** if portability matters. Sorting by individual ID components is clearer and much easier for writing keyset predicates.

## 56. Indexing and Sorting for Composite Keys

With primary key `(tenant_id, local_id)` and queries always filtering by tenant:

```sql
SELECT ...
FROM tenant_orders
WHERE tenant_id = ?
ORDER BY created_at DESC, local_id DESC
LIMIT 20;
```

Candidate index:

```sql
CREATE INDEX idx_tenant_orders_created_local
ON tenant_orders(tenant_id, created_at DESC, local_id DESC);
```

If aggregating across multiple tenants:

```sql
ORDER BY created_at DESC, tenant_id ASC, local_id DESC;
```

verify an index matching both filter and order; do not rely on an index over `local_id` alone to satisfy the full sort order.

Index choices must be driven by workload, table size, and the database planner.

## 57. Evaluating Large OFFSET Performance

Query:

```sql
SELECT id, created_at
FROM purchase_orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 100000;
```

may force the database to walk/discard many index entries or rows before returning 20 results. With additional `JOIN`s/filters, the cost grows further.

Keyset:

```sql
SELECT id, created_at
FROM purchase_orders
WHERE created_at < :lastTime
   OR (
       created_at = :lastTime
       AND id < :lastId
   )
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

typically has the opportunity to perform an index range scan near the cursor.

**Do not promise keyset is always faster**: with multiple sort expressions, `NULL` logic, CTEs, grouping, joins, or mismatched indexes, the query plan can still be heavy. Measure via `EXPLAIN` and latency on representative datasets.

## 58. Do Not Paginate After Loading a Large Java List

Anti-pattern:

```java
List<PurchaseOrder> all = em.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

all.sort(comparator);

List<PurchaseOrder> page =
    all.subList(offset, offset + pageSize);
```

Problems:

- Loads all entities into the JVM.
- Risks `OutOfMemoryError`.
- Fails to leverage database indexes.
- Java `Comparator` can differ from SQL collation/`NULL` semantics.
- DB data can change while processing.
- `subList` can exceed list bounds.

For large datasets, sort and paginate **in the database**. After fetching a page via SQL/JPQL, sort in Java only when **restoring the order already established by an earlier query**, such as after fetching by `ID IN`.

## 59. Keyset and Access Control

A cursor API:

```http
GET /orders?status=PAID&limit=20&cursor=...
```

must never treat a cursor as an authorization ticket to read data.

The server must:

1. Authenticate the caller.
2. Derive tenant/user scope from a trusted context.
3. Verify cursor integrity and version as needed.
4. Verify the cursor matches the requested filter/sort.
5. Re-apply tenant/authorization predicates on **every page**.
6. Return only permitted DTO fields.
7. Cap `pageSize` and rate-limit requests per policy.

Never pull a `tenantId` from inside the cursor into the query while bypassing the security context. Even a signed cursor could be stolen from another user; bind cursors to scope/user/tenant or enforce permissions independently.

## 60. Keyset and Filter Changes Between Pages

First page:

```text
status=PAID
ORDER BY createdAt DESC, id DESC
```

Client receives a cursor from the last row, then requests:

```text
status=CANCELLED&cursor=<old-cursor>
```

If the server allows this, the cursor no longer corresponds to a valid position in the new filtered list. Results may have gaps or confusing boundaries.

Simple policy:

- Bind each cursor to a **filter fingerprint**.
- When filters or sort change, require **starting back at page one**.
- Include sort definition version inside the cursor.
- Do not let clients pass cursors from one endpoint to another with different semantics.

You can hash a canonical representation of the filter/sort; normalize values consistently (JSON key order, timezone, case/collation) if using it for verification.

## 61. How to Test Deterministic Ordering

An integration test suite should deliberately seed **tied sort keys**:

```text
10 orders with identical createdAt
IDs: 10, 9, 8, 7, 6, 5, 4, 3, 2, 1
Page size: 3
```

Using:

```sql
ORDER BY created_at DESC, id DESC
```

expect:

- Page 1: `[10, 9, 8]`.
- Page 2: `[7, 6, 5]`.
- Page 3: `[4, 3, 2]`.
- Page 4: `[1]`.

Tests should assert **all IDs with zero duplicates and zero omissions across a static dataset**, not merely that each page has 3 items.

For keyset:

- Next page starts strictly after `[lastTime, lastId]`.
- Cursor itself is never repeated.
- No tied-timestamp rows are skipped.
- `hasNext` is accurate using `pageSize+1`.
- Cursor is rejected when sort/filter changes.
- Nullable keys follow explicit policy.
- Backward paging returns items in the expected display order.

### Especially: Test Against the Real Database

A simple H2 test may not accurately mirror production PostgreSQL/MySQL collation, `NULL` ordering, index selection, or SQL query plans. For critical queries, run integration tests on the target DBMS or an equivalent environment.

## 62. Testing Concurrency Differs from Testing Unique Sorting

There are two distinct test categories.

**Deterministic Ordering Tests**

- Static dataset.
- Many rows sharing `createdAt`.
- No concurrent writes.
- Expect exact IDs in exact order.

**Pagination Under Concurrent Writes Tests**

- Fetch page 1.
- Insert/delete/update rows.
- Fetch page 2.
- Verify the semantics the API commits to.

Do not set false expectations that a cursor must always return the initial snapshot when other writers can mutate sort keys or delete rows. Document the contract explicitly:

- Feed: "advance to rows after cursor per current state."
- Or export: "all rows existing at a snapshot."
- Or admin order list: "paging where rows may shift over time."

Different contracts can demand different architectures.

## 63. Paginating Very Large Tables with Duplicate Creation Timestamps

In batch-ingestion systems, thousands of records can receive identical timestamps due to:

- Capturing `now` once for an entire batch.
- Insufficient DB timestamp precision.
- Legacy data imports.
- Simultaneous event creation.
- Timezone conversions collapsing distinct instants onto the same value.

Therefore, never eyeball it and assume "`createdAt` is granular enough; collisions are rare."

Even with low collision probability, large datasets experience collisions routinely. **A unique tie-breaker eliminates reliance on probability.**

## 64. Common Pitfalls Table

| Symptom | Cause | Resolution |
|---|---|---|
| Page 2 contains an item from Page 1 on static data | Non-unique sort key | Add ID / composite unique tie-breaker |
| Order changes after creating an index | `ORDER BY` lacks tie-breaker | Define complete `ORDER BY`; never rely on physical order |
| `createdAt DESC` repeats IDs across pages | Tied timestamps | `createdAt DESC, id DESC` |
| `Pageable` passed yet results stay unstable | Sorted only by business field | Enforce unique tie-breaker in service |
| Sort order reversed from UI expectation | Put ID before business field | Preserve precedence: business first, ID last |
| Timestamp-only cursor skips tied rows | Cursor lacks unique key | Carry both timestamp and ID |
| `ASC` cursor uses `<` | Comparator mismatches sort direction | Use `>` for `ASC` branches |
| Mixed `ASC`/`DESC` drops rows | Wrong tuple comparison | Write proper lexicographic `OR` branches |
| Cursor repeats last item of previous page | Used `<=`/`>=` instead of strict comparison | Use `<`/`>` appropriately |
| ID tie-breaker present yet `JOIN` creates duplicates | To-many join multiplies result rows per root | `EXISTS`/`DISTINCT`/IDs first |
| `SELECT DISTINCT status ORDER BY id` fails | ID is meaningless after `DISTINCT` | Use appropriate group key/aggregate |
| Count is accurate yet page still repeats | Count does not govern ordering | Fix content query `ORDER BY` |
| 20 orders return fewer than 20 with collection fetch | Collection `JOIN` + pagination | Page IDs first, then fetch associations |
| Second query `IN (:ids)` returns wrong order | `IN` does not preserve input list order | Reorder by page IDs |
| `OFFSET` repeats on new `INSERT` | Rows shift position between requests | Keyset where suitable; define consistency policy |
| Keyset repeats when sorting by `updatedAt` | Mutable sort key | Use immutable key or snapshot strategy |
| Page never returns `NULL` rows | Cursor predicate ignores `NULL` | Define `NULL` rank and comparator |
| Accented names sort differently across DBs | Different collations | Pin/test collation; keep ID tie-breaker |
| Cursor timestamp truncated/rounded | Lost DB sort key precision | Serialize exact sort value |
| ID unique only per tenant yet multi-tenant query | Tie-breaker not unique across result set | Use composite key tuple |
| Tampered cursor accesses another tenant | Trusted cursor as authorization | Sign/verify token and enforce security predicates |
| Index still performs heavy sort | Index mismatches `WHERE`/`ORDER BY` | Check `EXPLAIN`, consider composite index |
| Very deep `OFFSET` is slow | DB skips many entries | Keyset or adjust UX/filters |
| API lets client sort by any field | Sort injection / unbounded complexity | Whitelist fields and directions |
| Backward cursor paging fails | Wrong reverse comparator/order | Filter before cursor, invert `ORDER BY`, reverse list |
| Old cursors break after sort policy change | Unversioned cursors | Version and invalidate old cursors |
| Using `id DESC` as "newest" with UUID v4 | UUIDs carry no temporal order | Sort by `createdAt` first; UUID only breaks ties |

## 65. Process for Designing Ordering on Every Paginated Endpoint

**Step 1 — Identify the Item Unit**

Is it a `PurchaseOrder`, `Customer`, `OrderLine`, aggregate DTO, or group row? This determines the unique key.

**Step 2 — Define Primary Business Sort**

For example: newest creation date, highest amount, or priority level.

**Step 3 — Append a Truly Unique Tie-Breaker**

Usually the entity ID; for composite keys, include all necessary components.

**Step 4 — Define Direction, NULL Placement, and Collation**

Do not leave these rules implicitly up to the database.

**Step 5 — Express ORDER BY in the Query**

JPQL, Criteria API, SQL, or Spring Data `Sort` must all carry the exact order.

**Step 6 — Decide Between OFFSET and Keyset**

Do you need random page jumping or infinite scroll? Is data highly volatile? Are sort keys immutable?

**Step 7 — If Keyset, Define Complete Cursor and Predicates**

Carry every required sort key; `WHERE` comparators must match `ORDER BY`, including `ASC`/`DESC`/`NULL`.

**Step 8 — Handle JOIN/DISTINCT/Grouping**

Ensure every result item has a unique key, not merely that a root entity somewhere has a primary key.

**Step 9 — Optimize Indexes and Authorization**

Add tenant/authorization predicates, consider indexes matching filter and sort; never trust cursors for access control.

**Step 10 — Test Duplicate Sort Keys and Concurrency**

Test with tied timestamps, verify pagination, test while records mutate, and document API guarantees.

Diagram:

```mermaid
flowchart TD
    A[List-returning endpoint] --> B[Choose item unit]
    B --> C[Business sort keys]
    C --> D[Append unique tie-breaker]
    D --> E[Define ASC DESC NULL collation]
    E --> F{Need random page numbers?}
    F -->|Yes| G[OFFSET and total ORDER BY]
    F -->|No| H[Keyset + full-key cursor]
    G --> I{Has to-many JOIN?}
    H --> I
    I -->|Yes| J[EXISTS / DISTINCT / paginate IDs]
    I -->|No| K[DTO/Entity query]
    J --> L[Separate count query if needed]
    K --> L
    L --> M[Verify indexes and authorization]
    M --> N[Test tied duplicates and concurrent writes]
```

## 66. Exercise 1: Fixing Unstable ORDER BY

Given query:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC
```

**Requirement:** design newest-first pagination with a unique tie-breaker.

Answer:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

`id` is a globally unique primary key, so it breaks ties for rows sharing `createdAt`.

## 67. Exercise 2: Cursor with Multiple Orders Sharing a Timestamp

Data:

```text
(09:00, 50)
(09:00, 49)
(09:00, 48)
(08:59, 70)
```

Sort: `createdAt DESC, id DESC`.

Page 1 size 2: `(09:00, 50)`, `(09:00, 49)`.

**Cursor:** `(09:00, 49)`.

**Page 2 predicate:**

```sql
WHERE created_at < '09:00'
   OR (created_at = '09:00' AND id < 49)
ORDER BY created_at DESC, id DESC
```

Results: `(09:00, 48)` then `(08:59, 70)`.

In real SQL, pass full timestamps rather than `'09:00'`; the example is shortened to highlight the comparator.

## 68. Exercise 3: Mixed Sort

Sort:

```sql
ORDER BY total_amount DESC, id ASC
```

Cursor: `(100000, 20)`.

**Requirement:** select rows coming after the cursor.

Answer:

```sql
WHERE total_amount < 100000
   OR (
       total_amount = 100000
       AND id > 20
   )
```

ID uses `>` because ID is sorted `ASC` even though `totalAmount` is `DESC`.

## 69. Exercise 4: Grouped Report

Report:

```sql
SELECT region, COUNT(*) AS total
FROM customers
GROUP BY region
ORDER BY total DESC;
```

**Requirement:** make group row ordering deterministic.

Answer:

```sql
SELECT region, COUNT(*) AS total
FROM customers
GROUP BY region
ORDER BY total DESC, region ASC;
```

Because `region` is the unique group key of each result row under this `GROUP BY`. If `region` is nullable, define `NULL` ordering appropriately and check database semantics; there is still at most one `NULL` group.

Do not add an arbitrary customer ID to `ORDER BY` after `GROUP BY region`.

## 70. Exercise 5: OFFSET Behavior on INSERT

Initial order: `[9, 8, 7, 6, 5, 4]`.

Page 1 size 3: `[9, 8, 7]`. Before page 2, row 10 is inserted, making the order `[10, 9, 8, 7, 6, 5, 4]`.

`OFFSET 3` returns: `[7, 6, 5]` — 7 is duplicated.

**Question:** `ORDER BY id DESC` was already present; why did it still fail?

**Answer:** `ORDER BY` already determined order, yet the dataset shifted between requests. Using keyset with `id < 7` when sorted by `id DESC` continues cleanly with `[6, 5, 4]` unaffected by `INSERT 10` ahead of the cursor. Still, if deletes/updates occur, address the consistency contract.

## 71. Exercise 6: JOIN Returning Multiple Rows per Order

A `PurchaseOrder` has 3 lines. The query joins `OrderLine`, yet the API needs one item per order.

**Question:** Is adding `ORDER BY o.createdAt DESC, o.id DESC, line.id DESC` enough?

**Answer:** No. It establishes deterministic order across the **joined rows**, yet still returns the same order 3 times. You need a query returning one row per order (`EXISTS`/`DISTINCT`/IDs) before paginating at the root level.

## 72. Exercise 7: Designing Spring Data Sort

Caller:

```java
PageRequest.of(
    1,
    20,
    Sort.by("totalAmount").descending()
);
```

**Problem:** multiple orders share the same `totalAmount`.

Answer:

```java
PageRequest.of(
    1,
    20,
    Sort.by(
        Sort.Order.desc("totalAmount"),
        Sort.Order.asc("id")
    )
);
```

Another option is `id DESC` if policy prefers. Just ensure the direction stays consistent across UX, queries, and cursors.

## 73. Exercise 8: NULL Ordering

A query sorts by nullable `paidAt` and ID.

**Question:** Why can behavior differ between two databases?

**Answer:** Default `NULL` placement can differ; specify `NULLS FIRST`/`LAST` per dialect or a `CASE` null rank. With keyset, the cursor predicate must also handle the `NULL` group and strict ID comparison.

## 74. Exercise 9: Changing Sort After Receiving a Cursor

A client gets a cursor under `createdAt DESC, id DESC`, then requests `totalAmount ASC`.

**Answer:** The old cursor no longer matches the comparator. The server must reject the mismatched cursor or restart from page one, never reusing `lastCreatedAt`/`lastId` as a position in the new sort.

## 75. Exercise 10: API with Composite IDs

In a system where each tenant has local IDs 1, 2, 3..., an admin query can view multiple tenants.

**Question:** Is `ORDER BY createdAt DESC, localId DESC` unique?

**Answer:** No. Two tenants can have the same `localId` and timestamp. Include `tenantId` in the tie-breaker: `ORDER BY createdAt DESC, tenantId ASC, localId DESC`, assuming `(tenantId, localId)` is unique.

## 76. Code Review Checklist

When reviewing a PR that adds pagination, ask:

- Does the query have an `ORDER BY`?
- Are the `ORDER BY` keys unique on **the final result**?
- Which primary/unique key breaks ties?
- Are sort directions/`NULL` order/collation explicit?
- If using `Pageable`, does the service enforce a sort policy rather than blindly trusting the request?
- If using DTOs, are cursor keys included in the internal projection?
- If joining to-many, can an item duplicate before pagination?
- If the count query has a `JOIN`, is the count inflated?
- If fetching collections, is pagination happening in the DB or in RAM?
- If using keyset, does the cursor predicate match `ORDER BY` 100%?
- If mixing `DESC`/`ASC`, is each criterion's comparison sign correct?
- If sort keys are nullable, does the cursor handle `NULL`s?
- Is there an index matching filter + `ORDER BY`?
- Are tenant/authorization predicates enforced on every page?
- Can sort keys be mutated between requests?
- Does the API document consistency expectations under concurrent writes?
- Are there tests with duplicate sort keys?

This checklist prevents logic bugs before SQL tuning; a fast query returning duplicated or missing pages is still wrong.

## 77. Summary

**Designing deterministic ordering with a unique tie-breaker** is the foundation of every reliable relational pagination mechanism.

For a `PurchaseOrder` table with primary key `id`:

```sql
-- Missing tie-breaker: not a total order.
ORDER BY created_at DESC

-- Total order over orders:
ORDER BY created_at DESC, id DESC
```

In JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenant
ORDER BY o.createdAt DESC, o.id DESC
```

In Criteria:

```java
cq.orderBy(
    cb.desc(root.get("createdAt")),
    cb.desc(root.get("id"))
);
```

In Spring Data:

```java
PageRequest.of(
    pageIndex,
    pageSize,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
```

With keyset/cursor, use those exact same keys:

```sql
WHERE created_at < :lastCreatedAt
   OR (
       created_at = :lastCreatedAt
       AND id < :lastId
   )
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
```

Key takeaways:

1. **`ORDER BY` may be insufficient if keys are not unique.** Append a unique tie-breaker.
2. **The unique tie-breaker must match the item unit**, not necessarily the primary key of an arbitrary joined table.
3. **Determinism in static datasets differs from cross-request consistency**: concurrent `INSERT`/`DELETE`/`UPDATE` still affects `OFFSET` and sometimes keyset.
4. **Cursors must carry all sort keys and use correctly oriented comparators** for `ASC`, `DESC`, mixed directions, and `NULL`s.
5. **DTO projections do not solve ordering automatically; `Pageable` does not know unique keys**. Design `ORDER BY` at the query/service layer.
6. **`DISTINCT`, `GROUP BY`, and to-many `JOIN`s must be handled before paginating** so each item holds a single clear slot.
7. **Paginating with collection fetches usually requires splitting the ID query and the fetch query**; unique tie-breakers do not fix row multiplication.
8. **Indexes aid performance, not replace the `ORDER BY` contract**.
9. **Security predicates, cursor integrity, and sort whitelists** must be enforced across every page.
10. **Testing with duplicate sort values** is the most direct way to catch missing tie-breakers.

When total ordering is designed properly, DTOs and pagination in JPA yield consistent, predictable results even when many records share timestamps, priorities, or amounts. And when traversing large datasets via cursors, **the unique tie-breaker is the exact link connecting `ORDER BY` to accurately reading after the last row**.
