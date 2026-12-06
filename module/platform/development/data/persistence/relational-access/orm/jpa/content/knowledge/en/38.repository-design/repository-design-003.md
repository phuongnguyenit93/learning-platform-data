# Choosing Between Entities, DTOs, and Aggregate Results in JPA Repository Design

A repository in a Java application using JPA can return a `PurchaseOrder` entity, an `OrderListRow` DTO, a `Long`, a `BigDecimal`, a group of metrics like `StatusSummary`, or a page of data `Page<OrderListRow>`. Those return types do not differ merely in syntax. They express **the purpose of the operation**, **the transaction boundary**, **the volume of data fetched from the database**, **the data contract for callers**, and **the risk of accidental mutation or data leakage**.

For example, the same orders table serves three distinct requirements:

- **Confirming an order:** requires loading the stateful entity and applying business rules before writing. An **entity/aggregate root** may be appropriate.
- **Displaying an order list:** only needs ID, status, customer name, and total amount. A **DTO projection** is usually better than returning the entire entity.
- **Plotting a revenue chart:** needs order count and total revenue by status/month. An **aggregate result** from `COUNT`/`SUM`/`GROUP BY` is the natural choice.

The lesson **"Choosing Between Entities, DTOs, and Aggregate Results"** belongs to the **Repository Design** chapter, **Data Persistence Relational Access ORM JPA** module. It builds an intentional framework for choosing return types, accompanied by JPQL, Criteria API, Spring Data JPA, native SQL, pagination, testing, and common pitfalls.

> **Key takeaway:** Repositories should neither always return entities nor always return DTOs. Choose the return type based on **usage intent**: whether you need to manipulate domain state, simply read a data projection, or compute metrics across multiple rows.

---

## 1. What Responsibilities Does a Repository Handle?

In application architecture, a repository typically hides details of retrieving and persisting business objects.

An illustrative interface:

```java
public interface OrderRepository {
    Optional<PurchaseOrder> findOwnedOrder(
        UUID tenantId, Long orderId
    );

    void save(PurchaseOrder order);

    List<OrderListRow> findRecentOrderRows(
        UUID tenantId, int limit
    );

    List<StatusSummary> summarizeByStatus(
        UUID tenantId
    );
}
```

Three branches of responsibility:

1. **Command-side persistence**: loading and saving aggregates/entities for business processing.
2. **Read/query projection**: returning data shaped for a specific view or use case.
3. **Aggregate/reporting query**: returning database-computed metrics.

One interface can hold all three in a small application. As the codebase grows, it can be split into:

```text
OrderCommandRepository
OrderReadRepository
OrderReportingRepository
```

This is a design choice, not a mandatory JPA requirement. More important than interface names are **the contracts and boundaries expressed by return types**.

## 2. Three Primary Return Choices

| Option | Representative | When to use |
|---|---|---|
| **Entity** | `PurchaseOrder`, `Optional<PurchaseOrder>` | Need domain behavior, dirty checking, relationships, lock/version |
| **DTO / projection** | `OrderListRow`, `OrderDetailView` | Reading for API/UI, fetching only needed fields, decoupling persistence model |
| **Aggregate result** | `Long`, `BigDecimal`, `StatusSummary` | Count, sum, avg, min/max, group by, KPIs, dashboards |

An **aggregate result** can itself be a **DTO** designed for statistics. The table's categorization reflects *query intent*, not two mutually exclusive Java class concepts.

## 3. Do Not Confuse the Two Meanings of "Aggregate"

In Domain-Driven Design (DDD):

- An **aggregate** is a cluster of entities and value objects forming a consistency boundary.
- An **aggregate root** is the business entry point for access and mutation, such as `PurchaseOrder`.

In SQL/JPQL:

- An **aggregate function** is `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`.
- An **aggregate query result** is a scalar metric or grouped summary such as monthly revenue.

These two meanings are independent:

```text
DDD aggregate root:
    PurchaseOrder ── OrderLine ── Money

SQL aggregate result:
    status=PAID, count=21, total=50_000_000
```

Do not return `PurchaseOrder` just because a task mentions "aggregate"; conversely, do not assume every `SUM` represents a DDD aggregate.

## 4. Return Types Are Part of Architecture

Compare:

```java
PurchaseOrder getOrder(Long id);
```

and:

```java
Optional<OrderDetailView> getOrderDetail(
    UUID tenantId, Long id
);
```

The first method suggests the caller receives an entity with a JPA lifecycle. The second clearly signals a read model and the possibility of absence.

The two signatures create very different expectations regarding:

- Who is permitted to mutate data?
- How completely is the data loaded?
- Must a transaction/persistence context remain open?
- Can it be returned directly via REST serialization?
- Can callers assume all fields belong to the output contract?
- Are all entity properties actually needed?

Therefore, return-type design should happen **before writing the JPQL statement**.

## 5. Initial Decision Flowchart

```mermaid
flowchart TD
    A[Use case calls Repository] --> B{Need to mutate domain state?}
    B -->|Yes| C[Load aggregate/entity with fetch and lock plan]
    B -->|No| D{Need per-record data?}
    D -->|Yes| E[DTO projection / read model]
    D -->|No| F{Need metrics across multiple records?}
    F -->|Yes| G[Scalar or grouped aggregate result]
    F -->|No| H[Existence / ID / lightweight projection]
    C --> I[Transaction + domain invariants + save/flush]
    E --> J[Authorization + pagination + output contract]
    G --> K[Count/sum/grouping + time range + consistency]
    H --> L[Boolean / Optional / identifiers]
```

This flowchart is a practical default, not a ban on exceptions. For instance, reading an entity to verify an invariant without mutating it can still make sense; a read-heavy service might use DTOs for nearly all queries.

---

# Part I — Understanding Entities Before Returning Them

## 6. A JPA Entity Is More Than a POJO

An object managed by `EntityManager` can participate in:

- **Persistence context** and first-level identity map.
- **Dirty checking** and automatic flushing.
- **Lazy loading** via proxies and collections.
- **Entity lifecycle callbacks**.
- **Optimistic locking** with `@Version`.
- **Cascades** and association management.
- **Transaction-scoped unit of work**.

Therefore, returning `PurchaseOrder` to a caller differs fundamentally from returning an immutable `OrderListRow` record.

## 7. Sample Entity: PurchaseOrder

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private UUID tenantId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public void confirm() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW orders may be confirmed"
            );
        }

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Order must have at least one line"
            );
        }

        status = OrderStatus.CONFIRMED;
    }

    public Long getId() { return id; }
    public UUID getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() {
        return List.copyOf(lines);
    }
}
```

```java
public enum OrderStatus {
    NEW, CONFIRMED, CANCELLED
}
```

`List.copyOf(lines)` returns a list preventing structural modification through that reference, though it does not make the inner `OrderLine` instances immutable. Domain methods should own adding and removing lines to uphold invariants.

## 8. When Is Returning an Entity Most Appropriate?

A typical case:

```java
@Transactional
public void confirmOrder(
        UUID trustedTenant,
        Long orderId
) {
    PurchaseOrder order =
        orderRepository.findOwnedForUpdate(
            trustedTenant, orderId
        ).orElseThrow(OrderNotFoundException::new);

    order.confirm();
}
```

Inside the transaction, the entity is managed and its state changes via a domain method. JPA can flush changes when the transaction finishes. `@Version` detects concurrent modifications.

Calling `save()` on an already-managed entity is not strictly necessary just for dirty checking to work; understand the semantics of your repository and framework.

Benefits:

- Domain invariants live inside the entity/aggregate root.
- Optimistic or pessimistic locking can be used.
- A single consistent unit of work.
- Avoids mapping a DTO back into an entity just to perform an update.

## 9. Returning an Entity Does Not Mean Every Field Is Editable

An entity with public setters for `tenantId`, `status`, and `totalAmount` lets callers bypass domain rules.

Good design practices:

- Expose behavior-revealing methods: `confirm()`, `cancel()`, `changeAddress()`.
- Limit public setters on invariant-sensitive fields.
- Never bind request JSON directly into an entity and call `merge()`.
- Enforce authorization in the application service before allowing mutation.
- Enforce appropriate transactions and locking.

**Returning an entity to a command-side service enables controlled domain manipulation**, not arbitrary field editing.

## 10. Managed, Detached, and Transient Entities

Three critical states:

| State | Practical meaning |
|---|---|
| Transient/new | Object not yet in a persistence context and not persisted |
| Managed | Tracked by EntityManager and eligible for dirty checking |
| Detached | Has an existing identity but is no longer managed by that context |

Example:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class, id
);

em.detach(order);

// 'order' is no longer dirty-checked by em.
```

When a service returns an entity outside its transaction, the entity can become detached depending on context scope. Callers must never assume changes to Java objects will automatically persist.

## 11. Returning Entities Over REST Is Risky by Default

