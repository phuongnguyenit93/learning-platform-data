# Avoiding the Assumption That Collection Fetch Joins Paginate Correctly in JPA

**Pagination** and **collection fetch joins** are two very common needs in Jakarta Persistence (JPA) applications, yet combining them without proper care can produce incorrect results or force the application to load enormous amounts of data.

Suppose an admin screen needs to display **20 orders per page**, along with the product lines (`OrderLine`) in each order. A very natural-looking query is:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.createdAt DESC
```

Then Java calls:

```java
query.setFirstResult(0);
query.setMaxResults(20);
```

At first glance, the query seems to ask for “20 orders and all of their order lines.” However, when joining a **one-to-many** relationship, **one order can generate multiple SQL rows**. If the database limits output to 20 SQL rows, that does not mean 20 orders. If the provider avoids that bug by fetching many rows and **paginating in memory**, the data may be closer to right, but the performance cost can be huge.

> **Core Principle:** Do not assume `setFirstResult()` and `setMaxResults()` paginate parent entities correctly when a query contains a **collection fetch join**. JPA does not guarantee pagination semantics combined with collection fetch joins; the safe strategy is usually to **paginate parent entities first, then load collections for the selected parent set**.

This lesson in the **DTOs and Pagination** chapter focuses on this limitation, how to spot its consequences, and alternative designs: two-step ID pagination, DTO projections, separate collection queries, controlled entity graphs, batch fetching, and keyset pagination. Examples use `PurchaseOrder` and `OrderLine`, accompanied by JPQL, Java services, and Spring Data JPA.

## 1. Two Separate Problems: Fetching a Page of Entities and Loading Associations

An application typically has two independent questions:

1. **Which parent entities belong to the current page?**
2. **For each selected parent entity, what related data needs to be loaded?**

For example, the user selects:

```text
Page 1, pageSize = 3, sorted by createdAt descending
```

The application needs to select the first three orders in that sort order. Once those three orders are identified, the UI needs their lines.

When both questions are combined into a single collection `JOIN FETCH` query, SQL operates on the **join result rows**, rather than directly operating on “parent entity groups” as the UI intends.

### 1.1. What Is a Fetch Join?

In JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

`FETCH` instructs the JPA provider to initialize the `o.lines` association alongside the returned `PurchaseOrder` entities. It differs from:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN o.lines l
```

The form without `FETCH` is primarily used to reference related elements in conditions, projections, or aggregations; it **does not inherently require initializing the collection**.

### 1.2. Paginating at the Parent Entity Level

In Java:

```java
query.setFirstResult(offset);
query.setMaxResults(pageSize);
```

`offset` and `pageSize` express the application's intent. For a query selecting only the root entity without joins that multiply root rows, the provider can implement this via SQL `OFFSET`/`LIMIT`, `FETCH FIRST`, or an equivalent syntax.

With a collection fetch join, however, the number of SQL rows after the join **no longer maps one-to-one with the number of parent entities**.

### 1.3. Desired UI Result Example

Suppose orders are ordered as:

```text
Order#1001 (3 lines)
Order#1002 (0 lines)
Order#1003 (2 lines)
Order#1004 (1 line)
Order#1005 (0 lines)
```

With `pageSize = 3`:

```text
Page 0: [Order#1001, Order#1002, Order#1003]
Page 1: [Order#1004, Order#1005]
```

**This pagination is by PurchaseOrder**, regardless of whether an order has 0, 2, 3, or 300 order lines.

If an implementation changes the parent list merely because one order's line count changed, that is a clear sign that the pagination boundary does not match the requirement.

## 2. Entity Model Used in Examples

Suppose the application has two entities:

```text
+-------------------------------+
| PurchaseOrder                 |
|-------------------------------|
| id : Long                     |
| createdAt : LocalDateTime     |
| status : OrderStatus          |
| lines : List<OrderLine>       |
+-------------------------------+
                1
                |
                |
                *
+-------------------------------+
| OrderLine                     |
|-------------------------------|
| id : Long                     |
| order : PurchaseOrder         |
| sku : String                  |
| quantity : int                |
| unitPrice : BigDecimal        |
+-------------------------------+
```

### 2.1. Status Enum

```java
package com.example.orders;

public enum OrderStatus {
    OPEN,
    PAID,
    CANCELLED
}
```

### 2.2. PurchaseOrder

```java
package com.example.orders;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY
    )
    @OrderBy("id ASC")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

`@OneToMany` defaults to `LAZY` in JPA; here it is stated explicitly to emphasize that the collection **should only be loaded when the use case needs it**.

`@OrderBy("id ASC")` describes how **the OrderLines inside the collection** are ordered. It **does not** determine the order of `PurchaseOrder` entities across a page. For stable parent pagination, you must specify `ORDER BY o.createdAt, o.id` on the query selecting parents.

### 2.3. OrderLine

```java
package com.example.orders;

import java.math.BigDecimal;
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

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected OrderLine() {
    }

    public Long getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
```

`OrderLine.order` is a single-valued association to the parent. `LAZY` is chosen intentionally; omitting `fetch` makes `@ManyToOne` default to `EAGER`, which can trigger unnecessary queries.

### 2.4. Relational Schema

Illustrative PostgreSQL DDL:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES purchase_orders(id),
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL
);

CREATE INDEX idx_orders_status_created_id
    ON purchase_orders(
        status,
        created_at DESC,
        id DESC
    );

CREATE INDEX idx_order_lines_order_id
    ON order_lines(order_id);
```

The first index supports filtering by status and ordering orders where the optimizer finds it useful. The second index supports looking up order lines by `order_id`. No index changes the fact that **one parent entity produces multiple rows when joining a collection**.

## 3. Example of Row Multiplication After LEFT JOIN

Suppose there are five orders, all in `PAID` status, sorted by `createdAt DESC, id DESC`:

| Order | OrderLine Count | Line IDs |
| --- | ---: | --- |
| #1001 | 3 | 11, 12, 13 |
| #1002 | 0 | — |
| #1003 | 2 | 31, 32 |
| #1004 | 1 | 41 |
| #1005 | 0 | — |

A corresponding SQL join:

```sql
SELECT
    o.id AS order_id,
    o.created_at,
    l.id AS line_id,
    l.sku
FROM purchase_orders o
LEFT JOIN order_lines l
    ON l.order_id = o.id
WHERE o.status = 'PAID'
ORDER BY o.created_at DESC, o.id DESC, l.id ASC;
```

Produces the rows:

| SQL Row | order_id | line_id |
| ---: | ---: | ---: |
| 1 | 1001 | 11 |
| 2 | 1001 | 12 |
| 3 | 1001 | 13 |
| 4 | 1002 | NULL |
| 5 | 1003 | 31 |
| 6 | 1003 | 32 |
| 7 | 1004 | 41 |
| 8 | 1005 | NULL |

There are only **5 orders**, yet `LEFT JOIN` returns **8 SQL rows**.

### 3.1. Rule for Counting Rows from LEFT JOIN

With one collection and one `LEFT JOIN` having no other filters or multiplying joins, each order yields:

- `n` lines where `n > 0` → `n` SQL rows.
- Zero lines → one SQL row with `NULL` on the line side.

The total row count can be illustrated as:

\[
\text{joinedRows}=\sum_{\text{order }o}\max(1,\text{lineCount}(o))
\]

This is not a formula you run in SQL; it helps explain why the **post-join row count** differs from the **root entity count**.

### 3.2. Distortion When LIMIT Applies to Joined Rows

If the database executes:

```sql
SELECT
    o.id AS order_id,
    l.id AS line_id
FROM purchase_orders o
LEFT JOIN order_lines l
    ON l.order_id = o.id
WHERE o.status = 'PAID'
ORDER BY o.created_at DESC, o.id DESC, l.id ASC
LIMIT 3 OFFSET 0;
```

the first three rows are:

```text
(1001, 11)
(1001, 12)
(1001, 13)
```

That gives a page of **3 SQL rows but only 1 PurchaseOrder entity**.

The user expects:

```text
[1001, 1002, 1003]
```

yet the limited SQL rows contain only:

```text
[1001, 1001, 1001]
```

