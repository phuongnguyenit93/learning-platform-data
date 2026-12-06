# Designing Query Methods Around Usage Needs in JPA

A Repository is where the application expresses its data access needs through a **meaningful contract**, not simply a collection of SELECT statements. A `findAll()` method may be completely reasonable for a configuration table with a few dozen records, yet easily becomes a source of bugs when reused simultaneously for a list API over millions of orders, reports, detail screens, and status update operations.

Compare these two designs:

```java
// Vague about purpose, scale, and returned data.
List<SalesOrder> findAll();

// Clearly states the business problem, boundaries, and data shape.
Page<OrderListRow> searchVisibleOrders(
    String authorizedTenant,
    OrderStatus status,
    Pageable pageable
);
```

The second approach prompts essential questions: which tenant does this list belong to, are deleted orders filtered out, is the result a managed entity or a DTO, is a total count needed, how is it sorted, and are `customer` or `lines` loaded? **Defining clear answers directly in the repository contract** prevents under-fetching, over-fetching, N+1 queries, broken pagination, or exposing unauthorized resources.

This lesson belongs to the **Repository Design** chapter in the *Data Persistence Relational Access ORM JPA* module. The focus is on **designing query methods starting from use cases** and turning them into durable, accurate, and efficient APIs. Examples use Jakarta Persistence/JPQL, Spring Data JPA, and provider-specific techniques where explicitly noted; it is not assumed that every framework shares identical capabilities.

> **Core mindset:** Every repository method should answer: "Who needs this data, for what purpose, within what scope, in what shape, with what bounds, in what order, and under what consistency expectations?"

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Translate UI or business requirements into clear query contracts.
2. Distinguish **list reads, detail reads, searches, existence checks, counts, aggregations, and load-for-update queries**.
3. Choose the right return type: `Optional<T>`, `List<T>`, `Page<T>`, `Slice<T>`, `Stream<T>`, or DTO.
4. Name methods after business intent rather than UI specifics or fragmented SQL.
5. Choose Spring Data **derived queries**, `@Query`, `Specification`/Criteria API, or custom repositories at the right time.
6. Design DTO/record projections and entity fetch plans without over-fetching or N+1 queries.
7. Design pagination, total record counts, stable sorting, and cursor pagination.
8. Enforce tenant, authorization, soft-delete, and status constraints per use case.
9. Handle optional filters, text search, time boundaries, and `null` inputs consistently.
10. Prevent SQL injection in dynamic sorting/searching and prevent user enumeration via queries.
11. Distinguish display queries from queries loading managed entities for mutation.
12. Design repository APIs that support concurrency/locking appropriately.
13. Use bulk updates with full awareness of persistence context and lifecycle implications.
14. Write tests verifying results, authorization scope, ordering, pagination, query counts, and DB constraints.
15. Recognize when to extract a read model or custom query service instead of bloating one repository into a "god interface."

## 2. A Repository Is Not Just a Renamed DAO

A traditional Data Access Object may expose table-close CRUD operations: `insert`, `update`, `delete`, `selectById`. A Repository typically represents **a collection of aggregates/entities or a data access port needed by the domain/application**.

In an application:

```text
HTTP Controller
   |
   v
Application Service / Use case
   |
   v
Repository interface (contract)
   |
   +-- Spring Data generated implementation
   +-- JPQL @Query
   +-- Criteria / Specification
   +-- Custom EntityManager implementation
   |
   v
JPA provider -> JDBC -> Database
```

### 2.1. What is a Repository responsible for?

- Expressing meaningful data selection patterns for the application.
- Keeping data access rules consistent: scope, filters, sorts.
- Selecting entities or read projections according to contract.
- Bounding row counts and making result cardinality explicit.
- Coordinating with transactions/contexts per architecture.
- Not hiding assumptions that could corrupt data.

### 2.2. What should a Repository NOT do?

- Return HTTP status codes, build JSON, or read request headers.
- Decide what permissions the current user has without receiving trusted authorization information.
- Call payment gateways, send emails, or execute multi-step workflows.
- Contain long business orchestration or distributed transaction logic.
- Return the entire entity graph for every use case "for convenience."

### 2.3. Domain-oriented or persistence-oriented Repository?

A system may declare a domain port interface `OrderRepository` in the domain/application layer and a Spring Data adapter `JpaOrderRepository` in the infrastructure layer. Simpler systems can use `JpaRepository` directly in application services. What matters is **making the contract explicit**, rather than forcing every project into one layering style.

---

## 3. Start with a Use-Case Inventory

Suppose a sales system has the following features:

| Use case | Business question | Required data | Suitable query style |
|---|---|---|---|
| Order list | "50 newest orders visible to staff?" | ID, status, customer name, amount, createdAt | Page/Slice DTO |
| Order detail | "What are the details of Order X?" | Order, Customer, Lines, Products | Detail DTO or bounded graph |
| Search | "PAID orders within a date range?" | Dynamic filters, sort, and paging | Specification/Criteria/JPQL |
| Existence check | "Is the order still active?" | Boolean | EXISTS |
| Order totals | "How many orders per status?" | Scalar/aggregate | COUNT/GROUP BY |
| Update order | "Load state to transition to SHIPPED" | Managed Order, version, rule state | Entity query in transaction |
| Batch processing | "Next 100 pending orders?" | Ordered IDs/status, possibly locked | Bounded query/claim |
| Export report | "Export 100,000 report rows" | Flat fields, chunks | DTO streaming/keyset |
| User cart | "Active cart for an owner?" | 0 or 1 Cart | Optional entity |
| Top products | "Top 10 best-selling products this week?" | Aggregate product summary | Custom DTO aggregate |

If every use case calls `findAll` and then filters/maps in Java, the backend shifts filtering, counting, and sorting from the database into memory while making the contract ambiguous.

### 3.1. Documenting each query contract

A concise specification:

```text
Operation: searchVisibleOrders
Consumer: OrderAdminList
Required scope: authorizedTenant, deletedAt IS NULL
Optional filters: status, dateFromInclusive, dateToExclusive
Result: Page<OrderListRow>
Default sort: createdAt DESC, id DESC
Maximum size: 100
Count required: yes (UI displays total)
Consistency: read-only, not a snapshot across requests
Security: must not query other tenants
```

### 3.2. "Every field of the entity" is rarely a real requirement

A list displaying 5 columns does not need to load the entire Customer, address, Lines, and Payment. Most read use cases can be described by projections.

### 3.3. Include cases that do not need full data

To check "does the order exist?", `exists` can be better than `find` + mapping. To check "is there a next page?", `Slice` can avoid a count query.

---

## 4. Running JPA Model Example

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @Version
    @Column(name = "version")
    private Long version;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected SalesOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getDeletedAt() { return deletedAt; }
    public List<OrderLine> getLines() { return lines; }

    public void markShipped() {
        if (status != OrderStatus.PAID) {
            throw new IllegalStateException(
                "Only paid orders can be shipped"
            );
        }
        status = OrderStatus.SHIPPED;
    }
}
```

Customer and Line:

```java
@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Customer() {}

    public String getDisplayName() {
        return displayName;
    }
}

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private SalesOrder order;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "product_id")
    private Product product;

    @Column(name = "quantity")
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}

public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

`Product` is a mapped entity assumed to have `id`, `sku`, and `name`. The illustrative snippets focus on query design; full constructors, validation, sequence definitions, and migrations vary by project.

### 4.1. LAZY relationships are a fetch-plan choice, not security

`LAZY` allows loading relationships per use case, but does not enforce authorization or control JSON serialization. The Repository must request the proper graph or projection.

### 4.2. Soft delete must have clear semantics

`deletedAt == null` is used to denote active orders. If a service is authorized to view deleted records as well, it must use a separate method with corresponding authorization; never let callers omit the filter by accident.

### 4.3. Tenant scope is a core condition

Querying by `id` alone may be insufficient in shared-schema multitenancy. Obtain the authorized tenant from a trusted context and enforce an explicit predicate in the repository query.

---

## 5. Designing Intent-Revealing Method Names

Read:

```java
List<SalesOrder> findByStatus(OrderStatus status);
```

It is hard to tell: how many items? Is there a tenant filter? Are deleted rows included? Is it sorted? Are Customer/Lines fetched?

A semantically rich name:

```java
List<SalesOrder> findActiveOrdersForCustomer(
    String authorizedTenant,
    Long customerId,
    int limit
);
```

The contract still needs to document which statuses count as active and the sort order. Longer names are not always better: if a method takes many flags/filters, use a query criteria object.

### 5.1. Name after business concepts, not specific UI screens

`findAdminTableData()` couples to the UI and is hard to reuse. `findOrderListRows(...)` describes the data shape; `findReadyToShipOrders(...)` describes the business state.

### 5.2. Names should reflect cardinality

`findActiveCartByOwner` suggests 0–1 results. `listActiveOrdersByCustomer` suggests multiple results. `countPaidOrders` returns a count.

### 5.3. Names must not hide write side effects

`findAndMarkProcessed()` is a mutating operation; it belongs in a service with an explicit transaction or a claim method named and documented with its specific side effects.

### 5.4. Do not use `get`/`find` with arbitrary guarantees

In Spring Data, method name prefixes carry framework semantics. In custom interfaces, teams set conventions. Do not mix "get = throw if missing" and "get = nullable" across repositories.

---

## 6. Choosing the Right Return Type

| Need | Suitable return type | Notes |
|---|---|---|
| Single entity that may be absent | `Optional<SalesOrder>` | Do not use null as an ambiguous signal |
| Bounded list, no total needed | `List<OrderListRow>` | Must enforce a bound in query/contract |
| Results with total count | `Page<OrderListRow>` | May execute a count query |
| Only need to know if next page exists | `Slice<OrderListRow>` | Avoids total count when unnecessary |
| Iterating large row sets | `Stream<OrderExportRow>` | Must close stream/transaction/connection |
| Existence check | `boolean` | Avoid loading entities unnecessarily |
| Count/aggregation | `long`, `BigDecimal`, DTO | Watch for SUM returning null and currency units |
| Top single result | `Optional<T>` + explicit sort | Never rely on implicit row order |
| Entity for modification | `SalesOrder`/`Optional<SalesOrder>` | Managed inside a transaction |
| Multiple groups | `List<StatusCountRow>` | COUNT/GROUP BY in the DB |

### 6.1. Do not return unbounded Lists

`List<Order> findAllByTenantId(...)` can cause OOM if a tenant has millions of records. For public APIs, enforce page/chunk limits at the boundary.

### 6.2. Optional does not automatically mean unique

If a query filters on a non-unique field while returning `Optional`, multiple matching rows can throw an exception. Ensure schema UNIQUE constraints or sufficiently strict predicates.

### 6.3. Page is not free

`Page` usually requires a count to determine total elements. If the UX only needs a "Load more" button, `Slice` or a cursor contract may fit better.

### 6.4. Streams require lifecycle management

Spring Data JPA stream results may hold JDBC resources; an active transaction and explicit close are required:

```java
try (Stream<OrderExportRow> rows =
         repository.streamExportRows(tenant)) {
    rows.forEach(this::writeRow);
}
```

`writeRow` is an illustrative output handler. Avoid holding transactions/connections open while writing very large files to remote services unless streaming, backpressure, and recovery are properly designed.

