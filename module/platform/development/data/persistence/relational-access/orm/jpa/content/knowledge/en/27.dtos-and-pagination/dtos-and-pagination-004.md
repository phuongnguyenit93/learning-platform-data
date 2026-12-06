# Pagination with setFirstResult and setMaxResults in JPA

In a Jakarta Persistence (JPA) application, querying hundreds of thousands of orders or products just to display 20 rows on a screen is wasteful and unnecessary. **Pagination** limits the number of results the application receives per read, supporting list UIs, reports, admin screens, and APIs.

JPA provides two methods on `Query` and `TypedQuery` to perform **offset-based pagination**:

~~~java
query.setFirstResult(40);
query.setMaxResults(20);
~~~

Here:

- `setFirstResult(40)`: skips the **first 40 results** in the query's order.
- `setMaxResults(20)`: retrieves **at most 20 results** starting from that position.
- If the list has fewer than 60 results, the returned page may contain fewer than 20 rows.
- If no results exist at the starting position, `getResultList()` returns an empty list.

These two methods do not by themselves establish **sort order**, **total record count**, **page count**, **access permissions**, or **stability when data changes**. To paginate properly, combine them with a deterministic `ORDER BY`, consistent filters, and an appropriate counting or page-navigation strategy.

This lesson focuses on using `setFirstResult` and `setMaxResults` with JPQL, Criteria API, Native SQL, and DTO projections; it also explains pitfalls such as N+1 queries, collection `JOIN FETCH`, `DISTINCT`, `GROUP BY`, performance of large offsets, cross-page consistency, and testing.

## 1. What Problem Does Pagination Solve?

Suppose the database has 125 orders matching a condition:

~~~text
125 orders after WHERE and ORDER BY
    |
    +-- Page 1: rows 0   -> 19
    +-- Page 2: rows 20  -> 39
    +-- Page 3: rows 40  -> 59
    +-- Page 4: rows 60  -> 79
    +-- Page 5: rows 80  -> 99
    +-- Page 6: rows 100 -> 119
    +-- Page 7: rows 120 -> 124 (only 5)
~~~

A page has `size = 20`; only the last page may return fewer than 20.

Using a **0-based page index** convention:

| Page Shown to User | `pageIndex` | `setFirstResult` | `setMaxResults` | Max Rows |
| --- | ---: | ---: | ---: | ---: |
| Page 1 | 0 | 0 | 20 | 20 |
| Page 2 | 1 | 20 | 20 | 20 |
| Page 3 | 2 | 40 | 20 | 20 |
| Page 4 | 3 | 60 | 20 | 20 |
| Page 7 | 6 | 120 | 20 | 5 |

`setMaxResults(20)` remains 20 on the last page. It expresses a **limit**, not a mandatory exact number of elements to return.

### Why Not Load Everything and Slice the List?

Avoid:

~~~java
List<PurchaseOrder> all = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

List<PurchaseOrder> page =
    all.subList(40, Math.min(60, all.size()));
~~~

This forces the database to send the entire list, JPA instantiates many managed entities, and the application holds them in RAM. `subList` slices in Java **only after the query/loading cost has already been paid**.

The right approach is to apply limits directly on the JPA query:

~~~java
List<PurchaseOrder> page = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "ORDER BY o.id",
        PurchaseOrder.class)
    .setFirstResult(40)
    .setMaxResults(20)
    .getResultList();
~~~

The provider typically pushes pagination down to SQL per dialect or uses an equivalent mechanism; still, inspect the actual SQL, especially for queries with collection fetch joins or complex structures.

## 2. The Two Core APIs and Parameter Meanings

Typical calls:

~~~java
TypedQuery<PurchaseOrder> q = em.createQuery(
    "SELECT o FROM PurchaseOrder o ORDER BY o.id",
    PurchaseOrder.class
);

q.setFirstResult(20);
q.setMaxResults(10);

List<PurchaseOrder> result = q.getResultList();
~~~

The two methods:

~~~java
Query setFirstResult(int startPosition);
Query setMaxResults(int maxResult);
~~~

`TypedQuery<T>` exposes corresponding methods returning the typed `TypedQuery` for chaining.

### setFirstResult

`startPosition` is the **0-based starting position** in the ordered query result set:

- `0`: start from the first result.
- `10`: skip the first ten results.
- `100`: start at the 101st result in everyday counting.

Do not pass the page number into `setFirstResult` unless the page size is exactly 1.

### setMaxResults

`maxResult` is the **maximum number of results to retrieve**, not the index of the last result:

- `10`: return at most ten results.
- `20`: return at most twenty results.
- `0`: limit to zero results; valid as a non-negative argument per API, though usually unhelpful for a UI page.

Negative values are invalid and the API may throw `IllegalArgumentException`.

### Default Values

If `setFirstResult` is not called, the query starts at position 0. If `setMaxResults` is not called, there is no application-imposed page limit; `getMaxResults()` typically reports `Integer.MAX_VALUE` per the JPA contract.

Thus, **omitting `setMaxResults` does not default to fetching 20 items**. A public API should enforce an explicit page size limit.

## 3. Formula from Page Number to Offset

With a 0-based page index:

\[
\text{offset} = \text{pageIndex} \times \text{pageSize}
\]

Then:

~~~java
query.setFirstResult(pageIndex * pageSize);
query.setMaxResults(pageSize);
~~~

Example:

~~~text
pageIndex = 3
pageSize  = 25

offset    = 3 * 25 = 75
limit     = 25

-> fetch at most 25 results, skipping the first 75.
~~~

### 1-Based Page Numbering in UIs

Users typically see "Page 1, 2, 3...", while backend code conveniently uses `pageIndex = 0, 1, 2...`.

If a request accepts a 1-based `pageNumber`:

~~~java
int pageIndex = pageNumber - 1;
int offset = pageIndex * pageSize;
~~~

Validate `pageNumber >= 1` **before subtracting 1**. Never mistakenly compute `pageNumber * size`, as the first displayed page would skip an entire page of data.

### Offset Is Not an ID Number

`setFirstResult(100)` does not mean "get `Orders` with ID starting from 100." It means **skip 100 rows in the query result**, regardless of whether IDs are 1, 4, 100, 1000, or UUIDs.

That is why an `ORDER BY` clause matters more than how entity IDs are numbered.

## 4. Preventing Integer Overflow When Multiplying Page by Size

The expression:

~~~java
int offset = pageIndex * pageSize;
~~~

can **overflow `int`** if either input is large. Even though normal users only view a few pages, APIs must not trust arbitrary inputs.

A safe helper:

~~~java
public static int offsetOf(
        int pageIndex,
        int pageSize) {

    if (pageIndex < 0) {
        throw new IllegalArgumentException(
            "pageIndex must be >= 0");
    }

    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException(
            "pageSize must be in [1, 100]");
    }

    long offset = (long) pageIndex * pageSize;

    if (offset > Integer.MAX_VALUE) {
        throw new IllegalArgumentException(
            "Offset exceeds JPA int limit");
    }

    return (int) offset;
}
~~~

### Why Compute Using long?

JPA takes an `int` parameter for `setFirstResult`, yet the multiplication should be done in `long` first to detect threshold breaches without overflow.

Avoid:

~~~java
long offset = (long) (pageIndex * pageSize);
~~~

because the multiplication occurs in `int` **before casting to `long`**. Cast before multiplying:

~~~java
long offset = (long) pageIndex * pageSize;
~~~

### Page Size Cap Is an Application Policy

`pageSize <= 100` is just an example API policy. JPA does not enforce a universal limit of 100. For internal exports, page size can differ while still balancing memory, latency, database load, and response size.

## 5. ORDER BY Is Essential for Pagination

The query:

~~~jpql
SELECT o FROM PurchaseOrder o
~~~

does not guarantee rows are returned in any fixed order. The database can switch execution plans, pick a different index, or distribute results differently as data changes.

Applying:

~~~java
query.setFirstResult(0).setMaxResults(20);
~~~

to a query without `ORDER BY` leaves "the first 20 rows" **non-deterministic**.

### Proper Example

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.placedAt DESC, o.id DESC
~~~

Meaning:

1. Most recently placed orders appear first.
2. If two orders share the same `placedAt`, the one with the larger ID comes first.
3. `id` is a unique key, establishing an explicit order for timestamp ties.

**Never paginate over an unspecified order.**

## 6. Tie-Breaker: Why Sorting by Date Alone Is Insufficient

Suppose we have orders:

| ID | placedAt |
| ---: | --- |
| 101 | 2027-06-01 09:00 |
| 102 | 2027-06-01 09:00 |
| 103 | 2027-06-01 09:00 |
| 104 | 2027-06-01 08:59 |

If the query only specifies:

~~~jpql
ORDER BY o.placedAt DESC
~~~

the first three orders tie on `placedAt`. The DBMS does not promise any relative order among 101, 102, and 103. When paginating with size 2, different executions can order the tied group differently, risking duplicates or omissions across pages.

Add:

~~~jpql
ORDER BY o.placedAt DESC, o.id DESC
~~~

to create a total order when IDs are unique.

### A Tie-Breaker Does Not Solve Concurrent Modifications

Even with a deterministic `ORDER BY`, a new `Order` inserted at the top between two reads still shifts offsets. A tie-breaker resolves **ordering ambiguity on a static dataset**, rather than turning separate requests into a single snapshot.

## 7. Example Entity Model

We use an order model:

~~~text
Customer (1) ------ (N) PurchaseOrder (1) ------ (N) OrderLine
  id                       id                         id
  name                     tenantId                   order_id
  email                    placedAt                   sku
                           status                     quantity
                           totalAmount                lineTotal
                           customer_id
~~~