Anti-pattern:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder getOrder(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
```

Problems:

- The JSON serializer may traverse lazy associations and throw `LazyInitializationException`.
- If OSIV is enabled, the serializer can trigger extra queries/N+1 outside service logic.
- Cascading or circular relationships can cause infinite recursion.
- Newly added fields like `internalNote` can be exposed unintentionally.
- Large object graphs cause uncontrolled payloads.
- The API contract becomes tightly coupled to the persistence model.

Normally, map entities to a **response DTO** inside the application service or query directly into a DTO projection.

## 12. Open Session in View Is Not an API Strategy

In some Spring configurations, Open Session/EntityManager in View keeps the persistence context open until view rendering finishes.

While that lets serializers lazy-load fields, it fails to address:

- Selecting exact fields for the API response.
- Authorizing nested associations.
- N+1 queries.
- Request latency and connection/resource pressure.
- Transaction semantics when queries execute outside the service transaction.

**Never use OSIV as a substitute for designing fetch plans and read DTOs.**

## 13. `@Transactional(readOnly = true)` Does Not Make Entities Immutable

A Spring method:

```java
@Transactional(readOnly = true)
public PurchaseOrder findForDisplay(Long id) {
    return repository.findById(id).orElseThrow();
}
```

provides read-only hints/optimizations depending on the transaction manager and provider, yet this annotation must not be interpreted as **security enforcement or physical immutability**.

It does not automatically:

- Restrict JSON fields.
- Block all native/JDBC UPDATEs at the DB.
- Guarantee entities cannot be mutated after detaching.
- Guarantee other transactions do not alter rows.
- Replace database read-only privileges.

When callers only need a view, returning a DTO is usually much clearer.

## 14. Entity Identity Map: Benefits and Limits

Within a single persistence context:

```java
PurchaseOrder a =
    em.find(PurchaseOrder.class, 101L);

PurchaseOrder b =
    em.find(PurchaseOrder.class, 101L);

assertSame(a, b);
```

When a record is already managed, two reads return the same object reference under JPA's identity guarantee.

This aids command-side consistency, yet:

- An external writer updating the DB will not automatically refresh object `a`.
- DTO projections do not carry entity identity semantics.
- Never share an `EntityManager` across threads.
- Never reuse an `EntityManager` from one tenant for another.
- Never treat the first-level cache as a general application cache.

## 15. Dirty Checking Is the Reason to Choose Entities for Writes

```java
@Transactional
public void updateOrderTotal(Long id, BigDecimal newTotal) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class, id
    );

    order.recalculateTotal(newTotal);
    // Flush/commit synchronizes state if the operation is valid.
}
```

In this example, `recalculateTotal()` is assumed to exist and perform business invariant checks. The main point: **managed entities are change-tracked**, eliminating the need for callers to receive a DTO and map it back just to update.

However, for bulk updates across millions of rows, loading millions of managed entities to mutate one by one is prohibitively expensive; bulk SQL/JPQL and a command-specific repository operation may fit better.

## 16. When Should a Read Query Not Return an Entity?

Warning signs:

- The controller/UI only needs a few fields.
- The query returns a multi-row paginated list.
- Returning the entity carries a large lazy graph.
- The read operation needs no domain methods.
- The public response contract must stay stable across JPA refactors.
- Sensitive or role-dependent fields exist.
- Data spans multiple entities without needing a managed graph.
- The query reads from a report or materialized view.
- Consumers need an immutable snapshot.

In these cases, consider a **DTO/read model**.

---

# Part II — DTOs and Projections for Read-Side Repositories

## 17. What Is a DTO?

A **Data Transfer Object** is a data structure shaped to transport results for a caller's needs, with no obligation to mirror a full JPA entity.

Example:

```java
package com.example.orders.read;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderListRow(
    Long orderId,
    OrderStatus status,
    String customerName,
    BigDecimal totalAmount,
    Instant createdAt
) {}
```

A Java `record` is convenient because:

- Its constructor explicitly defines fields.
- Accessors and `equals/hashCode/toString` are generated.
- Record components are final at the record level.
- Easy to assert in tests.
- Contains no JPA lifecycle or lazy proxies.

Note: `record` provides **shallow** immutability; if a component is a mutable list or object, its internal state can still change. Choose component types or defensive copies when needed.

## 18. How Do DTOs Differ from Entities?

| Aspect | JPA Entity | DTO |
|---|---|---|
| JPA managed state | Yes when managed by EntityManager | No |
| Dirty checking | Yes for managed entities | No |
| Lazy loading | Possible | No automatic JPA lazy associations |
| Purpose | Domain lifecycle/persistence | Read/API transfer |
| Output fields | Model-driven, potentially broad | Use-case-driven |
| API serialization | Requires careful control | Usually easier to control |
| Type stability on schema change | Not guaranteed | Can be decoupled |
| Mapping cost | Provider hydrates entity | Projection/mapper |
| Business behavior | May contain methods/invariants | Usually none |
| Lock/version | May have `@Version` | Holds only a snapshot if selected |

Choosing DTOs is not because entities are "bad," but because **read paths and write paths have different requirements**.

## 19. DTOs via Mapping from Entities

Simple approach:

```java
@Transactional(readOnly = true)
public OrderListRow getRow(UUID tenantId, Long id) {
    PurchaseOrder order =
        orderRepository.findByIdAndTenantId(
            id, tenantId
        ).orElseThrow();

    return new OrderListRow(
        order.getId(),
        order.getStatus(),
        order.getCustomer().getName(),
        order.getTotalAmount(),
        order.getCreatedAt()
    );
}
```

Advantages:

- Easy to reuse entity/domain services.
- Clear Java mapping code.
- Suitable when reading a single already-loaded aggregate.

Disadvantages:

- Loads more entity state than the DTO needs.
- `getCustomer()` can trigger a lazy query.
- For a list of N rows, mapping can trigger N+1 queries.
- Mapping may depend on an open transaction.
- Misses column-selection efficiency if JPA hydrates the entire entity.

For a small detail view, mapping entity → DTO can be completely reasonable. For large lists, direct projections are usually worth considering.

## 20. JPQL Constructor Projection

```java
List<OrderListRow> rows = em.createQuery(
    """
    select new com.example.orders.read.OrderListRow(
        o.id,
        o.status,
        c.name,
        o.totalAmount,
        o.createdAt
    )
    from PurchaseOrder o
    left join o.customer c
    where o.tenantId = :tenant
    order by o.createdAt desc, o.id asc
    """,
    OrderListRow.class
)
.setParameter("tenant", trustedTenantId)
.getResultList();
```

Advantages:

- Selects the exact fields needed.
- DTO is constructed directly from query results, not as a managed entity.
- Ideal for lists and reports.
- Avoids lazy-loading customer afterward just to get the name.

Limitations:

- Constructor argument types and order must match.
- Fully qualified class names (FQCNs) must typically be spelled out in JPQL.
- JPQL is not raw SQL table/column syntax.
- Nested collections do not automatically populate cleanly inside a list DTO.
- Projections do not enforce tenant/authorization automatically if the query omits predicates.

## 21. Constructor Mismatch Is a Bug Worth Testing

If the DTO is:

```java
record OrderListRow(
    Long id,
    OrderStatus status,
    String customerName,
    BigDecimal total,
    Instant createdAt
) {}
```

and JPQL accidentally selects `o.totalAmount` in the `customerName` slot, the query will either fail mapping or silently misassign fields sharing the same type.

An integration test must execute the real query and assert exact values:

```text
orderId=102
status=CONFIRMED
customerName="Alice"
totalAmount=200.00
createdAt=...
```

Never test only that the returned list is non-empty.

## 22. Criteria DTO Projection

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderListRow> cq =
    cb.createQuery(OrderListRow.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

cq.select(cb.construct(
    OrderListRow.class,
    order.get("id"),
    order.get("status"),
    customer.get("name"),
    order.get("totalAmount"),
    order.get("createdAt")
));

cq.where(cb.equal(
    order.get("tenantId"), trustedTenantId
));

cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.asc(order.get("id"))
);

List<OrderListRow> rows =
    em.createQuery(cq).getResultList();
```

Criteria's strength is cleanly composing typed/allowlisted dynamic filters. It is not automatically safe if code calls `root.get(rawClientField)` or interpolates user-supplied query fragments.

## 23. Spring Data JPA Class-Based Projections

A repository interface:

```java
public interface OrderJpaRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        """
        select new com.example.orders.read.OrderListRow(
            o.id,
            o.status,
            c.name,
            o.totalAmount,
            o.createdAt
        )
        from PurchaseOrder o
        left join o.customer c
        where o.tenantId = :tenant
        """
    )
    Page<OrderListRow> findOrderRows(
        @Param("tenant") UUID tenantId,
        Pageable pageable
    );
}
```

When using dynamic sorting from `Pageable`, the service must translate public sort names through a server allowlist; never accept `Sort.by(untrustedField)` verbatim.

For queries with complex joins, a separate `countQuery` may be needed so `Page` computes totals accurately. Test on your target Spring Data/JPA version, especially with `DISTINCT` or to-many joins.

## 24. Spring Data Interface Projections

```java
public interface OrderSummaryView {
    Long getId();
    OrderStatus getStatus();
    BigDecimal getTotalAmount();
}
```

Repository:

```java
List<OrderSummaryView> findByTenantIdAndStatus(
    UUID tenantId,
    OrderStatus status
);
```

Spring Data can generate proxy projections matching supported properties.

Advantages:

- Minimal boilerplate.
- Works with derived query methods.
- Fits simple read models well.

Caveats:

- Nested projections across associations can cause queries to fetch more data than expected depending on framework/query shape.
- Not all expressions or properties map identically.
- Interface getter names/aliases form the contract.
- Some open projections using SpEL may materialize the target entity and lack the column-selection optimization of closed projections.
- Avoid exposing entity references through projection interfaces.

**Do not assume interface projections are faster than constructor DTOs merely because they take less code.**

## 25. Dynamic Projections

Spring Data supports methods like:

```java
<T> List<T> findByTenantId(
    UUID tenantId,
    Class<T> type
);
```

Callers pick the projection type in code:

```java
List<OrderSummaryView> views =
    repo.findByTenantId(
        tenantId, OrderSummaryView.class
    );
```

Useful when one query family serves multiple read shapes. However:

- Never accept `Class<T>` from external input without an allowlist.
- Do not turn a generic repository into an arbitrary entity-field-querying endpoint.
- Test each actual projection type.
- For differing permissions, still enforce authorization and projection policies.

## 26. Should Tuple and Object[] Become Public Return Types?

JPQL:

```jpql
select o.id, o.totalAmount
from PurchaseOrder o
```

can return `Object[]`; Criteria offers `Tuple`.

They are convenient inside the data access layer, yet poor public application contracts:

- `row[0]` depends on positional index.
- Type casting is error-prone.
- No explicit field names in the Java API.
- Query refactors easily introduce runtime bugs.

Example:

```java
List<Tuple> tuples = em.createQuery(
    cb.createTupleQuery()
        // ... select alias expressions ...
).getResultList();
```

Inside the repository implementation, convert `Tuple` into a typed DTO. Never return `Tuple` to controllers and force them to know JPA aliases.

## 27. DTO Projections Do Not Equal a Read-Only DB

A DTO query only reads data, yet:

- It may execute within a non-read-only transaction.
- It could rely on native SQL side effects if misused.
- It does not automatically apply `@Transactional(readOnly=true)`.
- It does not make the database immutable.
- It does not protect tenants if `WHERE` omits guards.

A DTO is a **result contract**, not a complete security or transaction policy.

## 28. Per-Use-Case DTOs, Not One Universal DTO

An inefficient design:

```java
public record OrderDto(
    Long id,
    OrderStatus status,
    BigDecimal total,
    CustomerDto customer,
    List<OrderLineDto> lines,
    List<PaymentDto> payments,
    List<AuditDto> audits,
    ...
) {}
```

reused across lists, details, and admin exports causes over-fetching and lots of nullable fields.

Instead, separate them:

```text
OrderListRow
OrderDetailView
OrderInvoiceView
OrderAdminView
OrderSearchDocument
```

Each DTO serves a specific need and access scope. Nested value DTOs can be reused as long as the graph does not turn into an entity mirror.

## 29. Snapshot Semantics of DTOs

A DTO is a snapshot of values at query time. If the entity changes afterward:

```text
10:00 read OrderListRow(status=NEW)
10:01 another transaction confirms Order
10:02 DTO still has status=NEW
```

This is not necessarily a bug; UIs and read models normally accept per-request snapshots.

If a client prepares to write based on stale DTO data, combine with:

- Entity version or ETag.
- Domain state revalidation inside the write transaction.
- Optimistic concurrency control.
- Conflict responses when preconditions no longer hold.

**A DTO snapshot does not grant write authority based on stale state.**

---

# Part III — Aggregate Results: Scalars, Grouped Results, and Read Models

## 30. Aggregate SQL Returns Non-Entity Data

A dashboard asks:

> "How many confirmed orders does tenant ACME have, and what is their total value?"

There is no need to load 50,000 Orders into Java just to run:

```java
orders.stream().filter(...).count();
```

Usually, aggregate directly in the database:

```jpql
select count(o), sum(o.totalAmount)
from PurchaseOrder o
where o.tenantId = :tenant
  and o.status = :status
```

The database computes the result over the row set and returns minimal data.

## 31. Returning a Scalar When the Contract Needs One Number

Spring Data example:

```java
long countByTenantIdAndStatus(
    UUID tenantId,
    OrderStatus status
);
```

The caller asks for a count; `long` is clear enough.

Or JPQL:

```java
long count = em.createQuery(
    """
    select count(o)
    from PurchaseOrder o
    where o.tenantId = :tenant
    """,
    Long.class
)
.setParameter("tenant", tenantId)
.getSingleResult();
```

No "OrderCountEntity" is needed. A scalar result can be wrapped in a service response if timestamps, scope, or metadata are also required.

## 32. COUNT Is Not `List.size()`

```java
List<PurchaseOrder> orders =
    repository.findAllByTenantId(tenantId);

int count = orders.size();
```

