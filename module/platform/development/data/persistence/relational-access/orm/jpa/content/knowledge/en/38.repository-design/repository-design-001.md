# Distinguishing Business Repositories from Per-Table Wrappers

In Java applications using JPA, a common design pattern is to create one repository for every table:

```text
Table customers         → CustomerRepository
Table orders            → OrderRepository
Table order_lines       → OrderLineRepository
Table order_status_logs → OrderStatusLogRepository
Table order_totals      → OrderTotalRepository
```

If each repository only provides `save`, `findById`, `findAll`, and `deleteById`, one might assume a **business-meaningful data access layer** has been built. However, placing the name `Repository` on a set of CRUD methods does not express **consistency boundaries**, **business rules**, **how a use case loads and persists a dataset**, or **which objects are allowed to change independently**.

For example, consider an order with three order lines. If `OrderService` directly calls:

```java
orderTableRepository.insert(orderRow);
orderLineTableRepository.insert(lineRow1);
orderLineTableRepository.insert(lineRow2);
orderLineTableRepository.insert(lineRow3);
orderTotalTableRepository.updateTotal(orderId, total);
```

who is responsible for enforcing the invariants **"order total equals the sum of its lines, no order line exists without an order, and confirmed orders cannot be modified"**? If each wrapper has its own transaction, intermediate states can become committed data. If all logic sits in services and multiple layers edit tables concurrently, these rules easily scatter.

A Repository in the domain-design sense does not merely wrap SQL for a single table. It is **an access gateway for a group of domain objects with clear identity and lifecycle**, typically centered on an **aggregate root**, exposing operations aligned with use cases and protecting storage/retrieval boundaries. Consumers of the repository care about **the Order that needs processing**, rather than orchestrating `purchase_orders` and `order_lines` records themselves.

The lesson **"Distinguishing Business Repositories from Per-Table Wrappers"**, in the **Repository Design** chapter of the **Data Persistence Relational Access ORM JPA** topic, explains how to choose repository boundaries and apply them with JPA/Spring Data JPA. Topics include aggregate models, DAOs, repository ports/adapters, transactional consistency, lazy fetching, query projections, soft deletes, optimistic locking, CQRS read models, testing, and cases where **forcing an aggregate-style repository is unnecessary**.

**Core principle:** design interfaces from **business language and data mutation authority**, then let JPA/SQL handle storage. Do not derive one business repository per physical table.

---

## 1. Three Concepts Often Conflated

At least three abstractions must be distinguished:

| Concept | Focus | Example |
| --- | --- | --- |
| **Table gateway/DAO** | Reading/writing data of a table or group of SQL statements | `insertOrderRow`, `updateOrderLineRow` |
| **Business repository** | Accessing, persisting, and querying aggregates/domain objects defined by a business boundary | `findOrderForChange`, `add`, `findPendingOrders` |
| **JPA persistence context** | Managing identity, lifecycle, and unit of work of entity instances | `EntityManager.persist`, `find`, dirty checking, `flush` |

These three concepts can collaborate, yet they are not identical:

- A business repository can **use JPA EntityManager, multiple DAOs, or Spring Data JPA** internally.
- A DAO/table gateway can be very useful for SQL reporting or migrations.
- `EntityManager` is a low-level technical API; using it directly does not automatically turn a service into a business repository.
- `JpaRepository<T, ID>` is a framework abstraction providing CRUD for one entity type; it can serve as **implementation infrastructure** for a business repository, but does not guarantee proper aggregate design on its own.

**Do not judge architecture by class names.** Inspect actual responsibilities and public contracts.

## 2. Why Does One Table Not Equal One Business Concept?

A **table** is a relational structure. A **JPA entity** is an ORM-mapped class. A **domain object/aggregate** is a unit with business identity, lifecycle, and invariants.

They may correspond, but are not required to be 1:1.

```text
Domain aggregate:
PurchaseOrder
   ├── OrderLine #1
   ├── OrderLine #2
   └── OrderLine #3

Relational storage:
purchase_orders
order_lines
order_line_discounts
order_status_history

JPA object graph:
PurchaseOrder @Entity
   └── List<OrderLine> @OneToMany
         └── optional @Embeddable Money/Address
```

One aggregate can span multiple tables. Conversely, one table can serve multiple read views or part of a reporting model without being an independent aggregate root.

### Examples where 1:1 should not be forced

- `order_lines` stores line items inside an Order; if it has no independent lifecycle, there is no need for a public `OrderLineRepository` across the application.
- `order_status_history` may be an append-only audit table with its own query adapter, not necessarily an aggregate with regular CRUD.
- `order_summary_view` is a database view for dashboards, not something to `save()` like an entity.
- `product` has its own identity/lifecycle/rules, so a `ProductRepository` makes sense even though Order references Product.
- An aggregate can be stored in a single table when the domain is simple.

**Repository boundaries come from behavior and consistency, not table count.**

## 3. What Questions Does a Business Repository Answer?

Before creating an interface, ask:

1. Which objects have **business identity** and are named in use cases?
2. Which changes must remain consistent together after a transaction?
3. Which component is the **aggregate root**, the valid entry point for modifications?
4. Can child components be created, edited, or deleted independently?
5. Which **lookup patterns** do repository callers need?
6. Which queries are purely for reporting display and do not require managed entities?
7. Does the transaction boundary belong in the application service or elsewhere?
8. Are there tenant, authorization, soft-delete, or versioning requirements?
9. Which data constraints must also be enforced by the database?
10. If JPA is replaced by another backend, which contract must business use cases preserve?

If an interface only answers "what CRUD commands does this table support?", it leans toward a table gateway. If it answers "how must use cases load and save an aggregate to preserve invariants?", it is closer to a business repository.

---

## 4. What Is an Aggregate Root?

In Domain-Driven Design (DDD), an **aggregate** is a cluster of objects forming a consistency boundary. The **aggregate root** is the entry point external callers use to access and mutate the aggregate according to its rules.

For example:

```text
         [PurchaseOrder]        ← Aggregate root
          id
          tenantId
          status
          totalAmount
          version
             │
             ├── [OrderLine]    ← Child entity, not arbitrarily edited from outside
             │       productId
             │       quantity
             │       unitPrice
             │
             └── [OrderLine]
                     productId
                     quantity
                     unitPrice

         [Customer]             ← Separate aggregate root
         [Product]              ← Separate aggregate root
```

Some example invariants:

- No OrderLine may have quantity `<= 0`.
- An Order's total amount always equals the sum of its line totals under the agreed rounding rule.
- Lines cannot be added after an Order is `CONFIRMED`.
- An empty Order cannot be confirmed.
- An OrderLine cannot reference another tenant if domain scoping rules prohibit it.
- An OrderLine has no independent existence outside PurchaseOrder, if that is the domain rule.

Internal mutation behaviors should pass through the root:

```java
order.addLine(productId, quantity, unitPrice);
order.changeLineQuantity(lineId, quantity);
order.removeLine(lineId);
order.confirm();
```

Instead of having an application service call `orderLineRepository.save(...)` and update `order.totalAmount` separately.

**This is an illustrative model**, not a rule that every commercial application uses identical aggregates. An order might contain thousands of lines; in such cases, boundaries and consistency/performance trade-offs need redesigning.

## 5. Why Do Aggregate Roots Fit as Repository Targets?

If the repository returns a root capable of executing domain methods:

```java
PurchaseOrder order = orderRepository
    .findByIdForChange(tenantId, orderId)
    .orElseThrow(OrderNotFoundException::new);

order.confirm();
```

then the application layer does not need to remember sequences of SQL operations across child tables.

An appropriate transaction can perform these steps:

1. Repository finds the matching aggregate root scoped to the tenant.
2. Root enforces business invariants upon receiving the command.
3. JPA records modifications on managed entities.
4. Provider flushes SQL for the root and owned children per mapping.
5. DB verifies FK/UNIQUE/CHECK constraints and optimistic version.
6. Transaction commits or rolls back the entire unit of work.

A repository **does not guarantee full consistency alone**. Domain logic, transaction boundaries, mappings, database constraints, and concurrency policy all participate together.

## 6. Counterexample: Per-Table CRUD Repositories

A purely table-driven design might look like this:

```java
interface OrderRowRepository {
    OrderRow insert(OrderRow row);
    void updateStatus(Long id, String status);
    void updateTotal(Long id, BigDecimal total);
}

interface OrderLineRowRepository {
    void insert(OrderLineRow line);
    void updateQuantity(Long lineId, int quantity);
    void delete(Long lineId);
}

interface OrderStatusRowRepository {
    void append(OrderStatusRow row);
}
```

A service:

```java
void confirmOrder(Long orderId) {
    List<OrderLineRow> lines =
        orderLineRowRepository.findByOrderId(orderId);

    BigDecimal total = lines.stream()
        .map(OrderLineRow::lineTotal)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

    orderRowRepository.updateTotal(orderId, total);
    orderRowRepository.updateStatus(orderId, "CONFIRMED");
    orderStatusRowRepository.append(
        new OrderStatusRow(orderId, "CONFIRMED")
    );
}
```

Weaknesses that can emerge:

- The service must know which tables store related data.
- Invariants become scattered across multiple services.
- Another caller can call `updateStatus` while skipping the total calculation step.
- If each method commits individually, there is no atomicity.
- Rows can be modified concurrently between SELECTing lines and UPDATEing status.
- Audit rows might be written in a separate transaction.
- Code couples to schema columns rather than expressing domain behavior.

**SQL/DAOs are not inherently bad.** The problem is using table wrappers as **the primary business contract**, making invariants hard to protect in one place.

---

## 7. A Business Repository Example

Contract for Order-mutating use cases:

```java
public interface PurchaseOrderRepository {

    Optional<PurchaseOrder> findByIdForChange(
        Long tenantId,
        Long orderId
    );

    void add(PurchaseOrder order);

    boolean existsByOrderNumber(
        Long tenantId,
        String orderNumber
    );
}
```

This is a business-meaningful API:

- `findByIdForChange` explicitly states the intent of loading the aggregate for modification.
- `add` expresses creating a new Order without forcing callers to insert each child row.
- `existsByOrderNumber` supports validation/UI, **without replacing a unique constraint**.

There is no need to expose:

```java
void insertIntoOrderLine(...);
void updateOrderTableColumn(...);
void insertOrderStatusHistoryRow(...);
```

The contract also does not need to expose `EntityManager`, JPQL strings, table names, `JdbcTemplate`, or Spring's `Pageable` into the domain layer.

### Should `add()` always be used instead of `save()`?

Not as an absolute rule. `save()` can be acceptable if the team defines clear semantics. However, `add()`/`store()`/`findForChange()` make intent clearer in certain domains.

Most importantly, **callers must not arbitrarily edit tables underneath an aggregate while bypassing business rules**.

## 8. Naming in Business Language

Some useful naming comparisons:

| Generic technical name | More intent-revealing name | When to use |
| --- | --- | --- |
| `findAll` | `findAwaitingApproval` | Finding Orders needing approval |
| `findById` | `findByIdForChange` | Loading aggregate for a command |
| `findByStatus` | `findOverduePayments` | Expressing a business query |
| `updateStatus` | `order.confirm()` | Placing invariant inside a domain method |
| `saveLine` | `order.addLine(...)` | Owned child only modified through root |
| `delete` | `cancel` or `archive` | When the business action is not physical deletion |
| `countAll` | `countPendingApprovals` | Well-defined metric |

Do not turn method names into overly long sentences or embed arbitrary rules. Names should reflect **use-case access capabilities** and **meaningful domain states**.

## 9. Repositories Are Not the Place for All Business Logic

Another extreme is pushing business rules into the repository:

```java
interface PurchaseOrderRepository {
    void validateDiscountsAndCallPaymentGatewayAndSendEmail(
        Long orderId
    );
}
```

This is no longer a repository specialized in aggregate access. It mixes:

- Domain rules.
- External payment integration.
- Email.
- Transaction orchestration.
- Persistence.

A clear division of responsibilities:

```text
Application service:
  orchestrates use case / transaction / authorization
       │
       ▼
Domain aggregate:
  validates and mutates invariants
       │
       ▼
Domain repository contract:
  finds, adds, persists/restores aggregates as needed
       │
       ▼
Infrastructure adapter:
  JPA / SQL / caching / database
```

Repositories handle **retrieval and persistence**, not replacing domain methods or application-service orchestration.

---

## 10. Example JPA Entity Mapping an Aggregate