---

## 7. Returning an Entity or a DTO?

**Entity results** fit when the use case needs domain behavior, dirty checking, or operations on a managed aggregate.

**DTO projections** fit when read-only endpoints need flat or restricted data:

```java
package com.example.shop.api;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderListRow(
    Long id,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt
) {}
```

### 7.1. Lists should select only needed fields

If the UI only uses `customerName`, the query does not need to hydrate the whole Customer object or Lines collection.

### 7.2. Detail views can differ from list views

`OrderDetailResponse` contains `List<OrderLineRow>`, while `OrderListRow` does not. Do not create one DTO with dozens of nullable fields to serve every use case.

### 7.3. Projections are not dirty-checked

Modifying `OrderListRow` does not cause JPA to update the entity. For update use cases, load the managed Order or use an atomic update query as required.

### 7.4. Returning entities directly over REST risks graph expansion

Serializers may invoke lazy getters, triggering N+1 queries, circular references, and leaked fields. Use response DTOs at the API boundary.

---

## 8. Spring Data JPA Derived Queries

For simple cases, method names can be enough:

```java
public interface SalesOrderJpaRepository
        extends JpaRepository<SalesOrder, Long> {

    Optional<SalesOrder>
    findByIdAndTenantIdAndDeletedAtIsNull(
        Long id,
        String tenantId
    );

    boolean existsByIdAndTenantIdAndDeletedAtIsNull(
        Long id,
        String tenantId
    );

    long countByTenantIdAndStatusAndDeletedAtIsNull(
        String tenantId,
        OrderStatus status
    );

    List<SalesOrder>
    findTop20ByTenantIdAndStatusAndDeletedAtIsNullOrderByCreatedAtDescIdDesc(
        String tenantId,
        OrderStatus status
    );
}
```

### 8.1. Advantages

- Minimal boilerplate.
- Method names clarify field predicates for simple queries.
- Spring Data derives queries from entity property paths.
- Suitable for simple lookups, exists, count, and top-N.

### 8.2. Disadvantages when names grow too long

A method with 8 conditions, multiple `Or`s, and `OrderBy` obscures precedence and hurts maintainability. Move to `@Query`, `Specification`, or a custom query.

### 8.3. Check property names

The derived query parser relies on Java attribute names on the entity, not SQL column names. Renaming an entity field can break method definitions.

### 8.4. `findById` from JpaRepository is not automatically tenant-aware

`repository.findById(id)` is a generic CRUD API and does not inject `tenantId` from the security context. For shared-tenant data, enforce full contracts/scoping or verified access control at another layer.

### 8.5. Top/First still needs sorting

"The first order" is only meaningful with a deterministic `ORDER BY`. `findFirstByStatus` without sorting does not guarantee the newest record.

---

## 9. When to Switch from Derived Queries to @Query?

Use `@Query` when you need:

- JPQL constructor expressions for DTOs.
- Intentional JOINs, filters, and sorts.
- EXISTS, subqueries, or aggregations.
- Explicitly grouped OR conditions.
- Fetch joins/entity queries loading required associations.
- Custom count queries for pagination.
- Queries with complex predicates yet a stable result shape.

Example:

```java
public interface OrderReadRepository
        extends Repository<SalesOrder, Long> {

    @Query(
        """
        select new com.example.shop.api.OrderListRow(
            o.id, c.displayName, o.status,
            o.totalAmount, o.createdAt
        )
        from SalesOrder o
        join o.customer c
        where o.tenantId = :tenant
          and o.deletedAt is null
          and o.status = :status
        order by o.createdAt desc, o.id desc
        """
    )
    List<OrderListRow> findLatestRows(
        @Param("tenant") String authorizedTenant,
        @Param("status") OrderStatus status,
        Pageable pageable
    );
}
```

`Pageable` can paginate a `List`-returning query, though total count metadata is not returned like `Page`. When a static `ORDER BY` is present, avoid mixing in conflicting dynamic sorting.

### 9.1. Queries are easier to read than long method names

A multiline JPQL statement with explicit predicates is easier to review than a 150-character derived method name.

### 9.2. Not every query with a join needs a fetch join

`join o.customer c` suffices to select `c.displayName` for a DTO. `join fetch` is for entity association fetching, not constructor projections.

### 9.3. `@Query` belongs to Spring Data; JPQL belongs to JPA

The Spring Data `@Query` annotation is not a core `jakarta.persistence` annotation. Plain JPA applications can use `EntityManager.createQuery` or `@NamedQuery`.

---

## 10. Example Page DTO with Dedicated countQuery

```java
@Query(
    value = """
        select new com.example.shop.api.OrderListRow(
            o.id, c.displayName, o.status,
            o.totalAmount, o.createdAt
        )
        from SalesOrder o
        join o.customer c
        where o.tenantId = :tenant
          and o.deletedAt is null
          and (:status is null or o.status = :status)
        order by o.createdAt desc, o.id desc
        """,
    countQuery = """
        select count(o)
        from SalesOrder o
        where o.tenantId = :tenant
          and o.deletedAt is null
          and (:status is null or o.status = :status)
        """
)
Page<OrderListRow> searchOrderRows(
    @Param("tenant") String authorizedTenant,
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

### 10.1. Why a separate count query?

Counting does not need Customer columns or `ORDER BY`. When the main query has complex joins or projections, an explicit count query ensures accurate semantics and controllable SQL.

### 10.2. Filter logic must remain equivalent

If the main query applies a filter omitted by the count query, `Page.getTotalElements()` will be wrong. As optional filters grow, cross-test combinations thoroughly.

### 10.3. Optional filter `:status is null` is not always optimal

A query combining optional predicates can lead optimizers to pick poor plans or hit type-inference issues in certain DBs/dialects. For complex searches, dynamic predicates via Criteria/Specification may perform better. Inspect actual SQL and plans.

### 10.4. Sorting must be controlled by the repository/service

The query above uses static sorting `createdAt desc, id desc`. Callers should pass `PageRequest.of(page, size, Sort.unsorted())` or follow an explicit contract not adding conflicting sorts.

### 10.5. Page vs Slice

If totals are unneeded, you can design a query returning `Slice<OrderListRow>` to avoid counting. Whether Spring Data fetches an extra row to compute `hasNext` depends on the implementation and return type; test exact behavior on your framework version.

---

## 11. A Search Contract with a Criteria Object

When there are many filters, avoid 12-parameter methods:

```java
Page<OrderListRow> search(
    String tenant,
    OrderStatus status,
    Instant start,
    Instant end,
    Long customerId,
    String keyword,
    BigDecimal minAmount,
    BigDecimal maxAmount,
    boolean includeDeleted,
    int page,
    int size,
    Sort sort
);
```

Design a clear type:

```java
public record OrderSearchCriteria(
    OrderStatus status,
    Long customerId,
    Instant createdFromInclusive,
    Instant createdToExclusive,
    BigDecimal minimumTotal,
    BigDecimal maximumTotal
) {}
```

And API:

```java
Page<OrderListRow> searchVisibleOrders(
    String authorizedTenant,
    OrderSearchCriteria criteria,
    Pageable pageable
);
```

### 11.1. Do not put tenant inside criteria if callers might tamper with it

If `tenant` is a security boundary, separate it from user-controlled search fields. The application service retrieves the tenant from a trusted security context and passes it down to the repository.

### 11.2. Criteria is data, not SQL

Never allow clients to supply raw JPQL/SQL fragments, table names, or WHERE strings in criteria.

### 11.3. Validate upon creation

Check `createdFromInclusive <= createdToExclusive`, `min <= max`, bounded page sizes, and valid statuses. Do not let invalid values turn into confusing queries.

### 11.4. Records may contain sensitive data

Do not log entire criteria objects if they contain keywords, emails, or user identifiers. Use structured event summaries without raw input.

---

## 12. Choosing Specification/Criteria for Dynamic Predicates

Spring Data JPA `JpaSpecificationExecutor` supports `Specification<T>`. Example:

```java
import org.springframework.data.jpa.domain.Specification;
import jakarta.persistence.criteria.Predicate;
import java.util.ArrayList;
import java.util.List;

public final class OrderSpecifications {

    private OrderSpecifications() {}

    public static Specification<SalesOrder> visibleOrders(
            String authorizedTenant,
            OrderSearchCriteria criteria
    ) {
        return (root, query, cb) -> {
            List<Predicate> p = new ArrayList<>();

            p.add(
                cb.equal(
                    root.get("tenantId"),
                    authorizedTenant
                )
            );
            p.add(cb.isNull(root.get("deletedAt")));

            if (criteria.status() != null) {
                p.add(
                    cb.equal(
                        root.get("status"),
                        criteria.status()
                    )
                );
            }

            if (criteria.createdFromInclusive() != null) {
                p.add(
                    cb.greaterThanOrEqualTo(
                        root.get("createdAt"),
                        criteria.createdFromInclusive()
                    )
                );
            }

            if (criteria.createdToExclusive() != null) {
                p.add(
                    cb.lessThan(
                        root.get("createdAt"),
                        criteria.createdToExclusive()
                    )
                );
            }

            return cb.and(p.toArray(Predicate[]::new));
        };
    }
}
```

### 12.1. Predicate composition

Build individual `Specification` pieces and compose them explicitly with `and`/`or`, avoiding one massive method. Security predicates must be composed so an `OR` can never accidentally drop the tenant filter.

### 12.2. Query type sits at the entity root

`Specification<SalesOrder>` normally selects entities. If optimal DTO projections are needed, use a custom repository/`CriteriaQuery<DTO>` or appropriate framework projection support; do not assume every version offers identical dynamic specification-to-DTO behavior.

### 12.3. Avoid fetch joins in the count phase

A Specification executing `root.fetch("lines")` can break count queries or cause collection pagination issues. Separate fetch plans from reusable predicate specifications when returning `Page`.

### 12.4. Criteria API type-safety

`root.get("createdAt")` uses string field names; you can use the JPA static metamodel `SalesOrder_.createdAt` if the project generates it. Tests and the compiler help catch mistakes earlier.

---

## 13. Static JPQL or Dynamic Criteria?

| Situation | Usually suitable solution |
|---|---|
| Lookup single Order by ID + tenant | Derived query |
| List by status with static sort | Derived query or `@Query` |
| DTO with Customer name | `@Query` constructor expression |
| Search with many optional filters | Specification/Criteria |
| Complex analytics/grouping | `@Query`/native SQL/custom read repo |
| Dynamic projections and keyset paging | Custom EntityManager/Criteria/SQL |
| Query needing vendor-specific syntax | Controlled native SQL |
| Each filter has distinct business semantics | Named specification/predicate methods |

### 13.1. Avoid forcing one technique onto every case

Just because a team likes Specification does not mean `findByIdAndTenantId` should use Criteria. Conversely, stuffing 20 optional filters into one `@Query` makes it hard to read and hard to optimize.

### 13.2. Query By Example (QBE)

Spring Data QBE can help for simple object-example searches, but has limitations for ranges, nested ORs, subqueries, grouping, or complex authorization. Do not rely on QBE to enforce mandatory access-control predicates if they could be skipped.

### 13.3. Querydsl or jOOQ?

These are complementary tools offering strong DSLs and type safety for dynamic queries. jOOQ sits closer to SQL than JPA; if used, keep implementations inside adapters and preserve clear repository contracts. Do not label them as standard JPA.

---

## 14. Separating Business Predicates from Display Logic

A "ready-to-ship Orders" use case may have the rules:

```text
tenant_id = authorizedTenant
status = PAID
deleted_at IS NULL
shipping_method IS NOT NULL
created_at <= cutoff
```

A well-designed method expresses that consistent predicate:

```java
List<SalesOrder> findReadyToShip(
    String authorizedTenant,
    Instant cutoff,
    int limit
);
```

### 14.1. Business status is not automatically a single enum

"ReadyToShip" may require multiple predicates. Do not call `findByStatus(PAID)` and let 5 services apply inconsistent conditions in Java.

### 14.2. Method names do not replace documentation

Document the definition of "ready," sort order, limit, and lock semantics. When the rule changes, there is a single centralized implementation.

### 14.3. Keep orchestration out of the repository

The repository selects qualifying Orders, while the service handles shipment transitions, inventory, external calls, and transaction boundaries.

---

## 15. Time-Range Search: Half-Open Intervals

A date filter in the UI might be "from Nov 01 through end of Nov 07" in the user's timezone.

Do not turn this into an arbitrary `23:59:59.999`. Convert it into a half-open interval:

```text
[createdFromInclusive, createdToExclusive)
```

JPQL:

```jpql
select o
from SalesOrder o
where o.tenantId = :tenant
  and o.createdAt >= :from
  and o.createdAt < :to