Even if the JPA provider deduplicates objects sharing the same ID in the Java result list, that **does not turn three SQL rows into three distinct orders**.

### 3.3. A Worse Distortion: Incomplete Collections

If `Order#1001` has 30 lines but SQL is limited to the first 10 rows, the returned data may contain only **10/30 lines**.

If the provider initializes the collection from those rows, the application risks seeing an incomplete collection. A provider may avoid that risk by **not applying LIMIT directly to joined rows** and paginating differently. Thus one cannot assert that every JPA provider will return a truncated collection; the key takeaway is that **correct and efficient pagination per expectations is not guaranteed when a collection fetch join is combined with paging**.

## 4. Limitations Under the JPA Specification

Under Jakarta Persistence semantics, applying `setFirstResult` or `setMaxResults` to a query with a **collection fetch join** has no behavior guaranteed by the specification in the usual sense.

This is a limitation of the **JPA contract**, not merely a quirk of one ORM.

Therefore avoid reasoning like:

```text
JPA query returning parent entity
+ setMaxResults(20)
+ LEFT JOIN FETCH collection
= guaranteed 20 parent entities with complete collections
```

That equation is **not guaranteed**.

### 4.1. Why Can't the Specification Simply Reduce This to SQL LIMIT?

The provider would have to satisfy two requirements at once:

1. Limit the exact number of parent entities.
2. Load all child rows for those selected parent entities.

Putting `LIMIT` on joined rows generally satisfies only a limit on **SQL row count**, failing to achieve both goals.

To preserve both, a provider might have to use nested queries, an ID-selection step, in-memory processing, or DBMS-specific techniques. JPA does not force all providers into a single implementation strategy for this combination.

### 4.2. Do Not Rely on Accidental Behavior of One Provider Version

A given environment might:

- Emit a warning and **paginate in memory**.
- Reject the query when strict options are enabled.
- Generate SQL different from what you expected.
- Apply special optimizations for certain query shapes.

If you test a page with two small orders and see it pass, do not conclude the query will be correct or fast with thousands of multi-line orders.

**The safe path is to structure queries so they do not rely on unguaranteed behavior.**

## 5. In-Memory Pagination: Right Entity Count Does Not Mean Fast

Some Hibernate versions/configurations detect a collection fetch join combined with pagination and **read more rows than necessary**, then slice the entity list in memory.

For example, the user requests:

```text
Page 0, size 20
```

The database has:

```text
100,000 orders
1,000,000 order_lines
```

If the query has to transfer a huge amount of joined data to the application before paginating, the cost can look like:

```text
Database
   |
   | large volume of joined rows
   v
JDBC / network
   |
   | materialize entities/collections
   v
JPA provider / heap memory
   |
   | deduplicate + page in memory
   v
20 PurchaseOrders returned
```

The UI ultimately receives only 20 orders, yet the background work may process a vastly larger portion of the dataset.

### 5.1. “Correct Result” Does Not Equal “Paginated in the Database”

Suppose a test checks:

```java
assertEquals(20, result.size());
```

That does not prove:

- SQL used `LIMIT 20` properly at the root order scope.
- The provider did not load all joined rows.
- Millions of intermediate objects were not created.
- Latency will stay stable as data grows.
- Every order's collection is complete.
- No ORM warnings occurred.

You must separate **correctness of the final list** from **execution cost**.

### 5.2. Hibernate and the Pagination Over Collection Fetch Warning

Hibernate has warnings regarding applying `firstResult/maxResults` when fetching a collection; exact log messages or codes can vary across versions.

In Hibernate configuration, there is a provider-specific setting:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

Meaning: rather than silently handling it via in-memory pagination, Hibernate can **throw an exception** when it detects this risky query pattern.

This is a **Hibernate option**, not a standard Jakarta Persistence property. When a project uses another provider, look for an equivalent safeguard or enforce at the repository layer that bad queries are never built.

### 5.3. Why Fail Fast?

A small page may work fine in development and turn into a query taking seconds or minutes in production as child row counts grow.

If fail-fast is enabled, the failure surfaces immediately during development/integration instead of waiting for high data volumes. Even so, **fail-fast does not replace proper query design**.

## 6. DISTINCT Does Not Solve the Pagination Limit

Many codebases try to handle this with:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.createdAt DESC
```

`DISTINCT` expresses the intent to return non-repeating `PurchaseOrder` entities according to JPQL semantics.

Yet in the SQL join, these rows:

```text
order_id=1001, line_id=11
order_id=1001, line_id=12
order_id=1001, line_id=13
```

**are not identical across the full column list** because `line_id` differs. A SQL-level `SELECT DISTINCT` cannot collapse distinct-line rows into a single row while still preserving every line.

### 6.1. DISTINCT Deduplicates Across Two Different Layers

- **SQL rows:** each order–line pair can still be its own row.
- **JPA entity results:** the provider can deduplicate root entities by identity.

Even when the Java result contains only one `PurchaseOrder#1001`, a `LIMIT 3` applied to the SQL join still fails to include #1002 and #1003.

### 6.2. Hibernate May Deduplicate Entity Roots

Different Hibernate versions handle duplicate roots in collection fetch joins differently; thus whether JPQL `DISTINCT` is needed and how it propagates to SQL can depend on the version.

**Do not treat “Hibernate automatically deduplicates roots” as a solution for collection fetch-join pagination.** The order of limit application and result boundary issues remain.

### 6.3. COUNT DISTINCT Is a Separate Matter

`COUNT(DISTINCT o.id)` handles multiplied **root entities** in an aggregate count query. However, it does not fix an unguaranteed `SELECT ... JOIN FETCH` paired with `LIMIT/OFFSET`.

Keep three requirements distinct:

1. No duplicate root entities in the result.
2. Total count of root entities matching the filter.
3. Page boundaries applied to root entities, not joined rows.

`DISTINCT` helps with (1) or (2), yet it **does not guarantee (3)**.

## 7. Foundational Solution: Paginate Parent IDs First, Fetch Collection Afterward

A common, controllable approach has two steps:

**Step 1:** Select the exact `pageSize` **PurchaseOrder IDs** in a stable order, without fetching the collection.

**Step 2:** Load the orders whose IDs fall on that page along with their `OrderLine`s, **without applying pagination to the collection fetch query**.

Diagram:

```text
Request pageIndex=0, pageSize=3
             |
             v
   QUERY 1: SELECT o.id ...
            ORDER BY createdAt DESC, id DESC
            OFFSET 0 LIMIT 3
             |
             v
       [1001, 1002, 1003]
             |
             v
   QUERY 2: SELECT DISTINCT o
            LEFT JOIN FETCH o.lines
            WHERE o.id IN (...)
            [NO LIMIT/OFFSET]
             |
             v
   PurchaseOrder#1001 + 3 lines
   PurchaseOrder#1002 + 0 lines
   PurchaseOrder#1003 + 2 lines
             |
             v
   Reorder roots by [1001,1002,1003]
             |
             v
        Page DTOs
```

### 7.1. Step 1: Select IDs in a Stable Order

JPQL:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

Java:

```java
List<Long> ids = em.createQuery(
        "SELECT o.id FROM PurchaseOrder o " +
        "WHERE o.status = :status " +
        "ORDER BY o.createdAt DESC, o.id DESC",
        Long.class
    )
    .setParameter("status", OrderStatus.PAID)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

**No collection fetch join** appears here. The result is a list of parent IDs, so pagination applies cleanly by root IDs.

Computing the offset directly is just for illustration; real applications must validate page index/size and check for multiplication overflow.

### 7.2. Why Does ORDER BY Need a Tie-Breaker?

If you write only:

```jpql
ORDER BY o.createdAt DESC
```

multiple orders may share the exact same `createdAt`. The database is not required to return them in a fixed order without an additional sort criterion.

Therefore, add a unique key:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

Since `id` is a unique primary key, this pair establishes a **deterministic order** when data and criteria remain unchanged.

Never assume SQL automatically sorts by PK when `ORDER BY` is omitted.

### 7.3. Step 2: Fetch the Collection for the Selected IDs

JPQL:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

Java:

```java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT DISTINCT o " +
        "FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines " +
        "WHERE o.id IN :ids",
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
```

**Critically important:** Do not call `setFirstResult` or `setMaxResults` on **this collection fetch query**.

The query loads only the orders chosen by Step 1. All lines of each order in the ID set can be retrieved completely via the fetch join.

### 7.4. Why LEFT JOIN FETCH?

An order with zero lines still belongs on the page. `LEFT JOIN FETCH` preserves it:

```text
Order#1002 -> lines = []
```

If you use `JOIN FETCH` (inner join), an order with an empty collection can be excluded from Step 2 results. Then Step 1 picks 3 IDs while Step 2 returns only 2 orders—a business bug.

### 7.5. Empty ID List

If Step 1 returns `List.of()`, do not build a query with `IN ()` and expect every DBMS/dialect to handle it identically.

```java
if (ids.isEmpty()) {
    return List.of();
}
```

An out-of-range page can return empty content, while the total record count should still come from the count query per the API contract.

## 8. Step 2 Does Not Automatically Preserve Step 1 Ordering

Another common misconception:

> “`WHERE o.id IN :ids` will return orders in the order of the Java List `ids`.”

No such guarantee exists.

If `ids = [1001,1002,1003]`, the database may return:

```text
[1003,1001,1002]
```

The `IN` condition is a membership predicate, **not an `ORDER BY`**.

### 8.1. Reorder by ID Position

```java
Map<Long, PurchaseOrder> byId = new HashMap<>();

for (PurchaseOrder order : orders) {
    byId.put(order.getId(), order);
}

List<PurchaseOrder> ordered = new ArrayList<>();

for (Long id : ids) {
    PurchaseOrder order = byId.get(id);

    if (order == null) {
        // Possible concurrent delete/update between the two steps.
        throw new IllegalStateException(
            "Order disappeared between page and fetch: " + id
        );
    }

    ordered.add(order);
}
```

The Java result preserves the exact `ids` order from Step 1.

### 8.2. Should You Repeat ORDER BY in the Fetch Query?

You could repeat the sort criteria:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
ORDER BY o.createdAt DESC, o.id DESC
```

However, **Step 1 is the source of truth for page membership and order**. If data is modified between the two steps, an `ORDER BY` in Query 2 could produce a different order, or some entities might no longer satisfy the original filter.

Sorting by `ids` in memory preserves the selected order; handling data changes between the two queries must be solved via higher-level transaction/isolation design.

### 8.3. Do Not Depend on Set Iteration Order

Once Step 1 produces `List<Long> ids`, do not accidentally convert it to a `HashSet<Long>` and rely on its iteration order for the API response.

`Set` is for membership/deduplication; `List` preserves page order.

## 9. Separate COUNT Query for Total Order Count

A paginated API response often looks like:

```json
{
  "pageIndex": 0,
  "pageSize": 3,
  "totalElements": 5,
  "content": ["..."]
}
```

`totalElements` must count **matching PurchaseOrders**, not `OrderLine`s or joined rows.

For the status-only filter example:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :status
```

Java:

```java
long total = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.status = :status",
        Long.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
```

### 9.1. Do Not Use a Collection Fetch Join in the Count Query

Avoid:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

`FETCH` exists to load associations of selected entities. An aggregate `COUNT` does not return owning entities to initialize collections on, so this combination is misplaced and may be rejected by the provider.

The count query must be designed **separately**, rather than taking the fetch query and replacing `SELECT o` with `COUNT(o)`.

### 9.2. COUNT with a Regular Join Can Double-Count

This query:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity >= :minimumQuantity
```

counts matching joined rows. If an order has three qualifying lines, that order may be counted three times.

If the goal is the number of **unique orders**:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity >= :minimumQuantity
```

Or avoid root multiplication via `EXISTS`:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.quantity >= :minimumQuantity
)
```

`EXISTS` accurately expresses “which orders have at least one line meeting the condition” without joining child rows into root rows of the outer query.

### 9.3. COUNT Can Diverge from Page Results if Filters Are Inconsistent

If the ID query filters by:

```jpql
WHERE o.status = :status
  AND o.createdAt >= :fromTime
```

while the count query only filters by:

```jpql
WHERE o.status = :status
```

then total metadata will be wrong.

Ensure that the count and page-ID queries share the **exact same definition of the eligible root set**. Valid differences are limited to projection, ordering, and pagination—count needs no `ORDER BY`.

## 10. Complete Java Service: Page IDs, Fetch Lines, Map DTOs

Below is an end-to-end example for a **page of PurchaseOrders with lines**. Structure:

1. Validate inputs.
2. Count root orders.
3. Select page IDs with a stable `ORDER BY`.
4. If IDs are empty, return an empty page.
5. Fetch lines for those exact IDs, without limits.
6. Restore page order.
7. Map to DTOs before closing the persistence context.

### 10.1. DTOs for API Response

Nested records inside a service example:

```java
public record LineDto(
    Long id,
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderDto(
    Long id,
    LocalDateTime createdAt,
    OrderStatus status,
    List<LineDto> lines
) {}

public record OrderPageDto(
    List<OrderDto> content,
    long totalElements,
    int pageIndex,
    int pageSize
) {}
```

DTOs differ from entities in that they do not require JPA to continue lazy-loading when the controller serializes them.

### 10.2. Service Implementation

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;

public final class OrderPageReader {

    public record LineDto(
        Long id,
        String sku,
        int quantity,
        BigDecimal unitPrice
    ) {}

    public record OrderDto(
        Long id,
        LocalDateTime createdAt,
        OrderStatus status,
        List<LineDto> lines
    ) {}

    public record OrderPageDto(
        List<OrderDto> content,
        long totalElements,
        int pageIndex,
        int pageSize
    ) {}

    public OrderPageDto readPage(
            EntityManager em,
            OrderStatus status,
            int pageIndex,
            int pageSize) {

        if (status == null) {
            throw new IllegalArgumentException(
                "status is required"
            );
        }
        if (pageIndex < 0 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                "Invalid page index/size"
            );
        }