Suppose `PurchaseOrder` is the root; `OrderLine` only exists within an Order's lifecycle.

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_no", nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status = OrderStatus.DRAFT;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount = BigDecimal.ZERO;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(Long tenantId, String orderNumber) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.orderNumber = Objects.requireNonNull(orderNumber);
    }

    public void addLine(
            Long productId,
            int quantity,
            BigDecimal unitPrice) {

        ensureDraft();
        OrderLine line = new OrderLine(
            this, productId, quantity, unitPrice
        );

        lines.add(line);
        recalculateTotal();
    }

    public void confirm() {
        ensureDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Cannot confirm an empty order"
            );
        }

        status = OrderStatus.CONFIRMED;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Order is no longer editable"
            );
        }
    }

    private void recalculateTotal() {
        totalAmount = lines.stream()
            .map(OrderLine::getLineTotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Long getVersion() { return version; }
}
```

The example requires imports `jakarta.persistence.*`, `java.math.BigDecimal`, `java.util.*`. `OrderStatus` is an enum `DRAFT, CONFIRMED`. The entity intentionally omits public setters for status/totalAmount/lines to restrict mutation paths that bypass rules.

`OrderLine`:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_id", nullable = false)
    private Long productId;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    OrderLine(
            PurchaseOrder order,
            Long productId,
            int quantity,
            BigDecimal unitPrice) {

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        if (unitPrice == null
                || unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must be nonnegative"
            );
        }

        this.order = Objects.requireNonNull(order);
        this.productId = Objects.requireNonNull(productId);
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    BigDecimal getLineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }

    public Long getId() { return id; }
    public Long getProductId() { return productId; }
}
```

**Important:** this is an illustrative mapping and does not include every rule for currency, tax, discount, rounding, immutable price snapshots, and collection synchronization. `orphanRemoval=true` fits when a line genuinely belongs to the Order's lifecycle; **do not use it for objects with an independent lifecycle**.

## 11. Why Is `OrderLineRepository` Unneeded in the Public Domain API?

If only Order is permitted to add/edit/remove lines, exposing a repository for external callers:

```java
orderLineRepository.deleteById(lineId);
```

could allow deleting a line from a CONFIRMED Order, bypassing `order.ensureDraft()` and skipping total recalculation. Separate write paths make invariants hard to control.

Instead:

```java
PurchaseOrder order = repository
    .findByIdForChange(tenantId, orderId)
    .orElseThrow();

order.removeLine(lineId);
```

`removeLine` verifies status, removes the element from the collection, updates the total, and lets the mapping handle orphan deletion within the transaction.

Note that the earlier code snippet did not implement `removeLine` yet. One implementation could be:

```java
public void removeLine(Long lineId) {
    ensureDraft();

    boolean removed = lines.removeIf(
        line -> Objects.equals(line.getId(), lineId)
    );

    if (!removed) {
        throw new IllegalArgumentException(
            "Unknown line in this order"
        );
    }

    recalculateTotal();
}
```

This goes inside `PurchaseOrder`. In production, consider null IDs on newly added lines, equality semantics, and allowing edits only to lines belonging to the Order. It illustrates where invariants live, rather than forcing every application to use identical collection mutation mechanics.

## 12. Product and Customer Are Separate Aggregates

Do not pull both Product and Customer into Order with `CascadeType.ALL` just because an association exists.

```text
PurchaseOrder
    ├── OrderLine (owned child)
    │       └── productId  → Separate Product aggregate
    └── customerId         → Separate Customer aggregate
```

Order typically needs to **reference** Product/Customer without owning their lifecycles. Deleting an Order should not automatically delete Product or Customer.

You can store IDs or use `@ManyToOne(fetch=LAZY)` **without cascade remove**, depending on the domain model and persistence design. Referencing by ID makes boundaries explicit and avoids accidentally hydrating or cascading graphs across aggregates, though it involves trade-offs in type safety and querying. Not every DDD model forbids JPA associations across aggregates; what matters is **not allowing one aggregate to delete or alter another aggregate's lifecycle via accidental cascades**.

## 13. Choose Aggregate Boundaries by Invariants, Not Always a Giant Object Graph

If PurchaseOrder has 300,000 lines, always loading every line just to edit metadata will consume excessive memory. You must ask:

- Which rules genuinely need synchronous consistency within the same transaction?
- Can totals/invariants be maintained via DB operations or a separate aggregate?
- Are lines edited independently in workflows?
- Are high-concurrency line-level edits required?
- Can the command model and read model be separated?
- Is eventual consistency across bounded contexts acceptable?

A DDD aggregate **does not mean bundling every FK-related object into one graph to JOIN FETCH**. Boundaries must be small enough to manage transactional consistency and real-world concurrency.

---

## 14. Domain Repository Port and Infrastructure Adapter

A ports-and-adapters structure:

```text
com.example.orders
├── domain/
│   ├── PurchaseOrder.java
│   ├── OrderLine.java
│   ├── OrderStatus.java
│   └── PurchaseOrderRepository.java     ← contract
├── application/
│   └── OrderApplicationService.java
└── infrastructure/
    └── persistence/
        ├── JpaPurchaseOrderRepository.java  ← adapter
        └── SpringDataOrderStore.java        ← JPA plumbing
```

Desired dependency direction:

```text
Application ──► Domain contract
                    ▲
                    │ implements
Infrastructure/JPA adapter
```

The domain contract does not need to know about Spring Data JPA or table names. The infrastructure module depends on the contract, not vice versa.

This is **an architectural option**, not a Jakarta Persistence requirement. For small CRUD applications, using a Spring Data repository directly in the application service can still yield high quality if rules are simple.

## 15. Repository Interface in the Domain Layer

```java
package com.example.orders.domain;

import java.util.Optional;

public interface PurchaseOrderRepository {

    Optional<PurchaseOrder> findByIdForChange(
        Long tenantId,
        Long orderId
    );

    void add(PurchaseOrder order);
}
```

Do not import:

```java
org.springframework.data.domain.Pageable
org.springframework.data.jpa.repository.JpaRepository
jakarta.persistence.EntityManager
org.hibernate.Session
```

into a **domain port** if the goal is to decouple the domain from frameworks.

However, if `PurchaseOrder` itself uses JPA annotations as in the example above, the domain model still knows mapping metadata at compile time. That is a **pragmatic domain entity**, not absolute persistence ignorance. For complete separation, you can use a separate domain POJO and a separate JPA mapping entity, at the cost of mapping between the two models.

**Not every project needs the same level of isolation.**

## 16. Spring Data JPA as an Infrastructure Adapter

A technical interface:

```java
package com.example.orders.infrastructure.persistence;

import com.example.orders.domain.PurchaseOrder;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;

interface SpringDataOrderStore
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByIdAndTenantId(
        Long id, Long tenantId
    );
}
```

Adapter implementing the domain port:

```java
package com.example.orders.infrastructure.persistence;

import com.example.orders.domain.PurchaseOrder;
import com.example.orders.domain.PurchaseOrderRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public class JpaPurchaseOrderRepository
        implements PurchaseOrderRepository {

    private final SpringDataOrderStore store;

    public JpaPurchaseOrderRepository(
            SpringDataOrderStore store) {
        this.store = store;
    }

    @Override
    public Optional<PurchaseOrder> findByIdForChange(
            Long tenantId,
            Long orderId) {

        return store.findByIdAndTenantId(
            orderId, tenantId
        );
    }

    @Override
    public void add(PurchaseOrder order) {
        store.save(order);
    }
}
```

For a `PurchaseOrder` with a generated ID that is a new entity, `JpaRepository.save` typically chooses `persist` according to Spring Data JPA's new-entity detection policy; for an entity considered existing, it may use `merge`. **Do not equate `save` with immediate SQL INSERT/UPDATE or database commit.** The transaction boundary is managed by the caller/application service.

### Why not expose `SpringDataOrderStore` directly?

Because if the application injects an interface extending `JpaRepository`, it gains access to operations like `deleteAll`, `saveAll`, `findAll`, and `getReferenceById`. In a domain with many invariants, that can allow bypassing use-case contracts.

Keeping the store in infrastructure/package-private isolates permitted operations, while the public adapter contract exposes only required methods. With Spring Data package scanning, configure repository scanning for the right package and compatible with current framework/provider visibility rules.

## 17. Can the Adapter Layer Be Omitted?

**Yes**, if system requirements are simple and the benefit of a separate port does not justify the boilerplate.

For example:

```java
public interface PurchaseOrderJpaRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByIdAndTenantId(
        Long id, Long tenantId
    );
}
```

Using it directly from an application service can fit when:

- It is a small CRUD application.
- Domain rules are minimal.
- There is no need to swap persistence technologies.
- The team intentionally chooses a Spring-centric architecture.
- There are no multiple write paths bypassing invariants.
- The system needs rapid development and easy maintenance.

What matters is a **conscious decision**. "Business repository" should not be interpreted as mandatory interface+adapter boilerplate for every entity, including pure CRUD passthroughs.

## 18. Do Not Create Abstractions Just for One-Line Forwarding

Another architectural anti-pattern:

```java
@Service
class OrderService {
    OrderRepository repo;

    Order find(Long id) {
        return repo.findById(id).orElseThrow();
    }

    Order save(Order order) {
        return repo.save(order);
    }
}
```

If a service defines no use case, transaction, authorization, or business behavior, it is merely a pass-through layer. Adding layers creates no value just to fill boxes on an architecture diagram.

A sensible application service should express operations like:

```java
placeOrder(...)
confirmOrder(...)
cancelOrder(...)
changeOrderLineQuantity(...)
```

and coordinate repositories together with domain methods.

---

## 19. Application Service Is Where the Transaction Boundary Lives

Spring example:

```java
@Service
public class OrderApplicationService {

    private final PurchaseOrderRepository orders;

    public OrderApplicationService(
            PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void confirmOrder(
            Long tenantId, Long orderId) {

        PurchaseOrder order = orders
            .findByIdForChange(tenantId, orderId)
            .orElseThrow(OrderNotFoundException::new);

        order.confirm();
        // Managed entity: JPA dirty checking on flush/commit.
    }

    @Transactional
    public Long placeOrder(
            Long tenantId,
            String orderNumber,
            List<LineCommand> lines) {

        PurchaseOrder order = new PurchaseOrder(
            tenantId, orderNumber
        );

        for (LineCommand line : lines) {
            order.addLine(
                line.productId(),
                line.quantity(),
                line.unitPrice()
            );
        }

        orders.add(order);

        return order.getId();
    }
}
```

The example assumes `LineCommand` is a record with those accessors, and `OrderNotFoundException` is a custom runtime exception. `@Transactional` methods must be invoked through the Spring proxy for the transaction interceptor to run under proxy-based configuration.

With `GenerationType.IDENTITY`, the ID is typically populated after `persist` because the provider must INSERT to obtain the generated key; however, **do not assume a returned ID means the transaction committed successfully**. If commit fails at the proxy boundary, the caller receives an error; side effects emitted outside the DB before commit will not be undone automatically.

### Who calls `save()` after `order.confirm()`?

With a managed entity loaded in a transaction, JPA dirty checking typically synchronizes changes on flush/commit automatically. An explicit `save(order)` call may not be needed for that update.

However, a team may adopt a convention of calling `save` for explicit intent. Do not confuse this convention with a technical prerequisite for JPA to update a managed entity. And do not blindly call `merge` on stale detached data just to "make sure it saves."

## 20. Repositories Should Not Open Transactions Per Table

Anti-pattern:

```java
void addOrder(OrderRow order) {
    begin();
    insertOrder(order);
    commit();
}

void addLine(OrderLineRow line) {
    begin();
    insertLine(line);
    commit();
}
```

A use case creating an order with three lines might commit the Order and then fail on the second Line → partial data. Instead of per-table-operation transactions, **application use cases** typically need one transaction enclosing the entire consistency unit.

In Spring, repository methods can carry transaction metadata, yet when invoked from an outer application `@Transactional` with propagation REQUIRED, they normally join the outer transaction. Understand propagation and avoid assuming every repository method creates a separate commit.

If an operation spans beyond a single transaction (e.g., payment gateway, external inventory service), use a saga/outbox/eventual consistency model rather than stretching a database transaction across network calls.

## 21. How Should a Repository Load an Aggregate?

An important question is whether `findByIdForChange` needs to load all lines.

If `order.confirm()` checks `lines.isEmpty()`, ensure the operation runs inside an active transaction/context and the collection is loaded when needed.

You can use:

```java
@EntityGraph(attributePaths = "lines")
Optional<PurchaseOrder> findByIdAndTenantId(
    Long id, Long tenantId
);
```

or an explicit fetch query:

```java
@Query("""
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    WHERE o.id = :id
      AND o.tenantId = :tenantId
    """)
Optional<PurchaseOrder> findForChange(
    @Param("id") Long id,
    @Param("tenantId") Long tenantId
);
```

`@EntityGraph` and `@Query` here belong to Spring Data JPA. Graph/fetch queries can widen SQL rows and materialize many lines; **there is no guarantee every EntityGraph emits only a single SQL statement**.

For an Order with a few lines where the use case needs all lines, fetching to-many can work well. For a list of 1,000 Orders with multiple collections, this can cause row explosion or pagination issues.

## 22. A Repository Is Not an Unbounded Graph Loader

Some code treats a repository as:

```java
Order findOrderWithEverything(Long id);
```

and attempts to load:

- Order.
- Lines.
- Product.
- Customer.
- Payments.
- Discounts.
- Shipment.
- Audit log.
- Notifications.
- Returns.

This typically mixes multiple aggregates/bounded contexts and incurs heavy costs:

- Excessive joins.
- Cartesian products when fetching multiple collections.
- N+1 on unfetched paths.
- High heap usage.
- Longer lock and transaction durations.
- Identity map bloated with unneeded entities.
- Mistaking consistency invariants for requiring the entire graph.

**Load only the data the use case actually needs to enforce its rules.** A repository can offer multiple query methods or collaborate with a dedicated read model.

---

## 23. Spring Data CRUD Is a Tool, Not the Domain Model

`JpaRepository<PurchaseOrder, Long>` provides many useful methods:

```java
save(entity)
saveAll(entities)
findById(id)
findAll()
existsById(id)
delete(entity)
deleteById(id)
flush()
saveAndFlush(entity)
```

They reduce boilerplate, yet have no built-in knowledge of:

- Whether an Order is already confirmed.
- Whether a shipped Order can be deleted.
- Whether a tenant is authorized to access this Order.
- Whether an audit event must be emitted.
- Whether total must equal the sum of lines.
- Whether an HTTP request version check is required.
- Whether payment state must remain consistent.

Therefore, the public use-case API should not default to exposing every `JpaRepository` method. **Leverage the framework implementation while constraining domain capabilities through contracts and business rules.**

## 24. When Should an Entity Have Its Own Repository?

A JPA entity should have its own business repository if it is truly an aggregate root or has an independent lifecycle.

For example:

```text
Product
  - Catalog manager edits Product
  - Product has its own identity/availability
  - Product has an independent lifecycle

PurchaseOrder
  - Buyer places Order
  - Order owns OrderLines and its own status
  - Order has its own version/consistency boundary

Customer
  - Onboarded/updated independently
  - Has its own permissions, can exist without an Order
```

Three sensible repositories:

```java
ProductRepository
PurchaseOrderRepository
CustomerRepository
```

Not because there are three tables, but because there are **three aggregate roots** with distinct use cases.

If `OrderLine` later becomes an independent fulfillment unit with its own lifecycle, **re-evaluate aggregate boundaries**. Adding a new repository as the business model evolves is normal; there is no need to lock into the initial design forever.

## 25. When Is a Table DAO Better Than a Domain Repository?

Cases include:

- Read-only SQL reporting.
- Large-scale ETL/import/export.
- Row-based batch reconciliation.
- Database migrations/backfills.
- Multi-table reporting/projections.
- Materialized views or summary tables.
- Search index ingestion.
- SQL-heavy stored procedures.
- Legacy modules with clear table-centric workflows.
- Simple configuration data that is almost purely CRUD.
- Internal maintenance tooling needing controlled table access.

An `OrderReportDao` using native SQL returning DTOs can be a better design than forcing `OrderRepository` to load millions of managed entities and sum them in Java.

The issue is not "DAOs are bad," but **using DAOs to let callers mutate an aggregate's data while bypassing invariants**.

---

## 26. Write Repositories Differ from Read Repositories

On the command side:

```java
PurchaseOrderRepository
    findByIdForChange(...)
    add(...)
```

On the query side:

```java
OrderQueryRepository
    searchOrderSummaries(...)
    findDailySales(...)
    findCustomerOrderHistory(...)
```

Read queries can return DTOs/projections without needing managed aggregates.

```text
Command path
HTTP command → Application service → Aggregate
                                 → Business repository → JPA write

Query path
HTTP query   → Query service → Read repository/DAO
                             → SQL/JPQL projection → DTO
```

This is **moderate command/query separation**, without requiring full CQRS with event sourcing and two databases. Two interfaces sharing one database may be all you need.

## 27. Why Read Models Do Not Have to Follow Aggregate Roots

A dashboard screen needs:

```text
Order ID
Created time
Customer display name
Order total
Paid amount
Shipment status
```

Data may span multiple aggregates and tables. Calling `findOrderWithEverything` and serializing entities causes:

- Loading many unused fields.
- Creating managed entities that will not be edited.
- Triggering N+1 queries.
- Risking serialization of lazy proxies.
- Increasing memory/GC overhead.
- Exposing domain structure in the API.

A direct DTO query is often a better fit. This **does not break aggregate boundaries**, because read-only queries do not mutate aggregate invariants.

## 28. Example DTO Projection for an Order List

DTO:

```java
package com.example.orders.application.query;

public record OrderSummary(
    Long id,
    String orderNumber,
    BigDecimal totalAmount,
    OrderStatus status
) {}
```

Spring Data JPA:

```java
public interface OrderQueryStore
        extends Repository<PurchaseOrder, Long> {

    @Query("""
        SELECT new com.example.orders.application.query.OrderSummary(
            o.id,
            o.orderNumber,
            o.totalAmount,
            o.status
        )
        FROM PurchaseOrder o
        WHERE o.tenantId = :tenantId
        ORDER BY o.id DESC
        """)
    List<OrderSummary> findRecent(
        @Param("tenantId") Long tenantId,
        Pageable pageable
    );
}
```

This is a concrete projection query example using Spring Data's `Repository` and `Pageable` types. A `List`-returning method can accept `Pageable` to apply limits and offsets depending on provider/framework; for APIs needing total record counts, use `Page`/count queries appropriately. Do not use `SELECT o` if the DTO only needs 4 fields.

In a domain port that should avoid Spring dependencies, you can define application-owned `OrderSearchCriteria` and `Slice<OrderSummary>` types, letting the adapter translate to Spring `Pageable`.

## 29. Pagination Is Part of the Read Contract

A repository method:

```java
List<PurchaseOrder> findAllConfirmedOrders();
```

can cause failures when the system has 5 million Orders.

Questions to ask:

- How many rows does the user actually need?
- Is there a page size limit?
- Does `ORDER BY` have a stable tie-breaker?
- Should it use OFFSET or keyset pagination?
- Is a total count required?
- Does the query need read-only DTOs or managed entities?
- Do indexes support `WHERE`/`ORDER BY`?
- Are tenant and soft-delete filters applied?
- Is a collection being loaded with `JOIN FETCH` alongside pagination?

A use-case-driven repository should **bound returned data sensibly**, rather than defaulting to returning an entire table.

## 30. Pagination + To-Many Fetch Join Is Not Simple

JPQL:

```java
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.id DESC
```

combined with `setMaxResults(20)` or `Pageable` can cause problems: each Order has multiple Lines, so 20 SQL rows do not equal 20 Orders. Some Hibernate versions paginate in memory or fail when warnings are configured as exceptions.

For read-only lists, DTO projections are usually better. If you genuinely need the object graph for 20 Orders:

1. Paginate IDs first.
2. Fetch Orders/Lines by that set of IDs.
3. Restore ID ordering in the application, since `IN` does not guarantee order.
4. Measure row count, bytes, and SQL count.
5. Verify consistency if two queries execute under concurrent writes.

A business repository must not silently return 20 root entities after the DB has loaded millions of joined rows.

---

## 31. Where Is the Repository Responsible for Tenant Scope?

An anti-pattern:

```java
Optional<PurchaseOrder> findById(Long orderId);
```

followed by every service remembering to check:

```java
if (!order.getTenantId().equals(currentTenantId)) {
    throw new ForbiddenException();
}
```

If one caller forgets, cross-tenant access becomes a risk.

A clear contract:

```java
Optional<PurchaseOrder> findByIdForChange(
    Long tenantId, Long orderId
);
```

The adapter applies the predicate:

```java
findByIdAndTenantId(orderId, tenantId)
```

However, tenant scope is not the entirety of authorization: there are also user ownership, roles, status checks, and organization membership. Checks can live in application policies/domain services, plus database Row Level Security where appropriate. **A tenant-scoped repository reduces the risk of missing filters, but does not replace full authorization.**

## 32. Soft Delete Must Be Expressed with Business Semantics

Suppose Order has `deletedAt`. When the business says "cancel Order," that does not necessarily mean deleting the row:

- Cancelled Orders still need auditing.
- Received payments require retention.
- Fulfillment still needs visibility.
- Fraud/compliance requires keeping history.
- Soft-delete may be a separate administrative action.

Do not carelessly call:

```java
repository.deleteById(id);
```

when the operation is actually `order.cancel(reason)`.

Repositories can hide soft-deleted rows in default queries per policy, while distinguishing:

- `cancel`: business state transition.
- `archive`: retention/read visibility policy.
- `softDelete`: storage policy.
- `delete`: physical deletion.

When the database has FK/UNIQUE/partial indexes, these states also affect data integrity and query performance.

## 33. Are `Long` IDs Expressive Enough for the Domain?

`Long` is convenient for JPA, yet easy to pass in the wrong order:

```java
repo.findByIdForChange(customerId, orderId);
```

A design can use value objects:

```java
record TenantId(long value) {}
record OrderId(long value) {}
record ProductId(long value) {}
```

and port:

```java
Optional<PurchaseOrder> findByIdForChange(
    TenantId tenantId,
    OrderId orderId
);
```

The adapter converts value objects to DB types.

However:

- Using custom ID value objects as JPA `@Id` requires an appropriate mapping/converter/embeddable strategy.
- Do not introduce excessive wrapper types just for architectural ceremony in a tiny CRUD project.
- Tenant/ownership validation at the boundary is still required.

The point is: **business interfaces can use domain-expressive types** instead of forcing callers to know column/key implementations.

---

## 34. Transaction Boundaries Are Not Repository Method Boundaries

A use case confirming an Order and creating an audit record:

```java
@Transactional
public void confirmOrder(Long tenantId, Long orderId) {
    PurchaseOrder order = orders
        .findByIdForChange(tenantId, orderId)
        .orElseThrow();

    order.confirm();

    auditRepository.append(
        OrderConfirmedEvent.from(order)
    );
}
```

If both share the same database transaction and the audit record must be atomic with the Order, the application service transaction wraps both operations.

However, if `auditRepository` uses a different DataSource or `REQUIRES_NEW`, atomicity is no longer guaranteed. For messaging, use an outbox/saga when cross-system consistency is required.

**Repositories do not automatically keep all calls in the same transaction.** Application architecture must define the transaction owner and connection/transaction manager.

## 35. Domain Invariants and Database Constraints Complement Each Other

In `PurchaseOrder.addLine`:

```java
if (quantity <= 0) {
    throw new IllegalArgumentException(
        "Quantity must be positive"
    );
}
```

The database can also enforce:

```sql
ALTER TABLE order_lines
ADD CONSTRAINT ck_order_line_quantity
CHECK (quantity > 0);
```

Reasons to have both:

- Domain methods give early, clear error messages.
- Database constraints protect data against native SQL, bulk DML, ETL, and legacy code.
- Database UNIQUE prevents races that `exists` checks cannot solve.
- FKs protect references.
- Optimistic versioning protects concurrent updates when JPA uses version-aware writes.

**Aggregate repositories do not replace database constraints.** The more write paths exist outside the ORM, the more vital DB constraints become.

## 36. `existsBy...` Before `save()` Does Not Guarantee Uniqueness

Code:

```java
if (orders.existsByOrderNumber(tenantId, number)) {
    throw new DuplicateOrderNumberException();
}

orders.add(order);
```

Two transactions can both observe "does not exist" and both insert. A database UNIQUE constraint is needed:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT uq_order_tenant_no
UNIQUE (tenant_id, order_no);
```

`existsByOrderNumber` improves UX with early feedback, while the unique constraint provides database-level enforcement. When a race occurs, the transaction may fail at `flush`/`commit`; the application boundary must translate the error into an appropriate domain conflict.

A pre-check cannot be treated as a reliable synchronization lock.

## 37. Optimistic Locking Belongs to the Aggregate Update Boundary

Root:

```java
@Version
private Long version;
```

Suppose:

```text
Transaction A loads Order version 3
Transaction B loads Order version 3

A confirms Order, commits → version 4
B modifies Order, flush/commit → stale version conflict
```

The JPA provider may throw `OptimisticLockException` or a wrapper at flush/commit. Spring may translate this into corresponding concurrency exceptions.

A business repository can expose version-aware commands or load managed entities and rely on `@Version` to protect writes. Yet you must verify in practice:

- Do owned child updates increment the root version under your provider/mapping?
- Do bulk JPQL UPDATEs bypass version checking?
- Which version does the client request rely on?
- Should optimistic retries run in a fresh transaction?
- Should business conflicts return HTTP 409/412?

Do not assume every `OrderLine` change automatically increments the Order root version across all providers. If invariants require serializing all modifications within the aggregate, **design explicit root versioning/locking strategies and integration tests**.

## 38. Pessimistic Locking When Needed

A high-contention operation may use:

```java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("""
    SELECT o
    FROM PurchaseOrder o
    WHERE o.id = :id
      AND o.tenantId = :tenantId
    """)
Optional<PurchaseOrder> findLocked(
    @Param("id") Long id,
    @Param("tenantId") Long tenantId
);
```

This uses a Spring Data JPA annotation and a JPA lock mode. An active transaction is required, and exact behavior depends on the DB.

Drawbacks: prolonged locks, deadlocks/timeouts, contention. Do not apply `PESSIMISTIC_WRITE` by default to every repository method "just to be safe" when workloads are mostly read-only.

The repository contract can name it `findForExclusiveChange` or similar, rather than hiding an expensive lock inside an innocent-looking `findById` that callers do not suspect.

## 39. Do Not Arbitrarily Return Entities/Proxies Across the HTTP Boundary

If a controller directly returns:

```java
return orderRepository.findById(orderId);
```

The JSON serializer may:

- Trigger lazy loading.
- Emit N+1 queries.
- Hit `LazyInitializationException` outside the transaction.
- Trigger infinite recursion on bidirectional associations.
- Leak tenant or internal fields.
- Expose unnecessary optimistic/version metadata.
- Serialize massive or sensitive graphs.

A business repository can return managed entities to an application service inside a transaction, while the API should build a **response DTO with explicit fields**. Never turn entity mappings into a public HTTP contract.

---

## 40. What Does `save()` in Spring Data JPA Actually Do?

When calling `JpaRepository.save(entity)`, Spring Data JPA distinguishes new entities from existing ones using its new-entity detection strategy and then invokes `EntityManager.persist` or `merge`.

Consequences:

- `save` does not mean the transaction has committed.
- `persist` makes a new entity managed.
- `merge` returns a managed copy, while the passed-in object may remain detached.
- The provider may send INSERT/UPDATE early or defer until flush.
- IDENTITY generation may force an early INSERT.
- Version/constraint errors can surface at flush or commit.
- For managed entities inside a transaction, dirty checking is usually sufficient.
- For detached graphs from clients, blind merging can overwrite omitted fields or stale state.

**Never accept a raw JSON entity graph from a client and call `save` directly** when the domain has invariants or authorization rules.

## 41. Command DTOs and Domain Behavior

An API receives:

```java
public record ConfirmOrderCommand(
    Long tenantId,
    Long orderId,
    Long expectedVersion
) {}
```

Application:

```java
@Transactional
public void confirmOrder(ConfirmOrderCommand command) {
    PurchaseOrder order = repository
        .findByIdForChange(
            command.tenantId(),
            command.orderId()
        )
        .orElseThrow();

    if (!Objects.equals(
            command.expectedVersion(),
            order.getVersion())) {
        throw new StaleOrderException();
    }

    order.confirm();
}
```

The pre-check helps return a domain conflict early. However, **pre-checks do not replace `@Version`**: between the check and commit, another transaction may update the row. Database/JPA optimistic versioning at flush/commit must serve as the final lost-update safeguard.

Custom imports/classes must be implemented. On the web, versions may be passed via ETag/If-Match, but must map accurately to the aggregate version and return appropriate HTTP semantics.

## 42. Do Not Let the Repository Decide Every Status Transition

A method:

```java
orderRepository.updateStatus(orderId, "CONFIRMED");
```

moves state transition logic out of the aggregate. It can bypass:

- Non-empty Order checks.
- Payment rules.
- Total invariants.
- Allowed transitions.
- Domain events.
- Version checking.
- Audit requirements.

Prefer domain operations:

```java
order.confirm();
```

with the repository persisting the changes.

In very large workloads, bulk status updates may be designed as specialized SQL commands; in that case, **intentionally reproduce any required invariants/callbacks/version checks** via SQL or domain policies. Never treat plain bulk DML as an automatic substitute for a domain method.

---

## 43. Bulk JPQL UPDATE Bypasses the Entity Lifecycle

Example:

```java
@Modifying
@Query("""
    UPDATE PurchaseOrder o
    SET o.status = :status
    WHERE o.tenantId = :tenantId
      AND o.id IN :ids
    """)
int bulkSetStatus(
    @Param("tenantId") Long tenantId,
    @Param("ids") Collection<Long> ids,
    @Param("status") OrderStatus status
);
```

This is a Spring Data/JPA bulk update. Key differences:

- Does not call domain `order.confirm()` per aggregate.
- Does not use standard managed-entity dirty checking.
- Entity lifecycle callbacks may not fire per entity.
- May not automatically check/increment optimistic versions.
- Existing persistence context may contain stale entities.
- Query can violate business transitions if it filters solely by ID.
- Actual updated row count should be verified.

If business rules allow mass transitions based on clear SQL predicates, design them deliberately and test invariants/race conditions. **Do not disguise a bulk update under a name like "saveOrder" that misleads callers into expecting managed-entity behavior.**

## 44. Delete and Cascade Semantics in Aggregates

If `PurchaseOrder` has `orphanRemoval=true` on Lines, `order.removeLine(...)` can delete the owned child row on flush.

However, `repository.deleteById(orderId)` deletes the root and may cascade depending on mapping/schema; it does not automatically check business rules such as "shipped orders cannot be deleted."

A clear contract might distinguish:

```java
void removeDraftOrder(...);
void archiveOrder(...);
void deleteExpiredTemporaryOrder(...);
```

Still, deletion methods do not always belong in the repository: business logic is often better served by `order.cancel()` and persisting the status change. Only physical deletion operations need an explicit persistence method backed by authorization/retention policies and transactions.

## 45. Audit/Event Logging May Need a Separate Repository

Confirming an Order may emit an `OrderConfirmed` event. There are two types:

- **Domain event:** describes an event within the domain.
- **Audit/persistence log:** records history or an outbox record.

If atomicity with the Order update is required, the application service/unit of work can persist the Order and outbox row in the same transaction. If logs are append-only and independent, a dedicated DAO/event store adapter makes sense.

Do not force an audit table to be a child entity inside the Order graph merely because of a foreign key, and do not publish messages over the network before commit expecting rollback to retract them.

---

## 46. A Repository Is a Collection Abstraction, Not an Actual Collection

In DDD, a repository is often described as a collection-like interface for aggregates:

```java
repository.add(order);
repository.findById(id);
repository.remove(order);
```

However, database operations have characteristics that in-memory collections lack:

- SQL has latency and locking behavior.
- Query results may not have associations loaded.
- Transactions can roll back.
- Constraints can fail at flush/commit.
- Optimistic conflicts can occur.
- Pagination and query timeouts apply.
- Entity identity is tied to the persistence context.
- Databases have concurrent writers.
- Failovers and connection errors happen.

Do not design interfaces promising "instant immutable in-memory collection semantics" when implementations must handle a real DB.

A repository abstraction should **hide unnecessary infrastructure** without **obscuring critical correctness and performance characteristics**.

## 47. Repositories Should Not Unconditionally Return `Stream<Entity>`

A method:

```java
Stream<PurchaseOrder> findAll();
```

may require keeping the EntityManager, transaction, and connection open for the entire duration of stream consumption. Some JPA implementations may materialize all results instead of bounded streaming.

If an application exports millions of Orders, consider:

- Chunked DTO projections.
- Cursors/streams with explicit lifecycle management.
- Keyset pagination.
- JDBC batching for writes.
- Stateless provider APIs when appropriate.
- Backpressure and restart checkpoints.
- Avoiding huge persistence contexts.

A domain-oriented repository does not require every report to flow through managed aggregate entities.

## 48. Transaction Outcomes Can Still Fail After Repository Return

```java
orders.add(order);
// add() returns, but the transaction has not committed yet.
```

JPA/DB may still throw errors at flush/commit:

- UNIQUE violation.
- FK/CHECK constraint.
- Optimistic version conflict.
- Lock wait/timeout.
- Connection failure.
- Deferred constraint.

The application service/proxy boundary must handle exceptions and translate them into appropriate domain/API errors. **A repository must not claim "permanently saved" simply because `save()` returned.**

## 49. Categorizing Exceptions by Layer

| Layer | Example | Handling |
| --- | --- | --- |
| Domain rule | `CannotConfirmEmptyOrder` | Return business validation error |
| Aggregate not found | `OrderNotFound` | 404 or hidden per policy |
| Optimistic conflict | `OptimisticLockException` | Conflict/retry policy in a fresh transaction |
| DB integrity | UNIQUE/FK/CHECK | Translate selectively; do not map every error to conflict |
| Infrastructure | Connection timeout | Bounded retry with idempotency or failure handling |
| Authorization | Tenant/permission denied | Enforce before acting; avoid leaking data |

Do not make the domain layer import every Hibernate exception just to know an "Order is duplicated." Infrastructure adapters or application boundaries can translate provider-specific failures; for errors that only surface when the Spring transaction interceptor commits, translation must sit **at a boundary enclosing the commit**.

---

## 50. Testing: Verifying Business Invariants Without a DB

Aggregate unit tests:

```java
@Test
void cannotConfirmEmptyOrder() {
    PurchaseOrder order =
        new PurchaseOrder(7L, "ORD-001");

    assertThrows(
        IllegalStateException.class,
        order::confirm
    );
}
```

Testing line additions:

```java
@Test
void orderTotalEqualsSumOfLines() {
    PurchaseOrder order =
        new PurchaseOrder(7L, "ORD-002");

    order.addLine(
        11L, 2, new BigDecimal("10.00")
    );
    order.addLine(
        12L, 3, new BigDecimal("5.00")
    );

    assertEquals(
        0,
        order.getTotalAmount()
             .compareTo(new BigDecimal("35.00"))
    );
}
```

Unit tests are fast and need no Hibernate. They prove domain methods, **not cascade, flush, or constraint mappings**.

## 51. In-Memory Fake Repositories: Use for the Right Purpose

A fake for unit-testing an application service:

```java
final class FakeOrderRepository
        implements PurchaseOrderRepository {

    private final Map<Long, PurchaseOrder> byId =
        new HashMap<>();

    @Override
    public Optional<PurchaseOrder> findByIdForChange(
            Long tenantId, Long orderId) {

        PurchaseOrder found = byId.get(orderId);

        if (found == null
                || !found.getTenantId().equals(tenantId)) {
            return Optional.empty();
        }

        return Optional.of(found);
    }

    @Override
    public void add(PurchaseOrder order) {
        if (order.getId() == null) {
            throw new UnsupportedOperationException(
                "Fake expects assigned identifiers"
            );
        }

        byId.put(order.getId(), order);
    }
}
```

**Note:** the demo entity uses `GenerationType.IDENTITY` and has no assigned ID prior to persist, so this fake **is unsuitable for testing the placement flow as-is**. This illustrates an important issue: a fake simulating identity behavior must assign IDs or the domain model must use assigned IDs. Do not write a fake with divergent semantics and treat service tests as proof of the real repository.

Better fake designs:

- Introduce `OrderIdGenerator` into application/domain and use assigned IDs.
- Have the fake assign IDs per the port contract.
- Unit-test `confirmOrder` on Orders that already have IDs, while integration-testing `placeOrder` with JPA.
- Use test doubles for orchestration logic, without claiming full persistence coverage.

**Fake repositories help test orchestration; they do not replace JPA integration tests.**

## 52. Integration Testing the JPA Adapter

Using PostgreSQL Testcontainers/Flyway or a production-like DB, test:

1. Seed a PurchaseOrder and two owned Lines.
2. Call `repository.add(order)` inside a transaction.
3. Commit and open a fresh EntityManager.
4. Call `findByIdForChange` and verify the Order and its Lines.
5. Verify a tenant mismatch does not find the Order.
6. Call `order.removeLine`, commit, and verify the orphan row was deleted.
7. Verify `order.confirm` enforces the empty-order invariant.
8. Verify `UNIQUE(tenant_id, order_no)` via the database constraint.
9. Test optimistic locking across two independent contexts.
10. Verify no partial data is committed after rollback.

Testing `repository.save(order)` followed by `assertNotNull(order.getId())` does not prove the aggregate committed or child mappings work.

## 53. Testing Cascades and Orphan Removal

Example:

```java
@Test
void addingOrderPersistsOwnedLines() {
    PurchaseOrder order =
        new PurchaseOrder(7L, "ORD-TEST");

    order.addLine(
        101L, 2, new BigDecimal("12.00")
    );
    order.addLine(
        102L, 1, new BigDecimal("8.00")
    );

    transactionTemplate.executeWithoutResult(status -> {
        orders.add(order);
    });

    // Use a new transaction/EntityManager to query.
    // Assert the root row and two child rows have the expected order_id.
}
```

The example uses Spring `TransactionTemplate` and the demo JPA mapping. Assertions are written as guidance because query/cleanup details depend on the test harness. Test both FK ownership and line count; checking only `order.getLines().size() == 2` before commit does not test cascade persistence.

## 54. Testing Optimistic Conflicts and State Preservation

Seed an Order at version 0. Two independent EntityManagers load the same version:

```text
EM A: load Order v0 ── confirm ── commit v1
EM B: load Order v0 ── change ── flush/commit fails
DB: Order retains A's committed state
```

Assertions:

- Failure type matches optimistic conflict or the expected wrapper/cause.
- Transaction B rolls back.
- A fresh context reads A's state.
- No audit/outbox row from attempt B is committed.
- No stale object is reused after the conflict.

If owned child updates do not bump the root version as expected, adjust the versioning/locking strategy and retest.

## 55. Testing Query Projections Differs from Testing Aggregate Behavior

Query read-model test:

```java
List<OrderSummary> rows =
    orderQueryStore.findRecent(
        7L,
        PageRequest.of(0, 20)
    );
```

Verify:

- Tenant scope.
- `ORDER BY`/page size.
- Exact DTO fields.
- No N+1 queries when mappers access Customer names.
- SQL query count with a multi-Order dataset.
- Not fetching to-many collections just to return summaries.
- Indexes/plans when performance-critical.

Command repository tests emphasize consistency, transactions, and invariants. **Do not apply identical criteria to every repository method.**

---

## 56. Role of DAOs in an Architecture with Domain Repositories

A system can simultaneously have:

```text
Domain:
  PurchaseOrderRepository
  ProductRepository
  CustomerRepository

Read/report:
  OrderSummaryQueryDao
  SalesReportDao
  InventorySnapshotDao

Operations/maintenance:
  LegacyOrderImportDao
  DataRepairDao
  Migration scripts
```

Provided that:

- Normal business writes go through domain rules and transaction designs.
- Low-level repair/bulk code has controlled permissions and tests.
- Read-only reporting does not accidentally return managed mutable aggregates to callers.
- Components understand consistency, caching, and query semantics.
- Two layers do not independently mutate the same invariant under conflicting rules.

Business repositories and DAOs **are not mutually exclusive**. They serve different kinds of operations.

## 57. Do Not Apply Aggregate Repositories Dogmatically

Situations not needing heavy abstractions:

- Read-only province/city lookup tables.
- Simple `UserPreference` key/value mappings.
- Internal MVPs with minimal domain rules.
- Admin CRUD forms without complex lifecycles.
- Services running SQL batches with no useful object-oriented domain model.
- Columnar/OLAP SQL analytics pipelines.

A direct `JpaRepository<SimpleSetting, Long>` can be a great choice. Creating a domain repository interface + adapter + assembler + DTO + query spec for every key/value pair increases code without meaningfully protecting invariants.

Focus on change cost and domain risk, not layer count.

## 58. Signs You Need to Separate Business Repositories from Table Wrappers

Indicators:

- Multiple services must call 3–5 repositories to complete a single domain action.
- A rule like "confirmed Orders cannot edit lines" is duplicated in multiple places.
- Multiple callers mutate total/status using unrestricted setters.
- The DB accumulates inconsistent rows despite CRUD methods succeeding.
- Schema changes force edits across controllers, services, and business logic.
- Transaction boundaries are unclear.
- Tests struggle to verify aggregate invariants.
- List endpoints always load entire entity graphs.
- APIs return entities directly with lazy serialization bugs.
- Concurrency conflicts go unhandled.
- Tenant/authorization filters are duplicated and often forgotten.
- Audit/event writes commit in different transactions from critical data.

Not every sign mandates full DDD; they indicate a need to **define clear behavioral and persistence boundaries**.

## 59. Signs a Business Repository Is Over-Engineered

At the opposite extreme:

- Repositories contain dozens of methods merely renaming `findAll`/`save`.
- Every entity has a domain interface, adapter, mapper, and Spring store despite having zero rules.
- Read-only reports must load massive aggregates.
- Nobody knows who owns transactions because each abstraction hides a layer.
- Adapters start calling payment gateways or email services.
- Repositories return generic `Object` or `Map<String, Object>` with unclear semantics.
- Everything must route through an overly generic one-size-fits-all `BaseRepository<T>`.
- Optimal JPQL/SQL is hard to use because abstractions forbid query-specific projections.
- Ports preserve every framework type while merely changing package names.
- Unit tests rely on fakes whose semantics diverge from JPA/DB.
- Domain and persistence are split into two models with two-way mapping for no clear benefit.

The usual cure is **making interfaces smaller and responsibilities clearer**, rather than automatically adding more layers.

## 60. `GenericRepository<T, ID>`: Convenient, Yet Limited

An interface:

```java
public interface GenericRepository<T, ID> {
    Optional<T> findById(ID id);
    T save(T entity);
    void delete(T entity);
    List<T> findAll();
}
```

reduces boilerplate, but assumes every aggregate:

- Shares the same lifecycle.
- Can be arbitrarily saved or deleted.
- Supports unbounded `findAll` queries.
- Uses the same concurrency policy.
- Needs no tenant scope.
- Has no business-specific retrieval needs.

For complex domains, generic interfaces easily expose **invalid operations** such as deleting a paid Invoice or calling `findAll` on millions of rows.

Use generic bases in infrastructure where appropriate; **domain ports should expose only operations valid for each aggregate/use case**.

---

## 61. Exercise 1: One Table, One Repository?

There are five tables: Orders, Lines, Payments, StatusHistory, and Customers.

**Question:** Must we create five business repositories?

**Answer:** No. Identify aggregate roots, lifecycles, and consistency boundaries. Lines may belong to Order; Payments may be a separate aggregate; StatusHistory may be a log/read model; Customer is a separate aggregate.

## 62. Exercise 2: Deleting a Line When Order Is Confirmed

A public `OrderLineRepository.deleteById(lineId)` can delete a row even if the Order is CONFIRMED.

**Fix:** Place `order.removeLine` checking `DRAFT`, updating total, and persisting through the Order aggregate. DB constraints should also align.

## 63. Exercise 3: Each Repository Commits Individually

A service creates an Order and then three Lines using four separate transactions.

**Answer:** Risk of partial commits. Place the transaction at the application use case when atomicity is required.

## 64. Exercise 4: Repository Sends Email

`OrderRepository.confirmAndEmailCustomer` both UPDATEs the DB and invokes SMTP.

**Answer:** Mixes persistence and side effects; separate domain/application orchestration and after-commit/outbox strategies.

## 65. Exercise 5: `save()` on a Managed Entity

A service loads an Order inside a transaction, calls `order.confirm()`, and does not call `save()`.

**Answer:** With a JPA managed entity and transaction commit, dirty checking typically synchronizes changes. `save` is not strictly required merely because Spring Data JPA is used.

## 66. Exercise 6: Detached Merge

A client submits a stale raw entity JSON and the controller calls `repository.save(entity)`.

**Answer:** Risks stale overwrites, authorization bypass, and unintended association changes. Use a command DTO, load the managed aggregate, invoke business methods, and enforce optimistic version policies.

## 67. Exercise 7: Does Product Belong to Order?

OrderLine has `@ManyToOne Product`.

**Answer:** A relationship does not mean Product is owned by Order. Do not cascade REMOVE to Product; define aggregate boundaries clearly.

## 68. Exercise 8: Read-Only Dashboard

A dashboard only needs Order ID, customerName, and total.

**Answer:** Use DTO projections or a read query repository; do not force loading the whole aggregate with Lines.

## 69. Exercise 9: N+1

A repository lists 50 Orders and the mapper calls `order.getCustomer().getName()`.

**Answer:** Likely N+1; fix with query projections or appropriate to-one JOIN FETCH/EntityGraph and measure SQL count.

## 70. Exercise 10: Collection Pagination

`findAll(Pageable)` uses `JOIN FETCH lines` and returns 20 Orders.

**Answer:** Risk of in-memory pagination/row multiplication; use DTOs or controlled two-phase IDs + batch fetching.

## 71. Exercise 11: Unique orderNo

Two threads call `existsByOrderNumber` and then insert an Order.

**Answer:** Race condition. Enforce `UNIQUE(tenant_id, order_no)` in the DB and translate unique conflicts at the transaction boundary.

## 72. Exercise 12: Status Transition via Bulk UPDATE

Bulk JPQL updates `status=CONFIRMED` for 10,000 rows.

**Answer:** Bypasses normal domain methods, callbacks, and version behavior. Use only when the business permits it and SQL checks/invariants are explicitly designed.

## 73. Exercise 13: Optimistic Version on Children

Two threads modify two different OrderLines; does the root version always increment?

**Answer:** Not guaranteed across all providers/mappings. If invariants require root-level concurrency protection, test and design explicit locking/versioning.

## 74. Exercise 14: Tenant Query

`findById(orderId)` returns an Order belonging to another tenant.

**Fix:** Enforce tenant-scoped repository contracts, authorization policies, and appropriate DB protections.

## 75. Exercise 15: Entity Gains an Independent Lifecycle

OrderLine begins having its own fulfillment/returns workflow with direct edit permissions.

**Answer:** Re-evaluate aggregate boundaries and introduce a repository for that lifecycle; do not cling to child ownership solely because of initial schema design.

## 76. Exercise 16: Are DAOs Forbidden?

A sales report needs native SQL GROUP BY across multiple tables.

**Answer:** No. A read DAO/SQL projection can be an appropriate and efficient abstraction.

## 77. Exercise 17: Pass-Through Service

`UserService.save(user) { return userRepo.save(user); }` adds no rules or distinct transaction semantics.

**Answer:** Consider removing the layer or adding genuine use-case responsibilities rather than keeping it just to satisfy an architectural diagram.

## 78. Exercise 18: Domain Port Depending on Pageable

A domain interface imports `org.springframework.data.domain.Pageable`.

**Answer:** Pragmatic Spring-centric designs may accept this. If a framework-independent domain is desired, define custom query criteria/page abstractions or move query interfaces to the application/read layer.

## 79. Exercise 19: L2/L1 Cache in Tests

A test calls `save` and then `findById` in the same transaction and sees the entity.

**Answer:** Does not prove committed DB state. Commit and read from a fresh context, accounting for caching where needed.

## 80. Exercise 20: Version Conflict

Two EntityManagers update an Order with the same stale version.

**Answer:** `@Version` can raise an optimistic conflict at flush/commit; test that the DB preserves the winner's state and retry in a fresh transaction if policy permits.

## 81. Exercise 21: Physical Delete vs Cancel

`deleteById` deletes a paid Order, breaking audit/compliance.

**Answer:** The business action `cancel` differs from physical deletion; enforce lifecycle/retention rules in domain/application layers alongside appropriate DB permissions/constraints.

## 82. Exercise 22: Repository Returning Stream

A repository streams 1 million managed Orders without controlling EM/transaction lifecycle.

**Answer:** Resource leak and heap pressure; use bounded DTO queries, proper JDBC streaming lifecycles, or chunking.

## 83. Exercise 23: In-Memory Fake IDs

A fake repository assigns no ID, while the real JPA repository uses `IDENTITY`.

**Answer:** The fake fails to reproduce creation semantics. Adjust the fake/port or test creation flows at the integration layer.

## 84. Exercise 24: Overly Generic Repository

`GenericRepository` exposes `deleteAll` and `findAll` for every aggregate.

**Answer:** Risks invalid operations, unbounded queries, and tenant leaks. Public ports should expose small capability sets aligned with use cases.

## 85. Exercise 25: Designing the Order Feature

**Requirement:** Design APIs to place orders, adjust quantities, confirm, cancel, and list Orders.

**Implementation approach:**

1. Identify root `PurchaseOrder` and owned `OrderLine`.
2. Domain methods `addLine`, `changeQuantity`, `confirm`, `cancel`.
3. Domain repository port for loading/writing the aggregate.
4. Application service handling transactions and authorization.
5. JPA mapping cascade/orphanRemoval strictly for owned children.
6. `@Version` and DB UNIQUE/FK/CHECK protecting concurrency and integrity.
7. Separate repositories for Product/Customer aggregates.
8. Query repository/DTO projections for lists and reports.
9. Tenant-scoped retrieval and capped pagination.
10. JPA integration tests for cascades, rollbacks, and optimistic conflicts.
11. Tests for list SQL count/N+1 and fetch strategies.
12. Consider outbox/after-commit for external events or payment side effects.

**Not every step requires a separate class:** class count should reflect real complexity, testability, and maintainability needs.

---

## 86. Checklist for Distinguishing Business Repositories from Table Wrappers

When evaluating a repository design:

1. Does the repository name come from a domain concept or a SQL table name?
2. Is the aggregate root identified?
3. Are owned child entities clearly distinguished?
4. Are owned children prevented from arbitrary mutation by outside callers?
5. Are business invariants enforced in domain methods rather than scattered across services?
6. Does a multi-row use case have a clear transaction boundary?
7. Do repository methods avoid committing independently and causing partial transactions?
8. Are application orchestration and persistence responsibilities separated?
9. Do repositories avoid calling HTTP/email/payment outside the DB?
10. Does the public interface avoid exposing unnecessary CRUD operations?
11. Are `cancel`/`archive` business actions kept distinct from `deleteById`?
12. Is a separate domain port needed, or is a direct Spring Data repository sufficient?
13. If a domain port exists, does it avoid infrastructure dependencies?
14. Are JPA adapters clear without adding pointless boilerplate?
15. Do entity mappings preserve aggregate ownership?
16. Are cascade removes prevented from propagating to independent aggregates?
17. Do root methods guard state transitions?
18. Is managed-entity dirty checking properly understood?
19. Is blind `merge` of detached graphs from raw JSON avoided?
20. Are aggregate versioning and locking policies defined?
21. Are child updates protected by root versioning when required?
22. Do DB UNIQUE/FK/CHECK constraints enforce invariants at storage?
23. Are `exists` pre-checks prevented from being trusted against race conditions?
24. Are tenant/authorization scopes applied to necessary queries?
25. Are soft delete, cancel, archive, and physical delete clearly distinguished?
26. Are row limits and pagination applied to list queries?
27. Are read-only DTO queries separated from aggregate command loads?
28. Has the fetch plan of `findForChange` been verified?
29. Are multi-collection `JOIN FETCH` + pagination pitfalls avoided?
30. Is it understood that `EntityGraph` does not guarantee a single SQL query?
31. Are query/read DAOs used when reports do not need managed entities?
32. Is it understood that bulk DML bypasses entity lifecycle and can leave L1 stale?
33. Are exception and transaction completion boundaries defined?
34. Are optimistic conflict retries executed in a fresh transaction when valid?
35. Is there an outbox/after-commit policy for external side effects?
36. Do DB-independent domain unit tests exist?
37. Do JPA integration tests cover cascade/orphanRemoval/constraints?
38. Does verification read back using a fresh EntityManager after commit?
39. Are tenant isolation and soft-delete behaviors tested?
40. Are SQL statement counts tested for read projections and N+1?
41. Do fake repositories align closely with production semantics?
42. Is hardcoded database schema avoided in application business logic?
43. Are overly broad generic base repositories avoided?
44. Are read/write costs measured before splitting very large aggregates?
45. Are DAOs/table gateways allowed when they are genuinely the right tool?
46. Are DDD design choices distinguished from mandatory JPA rules?
47. Are interfaces that merely rename `JpaRepository` methods without adding value avoided?
48. Is repository ownership clearly understood across the team?
49. Are invariants protected when non-ORM writers also modify data?
50. When schemas change, is business logic insulated by appropriate abstractions?

This checklist is not meant to force every project into full-blown DDD. It helps answer whether **this repository protects a clear business need or is merely a CRUD forwarder for a table.**

## Conclusion

**Business repositories** and **per-table wrappers** differ in more than just naming. They differ in what they abstract:

- **Table gateways/DAOs** organize SQL/CRUD operations around storage structures; they are very useful for reporting, ETL, maintenance, and simple data.
- **Business repositories** organize retrieval and persistence of domain objects or aggregate roots in use-case terms, preventing callers from coordinating child tables manually and bypassing business invariants.
- **EntityManager/JPA providers** are technical mechanisms managing entity identity, dirty checking, lifecycle, flushing, and SQL; they can power a repository internally without dictating aggregate boundaries.
- **Spring Data `JpaRepository`** offers convenient CRUD that can back a business repository; it has no built-in knowledge of valid state transitions or tenant permissions.
- An aggregate may span multiple tables, and a report may read across multiple aggregates without loading managed object graphs.
- Transactions, database constraints, optimistic locking, and application policies are essential so business repositories maintain correctness under concurrent callers.
- You can implement decoupled domain ports/adapters or use Spring Data JPA directly in simple CRUD modules; base the choice on real complexity and practical payoff rather than dogma.
- Favor DTO projections/read DAOs for aggregated reads; route aggregate writes through proper invariants.
- Never use the "Repository" label to hide an unclear transaction boundary, a poor fetch plan, or updates that bypass domain rules.

The key question when designing each repository is not **"How many tables exist so I can create that many interfaces?"**, but rather: **"Which business objects have lifecycles and invariants to protect? Which valid access patterns does the application need? And how will JPA/SQL support them without leaking storage responsibilities into business code?"**

Answering those three questions well yields a persistence layer that fits the business, remains testable, and retains full ability to optimize SQL as data scales.