A `PurchaseOrder` belongs to one `Customer`. Each order can have multiple `OrderLine`s. `totalAmount` on `Order` is a **business-maintained stored total**, not recalculated from current SKU prices on every read.

### 7.1. Customer

~~~java
package com.example.shop;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

### 7.2. Order Status

~~~java
package com.example.shop;

public enum OrderStatus {
    PENDING,
    PAID,
    SHIPPED,
    CANCELLED
}
~~~

### 7.3. PurchaseOrder

~~~java
package com.example.shop;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public Instant getPlacedAt() {
        return placedAt;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
~~~

### 7.4. OrderLine

~~~java
package com.example.shop;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "line_total", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal lineTotal;

    protected OrderLine() {
    }
}
~~~

### Sample Data

| Order ID | Tenant | Customer | placedAt | Status | totalAmount |
| ---: | ---: | --- | --- | --- | ---: |
| 105 | 10 | An | 2027-06-03 14:10 | PAID | 800.000 |
| 104 | 10 | Binh | 2027-06-03 14:08 | PAID | 350.000 |
| 103 | 10 | An | 2027-06-02 10:15 | PENDING | 200.000 |
| 102 | 10 | Chi | 2027-06-01 09:00 | PAID | 450.000 |
| 101 | 10 | Binh | 2027-06-01 09:00 | PAID | 150.000 |
| 901 | 20 | An | 2027-06-03 14:11 | PAID | 900.000 |

With `tenant=10`, `status=PAID`, sorted by `placedAt DESC, id DESC`, the logical sequence is:

~~~text
[105, 104, 102, 101]
~~~

Choosing `pageIndex=1`, `size=2`:

~~~text
offset=2, limit=2 -> [102, 101]
~~~

Order 901 **does not appear** even though it has the newest timestamp, because it does not belong to the authorized tenant.

## 8. Complete JPQL TypedQuery Example

Find `PAID` orders in the current tenant, 20 orders per page:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.util.List;

public List<PurchaseOrder> findPaidOrders(
        EntityManager em,
        long tenantId,
        int pageIndex,
        int pageSize) {

    int offset = offsetOf(pageIndex, pageSize);

    TypedQuery<PurchaseOrder> query = em.createQuery(
        "SELECT o " +
        "FROM PurchaseOrder o " +
        "WHERE o.tenantId = :tenantId " +
        "AND o.status = :status " +
        "ORDER BY o.placedAt DESC, o.id DESC",
        PurchaseOrder.class
    );

    return query
        .setParameter("tenantId", tenantId)
        .setParameter("status", OrderStatus.PAID)
        .setFirstResult(offset)
        .setMaxResults(pageSize)
        .getResultList();
}
~~~

`offsetOf(...)` is from Section 4. In real applications, `tenantId` must come from a trusted authentication context, not unverified client-supplied requests.

### Why Use TypedQuery?

`TypedQuery<PurchaseOrder>` gives the Java result type `PurchaseOrder`, avoiding casting each element from `Object`. It **does not** automatically solve N+1, transactions, or pagination consistency.

### Why Use Named Parameters?

`:tenantId` and `:status` are bound via `setParameter(...)`. Request values must never be concatenated directly into JPQL strings. Sort structure must be controlled separately, as field names and `ASC`/`DESC` are not simple data values to bind arbitrarily.

### Should Entities Be Returned to List UIs?

Possibly, if the service needs to perform further operations on managed entities. However, if the API only displays a few columns, **DTO projection** generally clarifies the contract and reduces lazy-loading risk. The next section illustrates this.

## 9. Paginating DTO Projections

The screen only needs:

~~~text
Order ID | Placed At | Status | Customer | Total Amount
~~~

There is no need to return an object graph containing `Order`, `Customer`, and all `OrderLine`s.

Create a DTO:

~~~java
package com.example.shop.dto;

import com.example.shop.OrderStatus;
import java.math.BigDecimal;
import java.time.Instant;

public record OrderListRow(
        Long id,
        Instant placedAt,
        OrderStatus status,
        String customerName,
        BigDecimal totalAmount) {
}
~~~

The DTO uses a Java `record` (Java 16+); for older Java versions, replace with a POJO having a compatible constructor.

JPQL constructor expression:

~~~java
TypedQuery<OrderListRow> query = em.createQuery(
    "SELECT NEW com.example.shop.dto.OrderListRow(" +
    "o.id, o.placedAt, o.status, c.name, o.totalAmount) " +
    "FROM PurchaseOrder o JOIN o.customer c " +
    "WHERE o.tenantId = :tenantId " +
    "AND o.status = :status " +
    "ORDER BY o.placedAt DESC, o.id DESC",
    OrderListRow.class
);

List<OrderListRow> page = query
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.PAID)
    .setFirstResult(offsetOf(pageIndex, pageSize))
    .setMaxResults(pageSize)
    .getResultList();
~~~

### DTOs and Pagination Complement Each Other

- `setFirstResult`/`setMaxResults` limit **the number of result rows**.
- `SELECT NEW ...` limits **the values materialized into Java results**.
- `JOIN o.customer c` lets you select `c.name` directly, without creating a full entity graph where a serializer calls `order.getCustomer()`.
- `ORDER BY o.placedAt DESC, o.id DESC` ensures deterministic ordering with a tie-breaker.

**DTOs are not managed entities.** Changing `OrderListRow.totalAmount` (if the DTO were mutable) does not trigger dirty checking to update `PurchaseOrder` in the database.

### DTOs Do Not Magically Make Slow Queries Fast

If a query joins multiple collections or runs heavy subqueries/aggregates, the DTO still has to wait for the database to finish that work. However, DTOs avoid loading unused attributes/associations and establish a clean read contract.

## 10. Query.count and Page Metadata

The UI often needs:

~~~text
Page 3 / 7
Total 125 orders
Has next page: Yes
~~~

`setFirstResult` and `setMaxResults` **do not automatically return the total matching row count**. You must execute a separate `COUNT` query or use a navigation pattern that does not require a total.

Example:

~~~java
Long total = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.tenantId = :tenantId " +
        "AND o.status = :status",
        Long.class)
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
~~~

`COUNT(o)` in JPQL returns `Long`. Do not cast to `Integer` by default, as the count may exceed `int` range.

### Count Queries Do Not Need ORDER BY

A query returning only a total:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE ...
~~~

does not need to sort all `Orders` before counting. Do not copy `ORDER BY` from the page query into the count query when it serves no counting purpose.

### Do Not Apply Pagination to the Count Query

If code does:

~~~java
countQuery.setFirstResult(40);
countQuery.setMaxResults(20);
~~~

it defeats counting the entire filtered set. An aggregate count usually returns **one row**; paginating that single scalar row can even yield an empty result when offset > 0.

**`COUNT` must count the entire filtered dataset**, not only the rows on the current page.

## 11. Computing totalPages and hasNext Correctly

Suppose:

~~~text
totalElements = 125
pageSize = 20
~~~

Number of pages:

\[
\text{totalPages} = \left\lceil \frac{\text{totalElements}}{\text{pageSize}} \right\rceil
\]

Avoid blindly adding `size - 1` to `long total` when it could overflow `long`. Compute using quotient and remainder:

~~~java
public static long totalPages(
        long totalElements, int pageSize) {

    if (totalElements < 0) {
        throw new IllegalArgumentException(
            "totalElements must be non-negative");
    }
    if (pageSize <= 0) {
        throw new IllegalArgumentException(
            "pageSize must be positive");
    }

    long pages = totalElements / pageSize;
    if (totalElements % pageSize != 0) {
        pages++;
    }
    return pages;
}
~~~

Result:

~~~text
125 / 20 = 6 remainder 5
totalPages = 7
~~~

For `totalElements=0`, the function returns `totalPages=0`. Some UIs want to display "Page 1/1" for an empty result; that is a **UI convention** and should stay separate from calculating data-bearing page counts.

### HasNext

When total is available:

~~~java
long offset = (long) pageIndex * pageSize;
boolean hasNext =
    offset + rows.size() < totalElements;
~~~

If `rows` is empty on an out-of-range page, the condition above should align with request metadata semantics. You can alternatively compute `hasNext` using the theoretical end position of the page when desired:

~~~java
boolean hasNext =
    offset + pageSize < totalElements;
~~~

For valid pages on static data, both yield the same result when the page is full. When data changes between count and page or requests go out of bounds, define clear API semantics.

## 12. DTO for Paginated Responses

An API may return:

~~~json
{
  "content": [
    {
      "id": 105,
      "placedAt": "2027-06-03T07:10:00Z",
      "status": "PAID",
      "customerName": "An",
      "totalAmount": 800000.00
    }
  ],
  "pageIndex": 0,
  "pageSize": 20,
  "totalElements": 125,
  "totalPages": 7,
  "hasNext": true
}
~~~

This is an **illustrative API structure**, not a JSON object generated automatically by JPA.

A generic Java record:

~~~java
package com.example.shop.dto;

import java.util.List;

public record PageResult<T>(
        List<T> content,
        int pageIndex,
        int pageSize,
        long totalElements,
        long totalPages,
        boolean hasNext) {

    public PageResult {
        content = List.copyOf(content);
    }
}
~~~

Service:

~~~java
List<OrderListRow> rows =
    repository.findOrderRows(tenantId, status, page, size);
long total =
    repository.countOrderRows(tenantId, status);

long pages = totalPages(total, size);
long offset = (long) page * size;
boolean hasNext = offset + size < total;

PageResult<OrderListRow> response =
    new PageResult<>(
        rows, page, size, total, pages, hasNext);
~~~

If `rows` and `total` execute as two separate SQL statements, they may observe **two different snapshots** depending on transaction isolation. Metadata tables do not guarantee total always matches the page exactly in a system under concurrent updates.

## 13. Multi-Filter Queries Must Stay Consistent with COUNT

