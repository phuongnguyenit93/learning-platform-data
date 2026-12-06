# Two-Step ID-First Pagination When Fetching Additional Collections

## 1. Does a Page of 20 Orders Really Read Only 20 SQL Rows?

A sales admin screen needs to show the 20 newest orders. Each order can contain multiple line items, and the UI displays product names, quantities, or prices directly beneath each order. With Hibernate ORM, the first attempt often looks like:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.items
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.PAID)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

Looking at the Java code, it appears to load only 20 orders. However, an order with 5 line items produces 5 SQL rows after joining the items table. If 10,000 orders all have items, limiting to 20 **SQL rows** would fail to return 20 **complete orders**. Instead, Hibernate may load the massive joined result set and paginate in memory to avoid truncating collections.

**Two-step ID-first pagination** resolves this mismatch by separating two responsibilities:

1. **Step 1 — select the page of root entity identifiers (IDs):** the database limits the exact number of `PurchaseOrder`s to display.
2. **Step 2 — fetch entities and collections for those exact IDs:** Hibernate hydrates all needed associations for the selected parents without placing `LIMIT`/`OFFSET` on joined rows.

As a result, the application preserves both **parent page accuracy** and **collection completeness**. This is a core strategy in the **Results and Pagination** chapter of Hibernate ORM.

### Learning Objectives

After this lesson, you will be able to:

- Explain why collection fetch joins and `LIMIT`/`OFFSET` should not be combined directly.
- Understand row multiplication, Hibernate's in-memory pagination warning, and fail-fast configuration.
- Write ID-first queries, ID-set fetch queries, and restore original page ordering.
- Combine `COUNT`, `Page`, `Slice`, and keyset pagination with two-step loading.
- Handle child-based filters via `EXISTS` instead of parent-multiplying `JOIN`s.
- Recognize limits when fetching multiple collections, very large collections, DTOs, and N+1 queries.
- Understand the time gap between two `SELECT`s, transaction isolation, and concurrent data mutations.
- Design SQL/ORM tests verifying page sizes, ordering, and complete collections.
- Measure actual costs using SQL logging, returned row counts, and `EXPLAIN ANALYZE`.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, and PostgreSQL. Details regarding warning behavior, generated SQL, and provider-specific APIs should be confirmed against your actual Hibernate version. The cardinality principles of `JOIN` and `LIMIT` hold regardless of framework.

## 2. Parent, Child, and the Unit of Pagination

Suppose `PurchaseOrder` is the root entity and `OrderItem` is its child collection:

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ PURCHASE_ORDERS : places
    PURCHASE_ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced
    PURCHASE_ORDERS {
        bigint id PK
        bigint customer_id FK
        bigint tenant_id
        varchar status
        numeric total_amount
        timestamp created_at
        timestamp deleted_at
    }
    ORDER_ITEMS {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        integer line_number
        integer quantity
    }
~~~

For an order listing page, **the unit of pagination is `PurchaseOrder`**. Each order may have 0, 1, 3, 100, or thousands of `OrderItem` rows.

Example:

| Order ID | OrderItem count | Rows on LEFT JOIN |
|---:|---:|---:|
| 101 | 3 | 3 |
| 102 | 0 | 1 |
| 103 | 5 | 5 |
| 104 | 1 | 1 |
| 105 | 20 | 20 |

`LEFT JOIN` emits at least one row for orders with zero items, with child columns set to `NULL`. When joining one collection, total rows are roughly:

~~~text
joinedRows = sum(max(1, childCount(order))) across orders
~~~

In the table above, 5 `PurchaseOrder`s produce 30 SQL rows. A page of 5 parents does not mean a joined query returns 5 rows.

### 2.1. SQL LIMIT Cuts Post-JOIN Rows

~~~sql
SELECT
    o.id AS order_id,
    i.id AS item_id
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
ORDER BY o.id
LIMIT 4;
~~~

The result might be:

| order_id | item_id |
|---:|---:|
| 101 | 1001 |
| 101 | 1002 |
| 101 | 1003 |
| 102 | NULL |

The database returned only **2 parents** despite `LIMIT 4`. Even raising `LIMIT` to 6 would not guarantee 6 parents: the cap still operates on joined rows. If one `Order` has 100 items, an SQL `LIMIT 20` page might contain only the first slice of a single `Order`'s collection.

### 2.2. Why Is Slicing a Collection Semantically Wrong?

If Hibernate marks a collection as initialized after a fetch join, the application treats:

~~~java
order.getItems().size()
~~~

as the order's true item count. If SQL `LIMIT` sliced the collection mid-way, that count would not match all items in the database. Consequently, Hibernate avoids pushing pagination directly to SQL for collection fetch joins with limit/offset; instead, it loads all matching joined rows, deduplicates roots, and slices the page in memory.

This preserves object-graph completeness at the cost of potentially severe memory, network, and latency issues.

## 3. Signs Hibernate Is Paginating in Memory

A query combining a collection fetch join with `setFirstResult`/`setMaxResults`:

~~~java
select distinct o
from PurchaseOrder o
left join fetch o.items
order by o.createdAt desc, o.id desc
~~~

typically emits a warning:

~~~text
HHH90003004: firstResult/maxResults specified with collection fetch;
applying in memory
~~~

In Hibernate 6, this safeguard prevents slicing collections when the ORM cannot apply `LIMIT` to parents while still fetching complete children normally.

### 3.1. Why Can a Seemingly Correct Page Still Be Slow?

Suppose there are:

- 50,000 orders matching the filter.
- An average of 8 items per order.
- Page size = 20.

A single joined query across all orders produces roughly **400,000 SQL rows** before Hibernate slices the 20 root entities to display. Since the final DTO still has 20 orders, tests checking only page size miss the issue completely. Meanwhile, the database, driver, network, and JVM did orders of magnitude more work.

Symptoms:

- Endpoint slows down as total orders grow, even with a fixed page size.
- Heap spikes or heavy GC.
- Logs show only one SQL statement returning massive row counts.
- Logs show no `LIMIT`/`OFFSET` on the joined query despite `Pageable`.
- Hibernate logs the pagination-over-collection-fetch warning.

### 3.2. Enabling Fail-Fast Configuration

Spring Boot:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        query:
          fail_on_pagination_over_collection_fetch: true
~~~

Or direct Hibernate property:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

When enabled and Hibernate detects this pattern, it throws an exception rather than silently paginating collection fetch results in memory. This is a valuable guardrail in dev/test; consider enabling it in production too so a new query cannot quietly cause an outage.

**This setting only detects the mistake; it does not optimize the query.** You must redesign the query so the database paginates roots before fetching collections.

### 3.3. DISTINCT Does Not Fix the Root Cause

~~~hql
select distinct o
from PurchaseOrder o
left join fetch o.items
~~~

`DISTINCT` expresses root entity deduplication, yet SQL rows with different `item_id` values remain distinct. Even though Hibernate 6 deduplicates roots in memory after fetch joins, the SQL rows transferred and `OrderItem` instances hydrated do not shrink just from adding `DISTINCT`. Do not use `DISTINCT` as a fix for in-memory pagination.