        long offset = (long) pageIndex * pageSize;
        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Offset is too large"
            );
        }

        // Step A: count exact number of parent entities.
        long total = em.createQuery(
                "SELECT COUNT(o) FROM PurchaseOrder o " +
                "WHERE o.status = :status",
                Long.class
            )
            .setParameter("status", status)
            .getSingleResult();

        // Step B: select IDs for the exact page, without fetching lines.
        TypedQuery<Long> idQuery = em.createQuery(
            "SELECT o.id FROM PurchaseOrder o " +
            "WHERE o.status = :status " +
            "ORDER BY o.createdAt DESC, o.id DESC",
            Long.class
        );

        List<Long> ids = idQuery
            .setParameter("status", status)
            .setFirstResult((int) offset)
            .setMaxResults(pageSize)
            .getResultList();

        if (ids.isEmpty()) {
            return new OrderPageDto(
                List.of(), total, pageIndex, pageSize
            );
        }

        // Step C: fetch complete lines for the selected ID set.
        // DO NOT apply setFirstResult / setMaxResults here.
        List<PurchaseOrder> fetched = em.createQuery(
                "SELECT DISTINCT o " +
                "FROM PurchaseOrder o " +
                "LEFT JOIN FETCH o.lines " +
                "WHERE o.id IN :ids",
                PurchaseOrder.class
            )
            .setParameter("ids", ids)
            .getResultList();

        // Step D: map by ID to preserve page ordering.
        Map<Long, PurchaseOrder> byId = new HashMap<>();
        for (PurchaseOrder order : fetched) {
            byId.put(order.getId(), order);
        }

        List<OrderDto> content =
            new ArrayList<>(ids.size());

        for (Long id : ids) {
            PurchaseOrder order = byId.get(id);

            if (order == null) {
                throw new IllegalStateException(
                    "Order missing after ID selection: " + id
                );
            }

            List<LineDto> lines = order.getLines()
                .stream()
                .map(line -> new LineDto(
                    line.getId(),
                    line.getSku(),
                    line.getQuantity(),
                    line.getUnitPrice()
                ))
                .toList();

            content.add(new OrderDto(
                order.getId(),
                order.getCreatedAt(),
                order.getStatus(),
                lines
            ));
        }

        return new OrderPageDto(
            List.copyOf(content),
            total,
            pageIndex,
            pageSize
        );
    }
}
```

This is a **self-contained compilation unit** for `OrderPageReader` assuming the entities/enum above exist in the same package and the Java runtime supports `record` and `Stream.toList()`.

### 10.3. Why Build DTOs Inside the Method?

The service has an active `EntityManager`, so it can safely read `order.getLines()` after fetching. DTOs are constructed before returning so the HTTP layer never relies on lazy loading.

The method above **does not start a transaction on its own**. The caller or framework must define the transaction boundary if consistency between count, ID query, and fetch query is needed.

### 10.4. Do Not Silently Return an Incomplete Page by Skipping Missing IDs

If between queries an order is deleted or disappears from the snapshot, the fetch query can return fewer IDs.

The example intentionally throws an error so it **does not silently return a page violating the contract**. In a real application, choose an explicit policy:

- Retry the entire page read operation.
- Apply a transaction/isolation level providing an appropriate snapshot.
- Accept fewer items if the API specifies eventual consistency.
- Return a retryable error or instruct the user to refresh.

No single policy fits every product. What you must avoid is silently assuming both steps always read the exact same snapshot.

## 11. Transactions and Consistency Between Steps

Two data-loading queries run at different points in time:

```text
t1: COUNT(o)        -> total = 5
t2: SELECT o.id ... -> [1001, 1002, 1003]
t3: FETCH o.lines   -> orders and lines
```

Between `t2` and `t3`, the following can happen:

- Order#1002 is deleted.
- An order's `status` is updated.
- A new line is added to Order#1001.
- `createdAt` changes, shifting page order.
- Another transaction inserts a new order at the top of the list.

### 11.1. READ COMMITTED Does Not Provide the Same Snapshot Automatically

In many DBMSs, a `READ COMMITTED` transaction lets each statement see data committed as of that statement's execution time. Hence **three SELECT statements inside the same transaction do not necessarily see an identical snapshot**.

Do not assume that merely adding `@Transactional(readOnly = true)` makes all three queries see the same data. Behavior depends on isolation level and database implementation.

### 11.2. When a Stable Snapshot Is Required

If the business rule demands:

> “The ID list, total order count, and lines must come from one consistent snapshot.”

check your DBMS behavior and consider an appropriate transaction isolation/snapshot level. Keep in mind:

- `REPEATABLE READ` has different semantics across DBMSs.
- Snapshot isolation is not always equivalent to serializable.
- Holding long read transactions increases overhead and can affect concurrency.
- Changes to child collections require considering isolation on child tables too.

Do not raise the isolation level globally across the entire application without evaluating real workload impact.

### 11.3. Multi-Request Pagination Is Even Harder

Even when **a single page** is read consistently, a user may load page 1 after a new order was inserted. With offset pagination, an order may reappear or be skipped across page views.

That is a natural limitation of offset pagination over changing data, **not unique to fetch joins**. Keyset pagination can help in certain cases.

## 12. Counting and Selecting Page IDs When Filtering on a Child

A more complex scenario:

> Show `PAID` orders that have **at least one line whose SKU starts with `"BOOK"`**, still paginated by order, and return **all lines** of the selected orders.

Avoid:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN FETCH o.lines l
WHERE l.sku LIKE :skuPattern
```

Several problems arise:

1. In standard JPQL, a fetch join cannot define an identification variable for the fetched association the way a normal join does; some providers offer extensions, which are non-portable.
2. Putting a condition on a fetch-join child alias can leave the collection containing only lines matching the filter rather than **all lines**.
3. Paginating over a collection fetch join still suffers from row multiplication.
4. `DISTINCT` does not fix these issues automatically.

### 12.1. Place the Existence Condition in the Root ID Selection Step

Use `EXISTS`:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :status
  AND EXISTS (
      SELECT l.id
      FROM OrderLine l
      WHERE l.order = o
        AND l.sku LIKE :skuPattern
  )
ORDER BY o.createdAt DESC, o.id DESC
```

Here each `PurchaseOrder` appears **once in the ID results**, because the main query does not join the collection into rows.

### 12.2. Count Query with the Same Filter

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :status
  AND EXISTS (
      SELECT l.id
      FROM OrderLine l
      WHERE l.order = o
        AND l.sku LIKE :skuPattern
  )
```

### 12.3. Fetch All Lines in Step 2

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

**Do not put `sku LIKE ...` on the fetch join in Step 2** if the screen requires all lines. The SKU condition was already used to select **which orders belong to the page**, not **which lines must appear in the collection**.

### 12.4. Distinguish Two Different Use Cases

**Use case A:** Select orders that have at least one line matching SKU, then show **every line** of each order.

**Use case B:** Select orders and show only **the lines matching SKU**.

The two requirements call for different queries/DTO mappings. Never use a conditional fetch join without clarifying whether the collection is treated as complete or partially filtered.

For Use Case B, it is usually best to use a separate projection for matching lines and build a DTO rather than attaching a partially filtered collection to a managed entity's state.

## 13. When to Use DTO Projections Instead of Fetch Joins

Not every screen needs the whole aggregate or entire collection.

For example, a list page only displays:

- Order ID.
- Creation timestamp.
- Status.
- Total line count.
- Total amount.

There is no need to load every `OrderLine` as an entity just to compute a count.

### 13.1. Scalar-Selecting Projection

DTO:

```java
package com.example.orders.dto;

import java.time.LocalDateTime;

public record OrderSummary(
    Long id,
    LocalDateTime createdAt,
    String status,
    Long lineCount
) {}
```

If the entity enum is `OrderStatus`, the DTO can preserve the enum type instead of a string:

```java
public record OrderSummary(
    Long id,
    LocalDateTime createdAt,
    OrderStatus status,
    Long lineCount
) {}
```

This is an **alternative** to the record just shown; pick only the one definition matching your actual projection.

### 13.2. Counting Lines via Correlated Subquery in JPQL or Aggregate

A more portable way for a list with line counts is `LEFT JOIN` and `GROUP BY`:

```jpql
SELECT
    o.id,
    o.createdAt,
    o.status,
    COUNT(l)
FROM PurchaseOrder o
LEFT JOIN o.lines l
WHERE o.status = :status
GROUP BY o.id, o.createdAt, o.status
ORDER BY o.createdAt DESC, o.id DESC
```

Each resulting group is one order, so `setFirstResult()/setMaxResults()` can apply over the **root groups** after `GROUP BY` in an appropriate query.

Keep in mind:

- No collection is fetched.
- `COUNT` returns `Long`.
- `GROUP BY` can be expensive on large datasets.
- If more collection joins are added, counts can be multiplied; consider `COUNT(DISTINCT l.id)` or subqueries.
- The SQL/provider must support the projection/grouping properly.
- If the list needs no statistics, this query is still more complex than necessary.

### 13.3. When an Even Simpler DTO Is Better

If the UI only needs `o.id, o.createdAt, o.status`, use:

```jpql
SELECT o.id, o.createdAt, o.status
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

No `JOIN` or `FETCH` required.

**Fetch exactly the data the screen needs** before reaching for fetch joins across relationships.

### 13.4. Avoid Returning Managed Entities Directly Over HTTP

If a controller serializes `PurchaseOrder` directly, the serializer may touch `getLines()` and trigger lazy loading, or fail once the persistence context is closed.

DTOs help you:

- Specify explicitly which fields are returned.
- Control child record counts.
- Avoid JSON infinite recursion from bidirectional relationships.
- Prevent accidental loading of associations outside the fetch plan.
- Decouple persistence entities from API contracts.

## 14. Another Option: Parent Page + Separate Query for Children

If you only want to read **one page of parents** and **a set of children**, you do not strictly have to use a fetch join in Step 2.

Step 1 still selects page IDs:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

Step 2 loads parent data:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.id IN :ids
```

Step 3 loads all lines by parent IDs:

```jpql
SELECT l
FROM OrderLine l
WHERE l.order.id IN :ids
ORDER BY l.order.id ASC, l.id ASC
```

Then group lines by `orderId` and assemble into a **DTO**, without mutating persistent collections on managed entities.