Suppose the user searches:

~~~text
tenantId = 10
status = PAID
placedAt >= from
placedAt < to
customerName contains "an"
~~~

The page query must apply all these conditions before `ORDER BY` and pagination.

If the count query forgets the `customerName` condition, the UI may display:

~~~text
5 orders on current page,
but totalElements = 10,000
~~~

even though only 5 orders actually match the full filter.

### Rule

> The page query's filters and the count query's filters must have identical semantics; only `SELECT`, `ORDER BY`, and pagination differ where appropriate.

Two JPQL examples:

~~~jpql
-- Page query
SELECT NEW com.example.shop.dto.OrderListRow(
    o.id, o.placedAt, o.status, c.name, o.totalAmount
)
FROM PurchaseOrder o JOIN o.customer c
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND o.placedAt >= :fromInclusive
  AND o.placedAt < :toExclusive
  AND LOWER(c.name) LIKE :customerPattern
ORDER BY o.placedAt DESC, o.id DESC
~~~

~~~jpql
-- COUNT query
SELECT COUNT(o)
FROM PurchaseOrder o JOIN o.customer c
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND o.placedAt >= :fromInclusive
  AND o.placedAt < :toExclusive
  AND LOWER(c.name) LIKE :customerPattern
~~~

There is no need to `JOIN Customer` in the count query if no filter or logic references `Customer`, though in this example it is required for the `c.name` condition.

### Distinguishing Filtering from Fetching

Joining to filter on `Customer` name does not mean you need `JOIN FETCH` for the entire `Customer`. With DTO projection, we simply select `c.name`.

Never copy collection `JOIN FETCH` clauses into the count query. Count needs to count root entities, not initialize an object graph.

## 14. Complete Paged DTO Service Using Criteria API

When optional filters grow, the Criteria API helps build both the page query and count query from shared logic, while still creating separate `Root`s and `Predicate`s for each query.

Filter definition:

~~~java
package com.example.shop.dto;

import com.example.shop.OrderStatus;
import java.time.Instant;

public record OrderFilter(
        OrderStatus status,
        Instant fromInclusive,
        Instant toExclusive) {
}
~~~

Service using `CriteriaBuilder`:

~~~java
package com.example.shop;

import com.example.shop.dto.OrderFilter;
import com.example.shop.dto.OrderListRow;
import com.example.shop.dto.PageResult;
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public class OrderPageService {

    private final EntityManager em;

    public OrderPageService(EntityManager em) {
        this.em = em;
    }

    public PageResult<OrderListRow> findPage(
            long tenantId,
            OrderFilter filter,
            int pageIndex,
            int pageSize) {

        int offset = offsetOf(pageIndex, pageSize);
        validate(tenantId, filter);

        CriteriaBuilder cb = em.getCriteriaBuilder();

        // Page content query.
        CriteriaQuery<OrderListRow> dataQuery =
            cb.createQuery(OrderListRow.class);
        Root<PurchaseOrder> o = dataQuery.from(
            PurchaseOrder.class);
        Join<PurchaseOrder, Customer> c =
            o.join("customer");

        dataQuery.select(cb.construct(
            OrderListRow.class,
            o.get("id"),
            o.get("placedAt"),
            o.get("status"),
            c.get("name"),
            o.get("totalAmount")
        ));

        dataQuery.where(
            createRestrictions(cb, o, tenantId, filter)
        );
        dataQuery.orderBy(
            cb.desc(o.get("placedAt")),
            cb.desc(o.get("id"))
        );

        List<OrderListRow> content =
            em.createQuery(dataQuery)
                .setFirstResult(offset)
                .setMaxResults(pageSize)
                .getResultList();

        // Count query, with fresh Root/Predicates.
        CriteriaQuery<Long> countQuery =
            cb.createQuery(Long.class);
        Root<PurchaseOrder> countRoot =
            countQuery.from(PurchaseOrder.class);

        countQuery.select(cb.count(countRoot));
        countQuery.where(
            createRestrictions(
                cb, countRoot, tenantId, filter)
        );

        long total = em.createQuery(countQuery)
            .getSingleResult();

        long pages = totalPages(total, pageSize);
        boolean hasNext =
            (long) offset + pageSize < total;

        return new PageResult<>(
            content,
            pageIndex,
            pageSize,
            total,
            pages,
            hasNext
        );
    }

    private static Predicate createRestrictions(
            CriteriaBuilder cb,
            Root<PurchaseOrder> order,
            long tenantId,
            OrderFilter filter) {

        List<Predicate> predicates = new ArrayList<>();

        // Access control predicate: must not be omitted.
        predicates.add(cb.equal(
            order.get("tenantId"), tenantId));

        if (filter.status() != null) {
            predicates.add(cb.equal(
                order.get("status"), filter.status()));
        }

        if (filter.fromInclusive() != null) {
            predicates.add(cb.greaterThanOrEqualTo(
                order.<Instant>get("placedAt"),
                filter.fromInclusive()));
        }

        if (filter.toExclusive() != null) {
            predicates.add(cb.lessThan(
                order.<Instant>get("placedAt"),
                filter.toExclusive()));
        }

        return cb.and(
            predicates.toArray(Predicate[]::new));
    }

    private static void validate(
            long tenantId,
            OrderFilter filter) {

        if (tenantId <= 0 || filter == null) {
            throw new IllegalArgumentException(
                "Invalid tenantId/filter");
        }

        Instant from = filter.fromInclusive();
        Instant to = filter.toExclusive();

        if (from != null && to != null
                && !from.isBefore(to)) {
            throw new IllegalArgumentException(
                "Time range must have from < to");
        }
    }

    private static int offsetOf(
            int pageIndex, int size) {

        if (pageIndex < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "Invalid page index or page size");
        }

        long offset = (long) pageIndex * size;
        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Offset exceeds limit");
        }

        return (int) offset;
    }

    private static long totalPages(
            long total, int size) {

        return total / size +
            (total % size == 0 ? 0 : 1);
    }
}
~~~

### Design Analysis

1. `tenantId` is a **mandatory** condition present in both data and count queries.
2. `OrderFilter` attributes add restrictions only when non-null.
3. `createRestrictions(...)` receives the `Root<PurchaseOrder>` created by the **current query**.
4. The data query uses a DTO constructor without fetching the `lines` collection.
5. The count query only counts `PurchaseOrder` roots and has no `ORDER BY`.
6. `setFirstResult`/`setMaxResults` apply only to the page query.
7. Sorting uses two attributes with ID as the tie-breaker.
8. Page inputs and date range are validated before running SQL.

**Never reuse the exact same `Predicate` object from `dataQuery` in `countQuery`.** `Predicate`s reference a specific `Root`/Criteria tree. Reuse only the **logic builder function**, constructing fresh nodes on each query's own `Root`.

### Example Assumptions

Code uses Java 17+ for records and `Predicate[]::new`. To run in a real project, you need an `EntityManager` bound properly to a persistence context/transaction and configured JPA/provider. The service is read-only, yet the two queries do not automatically share the same snapshot under concurrent updates.

## 15. When Queries Return Entities, Is a Fetch Graph Needed?

A query returning:

~~~java
TypedQuery<PurchaseOrder> q =
    em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.tenantId = :tenant " +
        "ORDER BY o.id",
        PurchaseOrder.class);
~~~

Each `PurchaseOrder` has `customer` and `lines`. Associations may be `LAZY`; the page query **does not necessarily load them**.

If the UI calls `order.getCustomer().getName()` for 20 `Orders`, it can trigger extra `SELECT`s. Solutions:

- Prefer DTOs if only `customerName` is needed.
- Or use `JOIN FETCH o.customer` when managed `Order` and `Customer` are needed.
- Or an entity graph per use case.
- Consider batch fetching if multiple lazy associations must be loaded within one context.

### To-One Fetches Usually Fit Pagination Better Than To-Many

With `@ManyToOne`, one `Order` references at most one `Customer`, so joining `Customer` does not multiply `Order` roots the way joining a multi-element collection does. Still, check optionality/`INNER` vs `LEFT` join and filter predicates.

With `@OneToMany` `lines`, a fetch join can multiply rows and break pagination or become very expensive.

## 16. The Biggest Trap: Collection JOIN FETCH + setMaxResults

An easy-to-write query:

~~~java
List<PurchaseOrder> page = em.createQuery(
        "SELECT DISTINCT o " +
        "FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines " +
        "WHERE o.tenantId = :tenantId " +
        "ORDER BY o.id",
        PurchaseOrder.class)
    .setParameter("tenantId", tenantId)
    .setFirstResult(0)
    .setMaxResults(10)
    .getResultList();
~~~

The author expects **10 `Orders` with all their `OrderLine`s**, yet the joined data looks like:

~~~text
Order#1 + Line#1
Order#1 + Line#2
Order#1 + Line#3
Order#2 + Line#4
Order#2 + Line#5
...
~~~

One `Order` can produce **multiple SQL rows**. If the database applies `LIMIT` to the joined rows, fetching 10 rows may contain only 3 `Orders` and truncate a collection midway.

The provider might:

- Paginate in memory after loading many rows.
- Emit a warning or reject it to avoid incorrect results.
- Use a different SQL strategy depending on version/dialect.

Do not assume every JPA stack supports accurate, efficient root pagination alongside a collection fetch join.

### SELECT DISTINCT Does Not Erase Fan-Out Nature

`DISTINCT o` deduplicates the root entity list, but in the JDBC result set the line columns keep rows distinct. `DISTINCT` neither turns a one-to-many relationship into one-to-one nor ensures `LIMIT`/`OFFSET` is applied to root count before `FETCH`.

### Do Not Fix It by "Padding pageSize"

You cannot predict how many joined rows are needed to get 10 `Orders` because each `Order` has a different number of `lines`. Calling `setMaxResults(100)` and trimming back to 10 is unreliable.