## 4. The Right Two Steps: ID Page First, Fetch Graph Second

Full flow:

~~~mermaid
flowchart TD
    A[Request: page 0 size 20 + filter] --> B[Query 1: select IDs of 20 Orders]
    B --> C[Database LIMIT/OFFSET on parent IDs]
    C --> D{Any IDs?}
    D -->|No| E[Return empty page and matching count]
    D -->|Yes| F[Query 2: SELECT Order LEFT JOIN FETCH items WHERE ID IN list]
    F --> G[Hibernate hydrates complete entities and collections]
    G --> H[Build Map by Order ID]
    H --> I[Restore order from Step 1 ID list]
    I --> J[Map DTOs and return page]
~~~

### 4.1. Step 1 — Select Only Parent IDs

PostgreSQL:

~~~sql
SELECT o.id
FROM purchase_orders o
WHERE o.tenant_id = :tenant_id
  AND o.status = 'PAID'
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20 OFFSET 0;
~~~

Each row is one order ID. With no to-many join, `LIMIT 20` corresponds to at most 20 `PurchaseOrder`s.

HQL:

~~~hql
select o.id
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.status = :status
  and o.deletedAt is null
order by o.createdAt desc, o.id desc
~~~

Pagination code applies `setFirstResult`/`setMaxResults` on the ID query; the database executes `LIMIT`/`OFFSET` per dialect.

### 4.2. Step 2 — Fetch Those Exact Parents with Their Collections

HQL:

~~~hql
select distinct o
from PurchaseOrder o
left join fetch o.items
where o.id in :ids
  and o.tenantId = :tenantId
  and o.deletedAt is null
~~~

The second query has **no `Pageable`, `setFirstResult`, or `setMaxResults`**. Because there are at most 20 IDs, Hibernate fetches complete collections for the exact parents on that page without scanning all orders in the system.

Illustrative SQL:

~~~sql
SELECT o.*, i.*
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.id IN (?, ?, ?, ...)
  AND o.tenant_id = ?
  AND o.deleted_at IS NULL;
~~~

An order on the page with 30 items emits 30 SQL rows, all of which are genuinely needed to hydrate its collection. The second query's size depends only on the items of the **selected parents**, no longer on all matching orders in the database.

### 4.3. Why Use LEFT JOIN FETCH?

Using `INNER JOIN FETCH` drops orders with zero items in Step 2 even though Step 1 selected their IDs. To retain orders with empty collections, `LEFT JOIN FETCH` is required.

### 4.4. ORDER BY in Step 2 Cannot Replace Preserving Page Order

SQL `IN` does not guarantee result order matches the input ID list. For example:

~~~text
Step 1 IDs   = [105, 101, 104, 102]
Fetch result = [101, 102, 104, 105]
~~~

Returning the fetch query's order directly displays the page in the wrong order. You must **reorder according to Step 1's ID list** in Java.

### 4.5. Step 2 Must Never Paginate

Wrong:

~~~java
fetchQuery.setMaxResults(pageSize);
~~~

When the second query has a collection fetch join, adding a limit brings the original bug right back. Pagination finished in the ID query; the fetch query must retrieve all items for the selected parents.

## 5. Java Entity Structure Used in Examples

Below are two entities (abbreviated yet consistent across all queries):

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @OrderBy("lineNumber ASC, id ASC")
    private List<OrderItem> items = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Instant getCreatedAt() { return createdAt; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public List<OrderItem> getItems() { return items; }
}