Compared to:

```java
long count =
    repository.countByTenantId(tenantId);
```

Loading a List:

- Can materialize vast numbers of entities.
- Incurs memory, CPU, and cache overhead.
- Risks lazy associations/N+1 if accessed accidentally.
- Counts only loaded data, potentially truncated by pagination.

A `COUNT` query lets the database count; pick accurate predicates and understand transaction isolation. When exact counts matter under concurrent writes, count is still a transaction-scoped snapshot.

## 33. SUM on BigDecimal

```java
BigDecimal total = em.createQuery(
    """
    select sum(o.totalAmount)
    from PurchaseOrder o
    where o.tenantId = :tenant
      and o.status = :status
    """,
    BigDecimal.class
)
.setParameter("tenant", tenantId)
.setParameter("status", OrderStatus.CONFIRMED)
.getSingleResult();
```

With a `BigDecimal` persistent field, `SUM` returns the corresponding type under JPA semantics.

However, **SUM over an empty set normally returns null**, not `BigDecimal.ZERO`. Code must explicitly define the contract.

## 34. Normalizing Empty SUM Results

There are two approaches.

**In the application layer:**

```java
BigDecimal normalized =
    total != null ? total : BigDecimal.ZERO;
```

**Or inside the query:**

```jpql
select coalesce(sum(o.totalAmount), :zero)
from PurchaseOrder o
where o.tenantId = :tenant
```

binding `zero = BigDecimal.ZERO`. Query compatibility and type inference must be tested per provider.

Choose:

- `NULL` if "no data yet" differs from "sum equals 0."
- `ZERO` if the dashboard contract explicitly wants 0 when no rows match.

Do not let some services convert NULL while others throw NPEs.

## 35. Result Types of Aggregate Functions

In JPA/JPQL, common rules include:

| Function | Typical result type |
|---|---|
| `COUNT` | `Long` |
| `SUM` on integer fields | `Long` per standard integral promotion |
| `SUM` on `BigInteger` | `BigInteger` |
| `SUM` on floating-point fields | `Double` |
| `SUM` on `BigDecimal` | `BigDecimal` |
| `AVG` | `Double` |
| `MIN` / `MAX` | Type of the aggregated expression |

Do not cast results blindly to `Integer` just because a table currently has few rows. With native SQL, numeric scalar types also depend on the driver/DBMS and require real testing.

## 36. AVG and Currency

To compute "average order value":

```jpql
select avg(o.totalAmount)
from PurchaseOrder o
where o.tenantId = :tenant
```

`AVG` in JPQL typically returns `Double`, not `BigDecimal`, introducing floating-point representation error.

For financial calculations requiring strict precision and rounding, consider:

- Computing `SUM(BigDecimal)` and `COUNT(Long)` and dividing via `BigDecimal.divide(..., scale, RoundingMode)` in the service.
- Or native SQL `AVG(NUMERIC)` with verified casts/type mapping on the target DB.
- Never mixing multiple currencies into a single average.
- Defining the rounding mode in the business contract.

Example:

```java
BigDecimal average =
    count == 0L
        ? BigDecimal.ZERO
        : total.divide(
            BigDecimal.valueOf(count),
            2,
            RoundingMode.HALF_UP
        );
```

Numbers and rounding here are illustrative; financial rounding depends on business requirements.

## 37. Grouped Aggregate Results

A report:

```text
status       count     total
NEW          12        1_000_000
CONFIRMED    21        5_500_000
CANCELLED     3          120_000
```

cannot be modeled cleanly with one `Long` or an Order entity. Create a semantically clear DTO:

```java
public record StatusSummary(
    OrderStatus status,
    Long orderCount,
    BigDecimal totalAmount
) {}
```

## 38. JPQL Constructor Projection for GROUP BY

```java
List<StatusSummary> summaries = em.createQuery(
    """
    select new com.example.orders.read.StatusSummary(
        o.status,
        count(o),
        sum(o.totalAmount)
    )
    from PurchaseOrder o
    where o.tenantId = :tenant
    group by o.status
    order by o.status
    """,
    StatusSummary.class
)
.setParameter("tenant", trustedTenantId)
.getResultList();
```

Advantages:

- The DB groups the rows.
- Java receives typed rows.
- Avoids exposing raw `Object[]` to services.
- Explicitly scoped by tenant.

Limitation: **a status with zero rows will not appear** in the grouped result. Dashboards may need to backfill missing statuses with zeros if required by the contract.

## 39. GROUP BY Does Not Return Empty Groups

Suppose a tenant has no `CANCELLED` Orders.

Query:

```jpql
select o.status, count(o)
from PurchaseOrder o
where o.tenantId = :tenant
group by o.status
```

will not automatically generate `CANCELLED → 0`.

The service can:

1. Initialize a map of all enum statuses with zero.
2. Overwrite entries for statuses returned by the query.
3. Return a dashboard DTO in fixed order.

Or use a reference table, outer joins, or native SQL depending on requirements.

Distinguish **absent group** from **group with count=0** in the contract.

## 40. Time-Bucketed Aggregation

Monthly report:

```text
month       orderCount      revenue
2026-01     120             18_500_000
2026-02     135             22_100_000
```

Standard JPQL lacks a single month-extraction function that is completely portable across all DBs/providers/versions, so options include:

- Grouping by a persisted normalized `businessMonth` or date dimension.
- Calling a provider/dialect-supported function and testing it.
- Native SQL using `date_trunc` or database-specific expressions.
- Using a materialized or reporting table updated by a pipeline.

When time buckets affect billing or business cutoffs, lock down **timezone, calendar, and inclusive/exclusive boundaries** before coding.

## 41. Aggregate Results Can Combine Multiple Metrics

Example:

```java
public record OrderDashboard(
    long totalOrders,
    long confirmedOrders,
    BigDecimal confirmedRevenue,
    Instant asOf
) {}
```

The repository can return an internal `OrderAggregateValues`:

```java
public record OrderAggregateValues(
    Long totalCount,
    Long confirmedCount,
    BigDecimal confirmedRevenue
) {}
```

The application service then adds `asOf`, scope, or visibility context when building the API DTO.

Do not cram every dashboard field into one giant query if readability or transaction consistency suffers; yet when multiple metrics require the same database snapshot, design the query strategy carefully.

## 42. Conditional Aggregation and Portability

Some reports use SQL:

```sql
SELECT
    COUNT(*) AS total_count,
    SUM(CASE WHEN status = 'CONFIRMED' THEN 1 ELSE 0 END)
      AS confirmed_count,
    SUM(CASE WHEN status = 'CONFIRMED'
             THEN total_amount ELSE 0 END)
      AS confirmed_revenue
FROM purchase_orders
WHERE tenant_id = :tenant;
```

This is illustrative SQL. When using JPQL/Criteria `CASE` expressions, verify type inference and provider support. With native SQL, test aliases, JDBC numeric types, and empty-set behavior.

Map results into a typed summary/DTO rather than passing `Object[]` across layers.

## 43. COUNT with JOIN Can Be Wrong

An Order has three OrderLines. Query:

```jpql
select count(o)
from PurchaseOrder o
join o.lines l
where o.tenantId = :tenant
```

counts **joined rows**, not necessarily distinct Orders.

If the dashboard asks "how many orders have at least one line?", use:

```jpql
select count(distinct o.id)
from PurchaseOrder o
join o.lines l
where o.tenantId = :tenant
```

or an appropriate `EXISTS` predicate.

Test fixtures must include Orders with 0, 1, and multiple Lines to catch multiplied counts.

## 44. Aggregating Across a To-Many JOIN Can Multiply Revenue

A serious bug:

```jpql
select sum(o.totalAmount)
from PurchaseOrder o
join o.lines l
where o.tenantId = :tenant
```

If Order#101 has `total=100` and 3 Lines, the sum adds 100 three times.

`SUM(DISTINCT o.totalAmount)` **is not a general fix**: two distinct Orders with the same amount will collapse incorrectly.

Common solutions:

- Aggregate on root `PurchaseOrder` without joining to-many when unnecessary.
- Use `EXISTS` to filter Orders by Line criteria.
- Use subqueries or pre-aggregation by Order ID when required.
- For complex reports, use tested native SQL CTEs/groupings.

This is the critical difference between **counting rows** and **aggregating by business entity identity**.

## 45. DISTINCT Does Not Fix Every Aggregation

```sql
SUM(DISTINCT total_amount)
```

deduplicates **numeric values**, not duplicate joined rows per Order ID.

For two Orders:

```text
Order#1 total=100
Order#2 total=100
```

the true sum is 200, while `SUM(DISTINCT total_amount)` returns 100.

Before choosing `DISTINCT`, ask what the **unit of aggregation** is: row, Order, Line, Customer, Payment, or Product?

## 46. Aggregate Results Are Not Dirty-Checked by JPA

```java
StatusSummary summary =
    repository.summarize(...).get(0);
```

`summary` is a computed result, not a managed entity.

If a caller constructs a new summary with a different total, **no database state changes automatically**. Never build APIs that let clients PUT a summary to update underlying Orders unless it is a carefully designed dedicated business command.

## 47. Aggregate Results Are Point-in-Time Snapshots

Immediately after the query returns:

```text
Confirmed revenue = 5_500_000
```

another transaction may confirm another Order.

Thus a dashboard is a **snapshot at a given time/isolation**, not a permanent constant.

Depending on needs:

- **Strong transactional consistency:** use an appropriate transaction/isolation level and understand snapshot semantics.
- **Near-real-time metrics:** query directly or apply a materialized view refresh policy.
- **Eventually consistent analytics:** outbox/CDC/warehouse with documented latency.

Return types like `OrderDashboard` should expose measurement time, such as `asOf` or `lastUpdatedAt`, when needed.

## 48. When to Use a Read Model / Materialized View?

When a dashboard requires:

- Hundreds of millions of Orders.
- Multi-table aggregations with complex joins.
- Historical monthly charts.
- High-frequency, low-latency queries.
- Source data mutating many times per second.

Running `SUM/GROUP BY` on OLTP tables on every request can be too costly.

You can design:

```text
Order transaction
    → Outbox / CDC
    → Analytics projection updater
    → order_daily_stats
    → Reporting repository
```

The report repository returns `DailySalesSummary` from the precomputed summary table. Ensure idempotent updates, backfill/reconciliation, and clearly documented lag.

---

# Part IV — Designing Interfaces Returning Clear Semantics

## 49. `Optional<Entity>` for Lookups That May Be Absent

Instead of:

```java
PurchaseOrder findById(Long id); // Might be null?
```

a clear contract:

```java
Optional<PurchaseOrder> findByIdAndTenantId(
    Long id, UUID tenantId
);
```

The caller decides:

```java
PurchaseOrder order = repository
    .findByIdAndTenantId(id, tenantId)
    .orElseThrow(OrderNotFoundException::new);
```

`Optional` clarifies "may not be found," yet:

- Do not wrap every list as `Optional<List<T>>`.
- Do not return `Optional` for `COUNT` aggregates when 0 is valid.
- Do not treat `Optional<entity>` as the sole authorization check if tenant/user scope is untrusted.
- Distinguish not found from DB unavailability; never turn persistence exceptions into `Optional.empty()`.

## 50. `List<T>` for Bounded Sets

```java
List<OrderListRow> findRecentRows(
    UUID tenantId,
    int maxItems
);
```

fits when:

- The result size has a practical upper bound.
- Result ordering is defined.
- Callers process all items in memory.
- Page metadata is unneeded.

Returning an empty list for zero rows is usually clearer than null or `Optional.empty`.

By contrast, `List<PurchaseOrder> findAll()` on a multi-million-row table is not a safe operational contract.

## 51. `Page<T>` When Total Count Is Needed

In Spring Data:

```java
Page<OrderListRow> page =
    readRepository.findOrderRows(
        tenantId,
        PageRequest.of(0, 20, safeSort)
    );
```

`Page<T>` provides page content and metadata such as total elements/pages, usually triggering a count query or framework-specific optimizations.

Appropriate when the UI needs:

- Page numbers.
- Exact total item count.
- Jumping to page N.

Trade-offs:

- `COUNT` can be expensive with joins/filters.
- Count and data queries may observe different snapshots under concurrent writes.
- Deep OFFSETs can be slow.
- Dynamic sorting must use an allowlist.

Do not assume `Page` fits infinite scrolling or activity feeds.

## 52. `Slice<T>` When Only "Is There a Next Page?" Matters

Spring Data `Slice<T>` focuses on:

- Current slice content.
- Whether a next slice exists.

It does not require computing an exact total count like `Page`.

Fits:

- Infinite scrolling.
- Activity feeds.
- Dashboard lists.
- Views where totals are omitted.

Inspect the framework implementation to confirm no count query runs on that code path; custom implementations might still run a `COUNT` manually.

## 53. Keyset/Cursor Pagination for Large Datasets

Offset pagination:

```sql
ORDER BY created_at DESC, id DESC
OFFSET 100000 LIMIT 50;
```

can be expensive and affected by inserts/deletes between requests.

Keyset:

```sql
SELECT id, status, total_amount, created_at
FROM purchase_orders
WHERE tenant_id = :tenant
  AND (
      created_at < :last_created_at
      OR (
          created_at = :last_created_at
          AND id < :last_id
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT :size;
```

The read repository can return:

```java
public record CursorPage<T>(
    List<T> items,
    String nextCursor
) {}
```

Encode/sign cursors if they hold internal data, bind them to the tenant/filter/sort contract, and maintain a **unique stable ordering**.

## 54. When to Use `Stream<T>`?

Some JPA/Spring Data APIs support streaming results:

```java
Stream<OrderListRow> streamForExport(
    UUID tenantId
);
```

This can make sense for very large exports, under strict conditions:

- The database cursor/connection must stay open while the stream is consumed.
- A transaction/lifecycle must enclose consumption.
- The stream must be properly closed, e.g., `try-with-resources`.
- Fetch size and cursor behavior depend on the DB/provider.
- Never return an open stream to a controller to consume after the transaction closes.
- Never use streaming to bypass tenant authorization or export limits.

Conceptual example:

```java
@Transactional(readOnly = true)
public void exportOrders(
        UUID tenantId,
        OrderWriter writer) {

    try (Stream<OrderListRow> rows =
            repository.streamForExport(tenantId)) {
        rows.forEach(writer::write);
    }
}
```

`OrderWriter` is an illustrative abstraction; exceptions, cancellation, and backpressure must be handled per exporter.

## 55. Scalar, Optional, List, Page: Selection Table

| Question | Suggested return type |
|---|---|
| Does this Order exist? | `boolean` / `existsBy...` |
| One Order to mutate status? | `Optional<PurchaseOrder>` |
| One Order detail to display? | `Optional<OrderDetailView>` |
| Short bounded list? | `List<OrderListRow>` |
| Paginated list with total? | `Page<OrderListRow>` |
| Feed needing only `hasNext`? | `Slice<OrderListRow>` or cursor page |
| Total Order count? | `long` |
| Total revenue? | `BigDecimal` or nullable/typed result |
| Stats by status? | `List<StatusSummary>` |
| Multi-metric dashboard? | `OrderDashboard` |
| Very large export? | Streaming/chunked DTO process with transaction control |

These are guidelines; there is no single "one-size-fits-all" return type.

---

# Part V — Designing Repositories Around Commands and Queries

## 56. Command Repositories Return Entities for a Clear Reason

Interface:

```java
public interface OrderCommandRepository {

    Optional<PurchaseOrder> findForDecision(
        UUID tenantId,
        Long orderId
    );

    void add(PurchaseOrder order);
}
```

Service:

```java
@Transactional
public void confirm(
        UUID tenantId,
        Long orderId) {

    PurchaseOrder order =
        commands.findForDecision(tenantId, orderId)
            .orElseThrow();

    permissionPolicy.assertCanConfirm(order);
    order.confirm();
}
```

The repository does not need to expose all table methods when the application service only makes controlled business decisions.

## 57. Read Repositories Need Not Expose Public Entity Types

```java
public interface OrderReadRepository {

    Page<OrderListRow> search(
        UUID tenantId,
        OrderFilter filter,
        Pageable pageable
    );

    Optional<OrderDetailView> findDetail(
        UUID tenantId,
        Long id
    );
}
```

Callers never receive `PurchaseOrder`, so they cannot accidentally rely on dirty checking or lazy entity graphs.

To query the read model directly from the database, implementations can use JPA Criteria, JPQL constructors, Spring Data interface projections, or native SQL.

## 58. Reporting Repositories Express Business Metrics

```java
public interface OrderReportingRepository {

    long countOrders(
        UUID tenantId,
        Instant from,
        Instant before
    );

    BigDecimal sumConfirmedRevenue(
        UUID tenantId,
        Instant from,
        Instant before
    );

    List<StatusSummary> summarizeByStatus(
        UUID tenantId
    );
}
```

Method names should express **units, scope, and business definitions**.

For instance, `sumConfirmedRevenue` must clarify:

- Are refunds deducted?
- Which currency?
- Is "Confirmed" recognized as revenue, or only "Paid"?
- Is the time range by `createdAt`, `paidAt`, or `recognizedAt`?
- Are soft-deleted or test orders excluded?
- Which timezone, cutoff, and tenant?

A SQL-accurate `SUM` can still violate the business definition of revenue.

## 59. Command/Query Separation Does Not Require Two Databases

You can use:

```text
One PostgreSQL Database
    ├── OrderCommandRepository → entities
    ├── OrderReadRepository    → DTOs
    └── ReportingRepository    → grouped results
```

That already provides clean contract separation.

CQRS does not mandate event sourcing, Kafka, or separate read replicas. Split databases or async read models only when scale and consistency needs justify them.

## 60. CQRS Helps Limit Model Coupling

A domain entity can be complex:

```text
Order
    State transitions
    Invariants
    Version
    Lines
    Payment rules
```

While a screen needs:

```text
OrderListRow
    id, status, name, total, createdAt
```

Do not force UIs through the entire domain graph just to display 5 fields. Query models can evolve per screen without polluting domain APIs.

Conversely, never let controllers update an Order by editing a read DTO and calling `merge()`; commands must revalidate state inside their own transaction.

## 61. The Service Layer Coordinates Multiple Queries

A controller may need Order detail + shipping quote + current permissions.

Do not invent one repository method returning an object combining results from every external dependency, since repositories only handle persistence access.

The application service can:

1. Call the order read repository for the DTO.
2. Check permissions.
3. Call other providers/services as appropriate.
4. Assemble the composite API response.

A repository must never become an orchestration service making HTTP calls, publishing messages, or processing payments.

## 62. Avoid Returning EntityManager/Query/Stream Without Ownership

Do not return:

```java
TypedQuery<PurchaseOrder> createQuery(...);
```

to a controller and leave the controller to set filters, tenant, pagination, and transactions.

Prefer having the repository return **executed results** or an internal typed query specification with restricted access. For streams, explicitly define ownership and closing responsibilities.

Return types must not leak persistence framework internals past unnecessary boundaries.

---

# Part VI — Performance: Entities, Projections, and Aggregates

## 63. Entity Hydration Has Overhead

A query `select o from PurchaseOrder o` materializes entity state according to mappings.

Costs can include:

- Allocating entities, proxies, and collection wrappers.
- Persistence context identity entries.
- Snapshot/dirty-checking metadata.
- Loading eager associations per mapping/fetch plan.
- L1/L2 cache interactions.
- Lazy loads when callers access associations.

A few-field DTO projection can avoid much of that overhead.

However, do not claim DTOs are **always faster**: a DTO query with many joins and functions can cost more than a primary-key entity lookup hitting cache. Measure on realistic workloads.

## 64. N+1 When Returning Entity Lists

Anti-pattern:

```java
List<PurchaseOrder> orders =
    repository.findAllByTenantId(tenantId);

for (PurchaseOrder order : orders) {
    String customer =
        order.getCustomer().getName();
}
```

If `customer` is LAZY and uncached, one query for Orders triggers many queries for Customers.

Solutions by use case:

- DTO constructor projection joining needed fields.
- Fetch join on many-to-one for entity reads.
- EntityGraph.
- Batch fetching / provider settings.
- Split ID query + batch load.
- Effective caching if patterns permit.

Never slap `FetchType.EAGER` onto every association, as it often worsens data-loading overhead.

## 65. DTO Projections Often Eliminate List N+1

```jpql
select new com.example.orders.read.OrderListRow(
    o.id, o.status, c.name,
    o.totalAmount, o.createdAt
)
from PurchaseOrder o
left join o.customer c
where o.tenantId = :tenant
```

With a many-to-one join, the query returns one row per Order (assuming valid data integrity and relationship cardinality), eliminating per-Order lazy loads of Customer names.

This is a concrete reason to pick DTOs for list UIs, rather than repeating the slogan "DTOs are always better than entities."

## 66. Fetch Joins When Commands Need an Aggregate Graph

A command needing to inspect OrderLines:

```java
@Query(
    """
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    where o.id = :id
      and o.tenantId = :tenant
    """
)
Optional<PurchaseOrder> findWithLines(
    Long id, UUID tenant
);
```

This is an illustrative Spring Data JPA pattern.

Advantage: fetches Lines needed for invariants in a specific query shape.

Drawbacks:

- To-many joins multiply rows at the SQL level.
- Fetching multiple collections simultaneously causes Cartesian explosion.
- Generally unsuitable with pagination.
- `distinct` has provider-specific behavior and performance implications.
- For huge collections, loading everything to check one invariant may be impractical.

Choose fetch plans per command instead of eager-fetching the entire domain model.

## 67. `@EntityGraph` for Entity Fetch Plans

```java
@EntityGraph(attributePaths = {"customer"})
Optional<PurchaseOrder> findByIdAndTenantId(
    Long id, UUID tenantId
);
```

Spring Data applies the EntityGraph to fetch Customer alongside Order according to provider fetch semantics.

Advantages:

- Keeps the method returning an entity.
- Declares required associations explicitly.
- Avoids relying on callers triggering lazy getters.

However, EntityGraph does not automatically:

- Produce a DTO.
- Prevent all N+1 queries in nested collections.
- Enforce tenant isolation if security predicates are missing.
- Guarantee a single SQL statement across all providers.
- Make entities immutable.

## 68. To-Many Fetch Joins with Pageable Are Error-Prone

A query:

```jpql
select o from PurchaseOrder o
left join fetch o.lines
where o.tenantId = :tenant
order by o.createdAt desc
```

combined with `setFirstResult/setMaxResults` or Spring `Page` can encounter:

- SQL join row expansion.
- In-memory pagination in the provider.
- Missing or duplicate root entities.
- Mismatched count queries.
- Severe performance and memory spikes.