```

### 15.1. Example converting LocalDate to Instant

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant from = LocalDate.of(2026, 11, 1)
    .atStartOfDay(zone)
    .toInstant();

Instant toExclusive = LocalDate.of(2026, 11, 8)
    .atStartOfDay(zone)
    .toInstant();
```

This calculation is illustrative. Real applications must use the business timezone or user-authorized timezone defined by the contract; do not hardcode a timezone simply because the server runs in one location.

### 15.2. Why not use BETWEEN with arbitrary end-of-day?

`BETWEEN` is inclusive on both ends, causing overlaps or gaps at boundaries under differing timestamp precisions (milliseconds/microseconds). Half-open intervals compose cleanly across adjacent days.

### 15.3. Test DST and timezones

In zones observing daylight saving time, "one day" is not always 24 hours. Use calendar start-of-day in that zone rather than adding a fixed 86,400 seconds.

### 15.4. DB types and Java types

Mapping between `Instant`, `TIMESTAMP WITH TIME ZONE`, and `TIMESTAMP` varies by DB/provider. Test round-trips and boundary predicates on the target DB.

---

## 16. String Search with LIKE: Escaping and Collation

Example searching Customer display names containing a keyword:

```jpql
select c
from Customer c
where lower(c.displayName) like :pattern escape '!'
```

Code preparing the pattern with escape character `!`:

```java
static String likeContainsPattern(String raw) {
    String normalized =
        raw.strip().toLowerCase(Locale.ROOT);

    String escaped = normalized
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");

    return "%" + escaped + "%";
}
```

### 16.1. Escape wildcards, do not concatenate SQL strings

The pattern is bound via `setParameter("pattern", ...)`. Never concatenate user input directly into JPQL/SQL literals.

### 16.2. Is `lower()` needed?

For case-insensitive search, `lower(...)` can be used, though it may affect index usage and Unicode/collation behavior. Consider functional indexes, DB collations, or full-text search on your target DB.

### 16.3. Distinguish substring search from prefix search

`%abc%` usually struggles to leverage traditional B-tree indexes compared to `abc%`. If the business only needs "starts with," use a prefix predicate and an appropriate index.

### 16.4. Bound keyword length

An overly long string or one packed with wildcards can consume heavy resources. Validate length, normalize per policy, and rate-limit if needed; do not treat escaping alone as protection against expensive queries.

### 16.5. Native/full-text depends on the database

PostgreSQL trigram/full-text, Elasticsearch, and dedicated search engines serve different use cases. Do not stuff complex full-text queries into a derived `ContainingIgnoreCase` and assume it scales.

---

## 17. Semantics of null, Empty Strings, and Empty Collections

For `OrderSearchCriteria.status() == null`, pick a single clear meaning:

- `null` = do not filter by status.
- Status enum = filter by exact value.
- Empty string from HTTP = validation failure or normalized to absent per policy.

### 17.1. Do not confuse null with querying NULL columns

With `customerId=null`, one use case means "do not filter Customer"; another means "Orders without a Customer." These two semantics are distinct.

### 17.2. Do not generate arbitrary empty `IN ()`

An empty ID list can produce invalid SQL on some dialects. For `findByIds(empty)`, returning `List.of()` immediately often makes sense; if the caller wants "no filter," use a distinct, explicit input type.

### 17.3. Validate ID list sizes

`IN (:ids)` with 20 IDs differs from 100,000 IDs. Bound batch/chunk sizes to respect DB parameter limits and memory.

### 17.4. Do not treat absence in Java as authorization evidence

`Optional.empty()` can mean nonexistent **or** outside the authorized scope. The Service/API selects 404 or 403 per security policy without leaking extra detail.

---

## 18. Stable Sorting Is Part of the Contract

If a query uses:

```jpql
order by o.createdAt desc
```

and multiple Orders share the same timestamp, row ordering can shift between executions. Under pagination, this easily produces duplicate or skipped items across pages.

Use a unique tie-breaker:

```jpql
order by o.createdAt desc, o.id desc
```

### 18.1. Default sort must be explicit

Never let "database insertion order" become an implicit contract.

### 18.2. Dynamic sorting must use an allowlist

For example, a client sends `sortField=createdAt`, `direction=desc`. The service allows only approved fields: `createdAt`, `totalAmount`, `status`. Never pass raw strings as SQL identifiers.

### 18.3. Null sort semantics

Databases differ in `NULLS FIRST/LAST` defaults and support. If sorting on a nullable field, define null ordering explicitly and test the target dialect.

### 18.4. Sorting by a collection is ambiguous

"Order by line.product.name" when an Order has many Lines must define MIN/MAX/first/aggregate semantics. Otherwise, joining multiplies root rows and breaks pagination.

---

## 19. Pagination: Page, Slice, List, and Cursor

Choose based on UX:

| UX | Suggested contract |
|---|---|
| Table with page numbers and total | `Page<OrderListRow>` |
| "Load more" button | `Slice<OrderListRow>` |
| Infinite scroll feed | Cursor/keyset + slice DTO |
| Top 10 newest | Bounded `List` with sort |
| Large export | Chunked cursor/stream |
| Single item detail | `Optional<Detail>` |

### 19.1. Cap page size at the boundary

```java
int safeSize = Math.min(
    Math.max(requestedSize, 1),
    100
);
Pageable page = PageRequest.of(
    Math.max(requestedPage, 0),
    safeSize,
    Sort.unsorted()
);
```

### 19.2. Validate rather than silently clamping depending on API

Clamping bounds resource usage, whereas public contracts may need to return 400 for invalid input. Pick a policy and test it rather than letting endpoints behave inconsistently.

### 19.3. Deep OFFSETs have high cost

With many rows, large OFFSETs can scan and sort large amounts of data. When UX only needs sequential "next" navigation, keyset pagination can be much more efficient.

### 19.4. Page counts can be very expensive

If counting the full dataset is expensive, consider `Slice`, estimated counts, or a read model per business contract; never fabricate a fake number as an exact total.

---

## 20. Cursor/Keyset Pagination: What Should the Contract Express?

A cursor can carry the last sort key:

```text
lastCreatedAt = 2026-11-15T08:00:00Z
lastId = 98765
```

JPQL (descending sort):

```jpql
select o.id
from SalesOrder o
where o.tenantId = :tenant
  and o.deletedAt is null
  and (
      o.createdAt < :lastCreatedAt
      or (
          o.createdAt = :lastCreatedAt
          and o.id < :lastId
      )
  )
order by o.createdAt desc, o.id desc
```

### 20.1. First page has no cursor

Use a query variant without the cursor predicate or dynamic Criteria. Avoid passing sentinel values like min timestamps that can introduce edge-case bugs.

### 20.2. Cursors are not security tokens unless designed as such

Encoding sort keys in a cursor grants no access rights. Queries still require tenant/authorization predicates; if cursors contain sensitive fields, encode/sign them per contract.

### 20.3. Sort keys can mutate

If `createdAt` is immutable, keyset paging is simpler. If sorting on mutable fields like `status` or `updatedAt`, items can move between pages under concurrent writes. Define a consistency policy.

### 20.4. Do not expect a cursor API to support random page jumps

Cursors excel at sequential navigation, whereas "jump to page 100" requires a different design. Never assume Page and Cursor are interchangeable without changing UX.

---

## 21. Paginating Root Entities with To-Many Collections

An anti-pattern:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
where o.tenantId = :tenant
order by o.createdAt desc
```

combined with `setMaxResults(50)`.

### 21.1. One Order with many Lines produces many SQL rows

`LIMIT` on joined rows is not "50 complete Orders." The provider may paginate in memory, log a warning, or fail depending on version and configuration.

### 21.2. Solutions by use case

- List only needs totals/counts → DTO/aggregate query, do not load Lines.
- Paginated Orders with Lines → **paginate IDs first, then fetch children for those page IDs**.
- Single Order detail with a small collection → collection fetch join/`EntityGraph` may work.
- Order with 50,000 Lines → paginate Lines separately.

### 21.3. Two-step contract

```text
Step 1: SELECT Order IDs with filter/sort/page
Step 2: SELECT Lines / graph WHERE order_id IN (:pageIds)
Step 3: Map DTOs and restore original order
```

### 21.4. Measure rows, not just query count

One giant join uses one SQL query yet may transfer tens of thousands of duplicated rows. A multi-query plan is often clearer and more efficient.

---

## 22. JOIN FETCH, EntityGraph, and Projections Are Per-Method Decisions

Example reading an entity for state processing:

```java
@Query(
    """
    select o
    from SalesOrder o
    join fetch o.customer
    where o.id = :id
      and o.tenantId = :tenant
      and o.deletedAt is null
    """
)
Optional<SalesOrder> findActiveWithCustomer(
    @Param("id") Long orderId,
    @Param("tenant") String authorizedTenant
);
```

### 22.1. Do not add `join fetch o.customer` to every query

If a use case does not use Customer, a fetch join loads wasted data. Fetch plans should match response or domain logic needs.

### 22.2. EntityGraph can express the same intent

Spring Data `@EntityGraph(attributePaths={"customer"})` on a query method is another option. EntityGraph describes a fetch graph; it does not promise a single SQL statement.

### 22.3. Avoid fetching multiple to-many collections

Joining Lines + Payments + Notes can cause Cartesian row explosion and hit Hibernate multiple-bag limitations. Split read methods or query sections.

### 22.4. Do not use EAGER mappings instead of query design

`@ManyToOne(fetch=EAGER)` forces every use case to load Customer, sometimes via secondary selects. Optimization should be driven by the consumer.

---

## 23. Distinguishing Load-for-Update from Load-for-Display

Two consumers need the same Order ID for different purposes:

**Display:**

```java
Optional<OrderDetailResponse> findDetail(
    String authorizedTenant,
    Long orderId
);
```

**Change status:**

```java
Optional<SalesOrder> findActiveForTransition(
    String authorizedTenant,
    Long orderId
);
```

### 23.1. Managed entities are useful when modifying state

The application service runs:

```java
@Transactional
public void shipOrder(
        String authorizedTenant,
        Long id
) {
    SalesOrder order =
        orderRepository.findActiveForTransition(
            authorizedTenant,
            id
        ).orElseThrow(OrderNotFoundException::new);

    order.markShipped();
    // Dirty checking/flush at transaction boundary.
}
```

### 23.2. Do not load unrelated collections

If `markShipped` only checks status, there is no need to fetch Lines or Products. If a rule requires inventory/lines, load the exact relations or queries needed to preserve the invariant.

### 23.3. DTOs are not change-tracked

Reading `OrderDetailResponse` and mutating a field on the DTO does not update the database.

### 23.4. Separating intent does not require separate repositories for every query

The same domain repository can expose distinct methods. Split interfaces when read models, traffic patterns, or complexity diverge enough to make the benefit clear.

---

## 24. Where Should the Transaction Boundary Sit?

JPA repository methods normally participate in a transaction coordinated by the application service.

```text
Controller
  -> Service @Transactional
       -> repository.findActiveForTransition(...)
       -> domain invariant checks
       -> entity state mutation
       -> transaction flush/commit