enum OrderStatus { DRAFT, PAID, CANCELLED }
~~~

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_items")
public class OrderItem {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "line_number", nullable = false)
    private int lineNumber;

    @Column(name = "sku_snapshot", nullable = false)
    private String skuSnapshot;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderItem() {}

    public Long getId() { return id; }
    public int getLineNumber() { return lineNumber; }
    public String getSkuSnapshot() { return skuSnapshot; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
~~~

Each public class/enum resides in its own Java file; these snippets show mapping structure without full constructors, business setters, or migrations. Using `skuSnapshot` gives the screen the SKU captured at order creation without accidentally triggering lazy loading to `Product` during DTO mapping.

### 5.1. Collection Ordering vs. Page Ordering

`@OrderBy` on `items` sorts items **within each order** by `lineNumber`/`id`. It does not order the list of `PurchaseOrder`s on a `Page`. Parent order is dictated by the Step 1 ID query and must be preserved independently.

Also note `@OrderBy` is not equivalent to `@OrderColumn`: one sorts by an attribute, while the other persists collection index positions in the database with different semantics. Choose per your domain model.

## 6. Spring Data JPA Repository: Two Dedicated Queries

Repository:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.Collection;
import java.util.List;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    // Query 1: paginate only parent IDs.
    @Query("""
        select o.id
        from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.status = :status
          and o.deletedAt is null
        order by o.createdAt desc, o.id desc
        """)
    List<Long> findPageIds(
        @Param("tenantId") Long tenantId,
        @Param("status") OrderStatus status,
        Pageable pageable
    );

    // Query 2: fetch full items for a selected set of IDs.
    @Query("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.items
        where o.id in :ids
          and o.tenantId = :tenantId
          and o.deletedAt is null
        """)
    List<PurchaseOrder> fetchWithItems(
        @Param("ids") Collection<Long> ids,
        @Param("tenantId") Long tenantId
    );

    // Query 3 (optional): total matching parents.
    @Query("""
        select count(o)
        from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.status = :status
          and o.deletedAt is null
        """)
    long countVisibleOrders(
        @Param("tenantId") Long tenantId,
        @Param("status") OrderStatus status
    );
}
~~~

Distinctions:

- **`findPageIds`**: returns `List<Long>`, accepts `Pageable`, fetches no collections.
- **`fetchWithItems`**: returns the entity graph, accepts a small ID collection, **takes no `Pageable`**.
- **`countVisibleOrders`**: counts `PurchaseOrder`s, not `OrderItem`s.

In total, a full `Page` request may issue **three SQL `SELECT` statements**: fetch page IDs, fetch entities/items, and count total. The name **two-step pagination** refers to the two content-loading steps; counting is `Page` metadata work, not a third collection fetch.

### 6.1. Restrict Pageable.sort on the ID Query

`findPageIds` already defines a fixed `createdAt DESC, id DESC` order. Passing a `Pageable` carrying client-controlled `Sort` causes Spring Data to append or alter sorting per API/version, disrupting the intended order.

A clean approach is having the service accept `page`/`size` and construct:

~~~java
Pageable idPage = PageRequest.of(pageNumber, pageSize);
~~~

This is a `Pageable` with no dynamic `Sort`. If the UI supports multiple sort modes, design explicit allowed sort options each with a fixed tie-breaker, keeping Step 1 and cursor/page contracts consistent.

### 6.2. Why Not Return Page<PurchaseOrder> Directly from fetchWithItems?

Adding `Pageable` to `fetchWithItems` brings back collection fetch join + pagination. Even a custom count query would not cure that. Step 2 is bounded by **IDs**, never by `LIMIT`/`OFFSET`.

### 6.3. Never Pass an Empty ID Collection to IN

SQL `IN ()` syntax/behavior differs across providers and dialects. If Step 1 returns an empty `List`, the service must skip the fetch query completely. When past the last page, the count query may still be needed to report an accurate `totalElements`.

## 7. Complete Service: Select IDs, Fetch, Restore Order, Map DTOs

Returning entities directly over HTTP risks lazy loading, JSON cyclic references, and leaking internal fields. Define DTOs for the use case:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderItemRow(
    Long id,
    int lineNumber,
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderPageRow(
    Long id,
    Instant createdAt,
    OrderStatus status,
    BigDecimal totalAmount,
    List<OrderItemRow> items
) {}
~~~

In real projects, place these two public records in separate source files.

Service:

~~~java
import org.springframework.data.domain.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

@Service
public class OrderPageService {
    private final PurchaseOrderRepository repository;

    public OrderPageService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Page<OrderPageRow> findPaidOrders(
            Long trustedTenantId,
            int pageNumber,
            int pageSize) {

        if (trustedTenantId == null) {
            throw new IllegalArgumentException("Tenant is required");
        }
        if (pageNumber < 0 || pageSize < 1 || pageSize > 100
                || (long) pageNumber * pageSize > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Invalid pagination parameters");
        }

        Pageable pageable = PageRequest.of(pageNumber, pageSize);
        OrderStatus status = OrderStatus.PAID;

        // 1. Select only IDs in the database.
        List<Long> ids = repository.findPageIds(
            trustedTenantId, status, pageable);

        // 2. Count metadata, independent of the fetch join.
        long total = repository.countVisibleOrders(
            trustedTenantId, status);

        if (ids.isEmpty()) {
            return new PageImpl<>(List.of(), pageable, total);
        }

        // 3. Fetch full collections for the exact ID set.
        List<PurchaseOrder> fetched = repository.fetchWithItems(
            ids, trustedTenantId);

        Map<Long, PurchaseOrder> byId = fetched.stream()
            .collect(Collectors.toMap(
                PurchaseOrder::getId,
                Function.identity()
            ));

        // 4. IN does not preserve order: rebuild following Step 1's list.
        List<OrderPageRow> content = ids.stream()
            .map(byId::get)
            .filter(Objects::nonNull)
            .map(OrderPageService::toRow)
            .toList();

        return new PageImpl<>(content, pageable, total);
    }

    private static OrderPageRow toRow(PurchaseOrder order) {
        List<OrderItemRow> items = order.getItems().stream()
            .map(i -> new OrderItemRow(
                i.getId(),
                i.getLineNumber(),
                i.getSkuSnapshot(),
                i.getQuantity(),
                i.getUnitPrice()
            ))
            .toList();

        return new OrderPageRow(
            order.getId(),
            order.getCreatedAt(),
            order.getStatus(),
            order.getTotalAmount(),
            items
        );
    }
}
~~~

Key highlights:

1. **`Pageable` applies only to the ID query**.
2. **`fetchWithItems` accepts no `Pageable`**.
3. The ID query and count query share the exact `tenant`, `status`, and `deletedAt` filters.
4. The fetch query still enforces `tenant`/`deletedAt` since access boundaries must hold there too.
5. `Map<Long, PurchaseOrder>` restores root order from `ids`.
6. DTOs are constructed inside the transaction after collections are fetched.
7. Item positions are never conflated with parent positions.

### 7.1. Why Use a Map Instead of Calling sorted() Directly?

You could sort fetched results with a comparator on `createdAt`/`id`, yet doing so duplicates `ORDER BY` logic in Java and easily drifts when the ID query supports dynamic criteria, database collations, or nullable sort keys.

Using a `Map` and iterating the input ID list:

~~~java
Map<Long, PurchaseOrder> byId = fetched.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
~~~

guarantees the **exact ordering of the ID query** without re-implementing comparisons.

### 7.2. Why Filter Nulls During Mapping?

If an `Order` is deleted or becomes ineligible between the two `SELECT`s, `fetchWithItems` may omit that ID. `filter(Objects::nonNull)` prevents `NullPointerException`, though it **does not resolve snapshot drift**: page content may be shorter than `pageSize`. When strong consistency is required, decide transaction isolation/snapshot semantics or a retry policy per business rules.

Never quietly fetch an extra "replacement" ID without re-evaluating sort/cursor and filter predicates; doing so can duplicate or skip entities across pages.

### 7.3. Do Not Over-Rely on Read-Only Transactions

`@Transactional(readOnly = true)` enables certain Spring/Hibernate optimizations and keeps the persistence context alive during DTO mapping. However, it **does not guarantee** both `SELECT`s see the same snapshot at every isolation level, nor does it enforce read access control.

## 8. Empty Collections, Duplicate Items, and Collection Order

The two-step strategy must preserve valid behavior for edge-case parents.

### 8.1. Parents with Empty Collections

Suppose the ID query returns `[102, 103]`, where Order 102 has zero `OrderItem`s. `LEFT JOIN FETCH` returns Order 102 with an empty collection. `INNER JOIN FETCH` would drop Order 102 in Step 2, breaking page semantics.

### 8.2. Hibernate 6 Root Deduplication

When `JOIN FETCH`ing a collection, the same `Order` appears on multiple SQL rows; Hibernate 6 deduplicates root entities in the result list for fetch joins. Writing `select distinct o` in JPQL/HQL still communicates intent clearly, yet **does not eliminate the cost of transferring child rows**.

Never infer actual SQL row count from the result list size of a fetch join. Check counts, `Statistics`, and execution plans separately.

### 8.3. List/Bag, Set, and Duplicate Children

A `@OneToMany` `List` without `@OrderColumn` is usually treated by Hibernate as bag semantics. Fetch-joining one collection is fine, whereas fetching multiple bags simultaneously can throw `MultipleBagFetchException`.

Switching `List` to `Set` purely to bypass that exception does not cure Cartesian multiplication; it also alters collection semantics, `equals`/`hashCode`, and duplicate/order behavior.

### 8.4. Never Filter Children Inside FETCH JOIN When Expecting Complete Collections

A misleading query:

~~~hql
select distinct o
from PurchaseOrder o
join fetch o.items i
where i.quantity >= :minimumQty
~~~

The intent might be "select Orders containing at least one item with enough quantity", yet this fetch join can initialize the collection **with only the matching items**, not all items of the `Order`. The right approach when filtering parents by children and loading full children is:

1. Step 1 uses `EXISTS` to filter `Order` IDs.
2. Step 2 fetches `o.items` by IDs **without putting `i.quantity` filters in the fetch join**.

Only filter children in a separate query if the true goal is a filtered child list, rather than altering a full entity collection's state.

## 9. Optional Filters and To-Many Joins in the ID Step

Suppose the screen requires:

~~~text
PAID orders for the current tenant
created after time A
containing at least one OrderItem for productId = 900.
~~~

An easy-to-write query that needs caution:

~~~hql
select o.id
from PurchaseOrder o
join o.items i
where i.product.id = :productId
order by o.createdAt desc, o.id desc
~~~

If an order has 3 `OrderItem`s with that `productId`, the ID query can return the same ID 3 times. With `LIMIT`/`OFFSET`, page slots get consumed by duplicate IDs, leaving fewer real parents on the page than expected.

### 9.1. Use EXISTS to Select Parents

~~~hql
select o.id
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.status = :status
  and o.deletedAt is null
  and exists (
      select 1
      from OrderItem i
      where i.order = o
        and i.product.id = :productId
  )
order by o.createdAt desc, o.id desc
~~~

`EXISTS` tests whether a parent has at least one matching child without producing duplicate rows in the outer `SELECT ID`. Thus `LIMIT`/`OFFSET` continues counting `Order` units cleanly.

### 9.2. COUNT Query Must Share the Same EXISTS Condition

~~~hql
select count(o)
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.status = :status
  and o.deletedAt is null
  and exists (
      select 1
      from OrderItem i
      where i.order = o
        and i.product.id = :productId
  )
~~~

If the content query has `EXISTS` and the count query lacks it, `totalElements` will be wrong. For dynamic queries, reuse **predicate-building logic** (Criteria/Specification) per independent query rather than copying a `Predicate` bound to another query's `Root`.

### 9.3. Must Two Child Conditions Match the Same Item?

Example:

~~~text
Order contains an item with productId = 900
AND Order contains an item with quantity >= 10.
~~~

Two independent `EXISTS` clauses allow **two different items** to satisfy the two conditions. If the business requires **the same `OrderItem`** to have `productId = 900` and `quantity >= 10`, place both conditions inside **one `EXISTS`**. Splitting pagination into two steps never substitutes for analyzing predicate semantics accurately.

### 9.4. When to Use DISTINCT in the ID Query?

If a to-many join is unavoidable for sorting or aggregation, you might use `SELECT DISTINCT o.id` or `GROUP BY` on the root depending on the query, while ensuring `ORDER BY` is valid per database/dialect and parent counts are not multiplied.

Never apply `DISTINCT` reflexively: ordering by a child column missing from `SELECT DISTINCT` is rejected by many databases or leaves ordering ambiguous. When ranking by child metrics, compute per-parent aggregates first and paginate those metrics.

## 10. When Sorting Depends on Child Data

Suppose a user wants "orders with the most line items" first. You cannot simply join `OrderItem` and sort by `i.id` to page parents—a parent appears multiple times and the order does not reflect `itemCount`.

First produce **one row per parent**:

~~~sql
SELECT
    o.id,
    COUNT(i.id) AS item_count
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.tenant_id = :tenantId
  AND o.deleted_at IS NULL
GROUP BY o.id
ORDER BY item_count DESC, o.id DESC
LIMIT 20 OFFSET 0;
~~~

This query returns IDs and the `item_count` metric at the parent level. Step 2 still uses those IDs to fetch all items. When reconstructing orders, preserve order from Step 1's results (or extracted ID list) rather than letting the fetch query dictate order.

### 10.1. HQL Projection for ID and Metric

In Hibernate/JPA, use a constructor projection:

~~~java
public record OrderRankKey(Long id, Long itemCount) {}
~~~

~~~hql
select new com.example.shop.dto.OrderRankKey(
    o.id,
    count(i.id)
)
from PurchaseOrder o
left join o.items i
where o.tenantId = :tenantId
  and o.deletedAt is null
group by o.id
order by count(i.id) desc, o.id desc
~~~

Then apply `setFirstResult`/`setMaxResults` on this projection yielding one row per `Order`. Tie-breaker `o.id` stabilizes ordering.

### 10.2. Filtering by Child While Sorting by Another Child Metric

Define clearly whether `COUNT` includes all items or only items matching the filter. In SQL, placing conditions in `WHERE`, `ON`, or a correlated subquery produces different totals. The ID step must enforce **exact page semantics**; the fetch step handles only data loading.

## 11. Count Query: Root Entity Count, Not Joined Row Count

A `Page`-style API needs total elements and total pages.

Never count:

~~~sql
SELECT COUNT(*)
FROM purchase_orders o
JOIN order_items i ON i.order_id = o.id;
~~~

when the page unit is `PurchaseOrder`, because an order with 5 items is counted 5 times.

Valid parent counts depending on the query:

~~~sql
SELECT COUNT(*)
FROM purchase_orders o
WHERE o.status = 'PAID';
~~~

Or when filtering by children:

~~~sql
SELECT COUNT(*)
FROM purchase_orders o
WHERE o.status = 'PAID'
  AND EXISTS (
      SELECT 1
      FROM order_items i
      WHERE i.order_id = o.id
        AND i.quantity >= 10
  );
~~~

Or if a join is genuinely required:

~~~sql
SELECT COUNT(DISTINCT o.id)
FROM purchase_orders o
JOIN order_items i ON i.order_id = o.id
WHERE i.quantity >= 10;
~~~

`EXISTS` clearly expresses "parent has at least one child" without multiplying the outer set. Still, performance depends on optimizer and indexes; never assume `EXISTS` beats every `JOIN` in every situation.

### 11.1. Page, Slice, and List Differ

| API result | Needs total COUNT? | Characteristics |
|---|---|---|
| `Page<T>` | Usually yes; can be optimized away in special cases | Provides `totalElements`/`totalPages` |
| `Slice<T>` | Not required | Detects next page by reading one extra element |
| `List<T>` | No automatic count | Returns only results from one query pass |

If the UI does not need total page counts, `Slice` avoids costly count queries. Even with `Slice`, **the ID step must still paginate roots**, never applying `LIMIT` directly onto a collection fetch join.

### 11.2. Step 2 Never Uses COUNT to Select IDs

`COUNT` is metadata. It does not choose which `Order`s belong on the page. The ID query's ordering and limit decide which entities to fetch. Never blend count queries with fetch joins to solve both at once.

### 11.3. Out-of-Range Pages

If `pageNumber` exceeds the last page, the ID list is empty. A `Page` can still report `totalElements > 0`, because matching data exists in the database even though none sits at the requested offset. Never assume `totalElements = 0` just because the page's IDs are empty.

## 12. Optimizing Without Count: Slice by Fetching size + 1 IDs

If the UI only has a "Load more" button, select **`pageSize + 1` IDs** in Step 1:

~~~java
int pageSize = 20;
int offset = Math.toIntExact((long) pageNumber * pageSize);

List<Long> candidateIds = entityManager.createQuery("""
    select o.id
    from PurchaseOrder o
    where o.tenantId = :tenantId
      and o.deletedAt is null
    order by o.createdAt desc, o.id desc
    """, Long.class)
    .setParameter("tenantId", tenantId)
    .setFirstResult(offset)
    .setMaxResults(pageSize + 1)
    .getResultList();

boolean hasNext = candidateIds.size() > pageSize;
List<Long> visibleIds = candidateIds.stream()
    .limit(pageSize)
    .toList();
~~~

Only `visibleIds` are passed into Step 2's fetch query. The `(pageSize + 1)`th ID only determines `hasNext`—**never fetch it or accidentally include it on the page**.

### 12.1. Trap When Passing size + 1 to PageRequest

Do not naively call:

~~~java
PageRequest.of(pageNumber, pageSize + 1)
~~~

when you intend an offset of `pageNumber * pageSize`. `PageRequest` computes offset using the larger size (`pageSize + 1`), shifting pages 2, 3, ... out of alignment. Control offset explicitly or use Spring Data's `Slice` abstraction with matching semantics.

### 12.2. Returning Slice After Fetching

~~~java
return new SliceImpl<>(
    content,
    PageRequest.of(pageNumber, pageSize),
    hasNext
);
~~~

As with `Page`, `content` is assembled from fetched IDs and reordered afterward. Still account for parents disappearing between the two queries.

### 12.3. Why Doesn't Slice Fix Collection Fetch Pagination?

`Slice` only skips counting and checks whether more data follows. If the main query still uses a collection fetch join with a limit, Hibernate still hits row multiplication and in-memory pagination. ID-first separation solves the root cause.

## 13. Offset Pagination vs. Keyset Pagination

With `OFFSET`:

~~~sql
SELECT id
FROM purchase_orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 100000;
~~~

The database may have to skip many rows before returning a deep page. `OFFSET` can also cause duplicates or skipped records across requests when inserts or deletes occur ahead of the offset.

### 13.1. Keyset Selects IDs After a Cursor

Suppose sorting by `createdAt DESC, id DESC`. First page:

~~~sql
SELECT id, created_at
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND deleted_at IS NULL
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Next page uses the sort key of the previous page's last row:

~~~sql
SELECT id, created_at
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND deleted_at IS NULL
  AND (
      created_at < :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND id < :lastId
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

PostgreSQL can express the equivalent condition as a row-value comparison:

~~~sql
AND (created_at, id) < (:lastCreatedAt, :lastId)
~~~

HQL:

~~~hql
select o.id, o.createdAt
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.deletedAt is null
  and (
      o.createdAt < :lastCreatedAt
      or (
          o.createdAt = :lastCreatedAt
          and o.id < :lastId
      )
  )
order by o.createdAt desc, o.id desc
~~~

### 13.2. Step 2 Still Fetches by ID

Keyset only changes **how page IDs are selected**. Step 2 stays:

~~~hql
select distinct o
from PurchaseOrder o
left join fetch o.items
where o.id in :ids
~~~

Never put a limit on Step 2. Build cursors from the order/keys of **the ID selection step**, not from any arbitrary order returned by the fetch step.

### 13.3. Cursors Must Have Consistent Semantics

If the user changes status, tenant, keyword, or sort, the old cursor becomes invalid. APIs should encode or bind cursors to the filters and sort used. For nullable sort columns, define `NULL` ordering and matching keyset predicates; the simple comparison above assumes `createdAt` is non-null.

### 13.4. Keyset Does Not Guarantee an Immutable Snapshot

If an order updates its sort key from old to new between requests, keyset can also return results differing from an immutable snapshot. If the business needs consistent multi-page exports, consider snapshot tokens, immutable sort keys, transaction/replica snapshots, or dedicated export jobs.

## 14. Does One Transaction Guarantee Both Queries See the Same Data?

Splitting into two `SELECT`s creates a window between:

~~~text
T1: select Order IDs [105, 104, 103]
T2: another transaction deletes Order 104 or updates status
T3: fetch Orders for IDs [105, 104, 103]
~~~

In PostgreSQL under `READ COMMITTED`, each statement takes a snapshot as of that statement's start, even inside the same Spring transaction. The fetch query might miss 104, and a subsequent count might also change.

### 14.1. Acceptable Consistency Levels

| Use case | Suitable option |
|---|---|
| Standard admin lists | `READ COMMITTED`, accepting minor data drift |
| Reports needing an intra-transaction snapshot | Consider `REPEATABLE READ`, especially on PostgreSQL |
| Workflows ensuring an `Order` didn't change during updates | Locking/optimistic `@Version` per business rules, not `readOnly` alone |
| Long multi-page exports | Snapshot/point-in-time read model or consistent export mechanism |

`REPEATABLE READ` has different MVCC costs and behaviors; do not turn it on everywhere merely because a query has two steps. Long transactions hold snapshots open and increase database resource pressure.

### 14.2. Managed Entity State

If the persistence context already holds a `PurchaseOrder` before the fetch query runs, Hibernate typically reuses the existing entity instance via its identity map. Managed state can thus affect what you observe; native or bulk updates in another transaction or the same context can leave entity state stale.

To test real queries, do not reuse a persistence context already populated with all orders and items; open a fresh transaction/context or clear after fixture setup when appropriate.

### 14.3. When a Parent Disappears Between Steps

Options:

- Accept a page missing the newly deleted `Order` and return the remaining orders.
- Retry the full ID page + fetch a bounded number of times if the screen requires full pages.
- Use stricter transaction isolation if reports require exact snapshots.

Do not automatically blame a missing `Order` on an algorithm bug; it may be a valid concurrent mutation. However, if rows disappear frequently even without concurrent writes, inspect `JOIN` types, tenant filters, soft deletes, and mappings.

## 15. Tenant, Soft Delete, and Security Filters in Two Steps

In multi-tenant systems, the ID query must enforce the tenant filter:

~~~hql
where o.tenantId = :trustedTenantId
  and o.deletedAt is null
~~~

The second fetch query should also apply relevant security constraints:

~~~hql
where o.id in :ids
  and o.tenantId = :trustedTenantId
  and o.deletedAt is null
~~~

**An ID inside a list does not prove authorization.** Never accept a client-supplied ID list directly into a fetch query and return another tenant's object graph.

### 15.1. IDs Must Come from an Authorized Query

In the standard pattern, Step 1 produces IDs internally scoped by tenant/role. Step 2 takes those exact IDs—never arbitrary IDs from a request to load sensitive data. If an API offers `GET /orders/{id}`, access rights for that ID must still be checked independently.

### 15.2. Database Row-Level Security

If the database uses RLS, it adds another layer of protection. Still, the application must configure connection/session roles properly and keep meaningful business filters. Never assume RLS or ORM filters automatically secure every native/custom query; verify each execution path.

### 15.3. Soft Deletes Between the Two SELECTs

An order may be soft-deleted after the ID query and before the fetch; Step 2's `deletedAt is null` excludes it, producing a shorter page. That reflects a concurrent mutation. Dropping `deletedAt` in Step 2 could expose a newly soft-deleted order. Choose per contract and isolation rather than relaxing constraints just to pad page size.

## 16. When Collections Are Huge: Two Steps Are Still Not Enough

The ID-first technique bounds **parents**, not **children** per parent.

Example:

- Page size = 20.
- 19 orders have 2 items.
- 1 order has 100,000 items.

The second query still loads ~100,038 `OrderItem` rows, allocating huge numbers of Java objects. That beats loading every `Order` in the database, yet it cannot make one gigantic collection lightweight.

### 16.1. Paginate Collections Separately

Design separate APIs:

~~~text
GET /orders?page=0&size=20
GET /orders/105/items?page=0&size=50
~~~

The order list returns summaries/item counts; `OrderItem` details are paginated independently:

~~~java
public interface OrderItemRepository
        extends JpaRepository<OrderItem, Long> {

    Page<OrderItem> findByOrderId(
        Long orderId, Pageable pageable);
}
~~~

This bounds both entity types. Always verify authorization on the parent `Order` before returning items; a valid `Order` ID does not mean any user can read its items.

### 16.2. If You Only Need Item Counts, Do Not Fetch All Items

Alternative projection:

~~~hql
select o.id, count(i.id)
from PurchaseOrder o
left join o.items i
where o.id in :ids
group by o.id
~~~

Or an SQL aggregate grouped by `order_id`. It returns at most one summary row per parent, avoiding hydrating all `OrderItem`s just to call `size()`.

For UIs showing at most the first three items per `Order`, do not fetch all 100,000 and slice the `List` in Java. Write a top-N-per-parent query (e.g., SQL window functions) or provide an expand API when the user opens an `Order`.

### 16.3. Choose DTOs Matching Display Needs

If the screen only needs ID, status, `createdAt`, `totalAmount`, and `itemCount`, projections/aggregates are far cheaper than two-phase full-collection fetching. Two steps is the right tool when you **genuinely must load complete collections** for a page of parents.

## 17. Two-Step Loading with Multiple Collections: Avoiding Cartesian Multiplication

Suppose `PurchaseOrder` has:

- `items`: 5 elements.
- `payments`: 2 elements.
- `shipments`: 3 elements.

Fetching all at once:

~~~hql
select distinct o
from PurchaseOrder o
left join fetch o.items
left join fetch o.payments
left join fetch o.shipments
where o.id in :ids
~~~

can emit 5 × 2 × 3 = **30 SQL rows for one `Order`**, and far more when child counts grow. This is Cartesian multiplication across collections. Bag mappings can also trigger `MultipleBagFetchException`.

### 17.1. Split the Fetch Step into Multiple Queries

One way to structure it:

1. ID step: select 20 `Order` IDs.
2. Query A: fetch `Order` + `items` by IDs.
3. Query B: fetch `payments` for the selected `Order` IDs.
4. Query C: fetch `shipments` if the UI genuinely needs them.
5. Assemble DTOs inside the same transaction/context, preserving parent order from the initial IDs.

When Query B fetches `Payment` entities by order association, map them into DTOs independently or let Hibernate initialize the appropriate collection per mapping; never assume any `SELECT Payment` automatically marks `PurchaseOrder.payments` initialized. Depending on API, fetch each collection separately onto the managed `Order`s and verify actual SQL.

### 17.2. Multiple SQL Queries Are Not Always Slower Than One SQL Query

One query joining three collections can transmit hundreds of thousands of repeated parent, payment, and shipment rows. Three small `SELECT`s without Cartesian multiplication often save bandwidth, heap, and total time. Measure actual rows, bytes transferred, and query latency—do not optimize solely for SQL statement count.

## 18. Comparing Two-Step Fetching with Batch Fetching

Another option is loading the page of `Order`s normally and letting Hibernate batch-load collections when accessed:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 25)
private List<OrderItem> items = new ArrayList<>();
~~~

Or configuring globally:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        default_batch_fetch_size: 25
~~~

Parent query:

~~~sql
SELECT *
FROM purchase_orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Hibernate can then issue one or a few `SELECT`s to load items for batches of owners:

~~~sql
SELECT *
FROM order_items
WHERE order_id IN (?, ?, ?, ...);
~~~

### 18.1. When Does Two-Step ID + Fetch Fit Best?

- You need to define a parent page with complex filters/sorts.
- You need to load a complete bounded collection for DTO mapping.
- You want explicit control over which query fetches associations.
- You can afford one extra round trip compared to a plain query while avoiding in-memory pagination.

### 18.2. When Does Batch Fetching Fit Best?

- You already have a safely paginated parent query.
- Many use cases traverse `LAZY` collections with similar access patterns.
- You do not want a dedicated second fetch query for every screen.
- Multiple associations are accessed lazily at different points.

### 18.3. Subselect Fetching Can Work, Though Must Be Measured

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderItem> items = new ArrayList<>();
~~~

Hibernate can issue a subselect derived from the loaded parent group to initialize multiple collections. Exact SQL shape and owner scope depend on query and context. It does not replace database-level root pagination and does not bound items per parent. With high-cardinality data, inspect the actual queries.

### 18.4. Decision Table

| Use case | Usually suitable approach |
|---|---|
| `Order` list without items | Root entity/DTO page, no collection fetch |
| List needing `itemCount` | Aggregate/DTO projection |
| List needing all items of 20 orders, bounded collections | Page IDs then fetch collection by IDs |
| Root list with lazy traversal across several collections | Batch fetching or per-association fetch queries |
| Single `Order` detail with few items | Unpaginated fetch join |
| Single `Order` with huge item count | Paginate children separately |
| Multiple independent collections | Split fetches or aggregates across queries |
| Deep chronological paging | Keyset IDs then fetch by IDs |

## 19. Why EntityGraph Does Not Automatically Fix Pagination

Spring Data JPA can declare:

~~~java
@EntityGraph(attributePaths = "items")
Page<PurchaseOrder> findByStatus(
    OrderStatus status,
    Pageable pageable
);
~~~

`EntityGraph` specifies a fetch plan; it does not change relationship cardinality. If Hibernate executes the collection attribute via a `JOIN FETCH`, pagination may still run in memory or be rejected by fail-fast configuration.

Conversely, fetch-joining a to-one relation such as `PurchaseOrder.customer` usually does not multiply root rows when mappings and constraints are sound. A page of orders with to-one `customer` can often be paginated safely in the database. Yet adding just one to-many collection join brings the old problem right back.

**Never treat `EntityGraph` or `EAGER` mappings as a workaround for collection pagination limits.**

## 20. SQL Indexes Supporting ID Queries and Collection Fetches

For the ID query:

~~~sql
SELECT o.id
FROM purchase_orders o
WHERE o.tenant_id = :tenantId
  AND o.status = 'PAID'
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
~~~

A suitable PostgreSQL index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON purchase_orders(
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
~~~

For the fetch query:

~~~sql
SELECT *
FROM order_items
WHERE order_id IN (...);
~~~

Supporting index:

~~~sql
CREATE INDEX idx_order_items_order_id
ON order_items(order_id);
~~~

### 20.1. Indexes Do Not Replace Page Design

A great index speeds up fetching IDs, yet cannot turn a row-level `JOIN LIMIT` into accurate parent pagination. Conversely, an accurate ID-first design without indexes forces the DB to sort/filter large sets in Step 1. You need both **correct query semantics** and **efficient execution plans**.

### 20.2. Partial Indexes for Soft Deletes

If most queries view non-deleted orders, PostgreSQL can use a partial index:

~~~sql
CREATE INDEX idx_active_orders_tenant_status_created
ON purchase_orders(
    tenant_id, status, created_at DESC, id DESC
)
WHERE deleted_at IS NULL;
~~~

Use this only if filters, schema, and workload align; it adds write cost and storage. Do not blindly create every illustrative index.

### 20.3. Too Many IDs in IN

With page size 20 or 100, `IN` takes a reasonable parameter count. If page sizes up to tens of thousands are allowed, you can hit bind-parameter limits or poor plans. Cap `pageSize` per UX/SLA, or use temporary tables, arrays, or table-valued mechanisms appropriate to your database for large jobs. High-volume reports/exports belong in dedicated architectures rather than raising `pageSize` endlessly.

## 21. Measure Performance Properly, Not Just Statement Counts

Enable SQL logging in development:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Bind-parameter loggers can expose IDs, emails, or sensitive fields. Do not leave `TRACE` enabled by default in production.

### 21.1. Signs Two-Step Pagination Is Working Properly

In logs, expect:

1. The ID query contains database-level `LIMIT`/`OFFSET` or dialect pagination.
2. The `IN` fetch query targets the exact page IDs, **with no `LIMIT`/`OFFSET`**.
3. No `HHH90003004` warning on Step 2's query.
4. No N+1 burst of lazy queries while mapping DTOs.
5. The `COUNT` query (if `Page`) counts parents under the same filters.

### 21.2. Hibernate Statistics

~~~java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics statistics = sessionFactory.getStatistics();

long statementsBefore = statistics.getPrepareStatementCount();
long loadedBefore = statistics.getEntityLoadCount();

// Invoke the service to fetch one page in an isolated test.

long statementDelta =
    statistics.getPrepareStatementCount() - statementsBefore;
long entityLoadDelta =
    statistics.getEntityLoadCount() - loadedBefore;
~~~

`Statistics` counters are `SessionFactory`-wide and can be mutated by other threads. Only use deltas in isolated tests, and note they do not report actual SQL row counts. Query 1 + Query 2 + count may be just 3 statements yet still load huge numbers of `OrderItem`s if one `Order` has a massive collection.

### 21.3. EXPLAIN ANALYZE for Step 1

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id
FROM purchase_orders o
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
~~~

Inspect `Index Scan` vs. `Seq Scan`, `Sort`, actual rows, buffers, and execution time. The database can use the index to return IDs in order without sorting the entire set.

### 21.4. EXPLAIN ANALYZE for Step 2

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, o.created_at, i.id, i.line_number
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.id IN (105, 104, 103)
  AND o.tenant_id = 7
  AND o.deleted_at IS NULL;
~~~

Evaluate:

- How many parent IDs?
- How many joined rows did the database return?
- How many children per parent?
- Was the `order_items(order_id)` index used?
- Is most time spent in Step 1, Step 2, or DTO mapping?

Never compare "one SQL vs. three SQL" without accounting for actual rows, bytes transferred, entity hydrations, and heap. `EXPLAIN ANALYZE` executes the `SELECT`; run only in permitted environments and datasets.

## 22. Testing True Parent Pagination Behavior

Seed a fixture with highly uneven item counts:

| Order | createdAt | Items | Status |
|---:|---|---:|---|
| 105 | Newest | 3 | PAID |
| 104 | Newer | 0 | PAID |
| 103 | Medium | 50 | PAID |
| 102 | Older | 1 | PAID |
| 101 | Oldest | 5 | PAID |

With `pageSize=2`, `pageNumber=0`:

~~~text
Step 1 IDs = [105, 104]
Page content IDs = [105, 104]
Order 105: all 3 items
Order 104: empty collection
totalElements = 5
~~~

Next page:

~~~text
Step 1 IDs = [103, 102]
Page content IDs = [103, 102]
Order 103: all 50 items
Order 102: 1 item
totalElements = 5
~~~

### 22.1. Do Not Assert Only Parent Count

An in-memory paginated query can still return 2 parents and complete 3/0 items. A test checking only `content.size() == 2` does not prove the database paginated Step 1. Pair content assertions with SQL logging, fail-fast settings, counters, or SQL capture utilities.

### 22.2. Test Matrix

| Case | What to verify |
|---|---|
| First, middle, last pages | IDs in order, no duplicates, expected size when data suffices |
| Page past the end | Empty content while `totalElements` still reflects full set |
| Parent with zero items | Still appears with an empty item list |
| Parent with many items | All items loaded, never truncated by `pageSize` |
| Multiple parents sharing `createdAt` | ID tie-breaker produces stable order |
| Fetch query returns different order than ID query | Service restores initial ID ordering |
| Empty IDs | Skips empty `IN` fetch query |
| Child filter matching multiple items per `Order` | Parent occupies only one page slot |
| Count with child filter | `COUNT` counts parents, not items |
| Other tenant | Out-of-scope orders never returned |
| Soft-deleted `Order` | Excluded per contract |
| Large collections | Measure heap and actual rows, not just `SELECT` count |
| Hibernate fail-fast enabled | No pagination-over-collection-fetch on valid queries |
| Data changes between two `SELECT`s | Behavior defined and concurrency-tested if needed |

### 22.3. Integration Test Skeleton

~~~java
@SpringBootTest
class OrderTwoPhasePageTest {
    @Autowired OrderPageService orderPageService;

    @Test
    void pageParentsThenLoadCompleteItemCollections() {
        // Arrange:
        // Persist Order 105 with 3 items,
        // Order 104 with 0 items,
        // Order 103 with 50 items,
        // plus additional Orders.
        // Flush/commit fixture and use a fresh persistence context.

        Page<OrderPageRow> page =
            orderPageService.findPaidOrders(
                trustedTenantId, 0, 2);

        // Assert:
        // page.content IDs are [105, 104].
        // Order 105 has all 3 items.
        // Order 104 still appears with an empty list.
        // totalElements reflects all PAID Orders for the tenant.
        // The ID SQL query performs database-level pagination.
    }
}
~~~

This is a skeleton illustrating fixtures and assertions, not a standalone test with setup, imports, or `trustedTenantId`. Use PostgreSQL Testcontainers or a production-equivalent database to verify dialect, pagination, and logging accurately; H2 can differ in SQL syntax and execution plans.

### 22.4. Testing N+1 and DTO Mapping

After fetching, the mapper must read only already-loaded properties of `Order`/`OrderItem`. Adding `i.getProduct().getName()` when `product` is `LAZY` causes the mapper to fire separate queries per `Product` and reintroduce N+1. Tests should track statement counts during DTO mapping; add a to-one fetch for `Product` in the second query when cardinality allows, or use projections/batch fetching.

## 23. Practical Errors and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| Page of 20 triggers DB returning tens of thousands of rows | Collection fetch join + `Pageable` across all data | Page IDs first, fetch via `IN` second |
| Warning `HHH90003004` | Hibernate paginating in memory | Enable fail-fast and redesign query |
| `DISTINCT` still slow | SQL still transfers many child rows | Change fetch strategy; do not rely on `DISTINCT` |
| Page has fewer orders despite `LIMIT 20` | `LIMIT` applied to joined rows or duplicate IDs | Paginate un-multiplied parent IDs only |
| Last `Order`'s collection truncated | SQL `LIMIT` cut child fetch | Fetch query must have no `LIMIT` |
| Orders without items vanish | Used `INNER JOIN FETCH` | Use `LEFT JOIN FETCH` |
| Wrong page sort after fetching | `IN` does not preserve ID order | Map by ID and iterate Step 1 IDs |
| `COUNT` exceeds order count | To-many `JOIN` multiplied rows | Count parents/`EXISTS`/`count distinct` accurately |
| Product filter duplicates `Order` IDs | Joined `items` in ID query | Use `EXISTS` or `GROUP BY` parent |
| Cannot fetch two bags | `MultipleBagFetchException` | Split collection fetches across queries |
| Query 2 huge despite small `pageSize` | One parent has a massive collection | Paginate children separately or aggregate DTOs |
| N+1 queries during JSON serialization | DTO mapper hit unloaded `LAZY` associations | Fetch inside transaction or project directly |
| Two `SELECT`s see different data | Concurrent writes + `READ COMMITTED` | Accept/retry or choose appropriate isolation |
| Missing `Order` after fetch | Parent deleted/soft-deleted or bad join/filter | Define snapshot semantics and inspect filters |
| Cross-tenant IDs returned | Missing tenant filter | Enforce auth tenant on both steps |
| `PageRequest` `size + 1` shifts offset | Offset computed from larger size | Compute offset from real `pageSize` or use `Slice` properly |
| Deep pages slow | Large `OFFSET` | Keyset ID pagination |
| Adding collection `EntityGraph` still warns | Fetch plan triggers to-many join | Never use collection graph on limited query |

## 24. Comprehensive Practice Exercises

### Exercise A — Reproducing In-Memory Pagination

1. Create 100 orders with item counts from 0 to 100.
2. Write `SELECT DISTINCT Order LEFT JOIN FETCH items` with `Pageable`.
3. Observe SQL and `HHH90003004` warning.
4. Enable `hibernate.query.fail_on_pagination_over_collection_fetch=true`.
5. Confirm the exception catches the issue early.

### Exercise B — Switching to Two Steps

1. Write a query selecting `Order` IDs ordered by `createdAt DESC, id DESC`.
2. Apply `setFirstResult`/`setMaxResults` or `Pageable` **only on the ID query**.
3. Write the query fetching items for the ID list.
4. Omit limits on the fetch query.
5. Map orders by ID and rebuild order from the first query.
6. Assert every `Order` has complete items.

### Exercise C — Adding a Collection Filter

1. Add `OrderItem.productId` or a `Product` association.
2. Find orders containing at least one item for Product 900.
3. Give one order multiple items for Product 900.
4. Compare an ID query using `JOIN` vs. an ID query using `EXISTS`.
5. Ensure each `Order` occupies only one page slot.
6. Write the count query using the same `EXISTS` predicate.

### Exercise D — Page and Slice

1. Build a `Page` with `totalElements` from the count query.
2. Test a page past the end.
3. Build a `Slice` fetching `pageSize + 1` IDs to compute `hasNext`.
4. Prove the offset must still use the displayed `pageSize`.
5. Measure count duration as order volume grows.

### Exercise E — Keyset Pagination

1. Create multiple orders sharing identical `createdAt`.
2. Build cursor `(lastCreatedAt, lastId)`.
3. Query the next page's IDs using keyset predicates.
4. Fetch the graph by IDs as before.
5. Invalidate old cursors when filters/sorts change.
6. Observe the effect of new inserts between requests.

### Exercise F — Measuring Performance

1. Log SQL for the old join+pagination query.
2. Log SQL for the new ID and fetch queries.
3. Record rows, entity loads, heap, and latency.
4. Run `EXPLAIN ANALYZE` on the ID query with and without an index.
5. Create an order with 50,000 items and identify the remaining limit of two-step loading.
6. Replace collection fetching with child pagination or aggregates for that case.

### Exercise G — Concurrency and Security

1. Soft-delete an `Order` between the ID query and fetch query.
2. Compare `READ COMMITTED` vs. `REPEATABLE READ` behavior where applicable.
3. Test another tenant and confirm its orders cannot be read.
4. Ensure the fetch query only accepts IDs from an authorization-checked query.
5. Document the API contract when an `Order` disappears between steps.

## 25. Pre-Implementation Checklist

1. Is the **unit of pagination** parent or child? Do we truly need to load entire collections?
2. Does the first query return **one row per parent ID**?
3. Does the ID query have a **stable `ORDER BY` with a tie-breaker**?
4. Do child filters use `EXISTS` or avoid duplicate roots?
5. Are `LIMIT`/`OFFSET` actually executed by the database on the **ID query**?
6. Does the ID-based fetch query **omit `Pageable`/limits**?
7. Does the fetch query use `LEFT JOIN` to retain parents with empty collections?
8. Is an **empty ID list** handled before calling `IN`?
9. Is result order restored from the ID list?
10. Does the count query share the exact filters and count **parents**, not children?
11. If using `Slice`, did fetching one extra ID preserve the real offset?
12. With multiple collections, did you avoid Cartesian joins and `MultipleBagFetchException`?
13. If one collection can be huge, did you consider child paging, aggregates, or DTOs?
14. Are tenant, authorization, and soft-delete filters enforced on all required steps?
15. Are concurrent writes between the two `SELECT`s handled per contract?
16. Have you measured SQL rows, ORM entity loads, heap, and latency rather than just `SELECT` counts?
17. Is fail-fast enabled in appropriate environments to catch regressions?
18. Are integration tests covering 0-item parents, many-item parents, duplicate filter hits, and tied sort keys?

## 26. Principles to Remember

**Two-step ID-first pagination** means **paginate root entities first, load collections second**.

- Collection fetch joins allow one parent to span multiple SQL rows.
- `LIMIT`/`OFFSET` directly on joined rows cannot guarantee complete parent pages and can slice collections.
- Hibernate may paginate in memory to avoid slicing collections, causing excessive data loading.
- Step 1 fetches only page IDs using stable filters/sorts so the database bounds the right parents.
- Step 2 fetches full collections for that ID set via `IN`, **with no pagination**.
- `IN` does not preserve order, so rebuild page order from Step 1's ID list.
- `COUNT`, if needed, is a separate query counting parents under identical filters.
- `EXISTS` fits filtering parents by child existence because it avoids duplicate IDs.
- Two-step loading does not solve everything: one massive collection or multiple simultaneous collection joins still generate huge row counts.
- Read-only transactions do not guarantee identical snapshots across all isolation levels; pick appropriate consistency semantics.
- SQL logs, fail-fast checks, execution plans, and skewed-cardinality tests are essential to verify correctness.

A 20-`Order` page is only truly small when **the database decides which 20 `Order`s belong on the page first**, and Hibernate then fetches child data solely for those 20 `Order`s. Separating the two tasks by identifier keeps collections intact, preserves page order, and prevents cost from scaling with the total number of parents in the system.
