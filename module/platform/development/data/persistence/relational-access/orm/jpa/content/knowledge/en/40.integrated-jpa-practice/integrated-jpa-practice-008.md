# Returning Paginated DTOs Without Over-Fetching the Entity Graph

An order listing API typically only needs to display the **order number, customer, status, creation timestamp, and total amount**. However, if you fetch a list of `PurchaseOrder` entities and let the JSON serializer or a mapping loop access `order.getCustomer()`, `order.getLines()`, and `line.getProduct()`, the application easily triggers **N+1 queries**, hydrates thousands of unnecessary objects, and breaks pagination when `JOIN FETCH` is applied to a collection.

The goal of this hands-on practice is to build an endpoint that **returns truly database-paginated DTOs** without dragging in the entire entity graph:

```http
GET /api/orders?status=SUBMITTED&page=0&size=20
Authorization: Bearer <token>
```

Illustrative response:

```json
{
  "items": [
    {
      "id": 801,
      "orderNumber": "SO-2026-0801",
      "customerName": "Minh An Company",
      "status": "SUBMITTED",
      "createdAt": "2026-11-10T08:30:00Z",
      "totalAmount": 1250000.00
    },
    {
      "id": 799,
      "orderNumber": "SO-2026-0799",
      "customerName": "Hoa Binh Store",
      "status": "SUBMITTED",
      "createdAt": "2026-11-09T14:10:00Z",
      "totalAmount": 850000.00
    }
  ],
  "page": 0,
  "size": 20,
  "totalElements": 137,
  "totalPages": 7,
  "hasNext": true
}
```

These are sample values; counts and amounts do not come from an actual database.

We will progress from a flawed implementation to JPQL constructor projections, Spring Data JPA `Page`/`Slice`, handling to-many associations via two-step queries, data aggregation, cursor pagination, SQL count testing, and security constraints.

> **Core Principle:** For list read endpoints, **select the exact columns, exact row count, and exact relationships the UI needs**, instead of loading managed entities and trimming data in Java. Pagination must operate on **root rows** before expanding collections.

This guide belongs to the **Integrated Practice** chapter of the **Data Persistence Relational Access ORM JPA** module. Examples use Jakarta Persistence, JPQL, Java records, Spring Data JPA, and PostgreSQL for integration tests; provider-specific parts such as Hibernate configuration are explicitly noted.

---

## 1. Problem Statement and Completion Criteria

Suppose a sales system has three kinds of data:

```text
Customer
  id, tenantId, name, email, phone, address, ...
      |
      | 1
      v
PurchaseOrder
  id, tenantId, orderNumber,
  status, createdAt, totalAmount, version, ...
      |
      | 1
      v
OrderLine (*)
  id, orderId, productId, quantity,
  unitPrice, discount, ...
      |
      v
Product
  id, sku, name, description, images, ...
```

Each order belongs to one customer and may have many order lines. A customer may have very many orders. A product may carry extensive descriptions, images, and attributes.

The **listing screen** needs only:

| DTO Field | Data Source | Load Full Entity? |
| --- | --- | --- |
| `id` | `PurchaseOrder.id` | No |
| `orderNumber` | `PurchaseOrder.orderNumber` | No |
| `customerName` | `Customer.name` | No |
| `status` | `PurchaseOrder.status` | No |
| `createdAt` | `PurchaseOrder.createdAt` | No |
| `totalAmount` | `PurchaseOrder.totalAmount` | No |
| `totalElements` | `COUNT` query | No |

There is no need to load `Customer.email`, `Customer.address`, `OrderLine`, or `Product` for the basic list.

### 1.1. Technical Criteria

1. The database limits to at most `size` root orders per page.
2. Queries do not trigger N+1 selects as page size grows.
3. Return DTOs with a stable field set; never serialize entities or proxies.
4. Filter data by the authenticated tenant.
5. Deterministic sorting rather than relying solely on a column that can tie.
6. `totalElements` and page content apply identical filtering conditions.
7. Never place a collection fetch join directly on a pageable query.
8. Pagination does not rely on keeping `EntityManager` open until JSON serialization.
9. Handle empty pages cleanly and avoid invalid `IN ()` queries.
10. Include tests verifying correctness and ensuring SQL count does not grow linearly with item count.

### 1.2. Distinguish Two Requirements

**Simple list**: total amount is already stored in `PurchaseOrder.totalAmount`, so only a DTO query and a COUNT query are needed.

**List needing aggregated line metrics**: e.g., line count or total item quantity; add an aggregate query scoped strictly to **the order IDs on that page**, rather than fetching every line of every order before paging.

We will solve both cases.

## 2. Illustrative Entity Mappings

The following classes show the parts relevant to this lab. Production code also requires appropriate constructors, domain methods, validation, and migrations.

### 2.1. Customer

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "name", nullable = false)
    private String name;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

### 2.2. PurchaseOrder

```java
package com.example.shop.domain;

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
    private String tenantId;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(
        name = "total_amount",
        nullable = false,
        precision = 18,
        scale = 2
    )
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY
    )
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private Long version;

    protected PurchaseOrder() {}

    // Domain constructors and methods belong here.
}
```

### 2.3. OrderLine

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 18,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected OrderLine() {}
}
```

`OrderStatus` is a domain enum, for example:

```java
public enum OrderStatus {
    DRAFT,
    SUBMITTED,
    APPROVED,
    CANCELLED
}
```

### 2.4. Why Should Associations Default to LAZY?

`@ManyToOne` defaults to EAGER per the JPA spec; we explicitly specify `fetch = FetchType.LAZY` so eager fetching is not imposed on every use case. `@OneToMany` defaults to LAZY, and we state it explicitly as well to make intent clear.

**Note:** LAZY does not guarantee that a provider only creates a proxy or avoids every secondary SQL statement. Queries, bytecode enhancement, provider behavior, and entity access still determine the actual SQL executed. LAZY is a way to avoid loading a huge graph by default—not a cure-all for N+1 queries.

### 2.5. Why Not Make All Associations EAGER?

When an entity is shared across list views, detail screens, reporting jobs, and write transactions, global EAGER fetching pulls unnecessary data everywhere or causes the provider to issue secondary selects.

**Fetch plans should follow the use case**, not the desire to silence a lazy-loading exception in the API layer.

## 3. Designing DTOs as the API Contract

We use a Java record:

```java
package com.example.shop.api;

import com.example.shop.domain.OrderStatus;
import java.math.BigDecimal;
import java.time.Instant;

public record OrderListItem(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    Instant createdAt,
    BigDecimal totalAmount
) {}
```

### 3.1. Why Shouldn't a DTO Contain Entities?

Wrong:

```java
public record OrderListItem(
    Long id,
    Customer customer,
    List<OrderLine> lines
) {}
```

Even though the class is named a DTO, it still drags in JPA managed entities, lazy proxies, and serialization side effects.

Instead, select intentional scalar fields or value objects.

### 3.2. Can Nested DTOs Be Used?

Yes—for instance, `CustomerSnippet(Long id, String name)`. But when the screen only displays the customer's name, a flat scalar field is usually simpler.

### 3.3. Entities Differ from DTOs in Lifecycle

Managed entities carry persistence identity, dirty checking, lazy loading, cascading, and versioning. DTOs simply carry data for a specific use case. A DTO returned by a constructor projection is **not a managed PurchaseOrder or Customer**.

This reduces object materialization cost and eliminates the risk of a serializer accidentally triggering LAZY loading.

### 3.4. Where Should the Total Amount Come From?

In the main example, `totalAmount` is persisted on the Order and maintained consistently by domain workflows. This is an **intentional denormalized value**. If business rules require dynamically computing totals from the latest OrderLines, use an aggregate query or another consistency strategy—never blindly trust a stale cached total.

## 4. Anti-Pattern: Loading Entities and Mapping in Java

A naive initial implementation:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class
)
.setParameter("tenantId", trustedTenantId)
.setFirstResult(page * size)
.setMaxResults(size)
.getResultList();

List<OrderListItem> result = orders.stream()
    .map(o -> new OrderListItem(
        o.getId(),
        o.getOrderNumber(),
        o.getCustomer().getName(),
        o.getStatus(),
        o.getCreatedAt(),
        o.getTotalAmount()
    ))
    .toList();
```

This requires entity getters and an active transaction/context to resolve LAZY associations.

### 4.1. Why Does N+1 Happen?

Suppose there are 20 orders belonging to 20 distinct customers and L1/L2 caches are cold.

```text
1 SELECT purchase_orders (20 orders)
    +
20 SELECT customers WHERE id = ?
    =
21 SELECTs (illustrative)
```

This is a common outcome, not a fixed SQL count across every provider. If several Orders share a Customer, or the cache already holds Customers, fewer SELECTs occur. Still, the pattern scales badly as distinct target entities increase.

### 4.2. What If the Mapper Also Accesses Lines?

```java
o.getLines().size()
```

This can trigger additional collection SELECTs. If the loop also reads `line.getProduct()`, SQL counts climb even further.

### 4.3. The Open Session in View Trap

If Spring Boot keeps the persistence context open until the serialization layer, returning entities directly may appear to "work" because the serializer initializes associations after the service exits. That is not a performance solution; SQL becomes unpredictable and tightly coupled to JSON serialization structure.

### 4.4. The `@Transactional(readOnly=true)` Trap

A read-only transaction does not turn an entity query into a projection. It may adjust certain transaction/ORM hints depending on framework/provider, but it never drops unused columns or associations on its own.

### 4.5. The Slicing-in-Java Trap

Wrong:

```java
List<PurchaseOrder> all = repository.findAll();

List<PurchaseOrder> pageItems =
    all.subList(from, to);
```

The database still sends every row and the provider hydrates huge numbers of managed entities before Java slices the list.

## 5. Primary Approach: JPQL Constructor Projection

JPQL supports `SELECT NEW` to instantiate DTOs directly from query expressions.