## 17. Solution: Paginate IDs First, Fetch Collections Afterward

When a service needs 20 root `Orders` along with their `lines`:

**Step 1: paginate the `Order` IDs.**

~~~java
List<Long> ids = em.createQuery(
        "SELECT o.id " +
        "FROM PurchaseOrder o " +
        "WHERE o.tenantId = :tenant " +
        "AND o.status = :status " +
        "ORDER BY o.placedAt DESC, o.id DESC",
        Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("status", OrderStatus.PAID)
    .setFirstResult(offsetOf(pageIndex, pageSize))
    .setMaxResults(pageSize)
    .getResultList();
~~~

**Step 2: fetch entities for the selected IDs, without pagination on the collection `JOIN`.**

~~~java
if (ids.isEmpty()) {
    return List.of();
}

List<PurchaseOrder> orders = em.createQuery(
        "SELECT DISTINCT o " +
        "FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines " +
        "WHERE o.tenantId = :tenant " +
        "AND o.id IN :ids",
        PurchaseOrder.class)
    .setParameter("tenant", tenantId)
    .setParameter("ids", ids)
    .getResultList();
~~~

Notes:

- `IN :ids` represents a set and **does not guarantee returned order** matches Step 1's ID list.
- If the API must preserve order, re-sort using the recorded ID order.
- The ID set has size at most `pageSize`, avoiding giant `IN` lists.
- Step 1 must include proper authorization filters; Step 2 should retain the tenant scope to avoid logic slips.
- In practice, combine status/date conditions if records can change between queries and define a consistency policy.

### Restoring Page Order

~~~java
Map<Long, PurchaseOrder> byId = new HashMap<>();
for (PurchaseOrder order : orders) {
    byId.put(order.getId(), order);
}

List<PurchaseOrder> ordered = new ArrayList<>();
for (Long id : ids) {
    PurchaseOrder order = byId.get(id);
    if (order != null) {
        ordered.add(order);
    }
}
~~~

This code assumes imports `java.util.Map`, `HashMap`, `ArrayList`, `List`. If data is modified/deleted between Step 1 and Step 2, an ID may no longer be returned; **do not hide this by duplicating data or inconsistently pulling rows from another page**.

## 18. Another Kind of JOIN: Filtering by Collection Without FETCH

Suppose we need `Orders` having an `OrderLine` whose `sku` belongs to a set of SKUs:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku IN :skus
ORDER BY o.id
~~~

If an `Order` has two matching `lines`, the query can yield two rows for the same `Order`. When applying `setFirstResult`/`setMaxResults`, decide whether **the pagination unit is an `Order` or a matching `line`**.

### If Each Order Should Appear Once

One approach:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku IN :skus
ORDER BY o.id
~~~

Without a collection `FETCH`, the provider/DBMS can apply `DISTINCT` to return unique `Orders` before pagination. Still, inspect the actual SQL, especially with complex `ORDER BY` clauses and multiple joins.

### Using EXISTS Often Expresses Intent Better

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenant
  AND EXISTS (
      SELECT l.id
      FROM OrderLine l
      WHERE l.order = o
        AND l.sku IN :skus
  )
ORDER BY o.placedAt DESC, o.id DESC
~~~

In the outer query, each root `PurchaseOrder` logically appears once, avoiding row multiplication from joining `lines`. This is a clean option when the filter means **"there exists at least one matching child element."**

**`EXISTS` is not always faster than `JOIN`.** Base performance decisions on query plans, indexes, cardinality, and real data.

## 19. COUNT(DISTINCT ...) When Filters Must Join To-Many

Suppose the page query is:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o JOIN o.lines l
WHERE o.tenantId = :tenant
  AND l.sku IN :skus
ORDER BY o.id
~~~

Wrong count query:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o JOIN o.lines l
WHERE o.tenantId = :tenant
  AND l.sku IN :skus
~~~

Because one `Order` can have multiple matching `lines`, `COUNT(o)` can exceed the number of distinct root `Orders`.

Proper way to count `Orders`:

~~~jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o JOIN o.lines l
WHERE o.tenantId = :tenant
  AND l.sku IN :skus
~~~

Or use the same `EXISTS` filter:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.tenantId = :tenant
  AND EXISTS (
      SELECT l.id FROM OrderLine l
      WHERE l.order = o
        AND l.sku IN :skus
  )
~~~

### One Problem, Two Different Counts

| What to Count | Expression |
| --- | --- |
| Number of `Orders` with matching SKU | `COUNT(DISTINCT o.id)` or `COUNT(o)` with `EXISTS` |
| Number of matching `OrderLine`s | `COUNT(l)` over the matching `JOIN` |
| Number of `Customers` with matching `Orders` | `COUNT(DISTINCT c.id)` |

Do not apply `COUNT(DISTINCT ...)` mechanically without identifying which entity represents one page item.

## 20. DISTINCT and ORDER BY: Choosing Unambiguous Ordering

A query:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
ORDER BY l.lineTotal DESC
~~~

has a semantic flaw: an `Order` has multiple `lines` with different `lineTotal` values. **Which `lineTotal` determines the `Order`'s position?** Moreover, when `DISTINCT` deduplicates roots, many DBMSs require `ORDER BY` expressions to follow `SELECT DISTINCT` compatibility rules.

### Clear Alternatives

If sorting by **stored order total**:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenant
ORDER BY o.totalAmount DESC, o.id DESC
~~~

If sorting by **max `lineTotal` of the order**:

~~~jpql
SELECT o.id, MAX(l.lineTotal)
FROM PurchaseOrder o JOIN o.lines l
WHERE o.tenantId = :tenant
GROUP BY o.id
ORDER BY MAX(l.lineTotal) DESC, o.id DESC
~~~

The second option returns a **grouped projection**, not directly a `PurchaseOrder` entity list. You can paginate IDs by metric and then fetch entities if actually needed.

**Do not choose a column from a to-many relation as a root sort key without defining an aggregation or representative selection rule.**

## 21. Paginating GROUP BY/HAVING Queries

Example displaying categories with at least ten `Products`:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c JOIN c.products p
GROUP BY c.code
HAVING COUNT(p) >= :minCount
ORDER BY COUNT(p) DESC, c.code ASC
~~~

Applying:

~~~java
query.setFirstResult(20);
query.setMaxResults(10);
~~~

paginates **the aggregated rows after `GROUP BY`/`HAVING`**, not the raw `Products` before grouping.

### Do Not Use Product Count as Total Groups

If the UI paginates **categories**, `totalElements` must be the number of **categories satisfying `HAVING`**, not the number of `Products`.

With:

~~~jpql
SELECT COUNT(p) FROM Product p
~~~

you get total `Products`, not total rows of the grouped query.

### Counting Groups After HAVING

Some grouped queries can express total group count using a correlated subquery:

~~~jpql
SELECT COUNT(c)
FROM Category c
WHERE (
    SELECT COUNT(p)
    FROM Product p
    WHERE p.category = c
) >= :minCount
~~~

This counts `Categories` having at least `minCount` `Products` under a specific definition. For complex `GROUP BY` or multiple `HAVING` conditions, native SQL with a CTE/derived table or a read model may be more suitable.

### Portable JPQL Limitations

JPQL does not support subqueries in the `FROM` clause as derived tables in the same way general SQL does. Do not copy:

~~~sql
SELECT COUNT(*)
FROM (SELECT ... GROUP BY ... HAVING ...) t
~~~

straight into JPQL assuming portability. Use native SQL for your DBMS if needed.

## 22. Criteria API Also Supports setFirstResult/setMaxResults

The Criteria API builds a query tree, and `EntityManager.createQuery(criteriaQuery)` returns a `TypedQuery<T>`. Pagination is applied on the **`TypedQuery` after the Criteria structure is complete**.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> o =
    cq.from(PurchaseOrder.class);

cq.select(o);
cq.where(cb.equal(
    o.get("tenantId"), tenantId));
cq.orderBy(
    cb.desc(o.get("placedAt")),
    cb.desc(o.get("id"))
);

List<PurchaseOrder> rows = em.createQuery(cq)
    .setFirstResult(offsetOf(pageIndex, pageSize))
    .setMaxResults(pageSize)
    .getResultList();
~~~

### CriteriaQuery Does Not Mean Executed Query

Statements like:

~~~java
cq.select(...);
cq.where(...);
cq.orderBy(...);
~~~

merely describe the query. SQL is generated/executed by the provider when methods like `getResultList()` are called. You cannot call `setFirstResult` on a `CriteriaQuery` as if it were already a `TypedQuery`; they belong to two different API classes.

### Criteria with DTOs

~~~java
CriteriaQuery<OrderListRow> cq =
    cb.createQuery(OrderListRow.class);
Root<PurchaseOrder> o = cq.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> c = o.join("customer");

cq.select(cb.construct(
    OrderListRow.class,
    o.get("id"),
    o.get("placedAt"),
    o.get("status"),
    c.get("name"),
    o.get("totalAmount")
));
~~~

Then similarly:

~~~java
em.createQuery(cq)
    .setFirstResult(offset)
    .setMaxResults(size)
    .getResultList();
~~~

Pagination works the same regardless of whether the query was built from a JPQL string or the Criteria API.

## 23. Native SQL and Query Pagination Methods

With Native SQL:

~~~java
Query query = em.createNativeQuery(
    "SELECT id, sku, price " +
    "FROM products " +
    "WHERE tenant_id = ?1 " +
    "ORDER BY id ASC"
);

List<?> rows = query
    .setParameter(1, tenantId)
    .setFirstResult(40)
    .setMaxResults(20)
    .getResultList();
~~~

The JPA `Query` API provides the same two pagination methods. However, **how the provider applies pagination to native SQL** can depend on the JPA provider, JDBC driver, and DBMS dialect.

### Native SQL Must Have Its Own Stable Order

If the SQL lacks:

~~~sql
ORDER BY id
~~~

`setFirstResult`/`setMaxResults` will not make the ordering stable.

### Physical SQL Can Vary

The provider may generate:

~~~sql
-- PostgreSQL/MySQL-style, illustrative
SELECT ...
ORDER BY placed_at DESC, id DESC
LIMIT 20 OFFSET 40;
~~~

Or:

~~~sql
-- SQL-standard / SQL Server-style, illustrative
SELECT ...
ORDER BY placed_at DESC, id DESC
OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY;
~~~

Some DBMSs/providers use `ROW_NUMBER()` or other SQL constructs to paginate. **Do not write application logic assuming the provider always uses the exact `LIMIT`/`OFFSET` keywords.**

### Avoid Double Pagination

If native SQL already contains `LIMIT 20 OFFSET 40`, also calling:

~~~java
query.setFirstResult(40).setMaxResults(20);
~~~

can produce two-layer pagination or unexpected behavior depending on the provider.

Choose **one intentional pagination mechanism**: either the JPA API or self-managed native SQL, and verify it on your actual stack.

## 24. Single-Result Queries: Do Not Use Pagination to Replace getSingleResult

A query:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.id = :id
~~~

already has at-most-one `Order` semantics when `id` is the primary key. Use `getSingleResult()` or an appropriate optional-result API rather than calling `setMaxResults(1)` just to look "clean."

However, for a query that **may match multiple rows**, such as finding the newest `Order`:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenant
ORDER BY o.placedAt DESC, o.id DESC
~~~

you can use:

~~~java
List<PurchaseOrder> latest = em.createQuery(
        jpql, PurchaseOrder.class)
    .setParameter("tenant", tenantId)
    .setMaxResults(1)
    .getResultList();

PurchaseOrder first = latest.isEmpty()
    ? null
    : latest.get(0);
~~~

For an API meaning "get the first item by sort order," `setMaxResults(1)` makes sense when the query has a deterministic `ORDER BY`. It **does not check uniqueness**; if a business invariant requires strictly one row, use another mechanism to detect duplicates.

## 25. Empty Pages and End-of-List Boundaries

Suppose there are 44 `Orders`:

~~~text
pageSize=20
pageIndex=0 -> 20 Orders
pageIndex=1 -> 20 Orders
pageIndex=2 -> 4 Orders
pageIndex=3 -> 0 Orders
~~~

`getResultList()` on a `SELECT` returns an empty list when there are no rows on the requested page; never `null`.

### Do Not Treat an Empty List as a Database Error

The API may return:

~~~json
{
  "content": [],
  "pageIndex": 3,
  "pageSize": 20,
  "totalElements": 44,
  "totalPages": 3,
  "hasNext": false
}
~~~

or follow another HTTP response convention. That is an API contract decision.

### Should page=3 Automatically Redirect to page=2?

There is no universal rule. An API may:

- Return an empty page with metadata.
- Return a "page out of range" error.
- Redirect to the last page in the UI.

If auto-redirecting, document clearly to clients that the returned `pageIndex` may differ from the requested `pageIndex`. Do not silently alter the offset inside the repository, as that makes the API unpredictable.

## 26. Avoiding COUNT: Slice Pagination via pageSize+1

A `COUNT` query can be very expensive on large datasets with complex filters. If the UI only needs a **"Load more"** button instead of "Page 3/127," you can skip counting.

Idea:

1. With `pageSize = 20`, query **at most 21** rows.
2. If 21 come back, at least one more row exists at query time.
3. Put at most 20 rows into the response.
4. No exact `totalElements` needed.

~~~java
public record SliceResult<T>(
        List<T> content,
        int pageIndex,
        int pageSize,
        boolean hasNext) {
}
~~~

Example:

~~~java
int size = 20;
int offset = offsetOf(pageIndex, size);

List<OrderListRow> fetched = em.createQuery(
        jpql, OrderListRow.class)
    .setParameter("tenant", tenantId)
    .setFirstResult(offset)
    .setMaxResults(size + 1)
    .getResultList();

boolean hasNext = fetched.size() > size;

List<OrderListRow> content =
    List.copyOf(
        fetched.subList(0, Math.min(size, fetched.size()))
    );

SliceResult<OrderListRow> result =
    new SliceResult<>(content, pageIndex, size, hasNext);
~~~

Here `jpql` is a constructor projection string with a deterministic `ORDER BY`, defined in the repository with matching filters.

### Why Is This Different from Loading All and Calling subList?

Here `subList` slices **at most `size+1` results already bounded at the JPA query level**. We do not load the entire database first.

### Watch Out for size = Integer.MAX_VALUE

`size + 1` can overflow. An API capping `pageSize` at a small value like 100 avoids this. If writing a generic helper, check `size < Integer.MAX_VALUE` before incrementing.

### Slice Still Suffers from OFFSET Drawbacks

This approach removes `COUNT`, yet still uses `setFirstResult(pageIndex * size)`. For very deep pages, the database may still have to scan/skip many rows, and data changes between pages still shift offsets. Those scenarios may call for keyset pagination.

## 27. Why Can Large Offsets Be Slow?

A request:

~~~text
pageIndex = 50000
pageSize  = 20
offset    = 1,000,000
~~~

means the application asks to skip one million results before taking at most 20.

Even with an appropriate index, the database may still have to **walk or evaluate many rows** to locate the next 20 in order.

### Diagram

~~~text
OFFSET 0:
    [read 20 rows] -> return 20

OFFSET 1,000,000:
    [traverse 1,000,000 rows]
    [read next 20 rows] -> return 20
~~~

Physical execution depends on the query plan and DBMS, yet skip cost growing with offset is a common limitation of offset pagination.

### Indexes Matching Filters and Ordering

Common query pattern:

~~~sql
WHERE tenant_id = ?
  AND status = ?
ORDER BY placed_at DESC, id DESC
~~~

Candidate index:

~~~sql
CREATE INDEX idx_orders_tenant_status_placed_id
ON purchase_orders(
    tenant_id,
    status,
    placed_at DESC,
    id DESC
);
~~~

This is an **illustrative suggestion**, not a guaranteed optimum for every DBMS. Whether an index helps depends on selectivity, row width, `INCLUDE`/covering columns, statistics, query plans, and read/write ratio.

## 28. Keyset Pagination: When Should It Be Considered?

**Keyset (seek) pagination** does not use an arithmetic position to skip rows; instead, it uses the **sort keys of the last item on the previous page** as a cursor.

With:

~~~jpql
ORDER BY o.placedAt DESC, o.id DESC
~~~

the first page can be:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenant
ORDER BY o.placedAt DESC, o.id DESC
~~~

and:

~~~java
query.setMaxResults(20);
~~~

Suppose the last item on the first page is:

~~~text
placedAt = 2027-06-01T10:00:00Z
id = 500
~~~

Next page:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenant
  AND (
       o.placedAt < :lastPlacedAt
       OR (
           o.placedAt = :lastPlacedAt
           AND o.id < :lastId
       )
  )
ORDER BY o.placedAt DESC, o.id DESC
~~~

Apply:

~~~java
query.setMaxResults(20);
~~~

**Do not call `setFirstResult(20)` on the next page** under this keyset pattern. The cursor replaces the offset.

### Typical Benefits

- Better efficiency for continuous forward scrolling over huge datasets when backed by suitable indexes.
- Avoids certain offset-drift duplicates when new rows are inserted ahead of the cursor.
- Eliminates extreme `pageIndex` values.

### Trade-Offs

- Cannot easily jump straight to "Page 5,000."
- The cursor must carry all necessary sort keys.
- Sort must be deterministic; nullable keys require special rules.
- When sort fields are edited, a record's position can still shift.
- Cursors may need signing/encryption so clients cannot tamper with sensitive data.
- Total result count is not inherently provided.

### When Is OFFSET Still Good?

For admin screens with a few thousand records, direct jump-to-page N navigation, stable filters, and moderate traffic, `setFirstResult`/`setMaxResults` remains simple and practical.

**Keyset does not replace offset in every scenario; it is an option tailored for different performance and navigation goals.**

## 29. Data Changing Between Requests: Duplicates and Omissions

Suppose `Orders` are sorted by descending ID:

~~~text
Initial:
[100, 99, 98, 97, 96, 95]

pageSize = 3
Page 1 -> [100, 99, 98]
~~~

Before the user opens page 2, a new `Order` with `ID=101` is inserted:

~~~text
After INSERT:
[101, 100, 99, 98, 97, 96, 95]
~~~

With `OFFSET 3`:

~~~text
Page 2 -> [98, 97, 96]
~~~

Order 98 is **duplicated** between page 1 and page 2 despite a completely deterministic `ORDER BY id DESC`.

### DELETE Case

If a row before the offset is deleted, remaining rows shift up. The next page may **skip** an ID the user has never seen.

### Distinguishing Two Bugs

| Symptom | Root Cause |
| --- | --- |
| Tied timestamps return different orders across runs | Missing tie-breaker in `ORDER BY` |
| `INSERT`/`DELETE` between requests shifts `OFFSET` | Dataset mutating between pagination requests |

A tie-breaker fixes the first issue, but **does not eliminate the second**.

### Solutions Based on Requirements

- Accept eventual consistency for standard feeds/admin tables.
- Use keyset pagination where suitable.
- Capture a snapshot/report version when iterating a fixed set is required.
- Use transaction isolation/snapshots for single long server-side tasks where appropriate, but never keep a DB transaction open across multiple user page clicks over long durations.

## 30. Count Query and Page Query May Observe Different Snapshots

Typical flow:

~~~text
T1: SELECT COUNT(*) -> 125
T2: Another transaction INSERTS 5 Orders -> COMMIT
T3: SELECT page -> data now contains 5 more Orders
~~~

The response may report `totalElements=125` while `content` comes from the 130-row state at T3.

### Does Being in the Same Transaction Guarantee Consistency?

Not by default. Isolation levels like `READ COMMITTED` allow statements to read different committed snapshots (depending on the DBMS). To obtain a consistent snapshot across multiple read queries, choose an isolation/transaction strategy matching the database and business needs.

### Do Not Treat @Transactional as Magic

Spring `@Transactional(readOnly=true)` manages transaction boundaries and can optimize read behavior, yet **does not automatically enforce `REPEATABLE READ` or `SERIALIZABLE`**. Plain JPA likewise defines no universal default isolation level across all DBMSs.

### API Design Must Accept Reasonable Consistency

For ordinary admin tables, the total count can be an approximate figure as of query time. For financial closing reports, define a snapshot/period or versioned read model instead of relying on disjoint page requests.

## 31. Do Not Change Filters/Sort Between Pages While Keeping the Old Offset

Suppose a user is on:

~~~text
pageIndex = 6
status = PAID
sort = placedAt DESC
~~~

Then changes the filter:

~~~text
status = CANCELLED
~~~

The new result set might contain only 15 `Orders`. If the UI still sends `pageIndex=6`, it receives an empty page and may mistakenly show "no CANCELLED orders."

### UI Rules

Whenever filters or sort change:

1. Usually reset `pageIndex` to 0.
2. Send full filter/sort parameters on every request.
3. Never reuse a cursor from an old dataset with new filters/sort.
4. If URL query parameters store state, update them accordingly.

### Why Shouldn't the Repository Silently Reset It?

The repository only knows offset and query. The UI/API must decide page navigation based on user interaction. If the repository silently alters `pageIndex`, response metadata becomes unpredictable and breaks navigation.

## 32. Dynamic Sorting: Accept Only Whitelisted Fields

An API may support:

~~~text
sort=placedAt,desc
sort=totalAmount,asc
sort=id,desc
~~~

Do not concatenate raw user-supplied sort strings into JPQL:

~~~java
String jpql =
    "SELECT o FROM PurchaseOrder o ORDER BY " + rawSort;
~~~

This introduces security, correctness, and query-control flaws.

### Sort Enum

~~~java
public enum OrderSort {
    NEWEST,
    AMOUNT_ASC,
    AMOUNT_DESC
}
~~~

Map from enum to fixed fragments:

~~~java
String orderBy = switch (sort) {
    case NEWEST ->
        "o.placedAt DESC, o.id DESC";
    case AMOUNT_ASC ->
        "o.totalAmount ASC, o.id ASC";
    case AMOUNT_DESC ->
        "o.totalAmount DESC, o.id DESC";
};
~~~

This illustrates building JPQL from **fixed application-whitelisted fragments**, rather than taking raw column names or JPQL syntax from the client.

### Always Include a Tie-Breaker

Two `Orders` with the same `totalAmount` need ID or another unique key to prevent ambiguous ordering.

### Sorting by Nullable Fields

A nullable field may have `NULL` placed first or last depending on DBMS dialect. If product requirements demand "NULLs always last," design a `CASE`/order expression or provider/DB mechanism accordingly; do not assume `ASC`/`DESC` treats `NULL` identically across databases.

## 33. Security Boundary: Filter Before Paginating

In a multi-tenant application, never do:

~~~java
List<PurchaseOrder> page =
    queryAllTenants()
        .setFirstResult(offset)
        .setMaxResults(size)
        .getResultList();

return page.stream()
    .filter(o -> o.getTenantId().equals(currentTenant))
    .toList();
~~~

This both risks data leaks if filtering logic errs and causes erratic page sizes alongside wrong offsets/counts for the tenant.

**Right:** apply `WHERE o.tenantId = :tenantId` and all authorization predicates **in the database before pagination**.

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
ORDER BY o.placedAt DESC, o.id DESC
~~~

The count query must share the exact same tenant condition as the data query.

### Tenant ID Must Not Come Unverified from the Client

Tenant identifiers in repositories should come from a trusted authentication/authorization context, not blindly from request JSON. Even when a query returns a DTO without sensitive fields, the record count itself can be sensitive information.

### Related Data Must Share the Same Permission Scope

If `Customer` has its own tenant, FKs and data must prevent unintended cross-tenant references. `WHERE o.tenantId = :tenantId` alone does not prove every association obeys owner/security policy.

## 34. Read-Only Transactions and DTOs

In Spring:

~~~java
@Transactional(readOnly = true)
public PageResult<OrderListRow> findOrders(...) {
    // Execute data query and count query.
}
~~~

`readOnly=true` is a Spring-specific hint/setting that may affect flush mode or connection behavior. It is **not a standard JPA flag** and does not guarantee every DBMS blocks every write.

### Why DTOs Help in Read-Only Services

- No need to pass managed entities to controllers.
- No lazy collections accessed by serializers after the service returns.
- Reduces risk of dirty checking triggered by accidental entity edits.
- Exposes only fields permitted by the API contract.

### Still, Sensitive Data Must Be Filtered

A DTO with fewer fields does not provide authorization on its own; tenant/ACL predicates and bounds remain necessary.

## 35. EntityManager Lifecycle and Lazy Loading on Pages

With an entity:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
~~~

A repository paginates `Orders` and returns entities to the controller:

~~~java
return em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "ORDER BY o.id",
    PurchaseOrder.class
).setMaxResults(20).getResultList();
~~~