```

### 24.1. Read-only does not automatically prevent N+1

`@Transactional(readOnly=true)` can act as a hint/optimization depending on the transaction manager, without altering query shapes. A mapper invoking lazy getters in a loop still triggers N+1 queries.

### 24.2. Read consistency across multiple queries

Loading Order+Customer and then Lines+Product in two queries under READ COMMITTED can observe data from two points in time. If a snapshot is needed, evaluate isolation levels, versioning, or read models.

### 24.3. Do not keep transactions open across slow external HTTP calls

Holding DB locks/connections while waiting on remote services risks connection pool exhaustion. Repository contracts and service orchestration need clear boundaries.

### 24.4. Do not place @Transactional arbitrarily on private methods

In proxy-based Spring transactions, self-invocation bypasses advice. Test real behavior under your project's configuration.

---

## 25. Repositories and Soft Delete

If using `deletedAt`, define:

- Do public list methods exclude deleted rows?
- Can admin restore view deleted rows?
- Do active counts exclude deleted rows?
- Does existence lookup by ID distinguish deleted rows?
- Do update/delete operations verify current state?

### 25.1. A clear pair of methods

```java
Optional<SalesOrder> findByIdAndTenantIdAndDeletedAtIsNull(
    Long id,
    String tenantId
);

Optional<SalesOrder> findByIdAndTenantId(
    Long id,
    String tenantId
);
```

The second method must be restricted to specific callers/use cases (e.g., admin recovery), not exposed broadly where callers might bypass soft-delete visibility by mistake.

### 25.2. "Unique among active rows" keys

If business rules allow reusing an `externalRef` from a soft-deleted Order, a partial UNIQUE index on `deleted_at is null` (database-specific) may be needed. Repository `existsByExternalRef` does not replace DB constraints.

### 25.3. Static provider filters require testing

Hibernate filters, `@Where`-style settings, and soft-delete annotations vary in behavior across versions. Never assume they automatically apply to all native SQL, bulk DML, count queries, and related collections.

### 25.4. Do not mix recovery queries into normal lists

A method like `findAllIncludingDeleted` is easy to invoke by mistake. Method names and adapter/authorization boundaries must reflect elevated privileges.

---

## 26. Tenant and Authorization Are Cross-Cutting Contracts

A service:

```java
public Optional<SalesOrder> findOrder(
        Long orderId,
        AuthenticatedPrincipal principal
) {
    String tenant = principal.authorizedTenantId();

    return repository
        .findByIdAndTenantIdAndDeletedAtIsNull(
            orderId, tenant
        );
}
```

### 26.1. Do not trust arbitrary tenant headers

If a client can pass `tenantId`, verify it falls within the authenticated principal's permissions. Repositories should receive the **authorized scope**, not raw untrusted request input.

### 26.2. Search, count, and exists must share the same scope

It makes no sense for lists to enforce tenant scope while counts omit it, or for exists checks to allow probing Order existence across tenants.

### 26.3. Querying across multiple authorized tenants

Admins permitted to view multiple tenants can use `tenantId IN (:authorizedTenantIds)`, provided the ID count is bounded and the set originates from policy rather than arbitrary client selection.

### 26.4. IDs do not replace authorization

An unguessable Long or UUID is not access control. Never call unscoped `findById` in a controller simply because the ID is a UUID/long.

### 26.5. Query caching requires scoped keys

If caching DTOs by `orderId` when IDs are only unique per tenant, cache keys must include the tenant; even globally unique IDs still require authorization checks.

---

## 27. Existence Checks: exists Does Not Replace Database Constraints

For example, before creating an Order with `externalReference`:

```java
boolean alreadyUsed = repository
    .existsByTenantIdAndExternalRefAndDeletedAtIsNull(
        tenant,
        externalRef
    );
```

However:

```text
Tx A: exists -> false
Tx B: exists -> false
Tx A: INSERT -> success
Tx B: INSERT -> ?
```

### 27.1. Race conditions still exist

`existsBy` only checks a point in time. Use a properly scoped DB UNIQUE constraint as the final safeguard.

### 27.2. Avoid TOCTOU assumptions

Never treat `if (!exists) save` as atomic. If the business requires idempotency, locking/request-keys and retry behavior must be designed explicitly.

### 27.3. Exists answers a question, not entity serialization

If only a boolean is needed, avoid `findBy...().isPresent()`, which can hydrate entities unnecessarily. Still, inspect the SQL generated by the framework on hot paths.

### 27.4. Prevent user enumeration

`existsByEmail` on a public API can reveal registered emails to strangers. Return generic responses when security policy demands it.

---

## 28. Count and Aggregate Methods

Total paid revenue in an interval:

```java
public record RevenueSummary(
    long orderCount,
    BigDecimal totalAmount
) {}
```

JPQL constructor:

```java
@Query(
    """
    select new com.example.shop.api.RevenueSummary(
        count(o),
        coalesce(sum(o.totalAmount), 0)
    )
    from SalesOrder o
    where o.tenantId = :tenant
      and o.deletedAt is null
      and o.status = :status
      and o.createdAt >= :from
      and o.createdAt < :to
    """
)
RevenueSummary summarizeRevenue(
    @Param("tenant") String tenant,
    @Param("status") OrderStatus status,
    @Param("from") Instant from,
    @Param("to") Instant to
);
```

### 28.1. Aggregates return scalars without hydrating Orders

Never load a million Orders into Java just to compute a SUM. Databases have aggregate operations; queries should select only required results.

### 28.2. Aggregate data types

`count` typically returns `Long` in JPQL, and `sum` on `BigDecimal` returns `BigDecimal`; DTO/record constructors must match. `COALESCE` literal type inference can vary across providers; test JPQL parsing/runtime behavior, or handle null results in Java for portability.

### 28.3. COUNT differs from COUNT DISTINCT

When joining Lines, an Order with 3 Lines can be counted 3 times. Use `count(distinct o)` or design an `EXISTS` predicate as appropriate.

### 28.4. Aggregates require business definitions

Does "revenue" mean gross, net, paid, refunded, tax-included, and in which currency? Repository names and filters should reflect the definition rather than a vague `sumAllTotals()`.

### 28.5. Multiple currencies cannot be summed as one unit

If Orders span currencies, group by currency or convert under a rate policy; never sum `BigDecimal` values of different currencies into a meaningless figure.

---

## 29. Filtering Parents by Child Predicates: EXISTS Is Often Clearer

"Orders containing at least one Line with Product SKU X":

```jpql
select o
from SalesOrder o
where o.tenantId = :tenant
  and o.deletedAt is null
  and exists (
      select l.id
      from OrderLine l
      where l.order = o
        and l.product.sku = :sku
  )
```

### 29.1. Why not `join o.lines l` with DISTINCT?

To-many joins produce multiple SQL rows for the same root. `EXISTS` directly expresses "at least one" and preserves root cardinality by Orders, depending on the DB optimizer.

### 29.2. Simpler count queries

Root `count(o)` combined with `EXISTS` usually avoids row multiplication, though performance still needs plan and index verification on the target DB.

### 29.3. Do not fetch filtered children and treat the collection as complete

Filtering Lines in a join does not mean a partial collection can be treated as a fully initialized `Order.lines`. Separate root filtering from child loading.

### 29.4. Authorization in subqueries

In multi-tenant systems where FKs or row filters alone are insufficient, ensure child predicates cannot escape the authorized tenant scope.

---

## 30. Designing Top-N Per Group Differs from Overall Top-N

"Show at most 3 latest Lines per Order" is **top 3 Lines per Order**, not:

```jpql
select l
from OrderLine l
where l.order.id in :ids
order by l.id desc
```

with `setMaxResults(3)`, because that query returns at most 3 Lines across the **entire set of Orders**, not 3 for each Order.

### 30.1. Approaches

- Paginate Order IDs, then use native SQL with window functions like `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ...)` on supported DBs.
- Maintain a materialized/read model holding previews.
- When the number of Orders is very small, controlled separate queries can occasionally be acceptable, provided N+1 is measured.

### 30.2. Native SQL needs type-safe mapping

Never concatenate input directly into SQL; map to DTOs via `@SqlResultSetMapping` or provider-specific mappings. Window functions are not portable across all traditional JPQL versions.

### 30.3. Method naming

`findRecentLinePreviewsForOrders(ids, limitPerOrder)` expresses cardinality clearly. `findTop3Lines(ids)` invites misunderstanding.

---

## 31. Querying Data for Modification and Locking

A batch worker picking Orders to ship may need to prevent two workers from claiming the same Order.

### 31.1. Scoped pessimistic locking

```java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query(
    """
    select o
    from SalesOrder o
    where o.id = :id
      and o.tenantId = :tenant
      and o.deletedAt is null
    """
)
Optional<SalesOrder> findActiveForExclusiveUpdate(
    @Param("id") Long id,
    @Param("tenant") String tenant
);
```

`@Lock` is a Spring Data JPA annotation; `LockModeType` belongs to Jakarta Persistence.

### 31.2. Do not apply locks indiscriminately to every read query

Locks increase contention and deadlock risk, especially during long transactions. Use them only when business invariants truly require them.

### 31.3. "Skip locked" is not portable under a single standard annotation

Claim-queue patterns using `FOR UPDATE SKIP LOCKED` are database/dialect-specific or require query hints/provider extensions. Test with your target DB and transaction boundaries.

### 31.4. Optimistic locking is usually sufficient for standard CRUD

`@Version` detects concurrent stale updates when flushing entity changes. Repositories do not need pessimistic locks when retry/conflict semantics are acceptable.

### 31.5. Do not hold locks while calling external services

Claim task state and commit first, then process external calls with proper workflows/idempotency rather than holding DB transactions open during network requests.

---

## 32. Bulk Update Methods Are a Different Contract

To transition multiple Orders from PAID to SHIPPED:

```java
@Modifying
@Query(
    """
    update SalesOrder o
    set o.status = :next
    where o.tenantId = :tenant
      and o.deletedAt is null
      and o.status = :current
    """
)
int transitionStatus(
    @Param("tenant") String tenant,
    @Param("current") OrderStatus current,
    @Param("next") OrderStatus next
);
```

### 32.1. Bulk JPQL DML bypasses normal managed-entity semantics

Bulk UPDATE does not invoke per-entity domain methods, nor does it by default trigger entity callbacks, dirty checking, or automatic optimistic-version increments like managed-entity updates. If the business requires those semantics, consider another approach or explicit conditions/version handling.

### 32.2. Persistence context can become stale

A managed `SalesOrder` loaded before a bulk update can retain its old status. `flush`/`clear`/reload as appropriate; Spring Data `@Modifying(flushAutomatically=..., clearAutomatically=...)` provides options, though clearing detaches other held entities.

### 32.3. Returned count is rows affected, not domain successes

`executeUpdate` / Spring `@Modifying` returns the count of affected rows. It does not prove external side effects completed or that business transitions were authorized.

### 32.4. Do not call transitionStatus without a transaction boundary

Bulk DML requires a transaction. The service must define scope, authorization, and rollback policy.

### 32.5. Method names must indicate mutation

`transitionStatus` or `markExpiredOrders` is clearer than `findAndUpdateSomething`. Write methods do not belong with read queries even if they share repository infrastructure.

---

## 33. "Not Found" Results Need a Consistent Policy

```java
Optional<SalesOrder> order =
    repository.findByIdAndTenantIdAndDeletedAtIsNull(
        id, tenant
    );