A common strategy:

1. Query **Order IDs** by tenant/filter/sort and page.
2. Batch-load Order details/Lines for those IDs.
3. Reorder the response to match the selected ID order.
4. Or query flat DTO rows and group in the service when datasets are small and bounded.

Always test count, ordering, and cardinality against a real database.

## 69. Returning Entities Is Not the Only Way to Perform Bulk Modifications

For a command:

> "Mark 100,000 old Orders as EXPIRED."

Loading 100,000 managed entities to call `setStatus` is very costly.

A command repository method:

```java
@Modifying
@Query(
    """
    update PurchaseOrder o
    set o.status = :expired
    where o.tenantId = :tenant
      and o.status = :pending
      and o.createdAt < :cutoff
    """
)
int expireOrders(
    UUID tenant,
    OrderStatus pending,
    OrderStatus expired,
    Instant cutoff
);
```

This is bulk JPQL; keep in mind:

- Does not automatically fire per-entity callbacks or dirty checking.
- Does not automatically increment `@Version` like regular entity updates.
- Can leave managed entities and L2 caches stale.
- Must preserve tenant and state preconditions.
- Complex business invariants may not fit bulk shortcuts.

**You do not have to return an entity for every write**, yet bulk commands require explicit semantics.

## 70. Aggregate Queries Let the Database Do What It Does Best

To sum revenue by status:

```java
List<PurchaseOrder> all =
    repository.findAllByTenantId(tenantId);

BigDecimal total = all.stream()
    .filter(o -> o.getStatus() == OrderStatus.CONFIRMED)
    .map(PurchaseOrder::getTotalAmount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

With millions of Orders, this is a suboptimal design.

A `SUM` query leverages indexes, execution engines, and transfers minimal data. Verify correctness and DB plans; never load massive datasets just to sum or count.

## 71. Aggregate Queries Also Have Costs

A `COUNT(*)` on a huge table can be slow, especially when:

- Filters lack indexes.
- Multiple tables are joined.
- High-cardinality `DISTINCT` is used.
- Time ranges are very wide.
- RLS/tenant predicates are difficult to optimize.
- Snapshot consistency is costly.

If the UI only needs "are there more pages?", `Slice` or `exists` can outperform full `COUNT`.

If analytics do not need real-time exact counts, use cached or materialized metrics with clear consistency contracts.

## 72. What Should You Measure?

For the same use case, measure:

- Number of SQL statements.
- Rows scanned and returned.
- p50/p95 response latency.
- Allocations and memory usage.
- Transaction and connection durations.
- N+1 query counts.
- Result payload size.
- Count query cost.
- Cache hit behavior.
- Database `EXPLAIN` plans.

Do not judge solely by Java line counts. A DTO with a longer constructor expression may save dozens of round-trips, or conversely complicate a query unnecessarily.

---

# Part VII — Security and Data Contracts

## 73. Repositories Returning Entities Risk Leaking Sensitive Fields

An entity:

```java
@Entity
class Customer {
    String email;
    String phone;
    String internalRiskNote;
    String billingTokenReference;
}
```

if serialized directly, can accidentally expose newly added fields in the API.

A Read DTO:

```java
public record CustomerPublicView(
    Long id,
    String displayName
) {}
```

makes the output contract explicit, provided that:

- Queries fetch only permitted data.
- Mappers do not leak fields via nested objects.
- Authorization is still enforced.
- Logs and caches do not store sensitive projections out of scope.

DTOs reduce **overexposure** risk, without replacing full security controls.

## 74. Mandatory Tenant Filters for Every Return Type

An entity query:

```jpql
select o from PurchaseOrder o
where o.id = :id
```

can leak another tenant's data.

A DTO query:

```jpql
select new ...OrderListRow(...)
from PurchaseOrder o
```

can leak it too.

An aggregate query:

```jpql
select sum(o.totalAmount)
from PurchaseOrder o
```

can leak **system-wide total revenue** even without returning individual rows.

Every return type must enforce:

```jpql
where o.tenantId = :trustedTenant
```

alongside any object-level or role policies required.

## 75. Counts, Sorts, and Filters Are Inference Channels

A client forbidden from viewing `riskScore` but permitted to filter by it can infer scores via result counts. Likewise, sorting by sensitive fields can leak relative rankings.

When designing repository read methods, review not only selected DTO fields, but also:

- Filterable fields.
- Sortable fields.
- `COUNT`/aggregates.
- Group keys.
- Search suggestions.
- Export scope.
- Cache keys.
- Report granularity.

A summary with zero direct PII can still disclose sensitive numbers.

## 76. Repositories Should Never Trust tenantId from URL/Body

Incorrect:

```java
return repository.findByTenantId(
    request.getTenantId()
);
```

without verifying permissions.

Better:

```java
UUID tenantId = authorizedTenantResolver
    .requireTenant(principal, selectedTenant);

return repository.findOrderRows(
    tenantId, pageable
);
```

`authorizedTenantResolver` must verify membership and roles. If a user accesses multiple tenants, `selectedTenant` is merely a selection within the authorized set.

## 77. Dynamic Filters and Sorts Must Use Allowlists

```java
Sort.by(rawClientField)
```

does not become safe just because the repository returns a DTO.

Use an explicit mapping:

```java
private static final Map<String, String> SORT_FIELDS =
    Map.of(
        "createdAt", "createdAt",
        "total", "totalAmount",
        "id", "id"
    );
```

The service resolves public field names to permitted properties and bounds direction, size, and depth. Never pass raw client property names or SQL expressions into JPQL, Criteria, or native SQL.

## 78. API Response Contracts Differ from Persistence Contracts

An entity might store `BigDecimal totalAmount`, while the API expects:

```json
{
  "orderId": 101,
  "total": {
    "amount": "100.00",
    "currency": "VND"
  }
}
```

Design a DTO matching the API contract instead of forcing the entity to persist data in that JSON layout.

Conversely, a business `Money` value object may fit naturally in the domain model; transforming it to the API shape is an explicit responsibility of the read/service mapper.

Never let JPA annotation edits accidentally break backward compatibility of a public API.

## 79. DTOs Can Be Versioned Independently

For example:

```text
OrderListRowV1: id, status, total
OrderListRowV2: id, status, total, currency, customerName
```

A new public API version can maintain separate queries and mappings.

However, avoid creating dozens of unused DTOs. Balance:

- Public contract stability.
- Reusability.
- Number of query variants.
- Code maintainability.
- Security classification.

## 80. Return Types Should Express Units and Currency

A method:

```java
BigDecimal sumRevenue(UUID tenantId);
```

does not clarify currency, time range, eligible statuses, or monetary units.

A stronger contract:

```java
public record RevenueTotal(
    String currency,
    BigDecimal amount,
    Instant fromInclusive,
    Instant beforeExclusive
) {}
```

If a report spans currencies, group by currency and return `List<RevenueTotal>`; never add VND and USD directly without a conversion policy.

**SQL type accuracy does not equal business unit accuracy.**

---

# Part VIII — Native SQL and Non-Entity Results

## 81. Native SQL Can Return DTOs, but Needs Mapping

Native query:

```sql
SELECT
    o.id AS order_id,
    c.name AS customer_name,
    o.total_amount AS total_amount
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE o.tenant_id = :tenant
ORDER BY o.created_at DESC, o.id ASC;
```

JPA does not automatically know how to populate a full `record OrderListRow` if column names do not match constructor expectations. Options include:

- `@SqlResultSetMapping` + `@ConstructorResult`.
- Provider-specific Hibernate/native transformers.
- Manual `Tuple`/`Object[]` mapping inside the repository implementation.
- Spring Data projection mapping where supported by version/query.
- JDBC row mappers for reporting use cases.

Pick a strategy with a clear type/alias contract and test it against the actual DB dialect.

## 82. `@SqlResultSetMapping` and `ConstructorResult`

Illustrative mapping on a managed entity:

```java
@SqlResultSetMapping(
    name = "OrderTotalRowMap",
    classes = @ConstructorResult(
        targetClass =
            com.example.orders.read.OrderTotalRow.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(
                name = "total_amount",
                type = BigDecimal.class
            )
        }
    )
)
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    // Entity mappings...
}
```

DTO:

```java
public record OrderTotalRow(
    Long orderId,
    BigDecimal totalAmount
) {}
```

Query:

```java
List<OrderTotalRow> rows = em.createNativeQuery(
    """
    select id as order_id,
           total_amount as total_amount
    from purchase_orders
    where tenant_id = :tenant
    order by id
    """,
    "OrderTotalRowMap"
)
.setParameter("tenant", trustedTenantId)
.getResultList();
```

Note: integrate the example annotation into the real entity rather than declaring two `PurchaseOrder` classes in the same project. Test exact aliases, numeric conversions, and null semantics.

## 83. Native Scalar Result Types Depend on the Driver

Native `COUNT(*)`:

```java
Object result = em.createNativeQuery(
    """
    select count(*)
    from purchase_orders
    where tenant_id = :tenant
    """
)
.setParameter("tenant", tenantId)
.getSingleResult();

long count = ((Number) result).longValue();
```

The result may be any `Number` subtype depending on provider and driver. Avoid hard-casting `(Long) result` when supporting multiple dialects.

With `DECIMAL`/`NUMERIC`, `BigDecimal` is common; for raw numeric expressions, test types to prevent precision loss.

## 84. Native Entity Results Differ from DTO Results

```java
List<PurchaseOrder> orders = em.createNativeQuery(
    """
    select *
    from purchase_orders
    where tenant_id = :tenant
    """,
    PurchaseOrder.class
)
.setParameter("tenant", tenantId)
.getResultList();
```

This can hydrate **managed entities** with all mapped columns depending on the provider. Selecting only a subset of columns while requesting an entity `resultClass` can miss ID, version, or association columns and cause errors or invalid behavior.

When the goal is returning report or list rows, return DTOs or native scalars rather than incomplete native entity mappings.

## 85. CTEs and Window Functions Fit Complex Reports

PostgreSQL example:

```sql
WITH ranked AS (
    SELECT
        o.tenant_id,
        o.id,
        o.total_amount,
        ROW_NUMBER() OVER (
            PARTITION BY o.tenant_id
            ORDER BY o.total_amount DESC, o.id ASC
        ) AS rank_in_tenant
    FROM purchase_orders o
    WHERE o.status = 'CONFIRMED'
)
SELECT id, total_amount, rank_in_tenant
FROM ranked
WHERE tenant_id = :tenant
  AND rank_in_tenant <= 10