Once the persistence context closes, the controller calling `order.getLines()` cannot initialize the collection. In Hibernate, this can throw `LazyInitializationException`.

If the session remains open via Open Session in View, the serializer can trigger **N+1 SQL queries right during JSON rendering**. Thus, paginating 20 `Orders` is not the whole cost if each `Order` pulls in associations.

### Reading Lists with a Clear Plan

Appropriate:

~~~text
Repository:
  SELECT DTO for exact 20 Order rows
Service:
  assemble page metadata
Controller:
  serialize DTO, no surprise lazy loading
~~~

Avoid:

~~~text
Repository:
  SELECT 20 Order entities
Controller:
  serialize full object graph
  -> N+1 queries / recursion / exceptions
~~~

## 36. Pagination Alone Does Not Make Batch Processing Safe

Sometimes an application has a job processing millions of records using:

~~~java
for (int page = 0; ; page++) {
    List<PurchaseOrder> batch =
        findPage(page, 1000);
    if (batch.isEmpty()) break;
    process(batch);
}
~~~

If `process(batch)` **updates `status`** while the query filters only `PENDING`, the result set shrinks after each batch. Subsequent page offsets skip unprocessed `Orders`.

Example:

~~~text
Initial PENDING: [1,2,3,4,5,6]
Page size=2
Page 0 -> [1,2] -> updated to PAID
Remaining PENDING: [3,4,5,6]
Page 1 OFFSET 2 -> [5,6]
=> Skipped [3,4]
~~~