```

Absence may occur because:

- The ID was never created.
- The ID belongs to another tenant.
- The record was soft-deleted.
- The caller lacks permission.
- The data was deleted concurrently.

### 33.1. Repositories should express absence

`Optional.empty()` fits 0–1 cardinality. The service decides the business exception or API response.

### 33.2. getSingleResult and NoResultException

JPA `getSingleResult` can throw `NoResultException` and `NonUniqueResultException`; `getResultList` returns an empty list for 0 rows. An adapter may wrap into `Optional`, provided cardinality expectations are respected.

### 33.3. Do not collapse all error causes into a single "null"

For critical internal use cases, distinguishing unauthorized vs. soft-deleted may be needed in privileged services. Avoid leaking those distinctions to unauthorized callers.

### 33.4. Do not turn DB unavailability into Optional.empty

Connection errors or timeouts do not mean "no Order exists." Catch-all handlers returning `Optional.empty` disguise system outages.

---

## 34. Error Contract of a Repository

A repository can encounter:

- Query syntax or mapping errors.
- Database connection/timeout failures.
- Unique/FK constraint violations.
- Deadlocks or lock timeouts.
- Optimistic lock conflicts.
- Non-unique results.
- Stale object or persistence context issues.

### 34.1. Classify errors at the application boundary

Spring's `DataAccessException` hierarchy helps classify errors, but do not map them blindly into inappropriate business errors. A `DataIntegrityViolationException` is not always a duplicate ID.

### 34.2. Do not log entity/SQL bind payloads

Exceptions may contain SQL, constraint names, and rejected values. Log safe error codes, operation names, and request IDs; reserve raw stack traces for restricted diagnostics.

### 34.3. Do not catch and keep using a failed transaction

After a JPA/JDBC flush exception, the transaction may be marked rollback-only or aborted. Roll back and start a new transaction per recovery policy.

### 34.4. Timeouts are also part of the operational contract

Search queries can run very slowly if filters are too broad. Configure timeouts, query bounds, and appropriate UX rather than raising HTTP timeouts indefinitely.

---

## 35. Designing Custom Repositories When @Query No Longer Fits

When requirements grow complex:

- Query composition across many joins and optional filters.
- DTO shapes with nested sections.
- Keyset pagination.
- Window functions or native SQL.
- User-facing reports with dynamic groupings.
- Multi-step queries within one transaction.
- Vendor-specific search or locking.
- Batched reads by IDs with order restoration.

You can build a **custom repository fragment** or read adapter.

Interface:

```java
public interface OrderSearchQueries {

    Slice<OrderListRow> searchAfter(
        String authorizedTenant,
        OrderSearchCriteria criteria,
        OrderCursor cursor,
        int limit
    );
}
```

Illustrative implementation:

```java
@Repository
public class OrderSearchQueriesImpl
        implements OrderSearchQueries {

    @PersistenceContext
    private EntityManager em;

    @Override
    public Slice<OrderListRow> searchAfter(
            String authorizedTenant,
            OrderSearchCriteria criteria,
            OrderCursor cursor,
            int limit
    ) {
        // CriteriaBuilder/query implementation.
        // Apply mandatory tenant/soft-delete filters.
        // Apply cursor predicate and stable ordering.
        // Fetch limit+1, return bounded Slice.
        throw new UnsupportedOperationException(
            "Illustrative contract"
        );
    }
}
```

### 35.1. This is an interface design, not a completed implementation

`throw UnsupportedOperationException` is an illustrative placeholder; never ship it to production. When implementing, build the actual query, bind parameters, map DTOs, evaluate `hasNext`, and honor transaction boundaries.

### 35.2. Combining with JpaRepository

In Spring Data, a repository interface can extend the custom fragment `OrderSearchQueries`; implementation naming/configuration conventions vary across Spring Data versions. Run integration tests to verify fragment wiring.

### 35.3. Limit "god repositories"

A 120-method interface can be split by query responsibility—`OrderReadQueries`, `OrderWriteRepository`, `OrderAnalyticsQueries`—without splitting mechanically down to one class per method.

### 35.4. Splitting interfaces does not change the transaction model

A use case calling multiple repositories still needs clear transaction and service orchestration.

---

## 36. Separating the Read Side When Display Needs Diverge from Domain Aggregates

In small systems:

```text
SalesOrderRepository
  -> find for update
  -> find display rows
  -> count
```

may suffice. In larger systems:

```text
OrderCommandRepository
  -> load managed aggregate / persist

OrderListQueries
  -> search DTO rows / count

OrderDetailQueries
  -> detail DTO graph

OrderReportingQueries
  -> aggregates / exports
```

### 36.1. Full CQRS is not required

Separating read/write interfaces does not require two databases or event sourcing. The goal is clear contracts and avoiding ill-fitting entity graphs.

### 36.2. Choose read models by workload

A dashboard needing pre-aggregated revenue may use a materialized view or read table. However, refresh and consistency policies must be designed, never assuming data is always current.

### 36.3. Avoid duplicating business predicates

If active/tenant filters appear across 10 queries, establish conventions, shared specifications, or port-level tests so they stay aligned. Be careful not to over-abstract to the point where generated SQL becomes opaque.

---

## 37. Working with Multiple IDs While Preserving Order

A query:

```jpql
select o
from SalesOrder o
where o.id in :ids
  and o.tenantId = :tenant
```

**does not guarantee preserving the order of `ids`**.

### 37.1. When output must follow input order

```java
Map<Long, SalesOrder> byId = fetched.stream()
    .collect(Collectors.toMap(
        SalesOrder::getId,
        Function.identity()
    ));

List<SalesOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

### 37.2. Watch out for missing IDs

If an ID belongs to another tenant, was soft-deleted, or was concurrently removed, filtering nulls shortens the output. The contract must state whether to skip, report missing, or return per-ID statuses.

### 37.3. Do not query 10,000 IDs in one unbounded IN clause

Chunk by a sensible size and measure SQL plans and parameter limits. For large batches, temporary tables, array parameters, or native joins may fit better depending on the DB.

### 37.4. Duplicate IDs in input

Decide whether to preserve duplicates or deduplicate. A `Map` merges results by ID; if the caller expects one entry per input item, reconstruction must account for duplicates.

---

## 38. Fetching Multiple Relationships via Controlled Multi-Query Reads

An Order detail has Customer, Lines, Product, and Payments:

```text
Query 1: Order + Customer
Query 2: OrderLines + Products where order_id=:id
Query 3: Payments where order_id=:id
Map: OrderDetailResponse
```

### 38.1. Three queries are not "bad"

They often transfer far fewer rows and behave more predictably than a single join combining Lines × Payments that triggers Cartesian multiplication.

### 38.2. Do not run queries inside a loop per Line

If `Line.product` is LAZY and the mapper reads product names for 100 Lines, N+1 occurs. Query 2 should fetch the to-one Product or use a DTO projection.

### 38.3. Multi-query read services may need a read-only transaction

Ensure consistent authorization/filter semantics, and understand isolation when concurrent updates happen between queries.

### 38.4. Avoid passing managed graphs to serializers

Map to DTOs inside the service or read repository adapter; never let Jackson traverse associations after the transaction ends.

---

## 39. Time-Series Data: Latest, Active, and Historical

Methods:

```java
Optional<OrderSnapshot> findLatestSnapshotForOrder(
    String tenant,
    Long orderId
);

List<OrderStatusEventRow> listStatusHistory(
    String tenant,
    Long orderId,
    int limit
);
```

### 39.1. "Latest" needs an immutable sort key or tie-breaker

If multiple events share the same timestamp, sort by `timestamp desc, id desc`. Never take "the last row in the List" from a query without `ORDER BY`.

### 39.2. Historical records differ from current state

Domain entity `Order.status` represents current state; history belongs in an audit or event table. Do not reconstruct history from the current row.

### 39.3. Temporal data has version/cutoff semantics

"State as of time T" differs from `findById`. Depending on architecture, use snapshot tables, temporal DBs, or system-versioned tables.

### 39.4. Permissions for history may differ from current data

Historical data may contain sensitive actor details or fields absent from current views. Enforce separate authorization and retention policies.

---

## 40. GraphQL and Batch Queries

A GraphQL endpoint returns a list of Orders, and a resolver fetches Customer for each Order:

```text
Orders query: 1 SELECT
Customer resolver: N SELECTs
```

### 40.1. Repository provides batch-by-IDs

```java
Map<Long, CustomerSummary> findCustomerSummaries(
    String authorizedTenant,
    Set<Long> customerIds
);
```

Implementation can use bounded `IN` + DTO projection and map by ID.

### 40.2. Do not put tenant scope only in the outer resolver

Nested lookups must still respect authorized tenant/owner relationships; DataLoaders/caches should be scoped per request and permission context.

### 40.3. Contracts can return Map instead of List

When callers match by IDs, `Map` explicitly models lookup semantics. Document handling of duplicate/missing IDs and ordering.

### 40.4. Batch queries are not unbounded global caches

DataLoaders can cache within a request; never share an unscoped map across users or tenants.

---

## 41. Large Datasets and Export Queries

Incorrect:

```java
List<SalesOrder> orders = repository.findAll();
for (SalesOrder order : orders) {
    writer.write(order.getCustomer().getDisplayName());
}
```

Problems: loads the entire table, N+1 on Customer, persistence context balloons, hard to retry after failure.

### 41.1. Dedicated export repository

```java
List<OrderExportRow> readExportChunk(
    String authorizedTenant,
    Instant snapshotCutoff,
    OrderCursor after,
    int chunkSize
);
```

### 41.2. DTO projections and chunks

Select only needed columns, bound rows, and use keyset/cursors. Do not hydrate full entities when not updating them.

### 41.3. Do not hold transactions open too long

Chunk/stream reading requires designing snapshot consistency, connection management, retry/resume, and output backpressure.