### 14.1. Why This Approach Can Work Well

- No SQL join repeating parent columns many times.
- Child rows are queried strictly for the selected ID scope.
- Easy to build independent DTOs.
- No collection fetch join to paginate over.
- Can project only needed columns in the child query.
- Ideal when a parent page has **multiple distinct collections**.

### 14.2. Be Careful About Attaching Filtered Children to Managed Entities

Do not do:

```java
order.getLines().clear();
order.getLines().addAll(filteredLines);
```

just to replace a persistent collection with a UI-filtered subset. JPA can interpret that as modifying the relationship and issue updates/deletes on flush, especially if `orphanRemoval` is enabled.

When you need a filtered child subset, build a **DTO** rather than overwriting persistent collection state with presentation data.

### 14.3. Do Not Accidentally Create N+1

After loading 20 orders, code like:

```java
for (PurchaseOrder o : orders) {
    o.getLines().size();
}
```

can fire 20 extra queries to load uninitialized collections. Querying children with `WHERE l.order.id IN :ids` consolidates the reads into one controlled operation.

## 15. When Multiple Collections Are Needed: Avoid Cartesian Row Multiplication

Suppose `PurchaseOrder` has:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@ManyToMany
private Set<Tag> tags;
```

An order has:

- 30 lines.
- 10 tags.

If you fetch both in one query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.tags
WHERE o.id IN :ids
```

the joined row count can reach **30 × 10 = 300 rows for a single order**.

Across a 20-order page of similar orders, total joined rows become huge. Providers may also enforce constraints on certain collection types—for instance, Hibernate throwing `MultipleBagFetchException` when fetching multiple bags in certain setups.

### 15.1. Split Multi-Collection Loading

One approach:

1. Paginate IDs of 20 orders.
2. Load parents and lines.
3. Load tags for those exact 20 IDs in a separate query.
4. Build DTOs.

Or:

1. Paginate IDs.
2. Query parent DTOs.
3. Query line DTOs.
4. Query tag DTOs.
5. Group by order ID.

**Two or three SQL queries can outperform one massive JOIN query** by avoiding row multiplication and reducing redundant data over the wire.

### 15.2. Measure Row Counts Too, Not Just Query Counts

Do not assume “1 SQL query” is always better than “3 SQL queries.” One query returning 500,000 joined rows can be far worse than three queries returning 20 parents, 200 lines, and 50 tags.

Metrics to observe:

- Number of SQL statements.
- Number of rows returned by the database.
- Bytes transferred over the network.
- Database execution time.
- JVM heap allocation/GC.
- Endpoint p50/p95/p99 latency.

## 16. Does a Collection EntityGraph Solve Pagination?

Entity graphs specify which associations to fetch:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("lines");
```

You can attach it via:

```java
query.setHint("jakarta.persistence.loadgraph", graph);
```

However, if the primary query also uses:

```java
query.setFirstResult(offset);
query.setMaxResults(pageSize);
```

then **you must not assume an entity graph makes collection pagination safe**.

### 16.1. Why?

The graph requests loading the collection. The provider can fulfill this via:

- A join.
- Secondary SELECTs.
- A custom fetch strategy.
- A mix of techniques.

If the graph causes a SQL collection join inside a root-paginated query, row multiplication and limit hazards still apply.

### 16.2. When Is EntityGraph Appropriate?

- Loading **one order's details** with lines.
- Fetching collections for an already-paginated set of IDs.
- Purposefully describing a fetch graph for a non-root-paginated use case.
- Loading a few small single-valued relationships on a page query.

Never treat an entity graph as a magic switch guaranteeing “no N+1 and always-correct pagination.”

### 16.3. @EntityGraph in Spring Data JPA

Example:

```java
@EntityGraph(attributePaths = "lines")
Page<PurchaseOrder> findByStatus(
    OrderStatus status,
    Pageable pageable
);
```

Exercise particular caution: placing a collection `@EntityGraph` on a method returning `Page` does not guarantee accurate, efficient SQL-level root pagination.

A safer pattern is to **paginate IDs first**, then call another repository method with the entity graph or fetch join for those IDs.

## 17. Spring Data JPA: Two-Step Implementation

Spring Data JPA provides `Pageable`, `Page<T>`, and `@Query` to cut boilerplate, yet it still runs atop the JPA provider. It **does not remove collection fetch join limitations**.

### 17.1. Repository Paginating IDs

```java
package com.example.orders;