### Appropriate Batch Strategies

- Use keyset/cursor over an advancing key, maintaining clear filters and invariants.
- Or always read the first page `OFFSET 0` when the filter column itself is mutated, paired with idempotency/termination conditions.
- Or partition data into stable ID ranges.
- Or use DB streams/cursors under appropriate transaction/lifetime rules.

**Offset pagination fits user interfaces, yet is not automatically a safe full-dataset scan-and-mutate strategy.**

### Persistence Context Memory

A batch job loading entities and holding them in the `EntityManager` over long runs can bloat the first-level cache. Manage transaction size, `flush`/`clear`, and object ownership intentionally; note that `clear()` detaches entities, so never call it carelessly while pending changes exist.

## 37. N+1 When Mapping DTOs from Entities After Querying

A coding pattern:

~~~java
List<PurchaseOrder> orders =
    findPagedOrders(pageIndex, pageSize);

List<OrderListRow> rows = orders.stream()
    .map(o -> new OrderListRow(
        o.getId(),
        o.getPlacedAt(),
        o.getStatus(),
        o.getCustomer().getName(),
        o.getTotalAmount()))
    .toList();
~~~

If `Order.customer` is `LAZY`, `getCustomer().getName()` may trigger a secondary `SELECT` for each unloaded `Customer`. Even when paginating 20 `Orders`, you can end up with nearly 20 extra `SELECT`s.

### Two Better Directions

**Option A: Direct DTO projection in JPQL.**

~~~jpql
SELECT NEW com.example.shop.dto.OrderListRow(
    o.id, o.placedAt, o.status, c.name, o.totalAmount
)
FROM PurchaseOrder o JOIN o.customer c
...
~~~

**Option B: To-one fetch join when managed `Order` is needed.**

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE ...
ORDER BY o.placedAt DESC, o.id DESC
~~~

Then map to DTO inside the transaction. For to-one associations, this avoids to-many fan-out, though you should still measure SQL and verify provider semantics.

## 38. Do Not Confuse SQL LIMIT/OFFSET with Logical Evaluation Order

Typical logical query evaluation order:

~~~text
FROM / JOIN
     |
     v
WHERE
     |
     v
GROUP BY / HAVING (if present)
     |
     v
SELECT
     |
     v
ORDER BY
     |
     v
OFFSET / LIMIT
     |
     v
ResultList
~~~

This is a **logical semantics diagram**, not a physical execution plan the DBMS is forced to follow step-by-step.

### COUNT Example

If querying:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :status
~~~

`COUNT` evaluates over the filtered set of `Orders` and returns a single scalar. There is no reason to apply `LIMIT`/`OFFSET` as in root `Order` pagination expecting `COUNT` to count only 20 `Orders`.

### GROUP BY Example

If querying:

~~~jpql
SELECT o.status, COUNT(o)
FROM PurchaseOrder o
GROUP BY o.status
ORDER BY o.status
~~~

pagination applies to the **returned status groups**, not to individual `PurchaseOrder` rows prior to `GROUP BY`.

## 39. Interactions with DISTINCT, UNION, and Native CTEs

In standard JPQL, supported constructs depend on Jakarta Persistence version and provider; SQL features such as CTEs, `UNION`, or window functions may not be portable across JPA stacks.

With native SQL using a CTE:

~~~sql
WITH ranked_orders AS (
    SELECT
        o.id,
        o.placed_at,
        o.status,
        ROW_NUMBER() OVER (
            ORDER BY o.placed_at DESC, o.id DESC
        ) AS row_number
    FROM purchase_orders o
    WHERE o.tenant_id = ?
)
SELECT id, placed_at, status
FROM ranked_orders
WHERE row_number BETWEEN ? AND ?
ORDER BY row_number;
~~~

This is **illustrative native SQL** with a window function. It performs paging directly via `row_number`; do not also call `setFirstResult`/`setMaxResults` without an explicit reason.

### When Is Complex Native Pagination Needed?

- The DBMS supports window functions and reports need complex ranking.
- Grouping/CTE queries are hard to express portably in JPQL.
- Performance demands dialect-specific tuning.

Still, for a straightforward `Order` list, `setFirstResult`/`setMaxResults` on `TypedQuery` remains more readable and less DBMS-coupled.

## 40. Reading Logs and EXPLAIN for Paginated Queries

In test/development environments, check:

- Does SQL include the right tenant and filter `WHERE` predicates?
- Is there a deterministic `ORDER BY`?
- Does the provider use `LIMIT`/`OFFSET`, `FETCH`, or another construct?
- Does SQL have a collection `JOIN FETCH` multiplying rows?
- Are secondary `SELECT`s emitted from lazy associations during serialization?
- How many JDBC rows and materialized DTOs/entities are produced?
- Does the count query perform unnecessary `JOIN`s?
- Do large offsets scan/sort many rows?

### Query Plan Example

With:

~~~sql
EXPLAIN
SELECT id, placed_at, total_amount
FROM purchase_orders
WHERE tenant_id = 10
  AND status = 'PAID'