### 41.4. Exports are stateful jobs

The application service manages progress, checkpoints, file storage, retries, and idempotency; the repository simply supplies data step by step.

---

## 42. Indexes Follow from Query Contracts

When a method has predicates:

```text
WHERE tenant_id = ?
  AND deleted_at IS NULL
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 50
```

The database can benefit from a matching composite/partial index.

PostgreSQL-specific example:

```sql
CREATE INDEX idx_active_order_search
ON sales_order(
    tenant_id,
    status,
    created_at DESC,
    id DESC
)
WHERE deleted_at IS NULL;
```

### 42.1. Do not create indexes blindly

Indexes carry write and storage costs. Measure `EXPLAIN (ANALYZE, BUFFERS)` on a representative dataset/DB before concluding.

### 42.2. Query contracts must stabilize for indexes to help

If a method accepts 12 optional predicates while real UX filters mostly on 2 fields, analyze query frequency and parameter distributions before choosing indexes.

### 42.3. Do not use indexes to mask an unbounded method

Adding an index does not fix an API returning millions of rows. Data volume caps and pagination remain mandatory.

### 42.4. Security filters need performance support too

If tenant predicates slow queries down, design appropriate indexes or partitions rather than dropping tenant filters.

---

## 43. Measuring Performance per Repository Method

Important metrics:

- Number of SQL SELECT statements.
- JDBC round-trips.
- Rows returned/processed.
- Query execution plans.
- p50/p95/p99 latency per use case.
- DB CPU/IO and connection wait times.
- Java entity hydration/allocation.
- Memory and GC overhead.
- Count query cost.
- Data accuracy and access scope.

### 43.1. N+1 often hides inside mappers

The repository method emits 1 SQL statement, then the response mapper loops over `o.getCustomer()` and fires N selects. Measure **the entire use case**, not just the repository method.

### 43.2. Fewer SQL statements is not always better

A single fetch join across multiple to-many collections may process huge row counts. Compare end-to-end latency, memory, and resource consumption.

### 43.3. Test data must be representative

Listing 50 Orders all sharing the same Customer can hide N+1 via persistence context caching. Seed 50 distinct Customers, multiple Lines, and hot tenants.

### 43.4. Hibernate Statistics is not standard JPA

You can measure `SessionFactory.getStatistics()` or a JDBC proxy in Hibernate environments; other providers require equivalent instrumentation. Under parallel tests, factory-level counters can mix workloads.

---

## 44. Testing Repository Contracts: Beyond "The Query Runs"

A thorough test should assert:

1. Exact rows and fields.
2. No cross-tenant or unauthorized leakage.
3. Proper handling of soft-deleted records.
4. Correctness across combinations of optional filters.
5. Stable sorting and tie-breakers.
6. Accurate page sizes, totals, and `hasNext`.
7. No duplicate root rows from joins.
8. Contract behavior for null/empty inputs.
9. Accurate time boundaries, precision, and timezones.
10. SQL count does not grow linearly (N+1) with root count.
11. Accurate projection, enum, and `BigDecimal` mappings.
12. Proper transaction and concurrency semantics for write use cases.

### 44.1. Why flush/clear during setup?

The JPA L1 cache can mask mapping and fetch behavior. To verify reads hit the DB accurately, `flush` and `clear` after seeding fixtures before invoking the repository method.

### 44.2. DataJpaTest rollback

Spring `@DataJpaTest` normally rolls back transactions at the end of each test. This works well for mapping and read tests, yet does not prove commit durability or two-independent-transaction races. Use separate transactional boundaries when needed.

### 44.3. Testcontainers for the target DB

If production runs PostgreSQL, use PostgreSQL Testcontainers for dialect-sensitive SQL and constraint behavior. In-memory H2 does not reproduce all optimizer, collation, or isolation behaviors.

### 44.4. Test exact query semantics, not exact SQL aliases

ORM versions can change alias formats. Asserting behavior and SQL budgets/traces is more resilient than depending on raw SQL string formatting.

---

## 45. Example Repository Integration Test for a Scoped DTO Query

Fixture:

```text
Tenant A:
  Order #1 PAID, active, Customer A
  Order #2 SHIPPED, active, Customer B
  Order #3 PAID, deleted

Tenant B:
  Order #4 PAID, active, Customer C
```

Test:

```java
@Test
void listShowsOnlyActiveOrdersOfAuthorizedTenant() {
    // Insert fixtures into test DB, flush/clear.

    Page<OrderListRow> page =
        repository.searchOrderRows(
            "tenant-a",
            OrderStatus.PAID,
            PageRequest.of(
                0, 20, Sort.unsorted()
            )
        );

    assertEquals(1, page.getTotalElements());
    assertEquals(1, page.getContent().size());
    assertEquals(1L, page.getContent().get(0).id());
    assertEquals("Customer A",
                 page.getContent().get(0).customerName());
}
```

### 45.1. Do not test only one tenant

If fixtures contain only tenant A, a missing `tenantId` predicate still passes. Seed tenant B with matching statuses.

### 45.2. Include a deleted row with matching status

Seed a soft-deleted PAID Order to catch missing `deletedAt is null` predicates.

### 45.3. Page count and content must share filters

Assert both total metadata and content. Count queries can be wrong even when the item list is right.

### 45.4. Test tie-breaking on equal timestamps

Create two Orders with identical `createdAt` and assert `id desc` per contract.

---

## 46. Testing for N+1 When DTOs Evolve

Initial DTO:

```java
record OrderListRow(
    Long id, String customerName
) {}
```

Later, customer country is added:

```text
Order -> Customer -> Country
```

If the mapper accesses `o.getCustomer().getCountry().getName()`, secondary SELECTs per country may occur.

### 46.1. Regression dataset

- 50 Orders.
- 50 distinct Customers.
- 50 distinct Countries or minimal cache reuse.
- Fresh EntityManager / cold L1 when measuring.
- Assert field values and query budget.

### 46.2. Fix via query shape

Update the constructor projection to join to Country and select its name, or use an appropriate graph if entities are required.

### 46.3. Do not enable EAGER globally to fix one DTO

That affects all other methods. Query plans must follow each use case.

---

## 47. Matrix Testing for Search Filters

For `OrderSearchCriteria`, build test cases:

| Case | status | customer | date | Expected |
|---|---|---|---|---|
| F1 | null | null | null | All visible active orders |
| F2 | PAID | null | null | Only PAID |
| F3 | null | Customer A | null | Only owner A |
| F4 | PAID | Customer B | range | Intersection |
| F5 | null | null | empty range | Empty or validation error per contract |
| F6 | null | null | boundary timestamp | Correct half-open semantics |
| F7 | null | null | null | Tenant B rows excluded |
| F8 | null | null | null | Deleted rows excluded |

### 47.1. Include contradictory filters

`minAmount > maxAmount` must be rejected (or return empty per documented contract), never run an ambiguous query.

### 47.2. Test Unicode and search wildcards

`%`, `_`, accented characters, whitespace, upper/lower case. Ensure escaping, normalization, and collation match policy.

### 47.3. Test sort allowlist

Input `"DROP TABLE..."` must never enter the query. Reject as an unsupported sort instead of executing dynamic SQL.

### 47.4. Test huge page sizes

Input `size=1000000` must not cause the service to return a million entities. Validate or clamp according to API policy.

---

## 48. Repository Contracts Under Concurrency

A write service flow:

```text
Load Order#42 status=PAID version=7
Check can ship
Set status=SHIPPED
Flush/commit with optimistic version check
```

### 48.1. Repositories must return managed state

DTO-only queries are unsuitable when relying on dirty checking and versioning.

### 48.2. Test two independent transactions

Tx A and B both read version 7; A commits, then B's commit must conflict when updating the same version-controlled entity under the model.

### 48.3. Never share one EntityManager across two threads

EntityManager is not thread-safe. Concurrency tests must use separate contexts and connections.

### 48.4. Do not unconditionally retry entire business operations

If an operation triggers external side effects, retrying after an optimistic conflict can duplicate actions. Use idempotency/outbox/workflows appropriately.

### 48.5. Locking must be explicit in the method contract

`findForExclusiveUpdate` differs from `findForDisplay`. Callers must know an active transaction is required and understand lock duration.

---

## 49. Structuring a Readable Repository API

A suggested layout for a medium-sized system:

```java
public interface OrderCommandRepository {
    Optional<SalesOrder> findActiveForChange(
        String authorizedTenant, Long orderId
    );

    void saveNew(SalesOrder order);
}

public interface OrderListQueries {
    Page<OrderListRow> searchVisibleOrders(
        String authorizedTenant,
        OrderSearchCriteria criteria,
        Pageable page
    );
}

public interface OrderDetailQueries {
    Optional<OrderDetailResponse> findVisibleDetail(
        String authorizedTenant, Long orderId
    );
}

public interface OrderStatisticsQueries {
    long countVisibleByStatus(
        String authorizedTenant, OrderStatus status
    );

    RevenueSummary summarizePaidOrders(
        String authorizedTenant,
        Instant fromInclusive,
        Instant toExclusive
    );
}
```

### 49.1. These are contracts, not a mandate for 4 concrete classes

Implement via Spring Data fragments, adapters, or EntityManager based on application scale. Do not automatically create a class per method just because interfaces are separated above.

### 49.2. The word "visible" must have a definition

It may encompass tenant, soft delete, ownership, and authorization. Test behavior and document the policy clearly.

### 49.3. Write method saveNew needs clear semantics

Spring Data `save` performs persist/merge detection, especially with assigned IDs. If the service requires create-only semantics, the adapter must ensure it cannot accidentally overwrite an existing row.

### 49.4. Read contracts do not have to return JPA entities

DTOs decouple schema/domain models from API display shapes.

---

## 50. Query Approach Decision Table

| Question | Use case | Usually suitable choice |
|---|---|---|
| Lookup by key with tenant? | 0–1 entity | Derived query/JPQL + `Optional` |
| Check existence? | Boolean | `exists` query |
| Count by status? | Scalar | `COUNT` |
| List page with 5 fields? | Read-only list | DTO constructor/interface projection |
| Detail needing one to-one? | Managed entity | `JOIN FETCH`/`EntityGraph` |
| Detail with 2 collections? | Aggregate view | Split bounded queries/DTO |
| Search with 12 filters? | Flexible search | Criteria/Specification |
| Paginate root + children? | Nested list | Paginate IDs + fetch children |
| Infinite scroll over many rows? | Feed | Keyset/cursor |
| Large CSV export? | Batch reporting | Chunked DTO query |
| Client-chosen sort? | Search UI | Allowlisted sorting |
| Claim a job for processing? | Concurrent worker | Lock/claim query + transaction |
| Bulk status transition? | Database mass update | `@Modifying`/JPQL DML, explicit semantics |
| Top 3 Lines per Order? | Preview | Window function/native/read model |
| Total revenue? | Analytics | Aggregate DTO/query per currency |
| Count with child join? | Parent count | `EXISTS`/count distinct with proper semantics |

There is no single "best query method." The right one is **the query that fits the use case with a testable contract**.

---

## 51. Common Mistakes

### 51.1. Using findAll for paginated endpoints

Pulling all rows into Java and calling `subList` causes over-fetching and OOM risk.

### 51.2. Returning unbounded Lists from public repository methods