ORDER BY rank_in_tenant;
```

Result DTO:

```java
public record TopOrderRow(
    Long orderId,
    BigDecimal total,
    Long rank
) {}
```

Test the numeric type of `rank_in_tenant`, tenant partitioning, tie-breakers, and database version.

Native SQL has a legitimate role when expressing analytical queries more clearly or efficiently than JPQL. There is no reason to force an entity return type when the result is not an entity.

---

# Part IX — Transactions, Consistency, and Caching

## 86. Returning Entities Can Depend on an Open Transaction

If a service does:

```java
@Transactional(readOnly = true)
public PurchaseOrder find(Long id) {
    return repository.findById(id).orElseThrow();
}
```

and the controller subsequently calls:

```java
order.getLines().size();
```

the lazy collection may be uninitialized; under Hibernate, this can throw `LazyInitializationException` once the session closes.

Returning a fully constructed DTO before leaving the service removes the caller's need for an open persistence context.

This is a **boundary design reason**, not merely a performance optimization.

## 87. A Detached Entity Is Not a DTO

A detached `PurchaseOrder` still carries:

- Entity identity.
- Mappings and associations.
- Potentially uninitialized lazy proxies.
- Domain methods.
- Version and field state from detach time.

It lacks the contract of a read DTO and risks errors if callers later `merge()` stale state.

Never use `em.detach(entity)` as a shortcut for creating public API DTOs.

## 88. Repository DTO Queries Do Not Isolate Snapshots Automatically

A DTO projection and an entity query running inside a `READ_COMMITTED` transaction can observe committed states at different statements depending on the DB.

If a service executes:

```text
Query 1: count confirmed Orders
Query 2: sum confirmed revenue
```

another transaction may update data between the two queries. The dashboard could display counts and revenue from different logical snapshots.

Consider:

- Returning both metrics in a single SQL query.
- Using an appropriate isolation/snapshot level.
- Defining read-replica lag policies.
- Materialized views with `asOf`.
- Eventual consistency contracts.

Returning a DTO does not create transactional consistency by itself.

## 89. `@Transactional(readOnly=true)` and Read Replicas

A read-side repository may route to a replica. Benefits:

- Offloads the primary database.
- Scales reporting and list queries.

Caveats:

- Replicas can lag.
- A query immediately after a command commit may miss the new state.
- Counts and details from two replicas can disagree.
- Do not use replicas for decisions needing authoritative state if the consistency contract forbids staleness.

Document the **staleness tolerance** of read DTOs and reporting results. Command-side decisions typically require a primary transaction/DB to enforce invariants.

## 90. Caching DTOs Differs from Caching Entities

Caching read DTOs can work well:

```text
key = tenantId + orderId + visibilityScope + projectionVersion
value = OrderDetailView
```

Considerations:

- Cache keys must include tenant.
- If output varies by role, include scope/permission context or avoid shared caches.
- Invalidate when Order or Customer changes.
- Avoid caching stale statuses too long for critical operations.
- Manage serialization versions and TTLs.
- Never place Hibernate managed entities or proxies casually into distributed caches.

JPA L2 cache and Spring/Redis application caches are separate systems; understand both if both are active.

## 91. Aggregate Results Can Be Cached by Time Interval

A report:

```java
RevenueTotal confirmedRevenue(
    UUID tenantId,
    Instant from,
    Instant before
);
```

must include in its cache key:

- Tenant.
- Time range.
- Status/metric definition.
- Currency.
- Visibility.
- Aggregation version.
- Data freshness policy.

An improperly scoped cache key can serve tenant B's revenue to tenant A, even without leaking any individual entity row.

## 92. Native/Bulk Updates Can Make Entities Stale

A native SQL writer updates `purchase_orders` in the same transaction, while an already-managed `PurchaseOrder` retains stale in-memory state.

Tests must verify:

- Calling `flush()` on pending managed changes before bulk operations when appropriate.
- Calling `clear()/refresh()` or opening a new transaction after native/bulk updates.
- `@Version` protocol when updating outside the managed lifecycle.
- Cache invalidation.
- Avoiding mixing fresh DB summary queries with stale managed entities under the assumption they stay synchronized.

This is why repository bulk commands need separate contracts rather than returning managed entities as if refreshed.

---

# Part X — Testing Return Types

## 93. Use the Same Fixture Across All Three Choices

Sample dataset:

| Order ID | Tenant | Status | Total | Customer | Lines |
|---|---|---|---:|---|---:|
| 101 | ACME | NEW | 100.00 | Alice | 2 |
| 102 | ACME | CONFIRMED | 200.00 | Alice | 1 |
| 103 | ACME | CONFIRMED | 150.00 | Bob | 0 |
| 201 | BETA | CONFIRMED | 900.00 | Carol | 1 |

Expectations:

- Command lookup ACME/#102 → one managed `PurchaseOrder`.
- Read list ACME → 3 DTO rows.
- Summary ACME/CONFIRMED → count 2, total 350.00.
- BETA/#201 appears in no ACME read, count, or summary.
- Joining `OrderLines` does not duplicate Order#101 in lists/counts when the business contract asks for unique Orders.

The fixture includes **counterexamples** to catch missing tenant predicates or join errors.

## 94. Testing Repositories Returning Entities

```java
@Test
void loadsOwnedEntityForCommand() {
    PurchaseOrder order =
        repository.findByIdAndTenantId(
            102L, ACME
        ).orElseThrow();

    assertEquals(102L, order.getId());
    assertEquals(ACME, order.getTenantId());
    assertEquals(
        OrderStatus.CONFIRMED,
        order.getStatus()
    );
}
```

Depending on test configuration, `flush()/clear()` after seeding so assertions verify real DB state rather than references lingering in the persistence context.

## 95. Testing Entity Boundaries Against Other Tenants

```java
@Test
void doesNotReturnEntityFromAnotherTenant() {
    Optional<PurchaseOrder> result =
        repository.findByIdAndTenantId(
            201L, ACME
        );

    assertTrue(result.isEmpty());
}
```

This test is essential because a plain `findById(201)` would locate BETA's Order.

Similarly, test update and delete methods to ensure they cannot mutate rows of another tenant. If the DB uses RLS, test under the real application role.

## 96. Testing Exact DTO Projection Fields

```java
@Test
void returnsCorrectReadProjection() {
    List<OrderListRow> rows =
        readRepository.findRowsByTenant(
            ACME
        );

    assertEquals(
        List.of(101L, 102L, 103L),
        rows.stream()
            .map(OrderListRow::orderId)
            .toList()
    );

    OrderListRow paid = rows.get(1);

    assertEquals(
        OrderStatus.CONFIRMED,
        paid.status()
    );

    assertEquals(
        "Alice",
        paid.customerName()
    );

    assertEquals(
        0,
        new BigDecimal("200.00").compareTo(
            paid.totalAmount()
        )
    );
}
```

Assumes the repository orders by `id ASC`. Without an `ORDER BY`, never assert list order unless defined by contract.

## 97. Testing Aggregate COUNT and SUM

```java
@Test
void summaryCountsOnlyCurrentTenant() {
    long count =
        reporting.countByTenantAndStatus(
            ACME, OrderStatus.CONFIRMED
        );

    BigDecimal total =
        reporting.sumByTenantAndStatus(
            ACME, OrderStatus.CONFIRMED
        );

    assertEquals(2L, count);

    assertEquals(
        0,
        new BigDecimal("350.00").compareTo(total)
    );
}
```

BETA has a CONFIRMED Order with `total=900`, catching any missing tenant predicate.

## 98. Testing Empty Aggregate Results

For a tenant with zero Orders:

- `COUNT` must be 0.
- `SUM` may be `NULL` at the query layer.
- Service normalization must match the contract.
- `GROUP BY` may return an empty list.
- Dashboards may need all statuses populated with zero.

Explicitly test how the application represents "no data" in the API; do not only assert the query executes without error.

## 99. Testing GROUP BY with Missing Statuses

If ACME has no CANCELLED Orders:

```text
Grouped result:
NEW        → 1, 100
CONFIRMED  → 2, 350
```

There is no CANCELLED row.

If the API requires:

```text
CANCELLED  → 0, 0
```

test that the service layer fills in missing groups. Never assume `GROUP BY` generates every enum value automatically.

## 100. Testing Count/Sum Across To-Many Joins

Seed Order#101 with 2 Lines and another Order with 3 Lines.

If a reporting query joins Orders with Lines:

- `COUNT(o)` can scale with Line count.
- `SUM(o.totalAmount)` can multiply by Line count.
- `COUNT(DISTINCT o.id)` can fix distinct Order counts, whereas `SUM(DISTINCT totalAmount)` does not fix totals.

Tests must assert **unique Order semantics**, not merely result DTO shapes.

## 101. Testing Flush/Clear with Entities and DTOs

```java
em.persist(order);
em.flush();
em.clear();

OrderListRow row =
    readRepository.findRow(
        tenantId, order.getId()
    ).orElseThrow();
```

Note: once `order` is detached after `clear()`, reading scalar `order.getId()` normally still works, though saving the ID prior to `clear()` keeps tests clearer.

`flush()` does not commit; real transaction completion is required when testing commit or outbox semantics.

## 102. Testing N+1 and Query Performance

Hibernate statistics can be enabled in test profiles:

```java
SessionFactory sf = emf.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();
stats.clear();

List<OrderListRow> rows =
    readRepository.findRowsByTenant(ACME);

long statements = stats.getPrepareStatementCount();

assertTrue(statements <= queryBudget);
```

This is Hibernate-specific code; enable statistics and set `queryBudget` to match test expectations.

Do not measure fixture seeding. Never assume a DTO query always runs in one statement—inspect the actual generated SQL and projection strategy.

## 103. Testing Spring Data Page and Count

For `Page<OrderListRow>`:

- Assert exact IDs in `content`.
- Assert `totalElements` matches tenant/filters.
- Assert pages 0 and 1 do not duplicate or skip records under stable sorting.
- Seed identical `createdAt` values to test tie-breaking.
- Seed Orders with multiple Lines to test count distinct / `EXISTS`.
- Verify bounded page sizes.

Count queries must enforce the exact same mandatory tenant/soft-delete predicates as data queries.

## 104. Testing Transactions and Domain Behavior

For command entities:

1. Load Order inside a transaction.
2. Call `confirm()`.
3. Perform a real commit.
4. Read state using a fresh EntityManager/transaction.
5. Verify `@Version` and outbox if required by contract.
6. Test stale concurrent updates using two independent transactions.

Never treat an in-memory status change on the entity object as proof the database committed.

## 105. Testing That DTOs Do Not Serialize Sensitive Fields

An integration/API test:

- Authenticate as tenant ACME.
- Call the list endpoint.
- Assert the JSON contains only published fields.
- Assert no internal notes, customer security attributes, or lazy entity graphs appear.
- Call with both low-privilege and high-privilege roles.
- Request an ID belonging to tenant BETA → no data returned.

DTO classes help prevent overexposure, yet both query authorization and serialization settings must be tested.

---

# Part XI — Less Obvious Decisions

## 106. Should a "Detail Screen" Return an Entity?

There is no single answer.

If the screen only reads data, a DTO is a sensible default:

```java
Optional<OrderDetailView> findDetail(
    UUID tenantId, Long id
);
```

If an application service transaction needs to load the Order to execute a domain method, an entity makes sense:

```java
Optional<PurchaseOrder> findForDecision(
    UUID tenantId, Long id
);
```

Calling a UI screen "detail" does not require the domain to load the entire aggregate graph. Fields needed by the API detail view and state needed by a command can differ.

## 107. Is "Load Entity Then Map to DTO" Wrong?

No. It works well when:

- Querying few rows.
- The entity is already needed for domain logic.
- Mapping is straightforward.
- Fetch plans are explicit.
- Performance is acceptable.
- No N+1 queries occur.

Direct projections shine on large lists, read-heavy endpoints, or strict field-selection needs. Decide via measurement and boundary design, not dogma.

## 108. Is "Every Repository Must Return DTOs" True?

No. When commands need to:

- Invoke domain methods.
- Maintain aggregate invariants.
- Use `@Version`.
- Cascade managed changes.
- Coordinate optimistic/pessimistic locks.

replacing entities with DTOs and mapping back makes architecture harder and more error-prone.

DTOs belong at query/read boundaries; entities belong at domain/persistence boundaries in many designs.

## 109. Projections Do Not Automatically Reduce Joins

A DTO with fields:

```text
Order → Customer → Address → City
```

still requires joins/paths or multiple queries to retrieve data.

If a DTO pulls 50 fields across 12 relations, the query can be heavier than a well-tuned entity fetch plan. DTOs **reduce over-fetching and decouple contracts**, yet performance still depends on actual SELECTs, JOINs, and cardinality.

## 110. Are Aggregate Queries Always Faster Than Computing in Java?

Not in every case.

If you have already loaded 20 OrderLines because a command needed to validate them, computing a small sum in memory may beat issuing an extra query.

Conversely, reporting 12 months of revenue across millions of rows belongs in an aggregate query or read model.

Ask:

- Is the dataset already in memory?
- What is the data scale?
- What transaction snapshot is required?
- Are indexes/aggregations favorable for the query?
- Is there a cross-tenant security risk?
- Are cached or materialized results available?

## 111. Returning Boolean exists Differs from Returning an Entity

When the goal is simply checking existence:

```java
boolean existsByTenantIdAndExternalReference(
    UUID tenantId,
    String reference
);
```

is clearer and transfers less data than fetching an entity.

Still, existence checks **do not guarantee uniqueness or concurrency safety**. If code inserts after `exists=false`, two transactions can race. DB UNIQUE constraints remain mandatory.

## 112. Returning IDs for Batch Processing

A worker can query:

```java
List<Long> findPendingOrderIds(
    UUID tenantId,
    int batchSize
);
```

and then process each ID in its own transaction.

Advantages:

- Avoids materializing an entire entity graph at once.
- Easy to batch and partition work.
- Reduces long-lived transactions.
- Allows conditional locks or claims.

However, an ID list does not guarantee the state is still pending when the worker processes it. Each command must reload and revalidate inside its own transaction.

## 113. Optional DTO for Single-Row Lookups

```java
Optional<OrderDetailView> findDetail(
    UUID tenantId, Long id
);
```

fits when the Order may be absent or hidden by visibility policy.

If a query joins to-many associations and produces multiple rows, do not call `getSingleResult()` and force it into one DTO; load children separately or shape the read model differently.

## 114. DTOs Containing Collections Need a Dedicated Strategy

An Order detail view:

```java
public record OrderDetailView(
    Long id,
    OrderStatus status,
    List<OrderLineView> lines
) {}
```

cannot be constructed effortlessly from a simple JPQL constructor expression fetching an entire collection.

Strategies:

1. Query header DTO, then query line DTOs by Order ID.
2. Run one flat query and group rows into nested DTOs in the service.
3. Fetch the entity aggregate and map after loading required associations.
4. Use provider-specific advanced projections if the team understands them well.
5. Batch-load when rendering multiple Orders on a page.

Avoid Cartesian products and maintain stable line ordering. Do not pick a DTO merely because a nested record looks tidy.

## 115. Polymorphism/Inheritance in Entity Projections

If JPA uses inheritance:

```text
Payment
  ├── CardPayment
  └── BankPayment