import java.util.Collection;
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            SELECT o.id
            FROM PurchaseOrder o
            WHERE o.status = :status
            ORDER BY o.createdAt DESC, o.id DESC
            """,
        countQuery = """
            SELECT COUNT(o)
            FROM PurchaseOrder o
            WHERE o.status = :status
            """
    )
    Page<Long> findPageIds(
        @Param("status") OrderStatus status,
        Pageable pageable
    );

    @Query("""
        SELECT DISTINCT o
        FROM PurchaseOrder o
        LEFT JOIN FETCH o.lines
        WHERE o.id IN :ids
        """)
    List<PurchaseOrder> fetchWithLines(
        @Param("ids") Collection<Long> ids
    );
}
```

`Page<Long>` holds **root IDs** and page metadata. `fetchWithLines(...)` takes no `Pageable` and never applies `LIMIT/OFFSET`.

### 17.2. Service Using the Repository

```java
package com.example.orders;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPagingService {

    private final PurchaseOrderRepository repository;

    public OrderPagingService(
            PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Page<PurchaseOrder> findPaidWithLines(
            int pageIndex,
            int pageSize) {

        if (pageIndex < 0
                || pageSize < 1
                || pageSize > 100) {
            throw new IllegalArgumentException(
                "Invalid pagination"
            );
        }

        Page<Long> idsPage = repository.findPageIds(
            OrderStatus.PAID,
            PageRequest.of(pageIndex, pageSize)
        );

        List<Long> ids = idsPage.getContent();

        if (ids.isEmpty()) {
            return idsPage.map(id -> {
                throw new IllegalStateException(
                    "No IDs expected in empty page"
                );
            });
        }

        List<PurchaseOrder> fetched =
            repository.fetchWithLines(ids);

        Map<Long, PurchaseOrder> byId = new HashMap<>();
        for (PurchaseOrder order : fetched) {
            byId.put(order.getId(), order);
        }

        return idsPage.map(id -> {
            PurchaseOrder order = byId.get(id);
            if (order == null) {
                throw new IllegalStateException(
                    "Order missing: " + id
                );
            }
            return order;
        });
    }
}
```

The snippet demonstrates `Page.map` preserving page metadata and ID ordering. In a production REST API, **map further into DTOs within the transaction** rather than returning entities directly:

```java
Page<OrderPageReader.OrderDto> dtoPage =
    entityPage.map(order -> new OrderPageReader.OrderDto(
        order.getId(),
        order.getCreatedAt(),
        order.getStatus(),
        order.getLines()
            .stream()
            .map(l -> new OrderPageReader.LineDto(
                l.getId(),
                l.getSku(),
                l.getQuantity(),
                l.getUnitPrice()
            ))
            .toList()
    ));
```

This snippet reuses `OrderPageReader.OrderDto`/`LineDto` from the earlier example; it must run within a scope where fetched collections can be read.

### 17.3. Why Doesn't Pageable Go Into fetchWithLines?

Because page IDs were already selected in `findPageIds`. The second query must load full data for those IDs rather than re-limiting by joined rows.

### 17.4. Page Metadata Needs a Count Query

Spring Data can derive a count query from a paginated query; for complex JPQL, **declare an explicit `countQuery`** to guarantee accurate root totals.

Do not let the framework attempt to derive a count query by keeping a collection `JOIN FETCH`. That query shape is unsuitable for aggregate counting.

### 17.5. Note on Pageable Sorting

In the example above, the JPQL already contains `ORDER BY o.createdAt DESC, o.id DESC`. Thus `PageRequest.of(pageIndex, pageSize)` passes no dynamic `Sort`.

If the API lets users pick a sort field, whitelist permitted fields and design matching JPQL/Criteria—never concatenate raw column names from input. Every ID-selection query must retain a **unique tie-breaker**.

## 18. What If Only Single-Valued Associations Are Fetch-Joined?

A `@ManyToOne` or `@OneToOne` association has cardinality of at most one target per root. Therefore, a properly mapped to-one fetch join **typically does not multiply rows per root** the way a collection fetch join does.

Example:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

If `o.customer` is a required many-to-one association, a query of this form can work cleanly with root pagination since each order maps to at most one Customer row.

Still, distinguish carefully:

- A properly mapped to-one fetch join does not suffer from **collection row multiplication**.
- If the query also joins another collection for filtering, roots can still repeat.
- LEFT vs INNER joins affect whether optional associations drop roots.
- The provider may emit additional SQL for other eager associations.

Hence you should not say “no fetch join can ever be paginated.” **The specific hazard here is fetch-joining a collection-valued association.**

### 18.1. Is ID Pagination Still Useful with Multiple To-One Associations?

Possibly, though not always required. For a screen needing only order and customer, a DTO query or to-one fetch join often suffices without splitting into two steps.

Choose the strategy based on query shape and use case rather than rigidly applying “every pagination must be two-step.”

## 19. Keyset Pagination: Avoiding Deep OFFSET Limits

Offset pagination:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

with:

```java
setFirstResult(100000);
setMaxResults(20);
```

can grow expensive at deep offsets depending on DBMS and indexes. It is also prone to duplicated or skipped records across pages when new records arrive at the top.

**Keyset pagination** (seek pagination) locates the next page based on the key of the last item from the previous page.

### 19.1. Cursor by createdAt and ID

Suppose the sort is:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

The cursor carries:

```text
lastCreatedAt
lastId
```

Next-page query:

```jpql
SELECT o.id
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

Apply:

```java
setMaxResults(pageSize + 1);
```

to detect whether another page exists.

### 19.2. Why Must ID Be Part of the Cursor?

If multiple orders share the same `createdAt`, storing only the timestamp will skip or duplicate orders. The pair `(createdAt, id)` defines a deterministic order because ID is unique.

The JPQL assumes `createdAt` is non-null; if the field is nullable, define NULL ordering and corresponding cursor logic.

### 19.3. Keyset Does Not Fetch Collections Automatically

After fetching a page of IDs via keyset, still load lines in the next step:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

**Keyset replaces how root IDs are selected**, not the rule for fetching collections for the selected page.

### 19.4. Limitations of Keyset

- Cannot conveniently jump straight to “page 237.”
- APIs usually expose a `nextCursor` rather than `pageIndex`.
- Requires stable sort keys and matching indexes.
- If sort key values are mutated between requests, drift can still occur.
- May omit total counts per request, though if exact totals are required, a count query is still needed.

Keyset is a helpful technique, not a cure for every data-consistency issue.

## 20. Separating Child-Collection Pagination from Parent Pagination

Another use case:

> A list page of 20 orders where each order displays only its **first two product lines** with a “View more” button.

If you fetch all lines for 20 orders, a single order with 10,000 lines forces the service to load all 10,000 even though the UI displays two.

### 20.1. Two Different Pagination Dimensions

- **Parent pagination:** select 20 orders.
- **Child pagination:** select 2 lines per order.

These two problems are not solved by a single `LIMIT 40` on joined rows.

### 20.2. Simple API Design

You can:

1. Return DTOs for 20 orders, including `lineCount`.
2. When the user opens an order, call `GET /orders/{id}/lines?page=...`.
3. Paginate `OrderLine` directly by `orderId` with a stable sort order.

Child query:

```jpql
SELECT l
FROM OrderLine l
WHERE l.order.id = :orderId
ORDER BY l.id ASC
```

Here:

```java
setFirstResult(childOffset);
setMaxResults(childPageSize);
```

applies to **OrderLine roots**, not to a collection fetch join on `PurchaseOrder`.

### 20.3. When Top-N Children per Parent Are Needed in One Shot

SQL using a window function such as `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ...)` can retrieve the first N child rows per order. Syntax and performance vary by DBMS, often implemented with a native query and DTO mapping.

Never try to force a global `JOIN FETCH` with `LIMIT` to mean “2 lines per order.” It does not express per-group child pagination.

## 21. Batch Fetching and Subselect Fetching

If an application loads a page of `PurchaseOrder` without fetch-joining lines and then iterates over lines, it can trigger N+1 queries:

```text
1 query for 20 orders
20 queries for lines
```

Some providers support:

- **Batch fetching:** grouping multiple collection owner keys into fewer queries.
- **Subselect fetching:** loading collections for a group of entities based on the previously executed query.
- **Second-level cache:** avoiding certain database reads if data is cached.

Hibernate-specific example:

```java
@org.hibernate.annotations.BatchSize(size = 32)
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

This is not a standard Jakarta Persistence annotation. It can reduce N+1 on supporting providers, but:

1. Measure SQL to verify.
2. It does not replace use-case-driven DTO design.
3. Exact batch sizes/query counts are not guaranteed across every configuration.
4. It does not lift pagination limits if the query still uses a collection fetch join.

### 21.1. Batch Fetching vs Two-Step

**Two-step IDs + fetch join**:

- Very explicit about root page membership.
- Loads collections immediately for chosen IDs.
- Can still yield large joined row counts if a single owner has a massive collection.

**Page roots + batch loading**:

- May issue multiple SQL queries, though not necessarily N times.
- Useful when the provider optimizes collection loading well.
- Requires ensuring collections are actually initialized inside the transaction before building DTOs.

No single strategy is optimal for every parent/child ratio.

## 22. Collection Integrity and orphanRemoval

When loading a fetch-joined collection, JPA normally populates a persistent collection managed inside the persistence context.

If a query filters children and the provider marks the collection as initialized, there is a danger of mistaking the **collection as containing only the elements matching the filter**.

This is especially critical with:

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true,
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

If application code operates on a partially filtered collection and modifies or removes elements, the consequences can be severe.

### 22.1. Filter Roots Using Only EXISTS

If you need “orders with at least one line having quantity > 5,” use `EXISTS` to choose root IDs. Then fetch **all** lines if the domain needs to work on the aggregate.

### 22.2. Use DTOs for Filtered Child Data

If the UI only wants lines matching a condition, query:

```jpql
SELECT l
FROM OrderLine l
WHERE l.order.id IN :ids
  AND l.quantity > :minQuantity
ORDER BY l.order.id, l.id
```

and group into DTOs. Never overwrite a managed entity's persistent collection with a filtered subset.

### 22.3. Do Not Confuse Fetch with Cascade

- `fetch = LAZY/EAGER`: when data is loaded.
- `CascadeType.ALL`: which lifecycle operations propagate.
- `orphanRemoval = true`: how children removed from an owning relationship are handled.

These are distinct concepts. Fetch-join pagination is a **querying and loading** issue, not a property of cascading.

## 23. Why Don't @OrderBy or @OrderColumn Fix Root Pagination?

`@OrderBy` on a collection:

```java
@OneToMany(mappedBy = "order")
@OrderBy("id ASC")
private List<OrderLine> lines;
```

only controls the ordering of lines.

`@OrderColumn` persists list element positions in the database:

```java
@OneToMany(mappedBy = "order")
@OrderColumn(name = "position_idx")
private List<OrderLine> lines;
```

Neither annotation turns a collection into a single-valued association, nor do they stop SQL JOINs from multiplying rows.

**Collection order** is separate from **parent entity page order**.

### 23.1. Example of Two Independent Orders

```text
Order page:
  1003, 1002, 1001  (by createdAt DESC)

Lines in Order#1003:
  31, 32, 33        (by @OrderBy/@OrderColumn)
```

The root-ID query preserves the first order. The line-loading query preserves the second order if the UI needs it. A simple `ORDER BY l.id` cannot replace both.

## 24. Paginating When JOIN Filters Without FETCH

A query without `FETCH` can still multiply root rows if it joins a collection:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity >= :minQuantity
ORDER BY o.createdAt DESC, o.id DESC
```

If an order has 4 lines matching the condition, the query can produce multiple result rows for that order.

Therefore:

> **It is not only `JOIN FETCH` that needs attention for row multiplication.** Regular collection JOINs can also break root pagination if duplicates are not controlled.

### 24.1. When Can DISTINCT Help?

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity >= :minQuantity
ORDER BY o.createdAt DESC, o.id DESC
```

For a query selecting only the root entity and not fetching children, SQL/provider may apply `DISTINCT` so that roots before `LIMIT` are properly deduplicated—depending on SQL shape, projection, and ordering.

Even then, this remains a more complex query and `countQuery` must be carefully defined. `EXISTS` is usually simpler for **filtering roots by child existence**, because it avoids multiplying roots in the first place.

### 24.2. Use EXISTS When the Question Is Existence

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.quantity >= :minQuantity
)
ORDER BY o.createdAt DESC, o.id DESC
```

The main query still produces one root candidate per order, making it much better suited for pagination.

## 25. Testing Page Correctness

To evaluate a pagination solution, do not test only with one line per order. You need data shapes that expose bugs.

| Case | Objective |
| --- | --- |
| Order with 0 lines | `LEFT JOIN` still keeps the order on the page. |
| Order with 1 line | Baseline case. |
| Order with 30 lines, pageSize 10 | Ensure one order does not fill an entire page of SQL rows. |
| Two orders with same `createdAt` | ID tie-breaker ensures deterministic ordering. |
| 5 orders, pageSize 3 | Page 0 has 3 roots; page 1 has 2 roots. |
| Order with multiple matching lines | Root is not counted multiple times. |
| Two collections (lines/tags) | Does not accidentally trigger huge row multiplication. |
| Out-of-bounds result page | Empty content, valid total metadata. |
| Child added between two queries | Defined consistency policy holds. |
| Order deleted between two queries | Missing ID handled explicitly, never violates contract silently. |
| Filter with/without child | Count and page ID queries share exact predicates. |
| Empty IN list | Does not generate non-portable SQL `IN ()`. |

### 25.1. Page Result Invariants

Given page size `N` and a stable dataset, these invariants should hold:

1. `content.size() <= N`.
2. Each root ID appears at most once in `content`.
3. Content IDs follow the chosen `ORDER BY`.
4. `totalElements` counts root entities, not child rows.
5. Roots on the page satisfy the filter.
6. If the UI requires the full collection, each root's lines are **complete as of the data snapshot**.
7. Page size never shrinks because one root has many child rows.
8. No collection fetch query unintentionally receives `setFirstResult`/`setMaxResults`.

These are **business-solution quality requirements**. This lesson covers how to design tests; test execution is separate from authoring the documentation.

### 25.2. Inspecting Actual SQL

Enable provider SQL logging/metrics to check:

- Does the ID query use `LIMIT/OFFSET` or equivalent syntax?
- Does the fetch query accidentally carry `LIMIT/OFFSET`?
- Are there any in-memory pagination warnings?
- Is there unexpected N+1 SQL?
- Approximately how many SQL rows are returned?
- How do heap usage and latency change as `pageSize` increases?

Never use only the count of entities returned in Java as your sole measurement.

### 25.3. Hibernate-Specific Fail-Fast

In Hibernate environments, enable:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

and run integration tests to catch dangerous repository methods early. This is a provider-specific defense, not a substitute for tests verifying root counts and collections.

## 26. Common Mistakes

### Mistake 1 — Believing setMaxResults Limits Root Count with Collection Fetch Joins

```java
query.setMaxResults(20);
```

when the query uses `LEFT JOIN FETCH o.lines` does not guarantee receiving 20 orders as intended.

**Avoidance:** Paginate root IDs first, then fetch lines without paging.

### Mistake 2 — Thinking DISTINCT Solved Everything

`SELECT DISTINCT o` can deduplicate root results, yet it does not fix SQL `LIMIT/OFFSET` operating over joined rows.

### Mistake 3 — Failing to Separate SQL Rows from Entity Roots

One order with 100 lines can generate 100 SQL rows. Never equate SQL row count with order count.

### Mistake 4 — Ignoring In-Memory Pagination Warnings

The provider can pull in huge row sets and slice content afterward, hurting RAM and latency. Fix the query shape instead of silencing the log.

### Mistake 5 — Using INNER JOIN FETCH When Collections Can Be Empty

Orders with zero lines get dropped from the fetch result.

**Avoidance:** Use `LEFT JOIN FETCH` when empty roots must be preserved.

### Mistake 6 — Passing Pageable into the Step 2 Collection Fetch Query

The page was already determined by IDs; the fetch query must not apply limit/offset.

### Mistake 7 — Assuming IN Preserves ID Order

`WHERE id IN :ids` does not guarantee output matches the Java List order.

**Avoidance:** Reorder in Java by Step 1 IDs or apply an appropriate `ORDER BY`.

### Mistake 8 — Sorting Only by a Non-Unique Timestamp

If multiple orders share `createdAt`, pages become unstable even without joins.

**Avoidance:** Add `id` as a tie-breaker.

### Mistake 9 — Counting Joined Rows Instead of Roots

`COUNT(o)` over `JOIN o.lines` can count an order multiple times.

**Avoidance:** Use `COUNT(DISTINCT o.id)` or `COUNT(o)` with `EXISTS`.

### Mistake 10 — Putting JOIN FETCH Inside countQuery

An aggregate count does not need to load collections, and fetch-join syntax there can be invalid.

### Mistake 11 — Filtering Children in Step 1 and Fetching Only Matching Children in Step 2

If the UI wants full lines, fetched collections will be incomplete. Separate **root predicates** from **child projections**.

### Mistake 12 — Combining Multiple Collections in One JOIN FETCH

Produces Cartesian row multiplication and hits provider constraints.

**Avoidance:** Query collections separately or group via DTOs.

### Mistake 13 — Thinking @EntityGraph Automatically Fixes Pagination

An entity graph asks for a fetch; the provider may still use a collection join or other load strategy. Inspect the SQL.

### Mistake 14 — Turning All OneToMany Mappings Into EAGER

Static `EAGER` forces every use case to load collections, increasing cost without solving pagination.

### Mistake 15 — Returning Managed Entities Directly as JSON

Serializers can hit lazy collections outside the transaction or emit uncontrolled SQL.

**Avoidance:** Map to DTOs inside the service according to an explicit fetch plan.

### Mistake 16 — Modifying Persistent Collections Just to Display a Subset

If the entity is managed and has `orphanRemoval`/cascade, altering the collection can cause unintended DML at flush time.

**Avoidance:** Use DTOs for filtered child data.

### Mistake 17 — Using a Transaction Without Checking Isolation

Two queries in the same transaction do not necessarily see the same snapshot, depending on DBMS/isolation.

### Mistake 18 — Using Deep Offsets Without Measuring Performance

Deep `OFFSET` can be expensive. Consider keyset pagination when appropriate for the use case.

### Mistake 19 — Thinking Keyset Pagination Fetches Collections Safely by Itself

Keyset selects IDs; collections still need to be loaded for those IDs via an appropriate query.

### Mistake 20 — Testing Only Orders with One Line

With one line per order, joined rows look 1:1 and hide the bug. Test skewed datasets, empty collections, and large collections.

## 27. Practice Exercises

### Exercise 1 — Count SQL Rows

There are four orders with line counts of 3, 0, 2, and 1. How many rows does a `LEFT JOIN` over lines return when no other filters exist?

**Answer:** `3 + 1 + 2 + 1 = 7` rows. The order with zero lines still produces one row with null on the line side.

### Exercise 2 — Does LIMIT 3 Mean Three Orders?

The first order has 5 lines. A SQL join runs with `LIMIT 3`.

**Answer:** You may receive only three rows belonging to that same first order, not three orders. With a collection fetch join, intended root pagination is not guaranteed.

### Exercise 3 — What Does DISTINCT Help With?

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

**Answer:** Expresses the intent not to return duplicate root entities, yet does not collapse multiple joined rows into one row while preserving all children so that `LIMIT` pages roots accurately.

### Exercise 4 — Selecting Second-Page IDs

There are five orders, `pageSize` 3, 0-based `pageIndex`.

**Answer:** Step 1 selects `pageIndex` 1 → `offset = 3`, `maxResults = 3`; theoretical result is `#1004, #1005`.

### Exercise 5 — Fetching Orders Without Lines

An order in the page IDs has zero lines. Should Step 2 use `JOIN` or `LEFT JOIN FETCH`?

**Answer:** `LEFT JOIN FETCH` so that the order is preserved in the result.

### Exercise 6 — Step 2 Shuffled Ordering

IDs are `[1001,1002,1003]`, yet the fetch query returns `[1003,1001,1002]`.

**Answer:** Index into a `Map` by ID, then iterate the IDs List to construct the output in original order. `IN` is not `ORDER BY`.

### Exercise 7 — Is This COUNT Correct?

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity > 2
```

One order has three matching lines.

**Answer:** That order may be counted three times. Use `COUNT(DISTINCT o.id)` or `EXISTS` if counting root orders.

### Exercise 8 — Finding Orders Containing a BOOK Line

The UI needs **every line** of orders that have at least one `BOOK` line.

**Answer:** Use `EXISTS` in the root-ID selection query, then fetch all lines for the chosen IDs. Do not fetch only `BOOK` lines when the complete collection is required.

### Exercise 9 — Multiple Collections

An order has 20 lines and 10 tags. Roughly how many rows can a query fetch-joining both collections produce for that order?

**Answer:** Around `20 × 10 = 200` joined rows, depending on data and join conditions.

### Exercise 10 — Entity Graph and Page

A Spring Data repository returns `Page<PurchaseOrder>` and applies `@EntityGraph(attributePaths="lines")`.

**Answer:** Do not assume it is safe automatically; inspect the fetch strategy and switch to paging root IDs then fetching collections if needed.

### Exercise 11 — Choosing DTOs

A list only needs ID, status, and line count.

**Answer:** Use a scalar/DTO projection with `COUNT`/`GROUP BY` or appropriate count logic. No need to fetch full `OrderLine` entities.

### Exercise 12 — Concurrent Order Deletion

Step 1 returns IDs including Order#1002; before Step 2 runs, another transaction deletes it.

**Answer:** Query 2 can return a missing order. Design an explicit snapshot/transaction policy or retry/error handling rather than silently claiming the page is complete.

### Exercise 13 — Keyset Pagination

Sorted by `createdAt DESC, id DESC`. Cursor is `(2026-11-15T09:00, 1003)`.

**Answer:** Select subsequent orders where `createdAt < cursorTime` or timestamp matches and `id < cursorId`, with `ORDER BY createdAt DESC, id DESC`. Fetch lines for the selected IDs in the next step.

### Exercise 14 — Lazy N+1

A page of 20 orders is loaded; a loop accessing `o.getLines()` emits multiple SQL queries.

**Answer:** Use batch fetching/provider optimization, fetch lines by ID set, or execute a separate child query. Do not reflexively switch every collection to `EAGER`.

### Exercise 15 — Inspecting Page Metadata

`totalElements` equals the number of lines while page content holds orders.

**Answer:** The count query has the wrong scope; it must count `PurchaseOrder` roots under the same filters rather than counting joined rows.

## 28. Self-Check Questions

**1. Why does `JOIN FETCH o.lines` make root pagination hard to guarantee?**

Because one parent entity can produce many SQL rows, whereas `LIMIT/OFFSET` applies to rows rather than automatically grouping by parent.

**2. Can you rely on `setMaxResults(20)` with a collection fetch join to guarantee 20 root entities?**

No. JPA does not guarantee the outcome of this combination.

**3. Does `DISTINCT` fix row multiplication inherent in collection fetching?**

No. It helps deduplicate roots in the result, but does not perform SQL pagination by root automatically.

**4. What might a provider do when encountering collection fetch pagination?**

Depending on provider/version: paginate in memory, log a warning, fail fast, or apply other behavior. Never depend on one unguaranteed handling path.

**5. What is the safe two-step query shape?**

Paginate root IDs without fetching collections; then fetch collections for those exact IDs without pagination on the fetch query.

**6. Why is `LEFT JOIN FETCH` needed when collections can be empty?**

So parent entities with no children are not dropped.

**7. Why is `WHERE id IN :ids` insufficient to preserve page order?**

Because `IN` tests membership, not ordering.

**8. Why is `ORDER BY createdAt DESC` not stable enough?**

Because timestamps can collide; add a unique key such as `id DESC`.

**9. What should the count query count?**

Count matching root entities, not joined child rows.

**10. Should `JOIN FETCH` be used inside `COUNT`?**

No; counting does not load collections and the combination can be invalid.

**11. Which method filters roots by children without multiplying roots?**

An `EXISTS` correlated subquery.

**12. If the UI needs all lines of orders matching a child condition, should you filter the fetch join itself?**

No; select roots via `EXISTS` and then fetch the full collection.

**13. If you only need the first two children per order, does `LIMIT 40` over a join of 20 orders work?**

No. Per-group child pagination is a different problem requiring its own query/DTO.

**14. Does an entity graph eliminate all collection fetch pagination risks?**

No. It specifies fetch requirements; the provider still decides how to load them.

**15. Does a to-one fetch join necessarily multiply root rows like a collection fetch join?**

No. With proper single-valued cardinality, it does not multiply rows per child; other joins still have to be inspected.

**16. Why is a DTO projection usually well suited for list views?**

It reduces loaded data and avoids initializing entity collections when the UI only needs a few scalar fields.

**17. Are two queries in the same `READ COMMITTED` transaction guaranteed to see the same snapshot?**

Not necessarily, depending on DBMS and isolation semantics.

**18. Which step of the process does keyset pagination replace?**

It replaces how page root IDs are selected; it does not replace how collections are fetched for those IDs.

**19. If an order has 100 lines, what does `pageSize = 10` mean?**

`pageSize = 10` limits the **number of orders** if that is the API contract, not just 10 SQL rows from a join.

**20. What should you observe besides `content.size()`?**

SQL shape, row counts, SQL query count, in-memory pagination warnings, heap usage, latency, and collection completeness.

**21. Why shouldn't you blindly use one `JOIN FETCH` for both lines and tags?**

Because it can create huge row multiplication and hit provider restrictions.

**22. Why is mutating a persistent collection to show a filtered subset dangerous?**

It can trigger relationship updates/DML on flush, especially with `orphanRemoval`/cascade; use DTOs instead.

**23. Can you select root IDs with a query lacking `ORDER BY`?**

Not if you want stable pagination.

**24. Why test orders with zero children?**

To catch queries using inner joins that drop roots and distort page sizes.

**25. What is the single most important takeaway of this lesson?**

**Paginate roots first, load collections afterward; never assume a collection fetch join with `LIMIT/OFFSET` will paginate parent entities correctly on its own.**

## 29. Final Takeaways

In JPA applications, **collection fetch joins** and **parent-entity pagination** are two requirements that must be coordinated intentionally.

With:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.createdAt DESC
```

paired with `setFirstResult()/setMaxResults()`, JPA **does not provide a guarantee of accurate, efficient root pagination as expected**. An order with many lines can generate many SQL rows; providers may paginate in memory or vary by version. `DISTINCT` does not solve the underlying problem on its own.

When you need a page of parents along with complete collections, prefer:

1. **Query parent entity IDs** with accurate filters and a deterministic `ORDER BY` having a unique tie-breaker.
2. **Apply pagination to the ID query**, never to the collection fetch query.
3. **Fetch associations for those exact IDs** using `LEFT JOIN FETCH` without limit/offset, or using separate child queries.
4. **Restore page order** according to the selected ID list.
5. **Count total root entities using a separate count query** with the same filters.
6. **Map DTOs within the unit of work** so serialization never triggers lazy loading.
7. **Define a consistency policy** for data changing between count, ID query, and fetch query.
8. **Measure SQL row counts, latency, memory, and provider warnings** rather than inspecting only the number of returned entities.

If the UI only needs scalar fields, use a **DTO projection** instead of loading collections. If very deep pagination or continuously changing data is involved, consider **keyset pagination** in the root-ID selection step. If multiple collections are needed, consider **separate queries or batch fetching** to avoid row multiplication.

**Never equate “the final query returned the right number of Java elements” with “the database paginated the parent entity scope properly.”** Good pagination design simultaneously guarantees page membership, stable ordering, complete collection data per use case, and acceptable query cost.