ORDER BY placed_at DESC, id DESC
LIMIT 20 OFFSET 10000;
~~~

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` lets you observe actual execution and buffer I/O, though **`ANALYZE` executes the query**, so weigh side effects/costs before running on heavy workloads. For paginated `SELECT`s, measuring on representative data reveals why large offsets slow down.

### Indexes Do Not Replace Correctness

A good index reduces page-fetch latency, but it will not fix a missing `ORDER BY`, an inflated `JOIN` count, or tenant leakage. Prioritize **correct semantics** first, then optimize.

## 41. Test Dataset

Prepare `Orders`:

| ID | Tenant | status | placedAt |
| ---: | ---: | --- | --- |
| 1 | 10 | PAID | 2027-06-01T10:00:00Z |
| 2 | 10 | PAID | 2027-06-01T10:00:00Z |
| 3 | 10 | PAID | 2027-06-01T11:00:00Z |
| 4 | 10 | PENDING | 2027-06-02T08:00:00Z |
| 5 | 10 | PAID | 2027-06-03T08:00:00Z |
| 6 | 20 | PAID | 2027-06-04T08:00:00Z |

Filter:

~~~text
tenantId=10
status=PAID
ORDER BY placedAt DESC, id DESC
~~~

Full expected sequence:

~~~text
[5, 3, 2, 1]
~~~

With `pageSize=2`:

~~~text
pageIndex=0 -> [5, 3]
pageIndex=1 -> [2, 1]
pageIndex=2 -> []
totalElements=4
totalPages=2
~~~

Order IDs 1 and 2 share the same `placedAt`, so tie-breaker `ID DESC` places 2 before 1.

## 42. Important Integration Tests

### First Page Test

~~~java
List<OrderListRow> first =
    findPage(tenantId, filter, 0, 2).content();

assertEquals(
    List.of(5L, 3L),
    first.stream().map(OrderListRow::id).toList());
~~~

### Second Page Test

~~~java
List<OrderListRow> second =
    findPage(tenantId, filter, 1, 2).content();

assertEquals(
    List.of(2L, 1L),
    second.stream().map(OrderListRow::id).toList());
~~~

### Total Count Test

~~~java
PageResult<OrderListRow> page =
    findPage(tenantId, filter, 0, 2);

assertEquals(4L, page.totalElements());
assertEquals(2L, page.totalPages());
assertTrue(page.hasNext());
~~~

These are JUnit-style illustrations assuming test fixtures, helper services, static assertion imports, and execution via a real `EntityManager`/provider.

### Additional Edge-Case Tests

1. Filter matching zero results: empty `content`, `total=0`, `totalPages=0`.
2. Partial last page: returns exact remaining count.
3. Out-of-range page: empty `content`, yet `total` still reflects dataset.
4. Negative `pageIndex`: reject input.
5. `pageSize` equal to 0: reject per API policy.
6. `pageSize` exceeding limit: reject.
7. `pageIndex × pageSize` overflowing `int`: reject before calling JPA.
8. Two rows sharing sort key: tie-breaker establishes deterministic order.
9. Another tenant has newer rows: excluded from page and count.
10. Status/date filters change: data and count queries remain consistent.
11. To-many `JOIN` with multiple matching lines: does not double-count roots.
12. DTO query does not cause N+1 during serialization.
13. Collection fetch join is not used directly for root pagination unintentionally.

### Why Are Database Integration Tests Necessary?

Mocking a query to return a list confirms the application called `setFirstResult(20)` and `setMaxResults(10)`, yet **does not prove** whether the generated SQL has the right `ORDER BY` or whether a `JOIN` broke pagination. Only integration tests with the target provider/DBMS catch mapping, dialect, and cardinality flaws.

## 43. Concurrency Testing for Offset Pagination

A dedicated test for mutating data can:

1. Transaction A reads page 0 sorted by `ID DESC`.
2. Transaction B `INSERT`s an `Order` with the newest sort key and `COMMIT`s.
3. Transaction A or a new request reads page 1.
4. Observe IDs potentially duplicating or skipping depending on isolation/snapshots.

This is **not necessarily a JPA bug**. It is a property of offset-based pagination over mutating datasets.

### Use Fresh Transactions When Needed

If verifying committed state, do not inspect via an `EntityManager` still holding previously managed entities or reading an old snapshot without understanding isolation. Design tests with explicit transaction boundaries.

### Do Not Use Thread.sleep to Control Race Ordering

For concurrency tests, use barriers/latches or controlled transaction coordination rather than machine-speed-dependent sleeps.

## 44. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `setFirstResult(pageIndex)` | Page N skips N rows, not N × size | Compute `offset = pageIndex × pageSize` |
| 1-based UI while backend assumes 0-based | Skips the first page | Standardize page numbering convention |
| Multiplying offset in `int` before casting to `long` | Overflows before cast | Cast to `long` before multiplying |
| `size=0` or negative | Meaningless page / API error | Validate positive, bounded `pageSize` |
| Negative offset | `IllegalArgumentException` | Validate `pageIndex >= 0` |
| Missing `ORDER BY` | Unstable pages | `ORDER BY` with unique tie-breaker |
| Only `ORDER BY placedAt` | Tied timestamps yield ambiguous order | Add ID/unique key |
| Filtering tenant after fetching page | Wrong item/count and leak risk | Filter in `WHERE` before pagination |
| Data filter differs from count filter | Wrong total pages | Reuse filter logic |
| Calling `setFirstResult` on count query | Count becomes meaningless | Paginate only the data query |
| `COUNT(o)` after to-many `JOIN` | Inflated `Order` count | `COUNT DISTINCT` or `EXISTS` |
| `JOIN FETCH lines` with direct `LIMIT` | Truncates root/collection, in-memory paging | Page IDs first, then fetch |
| Seeing `DISTINCT` and assuming fan-out is gone | SQL still multiplies rows across collection | Inspect cardinality and query plan |
| Returning `LAZY` entities to JSON | Lazy exceptions / N+1 in serializer | DTO projection |
| Loading full list then `subList` | Wastes RAM/I/O | Apply limits on `Query` |
| Running `COUNT` on every request unnecessarily | Expensive `COUNT` on large datasets | `Slice` `size+1` |
| Fetching deep pages with large `OFFSET` | DB scans/skips many rows | Keyset pagination or index/report design |
| Changing filter while keeping page 99 | Misleading empty page | Reset page to 0 |
| Concatenating raw `ORDER BY` from input | Query injection / sort bugs | Whitelist sort keys |
| Ambiguous sort by to-many field | Unclear which line represents the `Order` | Aggregate sort key or explicit query |
| Page + count observe different snapshots | Metadata skew | Isolation/snapshot/cursor policy |
| Job updates filtered column and increments offset | Skips records needing processing | Keyset or stable ID batching |
| Assuming `setMaxResults` defaults to `pageSize` | Query returns too many rows | Set explicit limits on every endpoint |
| Combining native SQL paging and JPA pagination | Two-layer pagination | Pick only one mechanism |
| Counting total `Products` for `GROUP BY` Categories page | `totalElements` in wrong unit | Count groups satisfying `HAVING` |
| Query missing tenant/ACL bounds | Leaks data via content and count | Scope authorization in DB query |

## 45. Pagination API Design Checklist

Before shipping a paginated endpoint to production:

1. **Define page index:** 0-based or 1-based in the API?
2. **Cap size:** default, minimum, maximum?
3. **Validate offset:** use `long` multiplication and check `int` range.
4. **Identify pagination unit:** `Order`, `OrderLine`, `Customer`, or an aggregate row?
5. **Apply mandatory filters:** tenant/ACL and business rules before pagination.
6. **Normalize optional filters:** nulls, empty collections, date ranges.
7. **Deterministic `ORDER BY`:** include ID/unique key as tie-breaker.
8. **Whitelist sorting:** never pass raw input into JPQL/SQL.
9. **Choose result type:** entity or DTO projection?
10. **Check relationships:** does a to-many `JOIN` multiply rows?
11. **Avoid direct collection fetch joins with root pagination.**
12. **Count the right unit:** `COUNT` root, `COUNT DISTINCT`, or count groups as appropriate.
13. **Is `total` really needed?** If not, consider `Slice` `size+1`.
14. **Determine consistency:** do data and count need a single snapshot?
15. **Measure deep offsets:** inspect indexes and query plans.
16. **Consider keyset** if only scrolling forward over large or fast-changing data.
17. **Test on real DBMS:** `ORDER BY`, `JOIN`, `COUNT`, last page, invalid inputs.
18. **Do not let serializers lazy-load graphs.**
19. **Monitor performance:** statement count, query time, response size.
20. **Define response contract:** page/size/total/hasNext/out-of-range behavior.

## 46. Practice Exercises

### Exercise 1 — Computing Offset

An API uses 0-based `pageIndex` and `pageSize=25`. Compute `setFirstResult` for `pageIndex=4`.

**Hint:** `4 × 25 = 100`; `maxResults` stays 25.

### Exercise 2 — 1-Based Page Numbering

UI sends `pageNumber=3`, `size=10`. What offset must the backend pass?

**Hint:** `(3 - 1) × 10 = 20`.

### Exercise 3 — Last Page

62 records exist, `size=20`. At most how many elements does `pageIndex=3` return?

**Hint:** Two elements; `totalPages=4`.

### Exercise 4 — Spot the Bug

~~~java
query.setFirstResult(pageIndex);
query.setMaxResults(size);
~~~

What is wrong?

**Hint:** `setFirstResult` expects an offset, not `pageIndex`.

### Exercise 5 — SQL Without ORDER BY

A query has `WHERE` but no `ORDER BY`. Can it guarantee page 1 and page 2 have no duplicates even when the database has no inserts/deletes?

**Hint:** Without deterministic ordering, results can vary whenever execution plans change.

### Exercise 6 — Tie-Breaker

`Orders` are sorted by `placedAt DESC`, with many orders sharing timestamps. Which field should be added for stable order?

**Hint:** A unique ID key with matching direction, e.g., `o.id DESC`.

### Exercise 7 — DTO vs Entity

A screen only needs Order ID, status, and `customerName`. Why is a DTO projection usually better than returning `PurchaseOrder` entities?

**Hint:** Selects only needed fields, avoids lazy loading/graph serialization, and avoids exposing managed state.

### Exercise 8 — Count Query

A page contains 15 `Orders`, while 180 `Orders` match the filter overall. Does `setMaxResults(15)` automatically return `total=180`?

**Hint:** No. A separate count query or another metadata mechanism is needed.

### Exercise 9 — Inflated Count from JOIN

An `Order` has three `OrderLine`s matching the SKU filter. What can `COUNT(o)` after `JOIN` return for that `Order`?

**Hint:** Three; to count `Orders`, use `COUNT(DISTINCT o.id)` or `EXISTS`.

### Exercise 10 — Collection Fetch Join

`pageSize=10`, yet the query uses `LEFT JOIN FETCH lines`. Why might SQL `LIMIT 10` return fewer than 10 `Orders`?

**Hint:** One `Order` produces multiple SQL rows because of its multiple `lines`.

### Exercise 11 — Two Steps

Describe the two steps to fetch a collection while still paginating `Order` roots accurately.

**Hint:** Query IDs with offset/limit; second query `FETCH`es `lines` by IDs, then restore order.

### Exercise 12 — Slice

The UI only has a "Load more" button and does not need a total. With `size=20`, at most how many rows should the query fetch to know `hasNext`?

**Hint:** 21, returning only 20 items.

### Exercise 13 — Large Offset

`pageIndex=100000` and `size=20`. What is the offset and why can the query be slow?

**Hint:** 2,000,000; the DB may have to skip/scan a massive number of rows.

### Exercise 14 — Keyset

With `ORDER BY placedAt DESC, id DESC`, the last cursor on the page is `(T, ID)`. What is the condition for the next page?

**Hint:** `placedAt < T OR (placedAt = T AND id < ID)`.

### Exercise 15 — Changing Data

A user viewed page 0, then a new `Order` is inserted at the top. What can page 1 using `OFFSET` encounter?

**Hint:** A previously seen `Order` may reappear; tie-breakers do not solve offset shifts caused by `INSERT`s.

### Exercise 16 — Count and Snapshot

The count query runs first, another transaction inserts and commits, and the data query runs afterward. Are the total and content guaranteed to reflect the exact same dataset?

**Hint:** No, it depends on isolation and read timing.

### Exercise 17 — Multi-Tenant

If you fetch a page of all `Orders` and filter tenants in a Java `Stream`, what goes wrong?

**Hint:** Wrong page size/count and data leakage risk; filter in `WHERE` at the database level.

### Exercise 18 — Updating Job

A batch job paginates `PENDING` `Orders` and updates them to `PAID`. Why can incrementing `pageIndex++` skip `Orders`?

**Hint:** Updated `Orders` leave the `PENDING` set, shifting offsets.

### Exercise 19 — Dynamic Sort

A user sends an arbitrary sort field from the URL. Should it be concatenated directly into JPQL?

**Hint:** No. Map the input against allowed sort fields and append a tie-breaker.

### Exercise 20 — Criteria API

In the Criteria API, is `setFirstResult` called on `CriteriaQuery` or `TypedQuery`?

**Hint:** On the `TypedQuery` returned by `em.createQuery(criteriaQuery)`.

### Exercise 21 — Grouped Pagination

A `GROUP BY Category` query returns one row per `Category`. Calling `setMaxResults(10)` paginates `Products` or `Category` groups?

**Hint:** The `Category` group rows of the result.

### Exercise 22 — Native SQL

A native SQL statement already includes `LIMIT`/`OFFSET`. Should you also add JPA `setFirstResult`/`setMaxResults` "just to be sure"?

**Hint:** Not by default; avoid double pagination.

### Exercise 23 — Offset Bounds

With `pageIndex = 2_000_000_000` and `size=100`, why avoid `int` multiplication?

**Hint:** `int` overflow; compute in `long`, check against `Integer.MAX_VALUE`, and reject the request.

### Exercise 24 — N+1 After Pagination

A query fetches 20 `Orders`, yet the controller calls a `Customer` getter on each `Order`. Why can the number of `SELECT`s exceed 1?

**Hint:** `LAZY` `customer` may load via secondary `SELECT`s; use a projection or a to-one fetch plan.

### Exercise 25 — Defining Empty Data Page Count

`TotalElements=0`, `size=20`. What should `TotalPages` be under our formula?

**Hint:** 0; the UI may choose its own presentation for an empty page.

## 47. Quick Cheat Sheet

| Need | Solution |
| --- | --- |
| Skip first N results | `setFirstResult(N)` |
| Fetch at most M results | `setMaxResults(M)` |
| 0-based page | `offset = pageIndex × size` |
| 1-based page | `offset = (pageNumber - 1) × size` |
| Avoid overflow | Compute offset as `long` then validate `int` |
| Stable page results on static set | `ORDER BY sortKey, uniqueId` |
| Fetch only a few fields | `SELECT NEW ...DTO(...)` |
| `TotalElements` | Separate `COUNT` query |
| `TotalPages` | `ceil(totalElements / pageSize)` |
| Exact total not needed | `Slice` fetching at most `size+1` |
| Filter by to-many | `DISTINCT` root or `EXISTS` |
| Count roots after to-many `JOIN` | `COUNT(DISTINCT root.id)` |
| Fetch collection + paging roots | Page IDs first, then fetch collection |
| Tenant filtering | `WHERE` before pagination in both data and count |
| Dynamic sorting | Whitelist and tie-breaker |
| Very deep offset | Consider keyset/cursor pagination |
| Mutating data queries | Accept drift or use snapshot/cursor policy |
| Using Criteria | Create `TypedQuery` then `setFirstResult`/`setMaxResults` |
| Using Native SQL | `Query` API with dialect/provider verification |
| Paginating `GROUP BY` | Page over grouped rows, count groups |
| Batch job reading & mutating filtered column | Avoid incrementing offset over shrinking sets |

## Conclusion

**`setFirstResult` and `setMaxResults` are the two foundational methods for offset-based pagination in JPA.** `setFirstResult` accepts a 0-based start position, `setMaxResults` caps the maximum returned results, and the offset for a 0-based page index is `pageIndex × pageSize`. In applications, always validate page/size, guard against overflow, and specify an `ORDER BY` with a unique tie-breaker so the result set has a deterministic order.

However, **proper pagination is more than two API calls**. Data and count queries must apply equivalent filters, including tenant/authorization scope; counts must count the exact **paginated unit**; DTO projections ensure only needed data is loaded; to-many `JOIN`s and especially collection `JOIN FETCH`es can multiply rows, break root pagination, or force the provider into in-memory pagination. When collections are needed, an effective pattern is paginating root IDs first and fetching associations in a second query.

Finally, `OFFSET` can grow expensive at deep pages and can duplicate or skip items when data changes between requests. If you only need "Load more," use a `size+1` slice to skip `COUNT`; if scrolling over large or rapidly changing datasets, consider keyset pagination. Choosing the right approach depends on UI goals, data volume, consistency requirements, and DBMS capabilities, yet the core rules remain: **filter right, sort right, limit right, count right, and load only what the use case actually needs**.