```

returning the base entity triggers polymorphic hydration per mapping.

An API read DTO might prefer:

```text
PaymentView(id, type, amount, status)
```

instead of serializing subclass-specific internal fields.

Test provider inheritance mappings, discriminators, type conversions, and per-payment-type authorization. Native query entity mappings may require specialized columns to hydrate the hierarchy properly.

## 116. Version/ETag Inside Edit DTOs

A read DTO serving an edit screen may carry a version:

```java
public record OrderEditView(
    Long orderId,
    String shippingAddress,
    Long version
) {}
```

The client submits the expected version on update. The command service:

1. Loads the entity in a transaction.
2. Checks current version and preconditions.
3. Applies the domain change.
4. Commits with optimistic locking.
5. Returns 409/412 per API semantics if stale.

**The version inside a DTO is precondition metadata**; it does not make the DTO managed by JPA.

## 117. Reporting Results Must Not Blindly Drive Critical Writes

A report returning:

```text
StockAvailable=10
```

may be stale if served from a replica, cache, or materialized view.

When reserving stock, never rely solely on report figures:

```sql
UPDATE products
SET stock = stock - :qty
WHERE id = :id
  AND tenant_id = :tenant
  AND stock >= :qty;
```

and inspect affected row counts inside the transaction.

Read aggregates inform the UI, while **commands must enforce invariants at the write boundary**.

---

# Part XII — End-to-End Design Patterns

## 118. Example Order API Serving Three Needs

```text
POST /orders/{id}/confirm
    → command service + entity

GET /orders?page=0&size=20
    → read repository + Page<OrderListRow>

GET /orders/summary?from=...&before=...
    → reporting repository + OrderDashboard
```

Each endpoint uses a different return type because **each endpoint answers a different question**.

## 119. Command Flow

```mermaid
sequenceDiagram
    participant API as API Controller
    participant S as OrderCommandService
    participant R as Command Repository
    participant DB as Database
    API->>S: confirm(orderId, actor)
    S->>R: findOwnedForDecision(tenant, orderId)
    R->>DB: SELECT entity/version/needed state
    DB-->>R: Entity data
    R-->>S: Managed PurchaseOrder
    S->>S: authorize + order.confirm()
    S->>DB: Flush/commit with version check
    DB-->>S: Commit result
    S-->>API: Business result / exception
```

In this flow, an entity fits because the service executes domain behavior and enforces invariants. Do not return the entity directly to the HTTP client; the controller returns a response DTO or identifier per the API contract.

## 120. Read-List Flow

```mermaid
sequenceDiagram
    participant API as API Controller
    participant S as OrderQueryService
    participant R as Read Repository
    participant DB as Database
    API->>S: listOrders(filters, sort)
    S->>S: authorize tenant + validate allowlist
    S->>R: search(typed filter, safe page)
    R->>DB: SELECT projected columns + count if Page
    DB-->>R: Rows
    R-->>S: Page OrderListRow
    S-->>API: Page DTO (authorized)
```

Here there is no need for dirty checking or loading the entire aggregate.

## 121. Reporting Flow

```mermaid
sequenceDiagram
    participant API as Dashboard
    participant S as Reporting Service
    participant R as Reporting Repository
    participant DB as Database/Read Model
    API->>S: Get dashboard for tenant/time range
    S->>S: Auth + validate range/currency
    S->>R: aggregate tenant-scoped metrics
    R->>DB: COUNT/SUM/GROUP BY or materialized view
    DB-->>R: Scalar/grouped metrics
    R-->>S: Typed summary result
    S->>S: Normalize missing groups + asOf
    S-->>API: OrderDashboard
```

Here an aggregate result is far better than returning all entities for the service to count manually.

## 122. Example Service with Clear Separation

```java
@Service
public class OrderApplicationService {

    private final OrderCommandRepository commands;
    private final OrderReadRepository reads;
    private final OrderReportingRepository reports;

    public OrderApplicationService(
            OrderCommandRepository commands,
            OrderReadRepository reads,
            OrderReportingRepository reports) {
        this.commands = commands;
        this.reads = reads;
        this.reports = reports;
    }

    @Transactional
    public void confirm(
            UUID tenantId,
            Long orderId) {
        PurchaseOrder order = commands.findForDecision(
            tenantId, orderId
        ).orElseThrow();

        order.confirm();
    }

    @Transactional(readOnly = true)
    public Page<OrderListRow> list(
            UUID tenantId,
            OrderFilter filter,
            Pageable safePage) {
        return reads.search(tenantId, filter, safePage);
    }