```java
List<OrderListItem> rows = em.createQuery(
    """
    SELECT new com.example.shop.api.OrderListItem(
        o.id,
        o.orderNumber,
        c.name,
        o.status,
        o.createdAt,
        o.totalAmount
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.tenantId = :tenantId
      AND o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    OrderListItem.class
)
.setParameter("tenantId", trustedTenantId)
.setParameter("status", OrderStatus.SUBMITTED)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

### 5.1. What Gets Fetched?

Only the expressions inside the constructor projection: six logical columns used to instantiate the DTO.

In most cases, the provider does not need to hydrate `PurchaseOrder`, `Customer`, or `OrderLine` into managed entities merely to populate scalar DTOs.

### 5.2. Why Use JOIN Instead of JOIN FETCH?

`JOIN o.customer c` lets the query read `c.name` as a scalar inside the projection.

`JOIN FETCH` is meant to populate an association on a **selected owner entity** inside the persistence context; when returning only a DTO, fetching the full Customer entity is unnecessary.

### 5.3. Class Name Must Be Fully Qualified

JPQL constructor expressions require the fully qualified class name:

```jpql
new com.example.shop.api.OrderListItem(...)
```

The constructor (for a record, its canonical constructor) must match the argument count, order, and types.

### 5.4. SQL Count

For a basic listing, the query above typically compiles into a single SELECT with a JOIN and pagination. While execution plans vary across DBMSs, the design leaves zero code paths for lazy-loading Customer after the DTOs are returned.

### 5.5. A Very Common Mistake

Do not write:

```java
SELECT o, c.name
FROM PurchaseOrder o
JOIN o.customer c
```

and claim it "avoids loading entities", because `o` in the select list is still an entity result. If you only need ID and number, select `o.id` and `o.orderNumber`.

## 6. Pagination Must Have a Deterministic Order

A paginated query without `ORDER BY` generally provides no stable page boundaries.

### 6.1. Sorting Only by createdAt Is Not Enough

Two orders can be created within the same millisecond:

```text
Order#801 createdAt=2026-11-10T08:30:00Z
Order#802 createdAt=2026-11-10T08:30:00Z
```

If the query only specifies:

```jpql
ORDER BY o.createdAt DESC
```

the ordering among rows sharing the same timestamp is indeterminate.

### 6.2. Add a Unique Tie-Breaker

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

`id` deterministically orders Orders sharing the same `createdAt`.

### 6.3. Deterministic Ordering Does Not Prevent Concurrent Data Drift

A new row INSERTed before the client requests page 2 can shift older rows across page boundaries. A tie-breaker guarantees deterministic ordering within a fixed dataset, **not snapshot isolation across multiple HTTP requests**.

### 6.4. Sorting Must Fit Indexes and Use Cases

Default ordering is commonly `createdAt DESC, id DESC`; if business rules require other sort keys, the repository must define explicit strategies and matching indexes—never splice raw client sort strings into the query.

## 7. Count Query: Mandatory When Returning a Page with Totals

A complete `Page` typically needs `totalElements`, `totalPages`, and `hasNext`.

Count query:

```java
Long total = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
      AND o.status = :status
    """,
    Long.class
)
.setParameter("tenantId", trustedTenantId)
.setParameter("status", OrderStatus.SUBMITTED)
.getSingleResult();
```

### 7.1. Never Use FETCH JOIN in a Count Query

Semantically invalid:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN FETCH o.customer
```

Fetch join populates associations on selected owner entities, not row counts. Providers may reject the query or misbehave.

### 7.2. Count Must Apply the Exact Same Predicates

If the content query filters by:

```jpql
WHERE o.tenantId = :tenantId
  AND o.status = :status
```

while count filters only by `status`, the response can leak total orders across other tenants and return wrong pagination metadata.

### 7.3. COUNT Differs from Row Count After a To-Many JOIN

Example:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.product.id = :productId
```

If an Order has multiple matching lines, `COUNT(o)` may count that Order multiple times. When the goal is distinct matching Orders, consider `COUNT(DISTINCT o.id)` or `EXISTS` according to semantics and JPQL provider support.

### 7.4. COUNT Can Be Expensive

On huge tables with selective filters, COUNT can dominate query latency. If the UI only needs a "Next Page" button, return a **Slice** instead of a Page and skip the COUNT query.

### 7.5. COUNT and Content Might Not Share One Snapshot

Under isolation levels like `READ COMMITTED`, two SELECTs inside the same transaction can observe different committed states if concurrent writers modify rows. If business rules require strict snapshot consistency, design transaction isolation or cursor snapshot policies accordingly.

## 8. Plain JPA Repository Implementation: DTO and Count

A complete page response independent of Spring Data:

```java
package com.example.shop.api;

import java.util.List;

public record OrderPageResponse(
    List<OrderListItem> items,
    int page,
    int size,
    long totalElements,
    long totalPages,
    boolean hasNext
) {
    public OrderPageResponse {
        items = List.copyOf(items);
    }
}
```

Repository:

```java
package com.example.shop.persistence;

import com.example.shop.api.OrderListItem;
import com.example.shop.api.OrderPageResponse;
import com.example.shop.domain.OrderStatus;
import jakarta.persistence.EntityManager;

import java.util.List;

public class OrderListQuery {

    private final EntityManager em;

    public OrderListQuery(EntityManager em) {
        this.em = em;
    }

    public OrderPageResponse findPage(
            String trustedTenantId,
            OrderStatus status,
            int page,
            int size) {

        if (trustedTenantId == null ||
            trustedTenantId.isBlank()) {
            throw new IllegalArgumentException(
                "Trusted tenant is required"
            );
        }

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "Invalid page or size"
            );
        }

        long offset = (long) page * size;
        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Page offset is too large"
            );
        }

        // Query structure is built from trusted code,
        // not from untrusted input.
        String statusPredicate =
            status == null ? "" : " AND o.status = :status";

        String contentJpql = """
            SELECT new com.example.shop.api.OrderListItem(
                o.id,
                o.orderNumber,
                c.name,
                o.status,
                o.createdAt,
                o.totalAmount
            )
            FROM PurchaseOrder o
            JOIN o.customer c
            WHERE o.tenantId = :tenantId
            """
            + statusPredicate
            + " ORDER BY o.createdAt DESC, o.id DESC";

        var contentQuery = em.createQuery(
            contentJpql,
            OrderListItem.class
        );

        contentQuery.setParameter(
            "tenantId",
            trustedTenantId
        );

        if (status != null) {
            contentQuery.setParameter("status", status);
        }

        List<OrderListItem> items = contentQuery
            .setFirstResult((int) offset)
            .setMaxResults(size)
            .getResultList();

        String countJpql = """
            SELECT COUNT(o)
            FROM PurchaseOrder o
            WHERE o.tenantId = :tenantId
            """
            + statusPredicate;

        var countQuery = em.createQuery(
            countJpql,
            Long.class
        );
        countQuery.setParameter(
            "tenantId",
            trustedTenantId
        );

        if (status != null) {
            countQuery.setParameter("status", status);
        }

        long total = countQuery.getSingleResult();

        long totalPages = total == 0
            ? 0
            : 1 + (total - 1) / size;

        boolean hasNext =
            offset + items.size() < total;

        return new OrderPageResponse(
            items,
            page,
            size,
            total,
            totalPages,
            hasNext
        );
    }
}
```

### 8.1. Design Choices in This Code

- `tenantId` comes from a trusted source.
- `page` and `size` are bounded.
- Offset is computed in `long` first before casting to `int` for JPA `setFirstResult`.
- The query string concatenates only a code-controlled fixed predicate; raw request input is never concatenated.
- Constructor projection returns no entities.
- Page ordering includes the `id` tie-breaker.
- Count applies the identical status predicate.
- Total pages is computed with integer arithmetic without floating-point conversion.
- The DTO list is defensively copied immutably at the response boundary.

### 8.2. Why Not Compute Total from `items.size()`?

`items.size()` is only the number of records on the **current page**, not the total rows matching the filter.

### 8.3. Why Not Pass Raw Request Sort Strings Straight into JPQL?

Client sort strings are untrusted input; allowlist property names and directions. Bound parameters cannot substitute for column identifiers in ORDER BY.

### 8.4. When Page Exceeds the End of the List

The content query returns `[]`, while count still reports `totalElements`. Returning an empty page (or a contract-defined status) is valid behavior.

### 8.5. When COUNT Is Very Large

`COUNT` returns `Long` in JPA. In our API contract, we use `long` rather than `int` to avoid overflow on large datasets.

## 9. Placing Transactions and Authorization in the Right Layer

A service class:

```java
@Service
public class ListOrdersService {

    private final OrderListRepository repository;
    private final CurrentActor currentActor;

    public ListOrdersService(
            OrderListRepository repository,
            CurrentActor currentActor) {
        this.repository = repository;
        this.currentActor = currentActor;
    }

    @Transactional(readOnly = true)
    public OrderPageResponse list(
            OrderStatus status,
            int page,
            int size) {

        Actor actor = currentActor.requireAuthenticated();
        String tenantId = actor.trustedTenantId();

        return repository.findPage(
            tenantId, status, page, size
        );
    }
}
```

`OrderListRepository` and `CurrentActor` are illustrative interfaces/ports; the adapter delegates to `OrderListQuery` from the previous section.

### 9.1. Where Does Tenant ID Come From?

Never write:

```java
repository.findPage(request.tenantId(), ...);
```

if clients can manipulate tenant arbitrarily. Tenant must be resolved from verified authentication/session/membership per security policy.

### 9.2. Tenant Filters Do Not Replace Fine-Grained Authorization

A user in tenant A is not necessarily authorized to view every Order in tenant A. If permissions depend on owner, team, or department, add those scope predicates to the query as well.

### 9.3. `readOnly` Does Not Imply a Single Frozen Snapshot

Spring's `@Transactional(readOnly = true)` is typically a hint to the transaction manager and persistence provider. It does not guarantee identical snapshots across COUNT and content queries under all database isolation levels.

### 9.4. Why Never Return Entities Through the Controller?

Because DTOs are materialized inside the transaction without LAZY proxies, serializing them outside the transaction triggers neither extra SQL nor `LazyInitializationException`.

## 10. Spring Data JPA: Returning `Page<DTO>` from a Repository

When using Spring Data JPA, you can declare:

```java
package com.example.shop.persistence;

import com.example.shop.api.OrderListItem;
import com.example.shop.domain.OrderStatus;
import com.example.shop.domain.PurchaseOrder;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            SELECT new com.example.shop.api.OrderListItem(
                o.id,
                o.orderNumber,
                c.name,
                o.status,
                o.createdAt,
                o.totalAmount
            )
            FROM PurchaseOrder o
            JOIN o.customer c
            WHERE o.tenantId = :tenantId
              AND o.status = :status
            """,
        countQuery = """
            SELECT COUNT(o)
            FROM PurchaseOrder o
            WHERE o.tenantId = :tenantId
              AND o.status = :status
            """
    )
    Page<OrderListItem> findSummaries(
        @Param("tenantId") String trustedTenantId,
        @Param("status") OrderStatus status,
        Pageable pageable
    );
}
```

### 10.1. Role of Pageable

`Pageable` carries page number, page size, and sort specification. Spring Data applies pagination and sorting to the query according to the active version's mechanism.

### 10.2. Using PageRequest with Deterministic Sort

```java
Pageable pageable = PageRequest.of(
    page,
    size,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<OrderListItem> result =
    repository.findSummaries(
        trustedTenantId,
        OrderStatus.SUBMITTED,
        pageable
    );
```

Property names in `Sort` must be supported entity/query attributes. With more complex projections or joins, inspect the generated SQL and ORDER BY expressions under your target Spring Data JPA version.

### 10.3. Why Declare an Explicit countQuery?

Because you should never assume the count query for a projection with JOINs, DISTINCT, or complex GROUP BY clauses can always be auto-derived accurately. An explicit count query states semantics clearly and keeps fetch joins out of the count path.

### 10.4. Does Page Always Run Exactly Two SQL Queries?

No. Spring Data can skip the count query in certain cases (for example, when total can be inferred from a partially filled page). Actual SQL counts also depend on the provider, transaction/cache state, and surrounding code. Avoid brittle tests hard-coding "always 2 SQL queries" when the framework intentionally optimizes counts.

### 10.5. Avoid Returning `Page` Directly in Public APIs Requiring Stable Contracts

JSON serialization of `PageImpl` can vary across Spring Data versions and configuration. For public APIs needing stable contracts, map `Page<OrderListItem>` into a dedicated response DTO:

```java
OrderPageResponse response = new OrderPageResponse(
    result.getContent(),
    result.getNumber(),
    result.getSize(),
    result.getTotalElements(),
    result.getTotalPages(),
    result.hasNext()
);
```

`Page.getTotalPages()` returns `int`; when populating a custom response with `long totalPages`, Java widens `int` to `long`. For datasets exceeding framework integer bounds, define the API contract accordingly.

## 11. Never Let Client-Supplied Sort Strings Become Arbitrary JPQL

An HTTP request might pass:

```http
GET /api/orders?sort=customerName,desc
```

Never take an unchecked string and concatenate it directly:

```java
String jpql =
    "SELECT ... ORDER BY " + rawSortFromRequest;
```

### 11.1. Allowlist

Example input model:

```java
public enum OrderSortKey {
    CREATED_AT,
    ORDER_NUMBER,
    TOTAL_AMOUNT
}
```

Mapping:

```java
String expression = switch (key) {
    case CREATED_AT -> "o.createdAt";
    case ORDER_NUMBER -> "o.orderNumber";
    case TOTAL_AMOUNT -> "o.totalAmount";
};
```

Parse direction into an `ASC`/`DESC` enum or boolean; never pass raw SQL fragments from the client into the query.

### 11.2. Query Parameters Cannot Replace Column Names

```jpql
ORDER BY :sortField
```

`:sortField` binds a literal value, not an identifier. It is not a valid mechanism for dynamic column sorting.

### 11.3. Always Append a Tie-Breaker

If a client sorts by `totalAmount DESC`, append `o.id DESC` (or another unique tie-breaker) to keep pagination deterministic.

### 11.4. Sorting Across Associations Can Trigger JOINs

Sorting by `customer.name` increases query complexity and alters the execution plan. For optional associations, inner vs. left join semantics also affect how many root orders remain.

## 12. To-One Relationships: JOIN for Scalars Instead of Hydrating Customer

In our core scenario, `PurchaseOrder.customer` is `@ManyToOne`.

```jpql
SELECT new com.example.shop.api.OrderListItem(
    o.id, o.orderNumber, c.name,
    o.status, o.createdAt, o.totalAmount
)
FROM PurchaseOrder o
JOIN o.customer c
```

### 12.1. Why Doesn't a To-One JOIN Usually Multiply Root Rows?

Each Order points to one Customer; normally joining from an Order to its single Customer does not multiply Orders the way a to-many join does. Thus it fits root-level pagination well.

Still, verify actual data integrity, join predicates, multi-tenancy, and true cardinality.

### 12.2. Use LEFT JOIN When Customer Is Optional

If business rules allow null `customer`:

```jpql
FROM PurchaseOrder o
LEFT JOIN o.customer c
```

then `c.name` is null when no Customer exists. An inner join would drop customerless Orders from results. The count query must match the same semantics.

### 12.3. Don't Select the Entire Customer Only to Read Its Name

`SELECT o, c` or entity graphs fetching Customer hydrate far more data than necessary when the endpoint only needs `c.name`.

### 12.4. JOIN Does Not Replace Authorization

In multi-tenant applications, keep tenant/permission predicates intact; the presence of a foreign key does not guarantee every referenced Customer is authorized for display.

## 13. To-Many Relationships Are Harder

Suppose an Order has 10 OrderLines. If you join:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
ORDER BY o.id
```

the root Order repeats across multiple relational result rows.

### 13.1. Row Multiplication

```text
Order A:  4 lines
Order B: 12 lines
Order C:  1 line

Relational JOIN:
  A A A A
  B B B B B B B B B B B B
  C

17 SQL rows
only 3 distinct Orders
```

Applying SQL `LIMIT 10` directly operates on SQL rows—you do not get 10 distinct Orders. It can slice right in the middle of Order B's lines.

### 13.2. To-Many JOIN FETCH with Pagination

An error-prone query:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

JPA offers no portable guarantee that a collection fetch join will paginate root entities as intended. Providers may emit warnings, paginate in memory (loading far more data than expected), reject the query, or behave unexpectedly.

### 13.3. Why Is DISTINCT Not Enough?

`DISTINCT` on the JPA query does not eliminate the SQL row-multiplication cost caused by the collection JOIN. The database still sends redundant rows before the provider deduplicates entity references.

### 13.4. Memory Risk

Fetching 20 Orders where each has 500 Lines produces a huge physical result set; if the provider falls back to in-memory pagination, it may load vastly more Orders and Lines than will ever be displayed.

### 13.5. Hibernate Fail-Fast Setting

Hibernate provides:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

Hibernate versions supporting this setting throw an exception upon detecting a collection fetch join paired with limit/offset, instead of silently paginating in memory.

This is a **Hibernate-specific configuration**, not part of the JPA standard. It catches the anti-pattern rather than making the broken query valid.

## 14. Handling To-Many Associations: Page Roots First, Load Child Data Second

When a DTO requires information from OrderLines, use a multi-step strategy:

```text
Filter and order PurchaseOrders
              |
              v
Page root Order IDs (LIMIT/OFFSET)
              |
              v
Read page-level DTO basics by IDs
              |
              v
Aggregate only OrderLines of page IDs
              |
              v
Assemble DTOs in original page order
              |
              v
Return Page/Response
```

Core idea: **never multiply root rows prior to applying pagination**.

### 14.1. Three Logical SQL Statements

- Query A: retrieve `20 Order IDs` matching filters and ordering.
- Query B: retrieve base fields for those exact 20 Orders.
- Query C: aggregate `OrderLines` where `order_id IN :pageIds`.
- COUNT query if the client genuinely requires `totalElements`.

The SQL statement count stays a small constant per page instead of `1 + N`, though total execution time still depends on line volume, data distribution, and indexes.

### 14.2. Don't Use Two Steps When Unnecessary

If the screen needs only columns on Order and Customer, a **single direct constructor projection** is simpler. Reserve multi-step queries for aggregations, to-many previews, or sorting shapes that cannot be done safely in one step.

## 15. Two-Step Hands-On: Paging IDs

ID query:

```java
List<Long> pageIds = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
      AND o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    Long.class
)
.setParameter("tenantId", trustedTenantId)
.setParameter("status", OrderStatus.SUBMITTED)
.setFirstResult(page * size)
.setMaxResults(size)
.getResultList();
```

Before multiplying `page * size` in production code, validate bounds and guard against integer overflow as shown earlier.

### 15.1. Empty Pages

```java
if (pageIds.isEmpty()) {
    // Return empty content and count metadata
    // according to the pagination contract.
}
```

Specifically, never execute:

```jpql
WHERE o.id IN :ids
```

with an empty list, as providers/DBMSs may produce invalid `IN ()` SQL. Return early and decide whether COUNT still needs to run.

### 15.2. The ID Query Should Have One Job

It applies filters and sorting to select root Order IDs. Never add `JOIN FETCH o.lines` to the ID paging query.

### 15.3. Suitable Index

For queries filtering by `tenant_id` and `status` and ordering by `created_at DESC, id DESC`, an aligned index lets the DB fetch page IDs quickly. Never create indexes blindly before inspecting the execution plan.

### 15.4. Keep the Tenant Predicate in Step 2

Even though `pageIds` came from an already filtered query, retain the tenant predicate on detail queries as defense in depth; never pass arbitrary client-supplied IDs without tenant scoping.

## 16. Loading Fields Strictly for Page IDs

```java
List<OrderListItem> details = em.createQuery(
    """
    SELECT new com.example.shop.api.OrderListItem(
        o.id,
        o.orderNumber,
        c.name,
        o.status,
        o.createdAt,
        o.totalAmount
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.tenantId = :tenantId
      AND o.id IN :pageIds
    """,
    OrderListItem.class
)
.setParameter("tenantId", trustedTenantId)
.setParameter("pageIds", pageIds)
.getResultList();
```

### 16.1. `IN` Does Not Guarantee Order

A `WHERE o.id IN :pageIds` query **does not automatically return rows in the order of `pageIds`**. Doing:

```java
return details;
```

can break the order established by the paging query.

### 16.2. Restoring Order from `pageIds`

```java
Map<Long, OrderListItem> byId =
    details.stream().collect(
        Collectors.toMap(
            OrderListItem::id,
            Function.identity()
        )
    );

List<OrderListItem> ordered = pageIds.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

This snippet requires imports for `Map`, `Collectors`, `Function`, and `Objects`. In applications with strict consistency rules, an ID vanishing between queries should not be silently filtered out; handle mismatches via transaction/snapshot semantics (such as failing or retrying per contract).

### 16.3. What If Two DTOs Have the Same ID?

A to-one query should never yield multiple DTOs for the same Order if mappings and cardinality are sound. If duplicates occur, `toMap` fails fast by default—a helpful signal that the query shape is wrong. Never silently merge duplicates by picking an arbitrary entry.

### 16.4. Avoid Oversized `IN` Lists

With page sizes capped at 100, the ID list stays small. If page size climbs into tens of thousands, DBMS parameter/IN-list limits and planner behavior degrade; the fix is capping page size, not stretching `IN` limits indefinitely.

## 17. Aggregating Page OrderLines Without Hydrating Entities

Suppose the DTO needs additional summary fields:

- `lineCount`: number of lines.
- `totalQuantity`: sum of quantities.
- `calculatedSubtotal`: sum of `quantity × unitPrice`.

Create a projection:

```java
package com.example.shop.api;

import java.math.BigDecimal;

public record OrderLineAggregate(
    Long orderId,
    Long lineCount,
    Long totalQuantity,
    BigDecimal calculatedSubtotal
) {}
```

JPQL:

```java
List<OrderLineAggregate> aggregates = em.createQuery(
    """
    SELECT new com.example.shop.api.OrderLineAggregate(
        l.order.id,
        COUNT(l),
        SUM(l.quantity),
        SUM(l.quantity * l.unitPrice)
    )
    FROM OrderLine l
    WHERE l.order.id IN :pageIds
    GROUP BY l.order.id
    """,
    OrderLineAggregate.class
)
.setParameter("pageIds", pageIds)
.getResultList();
```

### 17.1. Caveats Around Numeric Types

By JPQL aggregate typing rules, `COUNT` yields `Long`; `SUM` return types follow the numeric type of the argument expression. For `int quantity`, `SUM(quantity)` typically produces `Long` per specification; for expressions involving `BigDecimal`, verify constructor parameter compatibility and SQL numeric precision on your target provider and DBMS.

In monetary and tax domains, check **rounding, scale, currency, and discounts** alongside aggregate semantics. Never treat `SUM(quantity * unitPrice)` as the final payable order total across all business models.

### 17.2. What About Orders with Zero Lines?

A `GROUP BY l.order.id` query **produces no row for an Order that has zero lines**. Provide clean defaults in the assembly layer:

```java
OrderLineAggregate empty = new OrderLineAggregate(
    orderId,
    0L,
    0L,
    BigDecimal.ZERO
);
```

Never assume an aggregate query always outputs a zero-count row for every Order.

### 17.3. No OrderLine Entities Hydrated

The projection computes `l.order.id`, `COUNT`, and `SUM` directly. The provider/DB evaluates aggregates without instantiating each OrderLine as a managed entity in the JVM.

This pays off enormously when a page of 20 Orders has hundreds or thousands of lines each.

### 17.4. Scoping Aggregates by Tenant

Even when order IDs come from a trusted query, strengthen defense in depth:

```jpql
FROM OrderLine l
JOIN l.order o
WHERE o.tenantId = :tenantId
  AND o.id IN :pageIds
```

This keeps tenant scope explicit, simplifies security reviews, and protects against future refactoring of how `pageIds` are sourced.

## 18. Merging Aggregates into Returned DTOs

Detailed DTO with stats:

```java
public record OrderListWithStats(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    Instant createdAt,
    BigDecimal totalAmount,
    long lineCount,
    long totalQuantity,
    BigDecimal calculatedSubtotal
) {}
```

Once `details` and `aggregates` are loaded:

```java
Map<Long, OrderListItem> detailById =
    details.stream().collect(
        Collectors.toMap(
            OrderListItem::id,
            Function.identity()
        )
    );

Map<Long, OrderLineAggregate> aggregateById =
    aggregates.stream().collect(
        Collectors.toMap(
            OrderLineAggregate::orderId,
            Function.identity()
        )
    );

List<OrderListWithStats> items =
    pageIds.stream()
        .map(id -> {
            OrderListItem base = detailById.get(id);
            if (base == null) {
                throw new IllegalStateException(
                    "Page item changed during read"
                );
            }

            OrderLineAggregate stats =
                aggregateById.get(id);

            long lineCount =
                stats == null ? 0L : stats.lineCount();

            long quantity =
                stats == null ? 0L : stats.totalQuantity();

            BigDecimal subtotal =
                stats == null
                    ? BigDecimal.ZERO
                    : stats.calculatedSubtotal();

            return new OrderListWithStats(
                base.id(),
                base.orderNumber(),
                base.customerName(),
                base.status(),
                base.createdAt(),
                base.totalAmount(),
                lineCount,
                quantity,
                subtotal
            );
        })
        .toList();
```

### 18.1. Ordering Is Preserved

Iterating over `pageIds` guarantees exact preservation of the paginated sort order regardless of how rows came back in `details` or `aggregates`.

### 18.2. Java Overhead

At reasonable page sizes, allocating two small maps and 20 DTOs is negligible compared to loading thousands of managed OrderLine entities, though you should still profile for unusual workloads.

### 18.3. Keep Stored Total Distinct from Recalculated Subtotal

`totalAmount` may include taxes, shipping, discounts, and vouchers. `calculatedSubtotal` is strictly unit price × quantity. Name fields unambiguously and never interchange them.

### 18.4. Same Snapshot?

Running IDs, details, and aggregates sequentially can observe concurrent changes between queries if the isolation level permits it. If strict consistency is mandatory, apply snapshot isolation, atomic aggregation, or materialized snapshots.

## 19. Can COUNT and Aggregates Be Fetched in One Query?

Sometimes `GROUP BY` and projections can count lines per Order:

```jpql
SELECT
    o.id,
    COUNT(l)
FROM PurchaseOrder o
LEFT JOIN o.lines l
WHERE o.tenantId = :tenantId
GROUP BY o.id
```

Yet the critical question is: **does pagination apply to Orders after grouping, or to SQL rows before grouping?**

### 19.1. Grouping Can Complicate Queries

Selecting multiple columns from Order, Customer, and aggregated lines simultaneously can require listing many columns in GROUP BY per JPQL/DBMS rules. The resulting execution plan can be heavier than paging root IDs first.

### 19.2. Page COUNT Differs from `COUNT(lines)`

- `COUNT(o)`: total Orders matching filters.
- `COUNT(l)`: count of OrderLines.
- `COUNT(DISTINCT o.id)`: distinct root Orders in a query with a to-many join.

Confusing these produces broken pagination totals.

### 19.3. Fewer SQL Statements Is Not Always Faster

One huge join/group query can scan vast intermediate rows and burn more CPU/IO/memory than three small queries scoped to page IDs. Measure execution plans, rows scanned, and end-to-end latency rather than optimizing purely for statement count.

### 19.4. When Does Direct Aggregate Querying Make Sense?

With supportive indexes, small root result sets, and well-tuned aggregates, a single GROUP BY query with proper root-level paging semantics can perform nicely. Still, prove root-level pagination correctness under the real execution plan and provider rather than guessing.

## 20. When You Need a Few Representative OrderLines per Order

List views sometimes want "the first 3 products" for each Order.

### 20.1. Do Not Load Every Line Just to Take 3

Wrong:

```java
order.getLines().stream()
    .limit(3)
    .toList();
```

Initializing a lazy collection loads all lines before Java takes 3.

### 20.2. Two Practical Approaches

- **Denormalized preview** with clear update/consistency policies.
- **Per-page preview query** using SQL window functions like `ROW_NUMBER() OVER (PARTITION BY order_id ...)` or a targeted DB/provider strategy.

### 20.3. Distinguish Portable JPQL from Provider-Specific Features

Standard JPQL in a given version may lack clean syntax for "top K children per parent". Native SQL with PostgreSQL window functions or Hibernate extensions can fit well when encapsulated inside a dedicated read repository and tested on the actual DBMS.

### 20.4. Define Child Ordering Explicitly

"First three lines" must have a deterministic sort order, such as `line.position ASC, line.id ASC`, never arbitrary table storage order.

### 20.5. Never Use Global Pagination Instead of Top-K Per Parent

Calling `setMaxResults(3)` on `WHERE order_id IN :pageIds` returns only three lines **total across all Orders combined**, not three lines **per Order**.

## 21. Page vs. Slice: When to Skip COUNT

Spring Data models two concepts:

- **Page**: content plus total element/page metadata.
- **Slice**: content plus a flag indicating whether a next page exists, without needing total row counts.

### 21.1. When the UI Only Needs Next/Previous

Feeds or "Load more" interfaces rarely need `totalElements`.

Fetch `size + 1` rows:

```java
List<OrderListItem> candidates = em.createQuery(
    """
    SELECT new com.example.shop.api.OrderListItem(
        o.id, o.orderNumber, c.name,
        o.status, o.createdAt, o.totalAmount
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.tenantId = :tenantId
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    OrderListItem.class
)
.setParameter("tenantId", trustedTenantId)
.setFirstResult(offset)
.setMaxResults(size + 1)
.getResultList();

boolean hasNext = candidates.size() > size;

List<OrderListItem> current =
    candidates.subList(
        0,
        Math.min(size, candidates.size())
    );
```

In production, validate `size` so `size + 1` cannot overflow, and validate offset bounds as shown earlier.

### 21.2. Benefits

Eliminates the COUNT query per request when only `hasNext` is needed—especially impactful on large tables and complex filters.

### 21.3. Limitations

You cannot display "Page 3 of 142" without knowing the total. `hasNext` reflects only the state observed when the query ran.

### 21.4. Does Using Slice Remove Other Pagination Rules?

No—you still need deterministic sorting, database limits, tenant scoping, and concurrency awareness.

### 21.5. Spring Data Slice

A repository method can return `Slice<OrderListItem>` with `Pageable` where supported by the framework. Verify actual SQL and count behavior in your Spring Data version; for complex queries, writing `size + 1` explicitly is transparent and predictable.

## 22. Offset Pagination and Deep-Page Limitations

```java
.setFirstResult(page * size)
.setMaxResults(size)
```

is standard JPA API. The provider/dialect translates it to DBMS-specific SQL pagination.

### 22.1. Deep Offsets

At page 100,000, the database must process and discard vast numbers of rows before returning 20. Even without hydrating extra entities in the JVM, the database absorbs that scan cost.

### 22.2. Drift Under Concurrent INSERT/DELETE

Example:

```text
Page 0:
  [100, 99, 98]

A new Order 101 is inserted.

Page 1 with OFFSET 3:
  [98, 97, 96]
```

Order#98 appears twice across pages. This is inherent to offset pagination over mutating datasets.

### 22.3. When Is Offset Good Enough?

- Backoffice screens with modest row counts.
- Users mostly inspect the first few pages.
- Direct jumping to page N is required.
- Data churn and strict consistency constraints are mild.

### 22.4. When to Consider Keyset/Cursor Pagination?

- Continuously active feeds.
- Very large datasets.
- Slow deep paging.
- Next/Previous UI navigation.
- Avoiding page drift from new inserts at the head of the list.

## 23. Keyset Pagination with `createdAt` + `id`

With ordering:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

the client passes the cursor pair from the last row of the previous page:

```text
lastCreatedAt = 2026-11-10T08:30:00Z
lastId        = 801
```

Next-page query:

```java
List<OrderListItem> next = em.createQuery(
    """
    SELECT new com.example.shop.api.OrderListItem(
        o.id,
        o.orderNumber,
        c.name,
        o.status,
        o.createdAt,
        o.totalAmount
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.tenantId = :tenantId
      AND o.status = :status
      AND (
          o.createdAt < :cursorCreatedAt
          OR (
              o.createdAt = :cursorCreatedAt
              AND o.id < :cursorId
          )
      )
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    OrderListItem.class
)
.setParameter("tenantId", trustedTenantId)
.setParameter("status", status)
.setParameter("cursorCreatedAt", cursorCreatedAt)
.setParameter("cursorId", cursorId)
.setMaxResults(size + 1)
.getResultList();
```

### 23.1. Why Two Cursor Fields?

Comparing `createdAt` alone risks skipping or repeating Orders that share an identical timestamp. `id` breaks ties.

### 23.2. Should Cursors Be Protected?

When exposed over HTTP, encode cursors in an opaque or authenticated format per security policy to prevent tampering or leaking internal metadata. Bind tenant/filter/sort context on the server or validate on receipt.

### 23.3. Nulls and Mutable Sort Keys

This example assumes `createdAt` is non-null and immutable. If sort keys are nullable or frequently updated, keyset predicates and consistency handling need extra care.

### 23.4. Does Keyset Solve All Concurrency Anomalies?

No. If a viewed record's sort value mutates or authorization visibility changes between requests, shifts can still occur. Keyset primarily avoids deep OFFSET scan costs and head-insertion drift.

### 23.5. Indexes

A composite index aligned with filters and sort keys makes keyset efficient. Still verify large-dataset cursor queries using `EXPLAIN` and benchmarks.

## 24. Optimization Starts Only After Measuring

Fewer SQL statements does not automatically mean faster execution. Measure:

| Metric | Explanation |
| --- | --- |
| JDBC SQL executions/request | Detects N+1 and stray SQL |
| Query latency p50/p95/p99 | User experience and tail latency |
| Rows returned from DB | Detects JOIN row multiplication |
| Bytes transferred | Heavy SQL result payloads |
| Entity load / collection load counts | Unnecessary ORM hydration |
| Heap allocation and GC | Oversized graph materialization |
| Database CPU/IO/locks | Work offloaded onto the DB |
| Connection acquisition wait | Pool contention |
| COUNT query duration | Signals whether Slice fits better than Page |
| Cache hits/misses | Cold vs. warm cache behavior |

### 24.1. Illustrative Baseline

A system might observe:

```text
page size=20
orders returned=20

Old entity mapper:
  1 query for orders
  20 queries for customers
  20 queries for lines
  total 41 queries

New DTO projection:
  1 content query
  1 count query (when required)
  total ~2 queries
```

This is an **illustrative model**, not guaranteed metrics. Real counts depend on provider, caches, filters, and how the framework optimizes COUNT.

### 24.2. Don't Rely Solely on Global Hibernate Statistics

`SessionFactory.getStatistics()` tracks useful counters, yet they are global. Under concurrent requests or parallel tests, counters aggregate across threads rather than isolating a single call.

### 24.3. JDBC Prepare Count Differs from Execute Count

`getPrepareStatementCount()` is not definitive proof of `executeQuery/executeUpdate/executeBatch` calls, because statement reuse and batching cause counts to diverge.

### 24.4. Measure End-to-End

Measuring only `getResultList()` while ignoring JSON serialization or post-query LAZY mapping misses most of the cost in naive implementations.

## 25. Indexing Aligned with Filters and Ordering

For the query:

```sql
SELECT ...
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.tenant_id = ?
  AND o.status = ?
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20 OFFSET 0;
```

A candidate PostgreSQL index:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON purchase_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

### 25.1. This Is a Candidate, Not a Universal Guarantee

Index effectiveness depends on selectivity, filter combinations, data skew, DBMS, and planner choices. If many queries omit status, a different index layout may be warranted.

### 25.2. Watch COUNT Cost Too

Counting by tenant/status on huge tables still takes work; an index does not turn every COUNT into O(1).

### 25.3. Composite Indexes and Keysets

An index on `(tenant_id, status, created_at DESC, id DESC)` can serve both shallow offsets and `createdAt/id` keysets when the optimizer deems it selective.

### 25.4. Write Overhead Trade-Off

Indexes consume storage and add cost to INSERT/UPDATE/DELETE statements. Avoid creating redundant indexes just to speed up one narrow test.

### 25.5. Inspect Actual Execution Plans

Use `EXPLAIN (ANALYZE, BUFFERS)` in PostgreSQL (or your DBMS equivalent) to inspect scanned rows, index usage, sort nodes, and I/O. Test fixtures with a few dozen rows never reflect production-scale plans.

## 26. Dynamic Filters and Count Consistency

An API may filter by:

```text
status
createdFrom
createdTo
customerName
minTotal
maxTotal
```

### 26.1. Never Concatenate Raw Input into JPQL

Wrong:

```java
"WHERE o.status = '" + request.status() + "'"
```

Right: assemble query structure from allowlisted expressions and bind values via `setParameter()`.

### 26.2. Criteria API Is Standard for Dynamic Filtering

`CriteriaBuilder`, `CriteriaQuery`, and `Predicate` construct dynamic conditions programmatically.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderListItem> cq =
    cb.createQuery(OrderListItem.class);

Root<PurchaseOrder> o =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> c =
    o.join("customer");

List<Predicate> filters = new ArrayList<>();

filters.add(
    cb.equal(o.get("tenantId"), trustedTenantId)
);

if (status != null) {
    filters.add(cb.equal(o.get("status"), status));
}

cq.select(
    cb.construct(
        OrderListItem.class,
        o.get("id"),
        o.get("orderNumber"),
        c.get("name"),
        o.get("status"),
        o.get("createdAt"),
        o.get("totalAmount")
    )
);

cq.where(filters.toArray(Predicate[]::new));

cq.orderBy(
    cb.desc(o.get("createdAt")),
    cb.desc(o.get("id"))
);
```

This fragment still needs `TypedQuery`, pagination bounds, and a separate count query. It uses standard JPA APIs; static metamodel attributes can replace string property names to prevent refactoring typos.

### 26.3. Keep Count Predicates Logically Identical

Share the same filter model to construct both Criteria queries, never reusing `Predicate`/`Root` objects bound to another `CriteriaQuery`. Rebuild predicates per query root from the same filter rules.

### 26.4. COUNT and LEFT JOIN on Optional Associations

If the content query uses LEFT JOIN to retain null Customers while the count query uses INNER JOIN, totals diverge. Audit join semantics carefully.

### 26.5. Apply Sensitivity Scoping Everywhere

Tenant and authorization predicates must govern every query: content, counts, line aggregates, searches, and exports.

## 27. DTO Projections vs. EntityGraph

`EntityGraph` is the standard JPA mechanism for specifying attributes to fetch on entity queries.

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

query.setHint(
    "jakarta.persistence.fetchgraph",
    graph
);
```

### 27.1. When Is EntityGraph Helpful?

When a use case genuinely requires managed `PurchaseOrder` and Customer entities to invoke domain logic or navigate a controlled graph inside a transaction.

### 27.2. When Is a DTO Projection Better?

When an endpoint only reads scalar columns without mutating entities. Why hydrate entire Order and Customer entities just to copy six fields into a DTO?

### 27.3. EntityGraph Does Not Make Collection Pagination Safe

If an entity graph includes to-many `lines`, providers still risk row multiplication or secondary queries. `EntityGraph` is **not a magic fix** for pageable collection queries.

### 27.4. Fetch Joins and Projections Solve Different Problems

| Need | Preferred Approach |
| --- | --- |
| List UI needing scalar columns | DTO projection |
| Load Order aggregate for editing | Entity query with scoped fetch plan |
| To-one N+1 while needing managed entities | `JOIN FETCH` / `EntityGraph` |
| Paginate roots and aggregate lines | Page IDs + aggregate query |
| Paginate roots and preview top-K lines | Dedicated per-page child query / native SQL |
| Infinite scrolling feed | Keyset/cursor + DTO |

## 28. A Complete DTO-Oriented REST Endpoint

Simple Spring MVC controller:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderListController {

    private final OrderListService service;

    public OrderListController(OrderListService service) {
        this.service = service;
    }

    @GetMapping
    public OrderPageResponse list(
            @RequestParam(required = false)
            OrderStatus status,

            @RequestParam(defaultValue = "0")
            int page,

            @RequestParam(defaultValue = "20")
            int size) {

        return service.list(status, page, size);
    }
}
```

`OrderListService` is the application service resolving the trusted actor/tenant and delegating to the repository.

### 28.1. Controller Does Not Accept `tenantId` Directly

When tenancy comes from authentication, never let query/body `tenantId` override the trusted context.

### 28.2. Validate Requests Before Touching the DB

- Non-negative page.
- Bounded page size (e.g., 1–100).
- Valid enum status.
- Allowlisted sort and filters.
- Clear deep-offset policy (or switch to keyset).

### 28.3. Response DTOs Hold Zero Lazy Proxies

Because the service returns `OrderPageResponse` built from scalar DTOs, serialization requires no open persistence context.

### 28.4. API-Contract Error Handling

Invalid page/size/sort should return 400 or 422 per API conventions—never leak raw persistence exceptions or SQL stack traces.

### 28.5. Control JSON Payload Size

Even with scalar DTOs, massive page sizes inflate payload bytes and serializer CPU. Bounding page size protects system stability.

## 29. Integration Testing: Catching Real N+1 Behavior

A tiny test seeding 2 Orders may mask N+1 completely. Seed enough records with **many distinct Customers**.

### 29.1. Representative Fixture

```text
Tenant A:
  100 Customers
  200 Orders
  5-50 Lines per Order
  Several Orders share createdAt timestamps

Tenant B:
  50 Customers
  100 Orders
  Orders with overlapping order numbers
```

These counts are illustrative; the essential factor is sufficient distinct associations to expose SQL scaling patterns.

### 29.2. Verifying Query Results

Example with JUnit and a transactional `EntityManager`:

```java
@Test
void returnsDtoWithoutEntityGraph() {
    // Arrange: fixtures already inserted and committed,
    // or created in this test transaction.
    em.flush();
    em.clear();

    OrderPageResponse result = query.findPage(
        "tenant-A",
        OrderStatus.SUBMITTED,
        0,
        20
    );

    assertEquals(20, result.items().size());

    assertTrue(
        result.items().stream().allMatch(
            item -> item.customerName() != null
        )
    );

    assertTrue(
        result.items().stream().allMatch(
            item -> item.totalAmount() != null
        )
    );
}
```

Add appropriate imports and fixture setup. If L2 cache is enabled, account for cache state; `clear()` resets only L1.

### 29.3. SQL Budget Tests

Use a JDBC/DataSource proxy or per-test tracing to count executions across a service invocation:

```text
start SQL counter
call listOrders(size=1)
record SQL executions

clear/cache-isolate
start SQL counter
call listOrders(size=50)
record SQL executions
```

**Target:** SQL execution count does not scale linearly with Order count due to lazy Customer or Line loading.

### 29.4. Avoid Brittle Exact-Statement-Count Assertions When Frameworks Optimize Counts

With Spring Data `Page`, the count query may be skipped when total elements can be inferred from content. Hard-coding "must execute exactly 2 SQLs" creates brittle tests across valid framework optimizations.

### 29.5. Use the Right Measurement Tool

Hibernate Statistics tracks prepared statements and entity loads, but for exact JDBC execute counts, JDBC DataSource instrumentation is more accurate. Global statistics suffer cross-talk under parallel test execution.

## 30. Testing True Root-Row Pagination

### 30.1. Non-Overlapping IDs Across Stable Pages

On an unmodified fixture:

```java
OrderPageResponse page0 =
    query.findPage("tenant-A", null, 0, 20);

OrderPageResponse page1 =
    query.findPage("tenant-A", null, 1, 20);

Set<Long> firstIds = page0.items().stream()
    .map(OrderListItem::id)
    .collect(Collectors.toSet());

Set<Long> secondIds = page1.items().stream()
    .map(OrderListItem::id)
    .collect(Collectors.toSet());

assertTrue(
    Collections.disjoint(firstIds, secondIds)
);
```

Concurrent inserts can shift offset pages in real workloads; keep this fixture **static** to verify sort and pagination correctness.

### 30.2. Tie-Breaker Tests

Seed multiple Orders with identical `createdAt` and distinct IDs. Verify pages sort ties consistently by `id DESC`.

### 30.3. TotalElements Verification

Verify:

- `totalElements` reflects all records matching tenant/status.
- `items.size() <= size`.
- `totalPages` is computed accurately.
- Final page sets `hasNext=false`.
- Pages past the end return empty content.

### 30.4. Tenant Isolation Tests

A tenant-A actor must never see tenant-B Orders even with matching status or order numbers. Counts must exclude tenant-B as well.

### 30.5. Optional Filter Tests

Verify `status=null` returns multiple statuses while keeping tenant isolation and sorting intact.

## 31. Technical Checks Proving No Unnecessary Entity Hydration

Beyond SQL counts, inspect Hibernate's entity/collection load counters if using Hibernate:

```java
SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();
```

This is Hibernate API, not standard JPA.

### 31.1. What to Watch For?

With scalar constructor projections, `PurchaseOrder` and `OrderLine` managed entity load counts must not climb merely from building the list DTOs.

Remember counters are global; isolate tests and check provider version behavior.

### 31.2. Returning DTOs Does Not Guarantee Zero DB Overhead

DTO projections eliminate ORM hydration, not JOIN, sort, COUNT, or disk I/O costs. Queries can still run slowly without proper indexes or selective filters.

### 31.3. Memory Measurements

Hydrating 20 Orders × 500 Lines allocates thousands of entities and collections. Projecting 20 scalar DTOs cuts allocation sharply; verify via heap/GC profiling.

### 31.4. Post-Transaction Serialization Test

Return DTOs from the service, close the transaction and persistence context, then serialize to JSON. Zero extra lazy SQL may run outside the service, and JSON must satisfy the API contract.

## 32. Testing Against Real PostgreSQL Containers and Migrations

When production runs PostgreSQL, run JPA integration tests on real PostgreSQL whenever queries depend on dialect behavior, indexes, column types, or transaction semantics.

```text
JUnit 5 / Spring @DataJpaTest
      |
      v
PostgreSQL Testcontainers
      |
      v
Flyway/Liquibase migrations
      |
      v
JPA EntityManagerFactory
      |
      v
DTO pagination queries
      |
      v
SQL count + correctness assertions
```

### 32.1. Avoid Masking Differences with H2

H2 compatibility mode does not faithfully reproduce PostgreSQL pagination plans, collation sorting, index behavior, or locking.

### 32.2. Let Migrations Own the Schema

When production uses Flyway, run real migrations in tests rather than letting Hibernate auto-run `drop-and-create`.

### 32.3. Numeric Precision and Timestamps

Test `BigDecimal` precision/scale, `Instant` timestamps, and boundary ties rather than seeding only records spaced far apart.

### 32.4. Separate Correctness from Scale Benchmarks

A PostgreSQL container with dozens of Orders verifies functional correctness, not production p95 latency across millions of rows.

## 33. COUNT and Content Queries in Real Transactions

A `Page` executes both a content query and a count query.

### 33.1. Potential Metadata Skew

Consider:

```text
T1: SELECT content -> 20 rows
T2: INSERT Order and COMMIT
T1: SELECT COUNT -> total increased
```

Under standard isolation levels, content and count can observe two slightly different committed states.

### 33.2. When Is That Acceptable?

Ordinary backoffice lists typically tolerate mild metadata drift during concurrent writes unless the API promises strict snapshots.

### 33.3. When Are Stronger Guarantees Required?

- Financial reconciliation reports.
- Exports requiring consistent point-in-time snapshots.
- Approval workflows tied to exact totals/counts.
- Batch cursor feeds requiring a stable view.

Use snapshot isolation, specialized transaction design, atomic aggregates, or materialized snapshots in those cases.

### 33.4. Read-Only Transactions Do Not Fix Every Consistency Anomaly

`@Transactional(readOnly=true)` does not equal Serializable isolation. Specify requirements explicitly and verify on the target DBMS.

## 34. Top 30 Common Mistakes

### Mistake 1 — Returning and Serializing `Page<PurchaseOrder>`

Exposes unintended fields, triggers lazy proxies, and invites N+1 queries.

### Mistake 2 — Adding Only `@JsonIgnore` on `lines`

Hides the JSON property without preventing eager fetches or other mappers from traversing associations.

### Mistake 3 — Switching Associations to EAGER to Fix `LazyInitializationException`

Bloats unrelated use cases and still may trigger secondary selects.

### Mistake 4 — Pairing `JOIN FETCH o.lines` with `Pageable`

Risks in-memory pagination or distorted root-row limits.

### Mistake 5 — Assuming `DISTINCT` Fixes Collection Pagination

Does not eliminate SQL row multiplication or provider-specific quirks.

### Mistake 6 — Calling `findAll()` Followed by `subList()`

Pulls every root row into JVM memory.

### Mistake 7 — Calling Lazy `getCustomer().getName()` in a Loop

Generates N+1 queries.

### Mistake 8 — Putting Entities Inside DTO Fields

Still materializes full entity graphs and lazy proxies.

### Mistake 9 — Selecting Entity `o` Inside a Projection

Fails to eliminate entity hydration.

### Mistake 10 — Paginating Without `ORDER BY`

Leaves page boundaries nondeterministic.

### Mistake 11 — Ordering by a Non-Unique Column Alone

Can skip or duplicate tied rows across pages even on static data.

### Mistake 12 — Omitting Tenant Predicates from the COUNT Query

Corrupts counts and leaks cross-tenant totals.

### Mistake 13 — Counting Over a To-Many JOIN Without `DISTINCT`

Counts a single Order multiple times.

### Mistake 14 — Executing `IN :ids` with an Empty List

Can emit invalid SQL or trigger provider-specific failures.

### Mistake 15 — Assuming `WHERE id IN :ids` Preserves Input List Order

Unordered by SQL; must reorder explicitly.

### Mistake 16 — Loading All OrderLines Only to Compute COUNT/SUM

Should run an aggregate query in the database.

### Mistake 17 — Calling `getLines().size()` Before Paging Root IDs

Triggers massive collection loading across many Orders.

### Mistake 18 — Running COUNT When the UI Only Needs `hasNext`

Wastes an expensive query; consider `Slice`.

### Mistake 19 — Deep OFFSET Paging Without Profiling

Forces the DB to scan and discard huge row ranges; evaluate keyset.

### Mistake 20 — Cursors Carrying `createdAt` Without an ID Tie-Breaker

Skips rows sharing equal timestamps.

### Mistake 21 — Splicing Raw Client `ORDER BY` Strings

Opens injection risks and unpredictable queries.

### Mistake 22 — Uncapped Page Size

Allows clients to request hundreds of thousands of DTOs and overwhelm DB/API.

### Mistake 23 — Measuring Only SQL Statement Count

One bloated JOIN query can perform worse than a few targeted queries.

### Mistake 24 — Treating `getPrepareStatementCount()` as Exact JDBC Executions

Prepared counts and actual executions diverge under reuse and batching.

### Mistake 25 — Testing Only on Tiny Datasets

Masks N+1 when all test orders share one customer or stay warm in L1 cache.

### Mistake 26 — Testing Only Page 0

Misses duplicate drift, final-page math, and empty pages.

### Mistake 27 — Assuming `@Transactional(readOnly=true)` Creates Projections

Read-only hints never restrict selected columns.

### Mistake 28 — Assuming EntityGraph Makes To-Many Pagination Safe

No such guarantee exists.

### Mistake 29 — Computing `page * size` in Unchecked `int` Arithmetic

Can overflow into negative or wrong offsets.

### Mistake 30 — Exposing Spring Data `PageImpl` Directly as a Fixed JSON Contract

JSON shape can shift across Spring Data versions and configuration.

## 35. Step-by-Step Practice Guide

### Step 1 — Define the Response Contract

```text
GET /api/orders
Query:
  status optional
  page >= 0
  1 <= size <= 100

Sort:
  createdAt DESC, id DESC

Response:
  items: scalar DTO[]
  page, size, totalElements, totalPages, hasNext
```

Ensure zero JPA entities appear in the response.

### Step 2 — Minimal Entity Mapping

- `@ManyToOne(fetch=LAZY)` to Customer.
- `@OneToMany(fetch=LAZY)` to OrderLine.
- Never add EAGER solely for the listing view.
- Maintain `totalAmount` per domain consistency rules.

### Step 3 — Write the JPQL Constructor Query

Select only the six fields needed for `OrderListItem`, joining Customer for its name.

### Step 4 — Write a Dedicated Count Query

Share identical tenant/status predicates and omit collection fetch joins.

### Step 5 — Bound Size and Offset

Cap page size, compute offset overflow-safely, and sort with a unique tie-breaker.

### Step 6 — Seed Edge-Case Fixtures

- 100 distinct Customers.
- 200 Orders.
- Multiple Orders sharing identical timestamps.
- Some Orders with zero lines.
- Some Orders with hundreds of lines.
- Separate Orders in Tenant B.

### Step 7 — Verify Functional Correctness

Assert DTO values, ordering, page metadata, final page, empty page, and tenant isolation.

### Step 8 — Test Against N+1 Scaling

Measure SQL executions as page size scales from 1 to 50. SQL counts must remain flat rather than growing linearly with Customers or Lines.

### Step 9 — Add Line Aggregates Safely

If UI requires line counts or subtotals, add page-ID paging followed by a grouped aggregate query—never switch to collection `JOIN FETCH` with `Pageable`.

### Step 10 — Measure Latency and Inspect Execution Plans

Record p95 latency, COUNT duration, rows returned, entity load counts, and EXPLAIN output on representative datasets.

## 36. Practice Exercises

### Exercise 1 — Spot the N+1

```java
orders.stream()
    .map(o -> o.getCustomer().getName())
    .toList();
```

**Question:** What happens if Customer is LAZY across 50 distinct Customers?

**Answer:** Likely 1 Orders query plus ~50 secondary Customer selects on cold caches. Use a constructor projection with `JOIN o.customer c` selecting `c.name`.

### Exercise 2 — Hidden Entity Inside DTO

```java
record OrderDto(Long id, Customer customer) {}
```

**Answer:** Still couples to the entity graph. Return scalar `customerName`/`customerId` or a non-entity nested DTO.

### Exercise 3 — JOIN FETCH Lines

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

with `setMaxResults(20)`.

**Answer:** Lacks portable DB-level paging for 20 distinct roots; page IDs first or switch to projection/aggregate queries.

### Exercise 4 — Mismatched COUNT Filters

Content filters `tenant=A AND status=SUBMITTED` while count filters only `status=SUBMITTED`.

**Answer:** Corrupts totals and leaks cross-tenant counts. Share predicates.

### Exercise 5 — Empty Page

`pageIds=[]` followed by `WHERE id IN :pageIds`.

**Answer:** Short-circuit early per contract; never rely on empty IN-list behavior.

### Exercise 6 — Reordering Results

ID page query returns `[9,7,4]`, detail query returns `[4,9,7]`.

**Answer:** Index details into a Map by ID and iterate over `pageIds` to restore original order.

### Exercise 7 — Counting Lines Instead of Orders

Order A has 4 lines, Order B has 2 lines. `COUNT(o)` over `JOIN lines` returns 6.

**Answer:** Counts joined rows; use distinct root counting, `EXISTS`, or restructure the query.

### Exercise 8 — Aggregating Zero-Line Orders

Aggregate query omits Order C because it has 0 lines.

**Answer:** Default missing map entries to count 0 / subtotal 0 during DTO assembly.

### Exercise 9 — Sort Ties

Two Orders share `createdAt`; query sorts only by `createdAt`.

**Answer:** Append a unique tie-breaker `id`.

### Exercise 10 — Deep Pages

`page=100000`, `size=50` on a huge table.

**Answer:** OFFSET degrades. Benchmark and evaluate keyset pagination.

### Exercise 11 — Incomplete Cursor

Cursor stores only timestamp; other records sharing the same timestamp get skipped.

**Answer:** Use a composite cursor `(createdAt, id)` aligned with the sort order.

### Exercise 12 — Expensive Count

UI displays only "Load more" without total page numbers.

**Answer:** Use `size + 1` / `Slice`; drop the count query if allowed by the API contract.

### Exercise 13 — Client Sort SQL

`sort=createdAt DESC; DROP TABLE ...`.

**Answer:** Never concatenate raw strings into JPQL/SQL; allowlist properties and directions.

### Exercise 14 — Tenant from Request

Client passes `tenantId=B` in query parameters while authenticated under A.

**Answer:** Never trust client tenant params; derive scope strictly from authenticated principal/membership.

### Exercise 15 — Read-Only Transaction

Service uses `@Transactional(readOnly=true)` yet returns `List<PurchaseOrder>`.

**Answer:** Still returns managed entities; read-only does not convert queries into DTO projections.

### Exercise 16 — L2 Cache Interference

SQL counts vary wildly between two runs with differing cache warmth.

**Answer:** Isolate cold vs. warm cache states and scope execution counters carefully.

### Exercise 17 — Final Page Math

Total=41, size=20.

**Answer:** 3 pages; page 2 has 1 row and `hasNext=false`.

### Exercise 18 — Offset Overflow

Large `page` and `size` cause `page * size` in `int` to wrap negative.

**Answer:** Compute in `long`, validate bounds, then cast.

### Exercise 19 — Row Count vs. SQL Count

One query returns 50,000 joined rows for 20 Orders; an alternative runs 3 SQLs returning 1,000 rows total.

**Answer:** Multiple targeted SQLs can beat one bloated join in speed and RAM; measure rows, bytes, latency, and DB load.

### Exercise 20 — Production-Like Testing

Tests pass on H2 while PostgreSQL behaves differently on ORDER BY/collation.

**Answer:** Run integration tests on the target DBMS with real migrations and representative datasets.

## 37. Self-Check Questions

**1. What is a DTO projection?**

A query selecting only the expressions needed to instantiate a DTO directly, avoiding loading and mapping managed entities.

**2. Does JPQL support constructor projections?**

Yes, via `SELECT NEW fully.qualified.Dto(...)`.

**3. Are DTOs from constructor projections dirty-checked by JPA like entities?**

No, not like managed entities.

**4. Why can mapping `getCustomer().getName()` cause N+1 queries?**

Because accessing an uninitialized LAZY association can fire a secondary SELECT for each Customer not already cached in the context.

**5. When a list only needs `Customer.name`, use JOIN or JOIN FETCH?**

Use JOIN to project scalar `c.name` into the DTO; there is no need to fetch the full Customer entity.

**6. Can `@ManyToOne` default to EAGER?**

Yes; declare fetch plans explicitly per association and use case to prevent accidental over-fetching.

**7. Why shouldn't REST endpoints return entities directly?**

Risks exposing internal fields, triggering lazy proxies/N+1, circular serialization graphs, and coupling JSON rendering to an open persistence context.

**8. Which API defines `setFirstResult` and `setMaxResults`?**

Standard Jakarta Persistence / JPA Query API.

**9. Is `ORDER BY` required for pagination?**

Yes, whenever deterministic page boundaries are required.

**10. Why add `id` as a tie-breaker?**

Because columns like `createdAt` or `totalAmount` can have duplicate values across records.

**11. How does `Page` differ from `Slice`?**

`Page` carries total count metadata; `Slice` reports only whether another page follows.

**12. When can the COUNT query be omitted?**

When UI/API needs no total count (using `size+1`/`Slice`), or when the framework infers totals safely from a partial final page.

**13. Does the count query need the tenant filter?**

Yes—for accurate counts and to prevent cross-tenant metadata leakage.

**14. Why is collection fetch joining dangerous with pagination?**

To-many JOINs multiply SQL rows, distorting page limits or forcing providers to paginate in memory.

**15. Does `SELECT DISTINCT` automatically fix all collection fetch-join pagination issues?**

No.

**16. What is a safe pattern when you need line counts on a page of Orders?**

Paginate root IDs first, then aggregate OrderLines via `IN :pageIds`.

**17. Does `IN :ids` preserve the order of the ID list?**

No; reorder in Java or sort appropriately.

**18. What should happen when page IDs are empty?**

Return an empty result per contract and avoid executing an empty IN query.

**19. Are `COUNT(l)` and `COUNT(o)` equivalent?**

No; they count distinct targets/rows.

**20. Does `GROUP BY` over `OrderLine` return a row for an Order with zero lines?**

No; supply zero defaults during DTO assembly.

**21. Why must `SUM(quantity * unitPrice)` be verified carefully?**

Numeric type coercion, scale, rounding, and domain total rules (tax/shipping/discounts) may differ.

**22. Should you return `Page<Entity>` and suppress fields with `@JsonIgnore`?**

No, if the objective is eliminating entity hydration and uncontrolled lazy loading.

**23. Is `EntityGraph` always better than projections?**

No; `EntityGraph` serves controlled entity loading, whereas projections fit scalar read views.

**24. Does `@Transactional(readOnly=true)` prevent N+1 queries?**

No.

**25. Why can deep offsets perform poorly?**

The DB must process and skip vast numbers of leading rows before emitting the page.

**26. Which fields belong in a keyset cursor for `createdAt DESC, id DESC`?**

Both `createdAt` and `id` to form the continuation predicate cleanly.

**27. Does keyset pagination guarantee an immutable snapshot across requests?**

Not automatically.

**28. How should dynamic client sorting be handled?**

Allowlist properties and directions; never concatenate raw identifiers.

**29. Which index is worth testing for tenant/status + `createdAt/id` sorting?**

A composite index covering filter predicates and sort columns, validated via `EXPLAIN` and benchmarks.

**30. Is minimizing SQL query count always fastest?**

No; transferred rows/bytes, DB execution plans, CPU/IO, and memory matter equally.

**31. Why do SQL tests need many distinct Customers?**

So identity maps or repeated Customers do not mask N+1 queries.

**32. Why control L1/L2 caches in performance tests?**

Cache hits distort both SQL counts and latency measurements.

**33. For Spring Data `Page`, should tests hard-assert always running exactly 2 SQL queries?**

Not necessarily; frameworks optimize counts when total can be deduced, and caches/providers affect execution counts.

**34. Do count and content inside a read-only transaction always observe the same snapshot?**

Not across every isolation level.

**35. What is the single biggest takeaway for paginated DTOs?**

Paginate root records in the DB, project only needed columns, decouple to-many aggregation/fetching from root paging, enforce scope/sort/count consistency, and test real SQL behavior.

## 38. Integrated Scenario: From Slow Endpoint to Stable API

Consider an e-commerce platform with:

```text
1,000,000 PurchaseOrders
300,000 Customers
~10 OrderLines/Order on average
PostgreSQL + Hibernate
Spring Boot REST API
```

The "Submitted Orders" screen renders 20 Orders per page with a status filter.

### 38.1. Initial Implementation

```java
Page<PurchaseOrder> entities =
    repository.findAll(pageable);

return entities.map(order -> new OrderListItem(
    order.getId(),
    order.getOrderNumber(),
    order.getCustomer().getName(),
    order.getStatus(),
    order.getCreatedAt(),
    order.getTotalAmount()
));
```

Problems:

- `findAll` omits tenant/status filtering.
- Lazy Customer getters trigger N+1 selects.
- Loaded entities retain unneeded state.
- Serialization/mapping couples to an active transaction/context.
- Adding `getLines()` for totals triggers additional collection loads.

### 38.2. First Fix

Switch to a JPQL constructor projection with `JOIN o.customer c`, tenant/status predicates, `ORDER BY createdAt DESC, id DESC`, `Pageable`, and a dedicated count query.

### 38.3. Second Fix When UI Adds `lineCount`

Do not switch to `JOIN FETCH o.lines`. Paginate root IDs first, then aggregate lines for those IDs, reorder, and assemble the DTOs.

### 38.4. Third Fix for Deep Scrolling

Measure p95 latency and execution plans under deep offsets; migrate feed-like views to keyset/cursor pagination if needed.

### 38.5. Regression Test Suite

- Correct tenant/status scoping.
- Zero duplicate root IDs across static pages.
- Tie-breakers and final-page accuracy.
- Flat SQL counts as Customers/Lines scale.
- Count query never leaks tenant-B totals.
- Aggregates match Orders with 0 or many Lines.
- SQL verified against real PostgreSQL migrations.
- JSON serializes cleanly with `EntityManager` closed.
- Dedicated tests for optional associations, NULLs, and `BigDecimal`.
- Oversized pages rejected.
- Concurrent insert behavior documented in API semantics.

### 38.6. Data-Driven Optimization

The projection alone may already meet your SLO. If not, examine indexing, COUNT cost, filter selectivity, DB load, and concurrency. Never flip every Hibernate fetch, batch, and cache knob at once and lose track of what actually helped.

## 39. Decision Flow Summary

```text
Which fields does the screen need?
               |
               v
Only scalar / to-one fields?
       /                     \
     Yes                      No
      |                        |
      v                        v
JPQL constructor DTO      Need to-many data?
with JOIN to-one                 |
      |                  +-------+------+
      v                  |              |
DB LIMIT/OFFSET       Aggregate     Preview rows
+ stable ORDER BY        |              |
      |                  v              v
      |             Page IDs        Page IDs +
      |              first          top-K child
      |                  |          query strategy
      |                  v              |
      |          GROUP BY page IDs      |
      +------------------+--------------+
                         |
                         v
                Assemble scalar DTOs
                         |
                         v
               Need totalElements?
                    /        \
                  Yes         No
                   |           |
                   v           v
              COUNT query   size+1 Slice
                   \          /
                    v        v
                 Observe SQL/count
                        |
                        v
            Test tenant, sort order, pages,
            rows, SQL budget, and latency
```

## 40. Conclusion

Returning paginated DTOs without over-fetching entity graphs is a **read-path architectural technique**, not merely swapping return types from `List<Entity>` to `List<Dto>`.

A solid implementation upholds these principles:

1. **Separate listing read use cases from aggregate-editing use cases**; return scalar DTOs whenever views only display data.
2. **Use JPQL constructor projections** (or an equivalent projection mechanism) to fetch strictly required columns.
3. **JOIN to-one associations for needed scalars** rather than hydrating whole Customer entities just for a name.
4. **Paginate root rows in the database** via `setFirstResult`/`setMaxResults` or `Pageable` with deterministic ordering.
5. **Never pair pageable collection fetch joins to patch N+1**, avoiding row multiplication and in-memory pagination hazards.
6. **When to-many data is needed, page root IDs first and aggregate/fetch strictly for those IDs**, avoiding loading thousands of child entities for a few metrics.
7. **Restore original page order** when querying details with `IN :ids`.
8. **Enforce identical filters and authorization scope in the count query**; avoid fetch joins and avoid counting multiplied join rows as roots.
9. **Use Slice or keyset pagination** when totals are unnecessary or deep offsets degrade.
10. **Cap page sizes, validate sorts/filters, bind parameters, and source tenant IDs from trusted contexts**.
11. **Never lean on Open Session in View or read-only hints** to mask over-fetching.
12. **Measure JDBC executions, returned rows, entity loads, and end-to-end latency**, not SQL statement counts alone.
13. **Test against production-equivalent DBMSs and migrations** whenever SQL dialect or constraints matter.
14. **Cover negative and edge cases**: empty pages, out-of-range pages, timestamp ties, null associations, 0 lines, duplicate child rows, tenant isolation, and concurrency.
15. **Make DTOs an explicit API contract**, never letting entity proxies or serialized `PageImpl` internals dictate your wire format.

A concise formula for read-list endpoints:

```text
Filter safely
    -> Sort deterministically
    -> Page root data in DB
    -> Project only needed columns
    -> Aggregate children only for page IDs if required
    -> Count only when needed
    -> Return stable DTO response
    -> Measure and regression-test SQL
```

The desired outcome is not merely "a page of 20 items", but ensuring **the database processes only the necessary slice, the ORM hydrates zero unused graphs, responses trigger no hidden queries, and pagination stays accurate as entity relationships grow complex**.