Without a max size, systems easily overload as data grows.

### 51.3. Returning Page when total is unneeded

Count queries can waste DB resources.

### 51.4. Using Optional on non-unique queries

A query returning multiple rows will throw an exception; enforce unique predicates and DB constraints.

### 51.5. Loading an entity when only a boolean is needed

Avoid unnecessary object hydration; use an `exists` query instead.

### 51.6. Counting by loading the entire collection

`order.getLines().size()` can lazy-load the entire collection; use an aggregate query if only a count is needed.

### 51.7. Writing overly long method names and assuming clarity

A derived method with 9 `And/Or` clauses does not replace documentation or grouped predicates.

### 51.8. Letting users pass JPQL/SQL fragments into repositories

Creates SQL injection risks and undermines authorization.

### 51.9. Querying by ID while forgetting tenant

Risks cross-tenant data leakage.

### 51.10. Filtering deleted rows in list but forgetting in count

Produces wrong page metadata and can leak counts of hidden data.

### 51.11. Sorting without a tie-breaker

Pages become unstable when timestamps match.

### 51.12. Unallowlisted dynamic sorting

Risks injection or exposing internal model fields; never trust raw input.

### 51.13. Uncontrolled to-many fetch joins inside Page queries

Can trigger in-memory pagination or wrong root cardinality.

### 51.14. Using JOIN FETCH for DTO projections

Misuses entity fetch joins; use standard joins selecting scalar fields.

### 51.15. Fetching every collection to "avoid N+1"

Can cause Cartesian explosions and OOMs.

### 51.16. Enabling global EAGER to fix one read endpoint

Causes over-fetching across other endpoints.

### 51.17. DTO mappers touching lazy relations in a loop

Still creates N+1 queries even though the API returns DTOs.

### 51.18. Paginating with ORDER BY on a mutable field without consistency rules

Rows can shift across pages during concurrent writes.

### 51.19. Using deep offsets on large tables without measuring

Can degrade badly even when page 1 is fast.

### 51.20. Unbounded IN lists

Can exceed bind parameter limits and yield poor query plans.

### 51.21. Assuming IN preserves ID order

SQL gives no ordering guarantee without `ORDER BY`; reorder in code.

### 51.22. LIKE searches without escaping `%`/`_`

User input becomes an unintended wildcard.

### 51.23. Summing amounts across currencies without grouping

Produces nonsensical business aggregates.

### 51.24. Calling exists then insert assuming no race

DB unique constraints remain mandatory.

### 51.25. Enabling pessimistic locks on every query

Increases contention and deadlock risk.

### 51.26. Treating bulk UPDATE like normal entity updates

Bypasses callbacks/versioning and leaves persistence context stale.

### 51.27. Putting HTTP status handling inside JPA repositories

Mixes application boundary concerns into the persistence layer.

### 51.28. Repositories calling external APIs inside transactions

Holds connections/locks longer and complicates rolling back external actions.

### 51.29. One "universal search" custom repository returning Object[]

Loses type safety and business semantics, and invites index/cast bugs.

### 51.30. Renaming entity properties without testing derived queries

Query parsers fail at bootstrap or runtime.

### 51.31. Failing to test multiple tenants and soft-deleted rows

Queries missing authorization filters can still pass on simplistic fixtures.

### 51.32. Asserting only SQL count without checking results

A query missing child rows still looks "efficient."

### 51.33. Forgetting timezones and day boundaries

Date filters drift across regions and timestamp precisions.

### 51.34. Catching exceptions and returning Optional.empty during DB outages

Masks infrastructure failures as missing resources.

### 51.35. Relying on H2 to prove production DB planners or locking

Behavior, collations, isolation, and SQL plans can differ drastically.

---

## 52. Step-by-Step Process for Designing Query Methods

### Step 1 — Describe the use case as a business question

"Staff views the 50 newest Orders tenant A is allowed to see" is far clearer than "need find orders."

### Step 2 — Identify security scope

Tenant, ownership, role, soft-delete, and data-retention visibility.

### Step 3 — List required fields and associations

Only 5 scalar fields? Nested Lines? Managed entity for mutation?

### Step 4 — Determine cardinality

0–1, bounded many, unbounded export, scalar aggregate, or grouped summary.

### Step 5 — Choose result shape

`Optional`, DTO `List`/`Page`/`Slice`, `Stream`, `Map`, aggregate DTO, or managed entity.

### Step 6 — Specify filters

Required vs optional, null semantics, date boundaries, text search normalization.

### Step 7 — Define ordering and paging

Sort keys, tie-breakers, page size caps, total count needs, cursor vs offset.

### Step 8 — Select query technique

Derived, JPQL `@Query`, Specification/Criteria, custom `EntityManager`, or native SQL based on complexity.

### Step 9 — Design the fetch plan

To-one joins, `EntityGraph`, DTO joins, two-step paging/explicit child queries; prevent N+1 and collection explosions.

### Step 10 — Specify transaction and consistency

Read-only snapshot expectations, managed updates, optimistic/pessimistic locks, bulk DML semantics.

### Step 11 — Review database support

Indexes, constraints, query plans, count cost, data distribution.

### Step 12 — Write tests

Fixtures with multiple tenants, statuses, NULLs, and equal timestamps; verify correctness, pagination, query count, and concurrency.

### Step 13 — Measure and tune

Measure against representative DB/schema/data; never optimize solely by statement count.

### Step 14 — Document the method contract

Callers should know input validation, outputs, ordering, missing-value semantics, authorization, and query cost assumptions.

---

## 53. Practice: Choosing Query Contracts for Eight Scenarios

### Scenario A — Admin page of 50 Orders

**Need:** ID, createdAt, status, Customer displayName, total; filter tenant/status; page + total.

**Recommendation:** `Page<OrderListRow> searchVisibleOrders(tenant, criteria, pageable)` using JPQL constructor projection, a dedicated `countQuery`, and stable sorting.

### Scenario B — Order detail with 8 Lines

**Need:** Order details, Lines, and Product names.

**Recommendation:** `Optional<OrderDetailResponse> findVisibleDetail(tenant, id)`; one query for Order+Customer and one for Lines+Products or a bounded `EntityGraph`. Do not force list queries to load Lines.

### Scenario C — Customer's open shopping cart

**Need:** 0 or 1 active Cart per owner and tenant.

**Recommendation:** `Optional<Cart> findActiveByOwnerAndTenant(owner, tenant)`; enforce an appropriate DB uniqueness policy.

### Scenario D — Pending orders badge count

**Need:** Count of NEW orders.

**Recommendation:** `long countVisibleByStatus(tenant, NEW)`, never loading `List<Order>` to call `size`.

### Scenario E — "Load more" History

**Need:** Next 30 Events, no total needed.

**Recommendation:** `Slice<OrderEventRow> findAfter(tenant, cursor, limit)`, cursor with stable tie-breaker.

### Scenario F — Exporting 200,000 rows

**Need:** Flat CSV rows, resumable on failure.

**Recommendation:** `List<OrderExportRow> readExportChunk(tenant, cutoff, cursor, chunkSize)`; DTO/keyset with the service managing checkpoints.

### Scenario G — Two workers processing PAID Orders concurrently

**Need:** No duplicate processing, clear transaction boundaries.

**Recommendation:** DB/dialect-appropriate repository claim/lock query or atomic state transition + idempotency, not just `findTop100ByStatus` followed by parallel service calls.

### Scenario H — Total revenue report

**Need:** Grouped by currency, date, and finalized status.

**Recommendation:** Aggregate DTO query or read model; do not load Orders and sum in the JVM.

---

## 54. Practice Exercises with Hints

### Exercise 1 — From findAll to use case

An orders table has 5 million rows. Why is `repository.findAll()` unsuitable for a list API?

**Hint:** No page/size bounds, over-fetching, and memory exhaustion.

### Exercise 2 — Method naming

Name a query for "one active Order by ID and authorized tenant."

**Hint:** `findByIdAndTenantIdAndDeletedAtIsNull`.

### Exercise 3 — Result type

An Order may not exist. What return type fits?

**Answer:** `Optional<SalesOrder>` or a result type representing absence per contract.

### Exercise 4 — Existence check

You only need to know if an active Order exists. Should you hydrate the entity?

**Hint:** Use `existsBy...`.

### Exercise 5 — Uniqueness

A method returns `Optional`, yet queries by non-unique `customer.displayName`.

**Hint:** Return `List` or add a unique predicate/constraint.

### Exercise 6 — Page vs Slice

The UI only has a "Load more" button and shows no total. What should you consider?

**Hint:** `Slice` or cursor to avoid counting.

### Exercise 7 — Stable sorting

Two Orders share the same `createdAt`.

**Hint:** Add `id desc` as a tie-breaker.

### Exercise 8 — Default ordering

No `ORDER BY` is specified. Are rows guaranteed to return in ascending ID order?

**Answer:** No.

### Exercise 9 — DTO

A list only needs `customerName`. Entity or DTO?

**Hint:** DTO projection joining to-one Customer.

### Exercise 10 — JOIN vs JOIN FETCH

In a JPQL constructor DTO query, do you need `join fetch o.customer`?

**Answer:** No, use a regular `join` to select scalar fields.

### Exercise 11 — EAGER

Is enabling EAGER on every Customer association a good fix for one list endpoint?

**Hint:** No, it causes over-fetching across other use cases.

### Exercise 12 — Dynamic search

15 optional filters with multiple ranges. Derived method name or Specification?

**Hint:** Specification/Criteria/custom query with explicit predicates.

### Exercise 13 — Required scope

Users can send `tenantId` in the request. Should the repository trust it directly?

**Answer:** No, pass the authorized scope from a trusted context.

### Exercise 14 — Soft delete

The main query includes `deletedAt is null`, while `countQuery` omits it.

**Hint:** Page totals are wrong and unauthorized counts leak.

### Exercise 15 — NULL criteria

What does `criteria.status() == null` mean?

**Hint:** Must be documented: typically means do not filter by status.

### Exercise 16 — Empty IN

Should `findByIds(List.of())` generate `IN ()`?

**Hint:** Return an empty result or handle explicitly per contract.

### Exercise 17 — SQL injection

A client sends `sort="createdAt; DROP TABLE ..."`.

**Hint:** Allowlist fields and use parameterized query APIs.

### Exercise 18 — LIKE wildcards

A user searches for literal `100%`, yet the query uses `LIKE '%100%%'`.

**Hint:** Escape `%`/`_` and bind the pattern.

### Exercise 19 — Unicode casefolding

Does `lower()` always behave identically in Java and the DB?

**Answer:** No; collations, locales, and Unicode rules differ.

### Exercise 20 — Date ranges

Searching "from Nov 01 through end of Nov 07" should use what interval?

**Hint:** `[start-of-Nov-01, start-of-Nov-08)` in the business timezone.

### Exercise 21 — Deep OFFSET

Page 1 is fast; page 100,000 is slow.

**Hint:** Evaluate keyset/cursor pagination + indexing.

### Exercise 22 — Cursor security

Does a cursor containing an Order ID from another tenant grant access?

**Answer:** No; queries must still scope by authorized tenant.

### Exercise 23 — Collection fetch pagination

What happens with `Page<Order>` combined with fetch-joining Lines?

**Hint:** Root row multiplication, in-memory pagination or exceptions.