    @Transactional(readOnly = true)
    public List<StatusSummary> summary(
            UUID tenantId) {
        return reports.summarizeByStatus(tenantId);
    }
}
```

The example assumes interfaces, DTOs, `OrderFilter`, and security resolution are implemented. In production, never let controllers pass an arbitrary `tenantId`; the service boundary must accept or resolve a **trusted tenant context**.

---

# Part XIII — Common Design Mistakes

## 123. Mistake 1: Returning Entities for Every GET

Issues:

- Over-fetching.
- N+1 queries.
- `LazyInitializationException`.
- JSON recursion.
- Field leakage.
- API coupled to persistence model.

Fix: use read DTOs/projections for read-shaped endpoints; when mapping from entities, verify fetch plans and output contracts.

## 124. Mistake 2: Using a DTO as an Entity for Updates

Wrong:

```java
OrderListRow dto = repository.findRow(...);
dto.status = CONFIRMED; // A record cannot even be mutated like this.
```

Even with mutable DTOs, modifying fields does not trigger JPA dirty checking.

Right: the command service loads a managed entity and applies domain behavior inside a transaction, or executes a typed bulk command with explicit preconditions.

## 125. Mistake 3: Querying COUNT by Returning an Entity List

If the requirement is "how many Orders?", do not load all Orders and call `size()` unless the dataset is intentionally bounded in memory.

Return `long` or a summary result from a `COUNT` query.

## 126. Mistake 4: SUM on an Empty Set Causing NPE

```java
BigDecimal total = repository.sum(...);
return total.add(fee); // total can be null.
```

Define NULL/zero semantics and normalize before using. Test empty tenants.

## 127. Mistake 5: Wrong SUM Caused by Collection JOIN

Joining OrderLines duplicates Order totals across rows. Never patch it with `SUM(DISTINCT totalAmount)`; define the proper aggregation unit and use `EXISTS`, subqueries, or pre-aggregation.

## 128. Mistake 6: Wrong DTO Projection Constructor

`select new ...` passes arguments with mismatched order or types. Test the real query, not just the DTO constructor.

## 129. Mistake 7: Page Count Missing Tenant Filter

The data query has `WHERE tenant`, while the count query omits it, causing wrong `totalElements` and leaking cross-tenant counts.

Test both `Page` content and metadata.

## 130. Mistake 8: Returning a Stream Past the Transaction

A `Stream` relies on a JDBC cursor/EntityManager, yet the caller consumes it after the transaction and connection have closed.

Keep consumption inside an explicit lifecycle, or export inside the service transaction with `try-with-resources`.

## 131. Mistake 9: Edit DTO Missing Version Field

The UI reads stale data and a `PUT` overwrites recent changes without an optimistic precondition.

Include `version` in the edit view and enforce it at the command boundary. Never use list DTOs for command validation.

## 132. Mistake 10: Blindly Casting Native Count to Long

JDBC/native results may be `BigInteger` or another `Number` subtype. Test per provider/driver and convert safely with range checks.

## 133. Mistake 11: One Giant DTO for Every Screen

Sharing a single giant DTO across lists, details, and reports causes over-fetching and unwieldy permission matrices.

Split DTOs by use case to stay lean and controlled.

## 134. Mistake 12: Projection Query Failing to Enforce Permissions

Avoiding entities does not prevent returning the wrong tenant or sensitive group counts. Apply tenant, owner, and role policies in queries/services and test negative paths.

## 135. Mistake 13: Treating Entity Graphs as Free

`JOIN FETCH` across multiple collections can trigger Cartesian explosions, broken count/pagination, or massive object materialization.

Design bounded fetch plans; use separate read projections when appropriate.

## 136. Mistake 14: Using a Replica Dashboard to Make Write Decisions

Replica counts or stock summaries can lag. Critical write decisions must check authoritative state via atomic updates or locking, never trusting read models alone.

## 137. Mistake 15: Averaging Money via Double Unknowingly

JPQL `AVG` may return `Double`; never use it as exact payment amounts without an explicit rounding policy and precision strategy.

## 138. Mistake 16: Missing Business Definitions in Aggregate Method Names

`sumRevenue()` miscounts if recognized vs. paid vs. confirmed, refunds, and currencies are ambiguous.

Define metrics in repository/service contracts and test edge statuses and financial rules.

---

# Part XIV — Practice Exercises

## 139. Exercise 1: Entity or DTO?

Use case: confirm an Order, checking status and Lines, with `@Version`.

**Choice:** Load the entity/aggregate root with an appropriate fetch plan/lock, invoke the domain method, and commit. The API can return a response DTO afterward, not the managed entity.

## 140. Exercise 2: List Screen for 10,000 Orders

Needs `id, status, total, customerName` with pagination.

**Choice:** DTO projection and `Page`/`Slice`/`CursorPage` per UX. Never load all 10,000 managed entities; verify JOINs, stable sorting, and tenant scope.

## 141. Exercise 3: Counting Orders

Needs a count by tenant and status.

**Choice:** `long` from a `COUNT` query, not a `List` of entities. `COUNT` over an empty set is 0.

## 142. Exercise 4: Revenue for an Empty Tenant

No Orders match.

**Choice:** `SUM` may be null. Specify whether the service returns `BigDecimal.ZERO` or an `Optional`/nullable metric per business semantics; test the empty dataset.

## 143. Exercise 5: Total Revenue After Joining Lines

An Order totaling 100 has 3 Lines. SQL `SUM` returns 300.

**Explanation:** The join creates three rows each carrying the Order total. Rewrite the query to aggregate by Order identity instead of blindly using `SUM(DISTINCT amount)`.

## 144. Exercise 6: Misordered DTO Constructor

DTO expects `(Long, String, BigDecimal)`, JPQL selects `(id, total, customerName)`.

**Choice:** Fix projection order and types. Write an integration test asserting every field on a distinguishable fixture.

## 145. Exercise 7: Page and Count

Data query filters tenant ACME; count query counts the whole database.

**Choice:** Count query must share identical authorization and filter semantics. Test `totalElements` and content with matching BETA rows present.

## 146. Exercise 8: N+1 When Mapping Entities to DTOs

Service loads 100 Orders and calls `getCustomer().getName()`.

**Choice:** Use a DTO projection joining Customer or an appropriate entity fetch plan/batch strategy. Measure statement count after seeding fixtures.

## 147. Exercise 9: Order Without a Customer

An Order has no Customer; JPQL constructor uses `INNER JOIN`.

**Result:** The Order is excluded.

If the business wants to keep the Order with a null `customerName`, use `LEFT JOIN` with a nullable DTO field and test it.

## 148. Exercise 10: Native COUNT Type

Driver returns `BigInteger`, while code casts to `Long`.

**Choice:** Map cleanly via `Number`/safe conversion and test against the target DB to avoid truncation.

## 149. Exercise 11: Stale Version on Edit View

Client reads `version=7`, another user commits `version=8`, and client submits an update.

**Choice:** Enforce precondition checks and optimistic locking inside the command transaction; return conflict/precondition failure per API policy.

## 150. Exercise 12: Data Belonging to Another Tenant

A DTO summary omits the tenant filter.

**Consequence:** Leaks another tenant's counts/revenue even without returning Order entities. Add a trusted tenant predicate and integration test.

## 151. Exercise 13: Monthly Report

Uses PostgreSQL `date_trunc('month', ...)`.

**Choice:** Native SQL/DB-specific projection or persisted month bucket, testing timezone and dialect. Never force results into managed Order entities.

## 152. Exercise 14: Returning `Optional<List<T>>`

No matching rows exist.

**Choice:** Return an empty `List<T>`; `Optional<List<T>>` introduces two ways to represent "nothing" with little benefit unless special semantics exist. Reserve `Optional` for single-item nullable lookups.

## 153. Exercise 15: Exporting Millions of Rows

API needs to stream CSV.

**Choice:** Chunked/streaming DTOs with controlled transactions, fetch sizes, and resource closure. Never return a giant `List` of entities or leak an open JPA `Stream` beyond the transaction boundary.

---

# Part XV — Return-Type Selection Checklist

## 154. Business Questions

- Is the caller running a command or a query?
- Does managed domain state need to change?
- Must invariants be checked in an aggregate root?
- Is optimistic or pessimistic locking needed?
- Are per-row details needed or only aggregated numbers?
- Is grouping by dimension or time required?
- How are "revenue," "order count," and "average" defined?
- What currency, unit, timezone, and precision apply?

## 155. Returned Data Questions

- Exactly which fields does the caller need?
- Are those fields public/authorized for that role and tenant?
- Are nested relations or collections needed?
- Is a DTO snapshot sufficient, or is a managed entity required?
- Is `version`/ETag needed for an edit view?
- When data is absent, should it return null, `Optional`, empty `List`, or zero?
- Is page metadata needed, or only `hasNext`?
- Must the API response remain stable if the schema/entity changes?

## 156. Performance Questions

- Is there over-fetching?
- Are there N+1 queries or lazy loads?
- Does a to-many join duplicate roots?
- Is a fetch join combined with pagination?
- Is `COUNT` too expensive?
- Can aggregations run in the DB rather than loading rows?
- Does the report need a materialized read model?
- Do SQL scalar types convert accurately?
- Is streaming or chunking needed?
- Which caching and invalidation policies apply?

## 157. Transaction and Consistency Questions

- Where is a transaction active?
- When does an entity become detached?
- Does the caller rely on dirty checking?
- Are DTOs constructed before closing the persistence context?
- Is the difference between `flush()` and `commit()` understood?
- Do aggregate metrics require a single consistent snapshot?
- Is read-replica lag acceptable?
- Could native or bulk SQL leave managed state stale?
- Do retries after failure open fresh transactions?

## 158. Security Questions

- Does the tenant come from a trusted context?
- Does the query enforce object-level authorization?
- Can counts or groupings leak sensitive information?
- Does any DTO inadvertently include internal fields?
- Do dynamic fields and sorts use allowlists?
- Are cache keys scoped by tenant and permissions?
- Does native SQL use parameter binding and identifier allowlists?
- Do CSVs and exports share the same row-visibility policy?
- Do repository commands prevent updating/deleting other tenants?

## 159. Testing Questions

- Do fixtures cover multiple tenants, statuses, and 0/1/many children?
- Are exact expected IDs and amounts asserted?
- Are DTO constructor aliases and types tested?
- Are empty `SUM` and missing `GROUP BY` groups tested?
- Are `COUNT DISTINCT` vs. joined-row counts tested?
- Are sorting ties and pagination tested?
- Are `@Version` and transaction completion tested?
- Are N+1 and statement counts tested after seeding?
- Is native SQL tested on the actual target DB dialect?
- Are cross-tenant negative paths tested?

---

## 160. Scenario Decision Table

| Scenario | Preferred return | Reason | Watch out for |
|---|---|---|---|
| Confirm Order | Entity / `Optional` entity | Domain methods, invariants, version | Transactions, authorization |
| Cancel Order | Entity or command result | State transition | Locking, idempotency |
| View Order detail | Detail DTO | API contract and bounded fields | Nested relations/permissions |
| List Orders | `Page`/`Slice` DTO | Projection + pagination | N+1, count, stable sort |
| Existence by reference | `boolean` | Only checking presence | Does not replace `UNIQUE` |
| Fetch a single ID | `Optional` ID/scalar | Avoids hydrating entity | Security scope |
| Total Order count | `long` | DB-level `COUNT` | Tenant / soft-delete |
| Total revenue | `BigDecimal` / `RevenueTotal` | DB-level `SUM` | Currency, `NULL` |
| Orders by status | `List<StatusSummary>` | `GROUP BY` | Missing groups, join counts |
| Top customers | `List<RankedCustomer>` DTO | Aggregation/ranking | Native/window/dialect |
| Multi-year report | Read model / materialized view | Offloads OLTP | Freshness / reconciliation |
| Large data export | Stream / chunked DTO | Bounds memory | Closure / transactions |
| Bulk writes | Command method returning count | Bulk DML | Callbacks / version / cache |
| Client edit with ETag | Edit DTO with version + command entity | Optimistic precondition | Revalidate in transaction |

---

## 161. Summary Diagram

```mermaid
flowchart TD
    A[What data does the caller need?] --> B{Must execute a domain transition?}
    B -->|Yes| C[Command Repository]
    C --> D[Load managed entity / aggregate root]
    D --> E[Authorize, validate, lock/version, commit]
    B -->|No| F{Need individual records?}
    F -->|Yes| G[Read Repository]
    G --> H[DTO projection / immutable view]
    H --> I[Filters, sort, pagination, fields, tenant]
    F -->|No| J{Need computations across rows?}
    J -->|Yes| K[Reporting Repository]
    K --> L[COUNT/SUM/GROUP BY/Read Model]
    L --> M[Units, null, currency, time, consistency]
    J -->|No| N[Scalar/exists/identifier]
    E --> O[Contract tests + transaction tests]
    I --> O
    M --> O
    N --> O
```

## 162. Summary

**Entities, DTOs, and aggregate results are three options expressing three distinct repository needs.**

Key points:

1. **Return entities when callers need domain behavior and managed persistence state**, especially inside command transactions with invariants, `@Version`, and controlled associations.
2. **Return DTOs when callers only need a read shape**, especially for API lists/details, narrow projections, role-sensitive outputs, and data crossing transaction boundaries.
3. **Return scalars or grouped aggregate results when asking for `COUNT`, `SUM`, `AVG`, `MIN`/`MAX`, or dimensional statistics**; avoid hydrating whole tables to compute them in Java.
4. **Never confuse a DDD aggregate root with a SQL aggregate function**: same word, different concerns.
5. **DTOs are not automatically secure or faster**; queries still need tenant/authorization predicates, accurate join cardinality, and measured performance.
6. **Entities should not be serialized directly to REST by default**; lazy loading, over-fetching, recursion, and sensitive field leaks are real risks.
7. **Constructor, `Tuple`, and native projections must be tested for aliases, argument order/types, NULLs, and `BigDecimal` semantics**, not just compilation.
8. **`COUNT` over joined rows differs from `COUNT` of distinct Orders, and `SUM` across a to-many join multiplies totals**; `SUM(DISTINCT amount)` is not a general fix.
9. **`COUNT` on an empty set is 0; `SUM` can be null; `GROUP BY` does not emit absent groups**—response contracts must handle all three.
10. **`Page` requires a count query and stable sort; `Slice`/cursors often fit better when totals are unneeded**, especially for deep pagination.
11. **`Stream`/batch return types require managing connections, transactions, and resource closure**; never leak open cursors past boundaries indefinitely.
12. **Native SQL and read replicas carry specific type, dialect, and freshness traits**; never treat reporting snapshots as authoritative write evidence.
13. **Separating command/read/reporting repositories clarifies contracts even on a single database**; complex CQRS is optional.
14. **Test on a shared dataset with counterexamples** to prove entity lookups, DTO projections, and summary metrics enforce tenant scope, row filtering, accuracy, and transaction semantics.
15. **Prioritize business intent and correctness first, then measure queries, memory, and cost**, rather than enforcing rigid slogans like "Repositories always return entities" or "Repositories always return DTOs."

A well-designed repository does not merely "fetch data"; it states clearly **what kind of truth the caller receives**: a stateful object with lifecycle and behavior, a display snapshot, or a measurement over a set of records. When return types reflect that meaning accurately, code becomes easier to maintain, queries stay efficient, and data boundaries remain safe and testable.