### Exercise 24 — Two-step IDs

What does the first step of two-step pagination fetch?

**Answer:** Root IDs matching filter/sort/page.

### Exercise 25 — IN ordering

Does `where id in :ids` preserve the order of input IDs?

**Answer:** No, reorder in application code.

### Exercise 26 — Nested Lines

Each Order previews 3 Lines. Does `setMaxResults(3)` on `WHERE order_id IN (:ids)` work per Order?

**Answer:** No; that returns the top 3 across the entire result set.

### Exercise 27 — Aggregates

You want total revenue per currency. Should you sum all amounts directly?

**Hint:** Group by currency or apply a conversion policy.

### Exercise 28 — COUNT with joins

An Order has 5 Lines; how many times can `count(o)` count it after joining Lines?

**Hint:** Potentially 5 times for that Order; consider count distinct or `EXISTS`.

### Exercise 29 — Exists race

Two transactions both observe `exists=false` and insert. Are duplicates prevented?

**Answer:** No; a DB UNIQUE constraint is required.

### Exercise 30 — Write workflows

Shipping an Order needs dirty checking. Does a DTO projection fit?

**Hint:** Load a managed entity inside a transaction.

### Exercise 31 — @Version

How should a stale Order update be detected?

**Hint:** Optimistic locking/version check at flush/commit.

### Exercise 32 — @Lock

Should `PESSIMISTIC_WRITE` be applied to all GET endpoints?

**Answer:** No; causes contention and lock overhead.

### Exercise 33 — Bulk updates

Does a JPQL bulk UPDATE call `order.markShipped()` or entity callbacks for every row?

**Answer:** No.

### Exercise 34 — Stale persistence context

A bulk UPDATE completed, yet a managed Order still holds the old status.

**Hint:** Flush/clear/reload per workflow.

### Exercise 35 — Transactions

Does `@Transactional(readOnly=true)` automatically prevent N+1?

**Answer:** No.

### Exercise 36 — Error handling

The DB is unavailable, yet the adapter returns `Optional.empty`.

**Hint:** Wrong; connection errors are not "not found."

### Exercise 37 — N+1 regression

50 Orders with 50 distinct Customers, mapper calls `getCustomer()`.

**Hint:** Count SQL statements across the entire use case; try projections or joins.

### Exercise 38 — Query indexes

A query filters tenant + status + active and sorts by `createdAt desc, id desc`. Which index should you consider?

**Hint:** Composite/partial index matching predicates and sort order, verified with EXPLAIN.

### Exercise 39 — Testing tenant leakage

A fixture contains only one tenant; will a missing tenant filter be caught?

**Hint:** Unlikely; seed tenant B with matching status/ID patterns.

### Exercise 40 — Testing boundaries

Two Orders exist at exact timestamp `createdToExclusive`. Are they selected?

**Answer:** No, under `createdAt < toExclusive`.

### Exercise 41 — Query result order

Does `getResultList()` guarantee insertion order when `ORDER BY` is omitted?

**Answer:** Not guaranteed.

### Exercise 42 — Client sorting

The UI asks to sort by `collection.productName`. What is the issue?

**Hint:** One Order has many Lines; define an aggregate sort key first.

### Exercise 43 — Large exports

Why not use `List<SalesOrder> findAll` to export 500,000 rows?

**Hint:** Memory, persistence context bloat, N+1, long-lived transaction.

### Exercise 44 — GraphQL resolvers

N resolvers call `repository.findById(Customer)`. How to eliminate N+1?

**Hint:** Batch-by-IDs / DataLoader scoped to tenant and request.

### Exercise 45 — Custom repositories

When is a custom `EntityManager` implementation needed?

**Hint:** Dynamic projections, keyset paging, complex SQL/window functions, multi-step queries.

### Exercise 46 — Method contracts

What must `findReadyToShip` document?

**Hint:** Status rules, tenant, deleted visibility, sort, max rows, lock/transaction expectations.

### Exercise 47 — Soft-delete security

`findByIdAndTenantId` does not filter deleted rows; who may call it?

**Hint:** Only privileged/recovery use cases under explicit authorization.

### Exercise 48 — Query plans

One query runs 1 SELECT returning 100,000 duplicated joined rows; another runs 3 SELECTs returning 2,000 rows. What metrics guide the choice?

**Hint:** End-to-end latency, bytes transferred, memory, correctness, DB CPU.

### Exercise 49 — Query contract tests

A `Page` query returns the right content but wrong `totalElements`. What should you inspect?

**Hint:** Mismatched filters in `countQuery`, joins, or missing count distinct.

### Exercise 50 — Synthesis

Design repository APIs for listing, viewing details, updating, counting, and exporting Orders.

**Hint:** Define 5 distinct query contracts differing in DTO/entity choice, cardinality, sorting, transactions/locks, pagination, and authorization; never force all of them into a single `findAll`.

---

## 55. Pre-Merge Review Checklist for Repository Methods

- [ ] Method name clearly expresses business intent or data shape.
- [ ] Consumer/use case is identified.
- [ ] Required scope (tenant/owner/permission) is always enforced.
- [ ] Soft-delete/archived visibility is defined.
- [ ] Return type reflects cardinality: `Optional`/`List`/`Page`/`Slice`/scalar.
- [ ] Query enforces appropriate row/page size bounds.
- [ ] Result shape includes only required fields.
- [ ] Entities are never returned directly to the API without a DTO boundary.
- [ ] For managed updates, the query returns entities in an active write transaction context.
- [ ] Optional filter, null, and empty-list semantics are documented.
- [ ] Date ranges specify exact timezones and half-open boundaries.
- [ ] Search user input is properly bound and escaped.
- [ ] Dynamic sort fields use an allowlist.
- [ ] Stable `ORDER BY` with tie-breaker is present for pagination.
- [ ] `Page` queries provide a `countQuery` with matching filters.
- [ ] Uncontrolled collection fetch joins with pagination are avoided.
- [ ] Mappers do not trigger lazy-loading N+1 queries.
- [ ] Fetch plans match the use case without global EAGER mappings.
- [ ] Child-based parent filtering uses `EXISTS`/aggregates where appropriate.
- [ ] `IN` queries are bounded and restore order when required.
- [ ] `COUNT`/`SUM` aggregates handle duplicates, currencies, and nulls properly.
- [ ] `EXISTS` is not used as a replacement for database uniqueness constraints.
- [ ] Locking/optimistic versioning is considered for write use cases.
- [ ] Bulk DML is not confused with managed-entity updates.
- [ ] Transaction boundaries and isolation expectations are clear.
- [ ] Missing data is distinguished from DB failures.
- [ ] Exceptions and logs do not leak SQL bind values or user payloads.
- [ ] DB indexes and constraints align with query predicates.
- [ ] Tests cover multiple tenants and soft-deleted records.
- [ ] Tests verify timestamp ties, boundaries, and pagination order.
- [ ] Tests assert both query output and count metadata.
- [ ] Tests measure query count/N+1 on realistic datasets.
- [ ] Concurrency tests exist when methods serve state transitions.
- [ ] Queries are tested on target provider/DB when using dialect-specific behavior.
- [ ] Method contract is documented for future maintainers.

## 56. Quick Reference Table

| If the requirement is... | Consider... |
|---|---|
| "Find a single Order" | `Optional` + unique predicate + tenant |
| "Find a deleted Order" | Explicit privileged query |
| "Paginated list with total" | `Page` DTO + `countQuery` |
| "Load more" | `Slice` / cursor |
| "Top 20 newest" | Bounded `List` + stable `ORDER BY` |
| "Search with many filters" | Specification/Criteria + typed criteria object |
| "Just check yes/no" | `exists` query |
| "Just count" | `COUNT` query |
| "Summarize revenue" | Aggregate DTO / grouped by currency |
| "Need Customer.name in list" | DTO JOIN projection |
| "Update Order status" | Managed entity + transaction/version |
| "Page Orders with Lines" | Paginate IDs then fetch children |
| "Single Order detail with a few Lines" | Bounded fetch plan / explicit queries |
| "Two to-many collections" | Split queries, avoid Cartesian explosion |
| "Dynamic sort" | Allowlist + tie-breaker |
| "Sort by collection field" | Aggregate business sort key |
| "Date from/to" | Half-open interval + business timezone |
| "Text search LIKE" | Bind + escape + normalize + index plan |
| "Empty IN list" | Handle explicitly per contract |
| "Very large IN list" | Chunk / alternative DB join strategy |
| "Claim a job for processing" | Lock/claim + transaction/idempotency |
| "Bulk update many rows" | JPQL DML + persistence-context policy |
| "Large export" | Chunked DTO / keyset / stream |
| "GraphQL N+1" | Batch-by-IDs / DataLoader |
| "Slow query" | SQL count / plan / latency / data distribution |
| "Repository interface too long" | Split read/write/analytics per use case |
| "Query tests pass on H2" | Verify against target dialect/constraints |
| "Wrong Page total" | Check `countQuery` filters/joins |
| "User sees another tenant's Order" | Mandatory scope + security tests |

## 57. Summary

1. **Good repository methods start from use cases**, not from a prebuilt list of CRUD APIs.
2. **Contracts must clarify return data, cardinality, authorization scope, filters, sorting, paging, and consistency**.
3. **Derived queries** fit simple lookups; **`@Query`** excels at projections/joins/aggregates; **Criteria/Specifications** fit dynamic predicates; **custom repositories** serve complex query plans.
4. **`Optional`, `Page`, `Slice`, `List`, `Stream`, and scalar results** are not arbitrarily interchangeable; each carries distinct cost, lifecycle, and semantics.
5. **DTO projections** suit read-only lists; **managed entities** are needed when domain writes rely on dirty checking and optimistic locking.
6. **Tenancy, soft-delete, and authorization must apply consistently** across lists, details, counts, exists checks, exports, and related lookups.
7. **Pagination needs stable sorting/tie-breakers**; count queries must match filter semantics; to-many fetch joins are not safe by default with `Page`.
8. **Search inputs need explicit semantics**: optional filters, nulls, dates, Unicode, LIKE wildcards, sort allowlists, and size limits.
9. **N+1 and over-fetching are solved per method** using DTOs, fetch plans, batching, or bounded multi-query reads.
10. **Aggregates and `EXISTS` belong in the database**, rather than loading thousands of entities to compute counts or check simple conditions.
11. **Bulk DML, locking, and concurrency** require dedicated contracts, separate from read methods.
12. **Repositories do not replace application services**, which coordinate transactions, business rules, authorization, and external side effects.
13. **Tests must verify data correctness and security**, alongside SQL statement counts, page metadata, DB constraints, ordering, and concurrency behavior.
14. **Bounding queries and controlling data sources protect system stability**, not just performance.
15. **Strong Repository design allows swapping SQL or providers without altering business intent**, provided adapters uphold the contract and tests.

**Conclusion:** Instead of funneling every operation into `findAll()` or writing repository methods strictly around column names, start by asking what each user and workflow needs: *which records, under what authorization scope, in what shape, with how much data, and in what order?* From there, choose the right derived query, JPQL, Criteria, projection, paging, and transaction design. Small, expressive, use-case-tested contracts keep repositories maintainable while preventing N+1 queries, pagination bugs, security leaks, and unintended data mutations.
