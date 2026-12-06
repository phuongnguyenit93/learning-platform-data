# Designing Domain Object Boundaries Instead of Wiring Every Table into a Graph

A relational database typically has many tables linked by foreign keys. When translating a schema to JPA, a common habit is declaring `@OneToMany`, `@ManyToOne`, `@OneToOne`, or `@ManyToMany` for **every foreign key**, letting every entity navigate to dozens of other entities. The result is an ever-growing object graph: from customer to orders, from orders to products, suppliers, warehouses, payments, and back again.

JPA **does not require** the object model to contain a bidirectional link for every relationship in the database. Good design starts with a business question: **which data must be controlled and changed together to uphold a consistency rule?** The answer helps define **aggregate boundaries (business object clusters)**, each entity's responsibilities, and how to reference other aggregates.

This lesson in the **Entity Relationships** section guides how to keep JPA associations only where genuinely needed, use identifiers to link independent business parts, and organize read queries without turning the entire schema into a single entity graph.

## 1. Why Should You Not Map Every Foreign Key as a JPA Relationship?

Suppose a sales system has the following linked schema:

```mermaid
flowchart LR
    C["Customer"] --> O["Order"]
    O --> L["OrderLine"]
    L --> P["Product"]
    P --> S["Supplier"]
    P --> I["Inventory"]
    O --> PM["Payment"]
    O --> SH["Shipment"]
    SH --> W["Warehouse"]
```

The diagram above is **sensible at the relational data level**: it shows which tables need to reference one another. Yet if every edge becomes an object field on entities—and many edges are declared bidirectionally—a line like `customer.getOrders().get(0).getLines().get(0).getProduct().getSupplier()` can trigger a chain of queries and couple business areas that ought to evolve independently.

Common consequences:

- **Bloated object graphs:** loading one entity inadvertently traverses multiple relationships and materializes unneeded data.
- **N+1 queries:** iterating collections and lazy associations in loops can issue numerous extra SQL queries.
- **Hard-to-control transactions:** a single update flow must understand entities and lifecycles across disparate features.
- **Dangerous cascades:** indiscriminately using `CascadeType.ALL` causes deleting or saving one entity to impact data managed by another business area.
- **Tight source-code coupling:** modifying a catalog table/model can force changes to order entities even though order logic only needs a product ID.
- **JSON serialization issues:** APIs returning entities directly easily trigger lazy loading, bidirectional relationship recursion, or unintended data leaks.
- **Difficulty enforcing business rules:** public setters and collections let code anywhere modify part of the graph without passing through consistency rules.

Key distinction: **foreign keys in the database express referential integrity; object relationships in JPA express how the Java model navigates and manages lifecycles**. Both roles are related, yet do not require a one-to-one mapping.

## 2. Three Conceptual Layers to Keep Separate

| Concept | What question does it answer? | Example |
|---|---|---|
| **DB relationship** | Which record can reference which record, and what constraints are needed? | `orders.customer_id` can have an FK to `customers.id` |
| **JPA relationship** | From this object, which objects do we need to navigate to, and how should fetch/cascade behave? | `Order.lines` is `@OneToMany` to `OrderLine` |
| **Aggregate boundary** | Which objects must change consistently within one business unit of work? | `Order` together with `OrderLine` forms an aggregate |

### 2.1. Entity

An **entity** has identity and lifecycle. For instance, `Order` exists with a stable ID even as status names, shipping addresses, or order lines change. In JPA, entities are typically annotated with `@Entity` and have `@Id`.

### 2.2. Value Object

A **value object** is defined primarily by its values, such as `Money` or `ShippingAddress`. Without independent identity and lifecycle, it can be an `@Embeddable` class or suitable Java type instead of an independent entity.

### 2.3. Aggregate and Aggregate Root

An **aggregate** is a cluster of entities/value objects treated as **a business consistency boundary**. The **aggregate root** is the entry point for modifying members of the cluster.

Example:

- `Order` is the root.
- `OrderLine` is a child entity belonging to the order; it should not be created or deleted by other features bypassing `Order`.
- `Customer` has its own identity and lifecycle; an order only needs `customerId` and can store snapshot details at order placement time.
- `Product` belongs to the catalog; an order needs `productId`, quantity, and unit price at ordering time, without owning the product's lifecycle.

**An aggregate is not synonymous with one table**, nor is it synonymous with a giant object graph. One aggregate may map to multiple tables; one business operation may also need to coordinate multiple aggregates.

### 2.4. Bounded Context

A **bounded context** is the scope within which a model and business language hold consistent meaning, such as Ordering, Catalog, Inventory, or Payments. It is a broader conceptual boundary than an aggregate; a bounded context can contain multiple aggregates.

Do not confuse them: an aggregate is a **consistency boundary in the domain model**, while a bounded context is a **model and language boundary**. You cannot equate every table to an aggregate or every Java module to a bounded context.

## 3. Defining Boundaries via Business Invariants

An **invariant** is a rule that must always hold true at required business points. List these rules before sketching JPA relationships.

For the sales system:

| Rule | Data needing joint control | Suggested boundary |
|---|---|---|
| A confirmed order must have at least one line | `Order` and `OrderLine` | Same aggregate |
| Each line's quantity must be greater than 0 | `OrderLine` belonging to an order | Controlled through the root |
| Total must reflect lines and locked-in prices | Lines and totals within the same order | Same aggregate or computed from lines |
| A product may change name/price after an order is placed | `Product` and `Order` have different lifecycles | Two independent aggregates; snapshot price in order |
| A customer changing account address must not alter past orders | `Customer` and `Order` differ in effective time | Two aggregates; snapshot shipping address |
| One product is used across many orders | Product exists independently of any order | Do not cascade `REMOVE` from Order to Product |
| Inventory deduction must avoid overselling | Inventory needs dedicated concurrency control | Separate inventory aggregate or stock reservation service |

**Key question:** when a business action modifies one object, which other objects **must change together within the same consistent transaction**?

If an object can be modified, looked up, and managed independently without violating the other object's invariants, it generally does not belong in the same aggregate.

### Do Not Lump Everything Together for a "Big Transaction"

Placing an order may involve customer, selling price, stock quantity, payment, and shipping. That does not mean all of that data belongs in one aggregate. Many rules can be executed via application workflows or event coordination; transactions should be designed per data boundary.

Conversely, if an invariant **genuinely** requires updating multiple entities atomically, splitting them arbitrarily can introduce consistency bugs. Boundaries must emerge from business rules, not a personal preference for using fewer `@OneToMany`s.

## 4. Example Design: Order as Aggregate, Customer and Product as External References

Proposed model:

```mermaid
flowchart LR
    subgraph O["Order aggregate"]
      OR["SalesOrder (root)"]
      OL["OrderLine"]
      OR -->|"owns lifecycle"| OL
    end
    C["Customer aggregate"]
    P["Product aggregate"]
    I["Inventory aggregate"]
    OR -.->|"customerId"| C
    OL -.->|"productId"| P
    P -.->|"productId"| I
```

Solid arrows denote object relationships managed inside the aggregate. Dashed arrows express **reference by identifier**, without requiring a JPA association declaration.

For an order, we need:

- `SalesOrder.id`: order identifier.
- `SalesOrder.customerId`: customer identifier; can have an FK if in the same database.
- `SalesOrder.lines`: `OrderLine`s belonging to the order's lifecycle.
- `OrderLine.productId`: independent product identifier.
- `OrderLine.unitPrice`: **locked-in unit price** at ordering time; unaffected if `product.price` changes later.
- `Order.status`: status mutated via root domain methods.
- `@Version`: basis for optimistic concurrency control when updating the root via JPA.

This design still allows a relational schema with multiple FKs. What changes is **the object API and management responsibility**, not removing data constraints.

## 5. JPA Mapping Within the Order Aggregate Boundary

The example uses Java 17+, Jakarta Persistence 3.1, and a provider supporting `GenerationType.UUID` (such as Hibernate 6). The code illustrates entity relationships and consistency; Spring Data JPA repositories/services are shown in a later section.

### 5.1. Aggregate Root Class `SalesOrder`

```java
package demo.order;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Version
    private long version;

    @Column(name = "customer_id", nullable = false, updatable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected SalesOrder() {
        // JPA constructor.
    }

    public SalesOrder(UUID customerId) {
        this.customerId = Objects.requireNonNull(customerId);
        this.status = OrderStatus.DRAFT;
        this.createdAt = Instant.now();
    }

    public UUID getId() {
        return id;
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public List<OrderLine> getLines() {
        return List.copyOf(lines);
    }

    public void addLine(
            UUID productId, int quantity, BigDecimal unitPrice) {
        requireDraft();
        lines.add(new OrderLine(this, productId, quantity, unitPrice));
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLine::lineTotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                    "Cannot confirm an order without lines");
        }
        status = OrderStatus.CONFIRMED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only a draft order can be modified");
        }
    }
}
```

```java
package demo.order;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
```

Notable decisions:

- **`customerId` is a `UUID`, not `Customer customer`.** The root does not own the customer's lifecycle.
- **`lines` is a JPA relationship** because order lines belong to the order's lifecycle and order confirmation rule.
- **`cascade = ALL` stays strictly inside the aggregate:** creating/deleting an order affects lines belonging to the order. Do not place similar cascades onto Customer or Product.
- **`getLines()` returns an unmodifiable list.** Changes must pass through root behavior, such as `addLine`.
- **`@Version` is placed on the root** to support optimistic locking when the root is updated. Whether editing only a child entity increments the root's version depends on provider management/SQL; do not assume this alone replaces a verified concurrency strategy.
- **`total()` is computed from lines**, avoiding turning totals and line items into conflicting data sources in this example. If a system persists the total for optimization, both must be updated under the same invariant.

### 5.2. Child Entity `OrderLine`

```java
package demo.order;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Column(name = "product_id", nullable = false, updatable = false)
    private UUID productId;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {
        // JPA constructor.
    }

    OrderLine(
            SalesOrder order,
            UUID productId,
            int quantity,
            BigDecimal unitPrice) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "unitPrice must not be negative");
        }

        this.order = Objects.requireNonNull(order);
        this.productId = Objects.requireNonNull(productId);
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public UUID getProductId() {
        return productId;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public BigDecimal lineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

The `@ManyToOne` relationship from `OrderLine` to `SalesOrder` is an **internal aggregate link**, serving a practical role in mapping the `order_id` FK. Field `productId` remains a scalar key because an order line is not responsible for updating a product's lifecycle.

`@ManyToOne(fetch = LAZY)` tells the provider to avoid loading the order immediately when reading a line where lazy loading is supported; yet per the specification this remains a hint. Do not rely on the annotation strictly eliminating all SQL. Conversely, omitting fetch configuration leaves many `@ManyToOne` associations defaulting to `EAGER` in JPA, easily causing unintended loads.

A practical detail: `OrderLine` should only be instantiated via the root or an invariant-enforcing factory. The constructor is package-private to express that intent; Java access modifiers **are not a DB security measure**, rather a way to structure code around domain ownership.

### 5.3. Why Have a Bidirectional Relationship Inside the Aggregate?

`SalesOrder.lines` gives the root access to its lines, while `OrderLine.order` lets the provider manage the foreign key. With `mappedBy = "order"`, `OrderLine.order` is the **owning side** of the relationship in JPA. Thus `addLine` must construct the line with `order = this`; merely adding a child object with a null order field into the collection leaves the mapping inconsistent.

There is no rule that every `@OneToMany` must be bidirectional. If a problem is simpler with unidirectional mapping or value objects, you can choose that approach. The goal is keeping representations small and serving invariants, not adding getter pairs on every table.

## 6. Relational Schemas Still Keep Foreign Keys

An aggregate-oriented design can retain constraints so the DB protects data. Illustrative DDL for a DBMS supporting `UUID` such as PostgreSQL:

```sql
-- Assume customers and products tables already exist
-- with UUID id types, if managed in the same DB.

CREATE TABLE orders (
    id         UUID PRIMARY KEY,
    version    BIGINT NOT NULL,
    customer_id UUID NOT NULL,
    status     VARCHAR(24) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id         UUID PRIMARY KEY,
    order_id   UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);

CREATE INDEX ix_orders_customer_created
    ON orders (customer_id, created_at DESC);

CREATE INDEX ix_order_lines_order
    ON order_lines (order_id);
```

**Omitting `@ManyToOne Customer` does not mean dropping the `orders.customer_id` FK.** If both tables live in the same database and operational ownership allows, the DB can verify references even when JPA maps `customerId` as a simple attribute.

If Customer and Order belong to **two separate databases or independent services**, a physical cross-database FK typically does not exist or is inappropriate; reference validation workflows, events, and architectural consistency handling are needed instead. Never implicitly assume DB constraints always exist.

Also decide explicitly whether `order_lines.product_id` should have an FK to `products.id`. If Product is in the same DB yet Catalog has special deletion/modification policies, an FK might fit. If Catalog is owned by a separate service, referenced IDs must be governed by inter-service contracts.

## 7. Placing Transactions and Behavior on the Aggregate Root

The application service layer coordinates data sources and then asks the aggregate to perform behavior. Do not let controllers directly mutate `order.getLines()` or assign `order.status` arbitrarily.

Example with Spring Data JPA:

```java
package demo.order;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, UUID> {
}
```

Suppose a trusted component has verified selling prices and ordering eligibility, passing details into a command:

```java
package demo.order;

import java.math.BigDecimal;
import java.util.UUID;

public record PricedLine(
        UUID productId,
        int quantity,
        BigDecimal approvedUnitPrice
) {}
```

Service:

```java
package demo.order;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;
import java.util.UUID;

@Service
public class PlaceOrderService {

    private final SalesOrderRepository orders;

    public PlaceOrderService(SalesOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public UUID placeOrder(UUID customerId, List<PricedLine> approved) {
        SalesOrder order = new SalesOrder(customerId);

        for (PricedLine line : approved) {
            order.addLine(
                    line.productId(),
                    line.quantity(),
                    line.approvedUnitPrice());
        }

        order.confirm();
        return orders.save(order).getId();
    }
}
```

Each `PricedLine` in the example must originate from a **trusted pricing and authorization workflow**, never accepting raw prices directly from a user's HTTP request. Where prices/discounts are time-bound, store snapshots or quote codes with matching validation policies.

The service does three things: creates the root, invokes behavior within the root's boundary, and saves via the repository. No line modifies Product or Customer during order creation.

For a new entity, `save()` typically routes to `persist()` under Spring Data JPA's new-entity detection; child associations save via aggregate cascade. SQL details may execute at `flush/commit`. `@Transactional` manages the configured datasource's transaction; it **does not automatically turn calls to external systems into an atomic transaction**.

### Checking References to Other Aggregates

Suppose you want to ensure a customer is allowed to place an order:

- The application service queries `CustomerPolicy` or the Customer repository to validate.
- If data shares a DB and referential integrity is desired, the FK still guards against non-existent customers.
- If customer status can change concurrently, define **when** the decision holds: accept status at request start, or enforce stricter locks/checks.
- In distributed systems, a check result can become stale immediately after the call. That is a consistency and workflow problem, not solvable merely by declaring `@ManyToOne`.

A getter `order.getCustomer().isActive()` looks convenient, yet does not automatically enforce transactional guarantees across two aggregates or two services.

## 8. Reading Data Across Boundaries Without Building an Entity Graph

**Write boundaries and read models do not have to match.** For writes, we must protect invariants. For display, we may need to combine info from multiple tables/aggregates into a **DTO (Data Transfer Object)**.

For example, an order history screen needs:

- Order ID, status, creation timestamp.
- Total amount and line count.
- Customer display name, fetched from a read model or suitable data source.

Do not chain calls like:

```java
List<Customer> customers = customerRepository.findAll();

for (Customer customer : customers) {
    for (SalesOrder order : customer.getOrders()) {
        for (OrderLine line : order.getLines()) {
            System.out.println(line.getProduct().getName());
        }
    }
}
```

This is an **anti-pattern**, assuming one cross-domain entity graph. Besides loading unneeded data, it easily triggers N+1 queries and couples read screens to the entire mapping.

### 8.1. JPQL Projections Fetching Only Display Data

Define a record:

```java
package demo.order.read;

import demo.order.OrderStatus;
import java.time.Instant;
import java.util.UUID;

public record OrderOverview(
        UUID id,
        UUID customerId,
        OrderStatus status,
        Instant createdAt
) {}
```

Query:

```java
List<OrderOverview> rows = em.createQuery(
        """
        SELECT new demo.order.read.OrderOverview(
            o.id, o.customerId, o.status, o.createdAt
        )
        FROM SalesOrder o
        WHERE o.customerId = :customerId
        ORDER BY o.createdAt DESC
        """,
        OrderOverview.class
    )
    .setParameter("customerId", customerId)
    .setMaxResults(50)
    .getResultList();
```

The query returns DTOs without loading the `lines` collection or requiring a `Customer customer` field. When totals or line counts are needed, build an aggregating projection query or use a pre-maintained read model.

### 8.2. SQL or JDBC Joining Multiple Tables to Build Read Models

A SQL query serving an order list can join on keys **without needing object associations in JPA**:

```sql
SELECT
    o.id,
    o.customer_id,
    o.status,
    o.created_at,
    COUNT(l.id) AS line_count,
    COALESCE(SUM(l.quantity * l.unit_price), 0) AS total_amount
FROM orders o
LEFT JOIN order_lines l ON l.order_id = o.id
WHERE o.customer_id = ?
GROUP BY o.id, o.customer_id, o.status, o.created_at
ORDER BY o.created_at DESC
LIMIT ? OFFSET ?;
```

This example uses PostgreSQL-compatible pagination syntax. This is a **read query**, not a reason to create object fields `Order.customer`, `Order.lines.product`, or `Product.supplier`. On large datasets, monitor query plans, indexes, and avoid deep OFFSETs when keyset pagination is appropriate.

Object model independence does not forbid SQL joins. It frees you to choose SQL tailored to read needs instead of being constrained by entity navigation.

### 8.3. Using Dedicated Queries or Batch Lookups Across Contexts

If a screen needs product names from Catalog, gather the `productId` list from order lines, call a Catalog batch query/API once, and merge them into DTOs. This reduces the risk of firing one request per line.

In multi-service systems, API composition, read replicas, or event-updated projections can fit better than cross-DB joins. Be explicit about whether screen data can be **eventually consistent** or must reflect immediate updates.

## 9. Fetch Strategies Must Also Follow Business Needs

Keeping aggregates small does not automatically solve all performance problems. Within an aggregate boundary, still design fetching per processing flow.

### 9.1. LAZY Is a Starting Point, Not a Guarantee

`@OneToMany` defaults to `LAZY`, while `@ManyToOne` and `@OneToOne` commonly default to `EAGER` in JPA. Declare strategies intentionally when justified, inspect actual SQL, and remember `LAZY` on certain association types is a hint subject to provider capabilities.

Do not fix every lazy loading error by switching all relationships to `EAGER`. That usually just moves the performance problem from field access to initial entity loading.

### 9.2. Fetch-Join Collections Only When Needed

Example reading **details of a single order** with its lines in Spring Data JPA:

```java
public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, UUID> {

    @Query("""
           SELECT DISTINCT o
           FROM SalesOrder o
           LEFT JOIN FETCH o.lines
           WHERE o.id = :id
           """)
    Optional<SalesOrder> findWithLines(@Param("id") UUID id);
}
```

Add imports for `Query`, `Param`, and `Optional`. This method has a clear purpose: loading one order with its lines. `DISTINCT` expresses the intent to avoid duplicating the aggregate root when joining across multiple lines.

**Do not reuse the same collection fetch-join query to paginate lists of thousands of orders** expecting results to stay efficient. Collection fetch joins with pagination can multiply rows and force the provider to paginate in memory or warn depending on configuration. For list pages, prefer projections or a two-step flow: paginate order IDs first, then load needed details for those IDs.

### 9.3. Avoid Keeping Entities Managed Just for JSON Rendering

If a controller returns `SalesOrder` directly, the serializer may access `lines` after the transaction closes, throwing `LazyInitializationException`, or fire queries if the session stays open. With bidirectional `Order`–`OrderLine`, the serializer can also loop infinitely if unconfigured.

A more controllable approach is **mapping to DTOs inside the service/query layer**, explicitly choosing returned columns/fields, and serializing the DTO. Do not tie API contracts directly to the JPA graph.

## 10. Cascade and orphanRemoval Must Stop at the Right Boundary

Cascade options are mechanisms for **propagating persistence operations**, not confirmations that "tables are related".

| Link | When is cascade reasonable? | Warning |
|---|---|---|
| `Order → OrderLine` | Order lines belong to order lifecycle, created/deleted via root | Can use `PERSIST` / `REMOVE`, `orphanRemoval` |
| `Order → Customer` | Usually no cascade | Deleting Order must not delete Customer |
| `OrderLine → Product` | Usually no cascade | Deleting order line must not delete Product |
| `Product → Supplier` | Do not auto-cascade based on FK | Supplier has its own lifecycle |
| `Order → Payment` | Must analyze ownership and transaction rules | Payment typically has separate processing, auditing, and statuses |

Dangerous wrong example:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
```

When `REMOVE` cascades across this link, the app can try deleting the Customer even while many other orders reference that customer. The database may block it via FK, yet you should never rely on DB errors to patch improper cascade design.

`orphanRemoval = true` means a child detached from its owning relationship can be deleted at flush. Use it only when the child **truly has no meaning existing independently**. Re-evaluate if an entity can change owners or be retained independently.

## 11. Transactions Are Consistency Boundaries, Not Whole-Object-Graph Boundaries

Aggregates are typically designed to protect key invariants within one transaction. For Order and its lines:

```text
Begin transaction
  ├─ Create Order
  ├─ Add OrderLine, validate quantity and price
  ├─ Confirm Order when at least one line exists
  └─ Persist Order + OrderLine
Commit
```

If the transaction fails, both Order and OrderLine roll back via the database transaction, provided they write through the same resource and matching transaction manager.

Yet a fuller workflow might be:

```mermaid
flowchart LR
    A["Order: confirm order"] --> B["Outbox: write event"]
    B --> C["Publisher"]
    C --> D["Inventory: reserve stock"]
    D --> E["Payment: capture payment"]
    E --> F["Order: update status"]
```

Here **Order, Inventory, and Payment** may be three distinct aggregates/contexts. If they live in separate services or independent DB sources, `@Transactional` on a JPA service **does not span** the whole workflow. A design using events, outbox, saga/process managers, or compensating actions may be necessary.

### When Can Multiple Aggregates Be Updated in One Transaction?

If aggregates share the same database and a use case requires updating them atomically, an application service **can** span one DB transaction across multiple repositories. Still, that does not require merging them into one object graph; keep clear which component owns each invariant.

In distributed systems, consistency rules must be designed transparently. You cannot substitute JPA associations for distributed transactions.

### Optimistic Locking and Child Changes

`@Version` on `SalesOrder` helps when concurrent requests update the root, yet some operations modifying only `OrderLine` might not trigger an `UPDATE` on the root row the way developers expect. If invariants over totals, line counts, limits, or statuses depend on concurrency:

- Route child mutations through the root.
- Verify exact version-update SQL and provider concurrency conditions.
- Where needed, use `OPTIMISTIC_FORCE_INCREMENT` or suitable DB locks/conditions on the root after evaluating performance impact.
- For high-concurrency invariants (such as inventory), use concurrency controls tailored to that aggregate.

Never assume "having `@Version` somewhere in the graph" automatically serializes all changes across tables.

## 12. When Is a JPA Relationship to Another Aggregate Still Worthwhile?

**Referencing by ID** is a clean way to reduce coupling when object navigation is unnecessary. Still, there is no absolute rule forbidding every cross-aggregate JPA mapping.

In a monolith sharing one database, a read-only mapping or a `@ManyToOne(fetch = LAZY)` link to another aggregate can simplify queries and eliminate repetitive mapping code, provided the team understands fetch/transaction behavior and ownership.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(
    name = "customer_id",
    nullable = false,
    insertable = false,
    updatable = false
)
private Customer customerView;
```

When a `UUID customerId` field already maps to `customer_id`, a read link like this must set `insertable = false, updatable = false` so two mappings do not both write the same column. This snippet illustrates **an intentional technical trade-off**, omitting the full entity/constructors.

If chosen, establish conventions:

- Use `customerId` as the primary reference/write field.
- Do not put `CascadeType.REMOVE` or `CascadeType.ALL` between independent aggregates.
- Do not allow Order domain methods to mutate Customer state.
- Do not serialize the association directly to APIs.
- Avoid dereferencing the link in list-reading flows where unnecessary.
- Control data access and transactions in services.

The benefit of having the association must clearly outweigh the coupling cost and SQL generation risk. Do not add an association merely because the schema has a foreign key.

## 13. Both Overly Large and Overly Small Aggregates Cause Problems

### 13.1. Overly Large Aggregates

For example, treating `Customer` plus every Order, Payment, Shipment, and Inventory as a single aggregate:

- A transaction updating Customer's address may inadvertently load or lock unrelated data.
- Multiple features contend on the same root/version.
- Deep multi-level object graphs are hard to reason about and prone to N+1.
- Deletion, persistence, and audit rules become ambiguous.
- Hard to modularize or evolve Catalog/Inventory independently.

There is no clear consistency benefit justifying bundling everything together.

### 13.2. Overly Small Aggregates

For example, making **every OrderLine an independent aggregate root**, with a service letting anyone edit quantities anytime while Order must always maintain valid totals and status. Updating a line could bypass Order's rules, leaving totals mismatched or altering a confirmed order.

You can still design OrderLine independently in systems with per-line workflows, yet you must relocate corresponding invariants into a suitable model (e.g., events, consistency checks, total recalculation). Do not split without a business reason.

### 13.3. Aggregate Size Is Usually Small, Yet Not Measured by Entity Count

Boundaries are evaluated via **invariants, lifecycles, update frequency, and concurrency**, not rules like "at most five tables" or "must be exactly one entity".

An aggregate with tens of thousands of children warrants review because loading/modifying the entire root may be unsuitable. Conversely, an aggregate with two entities can still suffer operationally if they contend continuously. Design must reflect real workloads and rules.

## 14. Distinguishing Object Graphs from Query Plans

| Goal | Suitable approach |
|---|---|
| Protect shared-lifecycle invariants | Aggregate root and domain behavior |
| Represent children owned by a root | JPA relationships with intentional ownership and cascade |
| Link independent aggregates | ID or read-only mapping with clear conventions |
| Enforce valid references within the same DB | Foreign keys, unique/check constraints |
| List data across multiple tables | DTO projections, JPQL, JDBC/SQL, read models |
| Load one aggregate in detail | Controlled fetch plan, query by ID |
| Load paginated lists | Projections/page of IDs; avoid rampant collection fetch joins |
| Integrate across services | APIs, events, outbox, sagas, and consistency policies |
| Prevent concurrent overwrites | Versioning/locking/conditions in matching transactions |

**Do not design an object model just so a reporting screen can write `order.getCustomer().getRegion()`.** Reporting needs can be served by an appropriate read query without saddling the domain model with every reporting constraint.

## 15. Gradually Migrating Away from an "Every Table Linked" Model

In projects that already have a large JPA graph, improve incrementally per use case rather than deleting all relationships at once.

### Step 1 — Map Real Update Flows

For each business command—creating an order, cancelling an order, changing product price, blocking a customer, refunding—record which entities are read, which are modified, and which invariants must hold.

### Step 2 — Identify Ownership Points

Pick roots responsible for mutating clusters of data. For instance, Order owns OrderLine, Product owns Catalog details, Payment owns transactions and capture status. Write domain methods instead of arbitrary setters.

### Step 3 — Find Unnecessary Object Edges

Audit `EAGER` links, rarely used collections, bidirectional associations lacking use cases, and cascades crossing independent lifecycles. Links used solely for lookups or display can become IDs and query methods.

### Step 4 — Decouple Read APIs from the Entity Graph

Introduce DTOs for list and report endpoints. Measure query counts, rows read, memory, and latency before/after to verify gains. Avoid touching collections needlessly.

### Step 5 — Preserve Data Integrity

When removing a JPA association, **do not delete database FKs out of habit**. Verify ID column mappings remain, migrations/schemas stay accurate, and creation/deletion flows do not depend on old cascades.

### Step 6 — Add Concurrency and Transaction Controls

When moving mutation logic into roots, verify versions, locks, transaction boundaries, and whether non-JPA SQL/JDBC operations can violate invariants.

### Step 7 — Gradually Cut Coupling

So Catalog or Payments do not import the Order entity just for an ID, use raw ID types (`UUID`) or minimal identifier value objects in shared contracts. Avoid circular package/module dependencies.

An improvement effort can start from **one screen suffering N+1 or one unsafe cascade**, then expand once evidence and boundaries are clear.

## 16. Common Misconceptions

**"Having an FK means you must have `@ManyToOne`."** No. JPA lets you map FK columns as ordinary ID fields. The database can still maintain the FK.

**"An aggregate is everything reachable through getters."** No. An aggregate is a boundary for consistency rules and lifecycle ownership, not the shape of a navigation graph.

**"Without an association you cannot join."** No. JPQL supports various conditional queries; SQL/JDBC can join on FK columns without object relationships.

**"LAZY solves every large-graph problem."** No. It can defer queries, yet does not fix coupling, wrong cascades, or ownerless invariants. Repeated access can still trigger N+1.

**"Every related update must sit inside a single JPA transaction."** Not necessarily. Some invariants need atomic transactions; some workflows can coordinate multiple aggregates across steps/events with eventual consistency. Choose based on business requirements.

**"Let controllers call entity setters because it's faster."** That easily bypasses invariants, especially if children are mutated directly. Services/aggregate roots should control meaningful domain mutations.

**"Bidirectional JPA associations should never be used."** Not absolute. Inside the same aggregate, bidirectional relationships can aid ORM mapping and behavior. What matters is confining them to the right boundary and synchronizing the owning side.

## 17. Case Studies

### Exercise 1 — Identifying Aggregates

Given a diagram with `Customer`, `Cart`, `CartItem`, `Product`, `StockBalance`, `Order`, `OrderLine`, and `Payment`. Propose roots and explain why:

1. A cart cannot have a line with quantity 0.
2. Product price changes today must not alter confirmed orders.
3. Payments can be refunded after an order is delivered.
4. Stock can be updated concurrently by multiple orders.

**Hint:** Cart/CartItem, Order/OrderLine, Product, Inventory, and Payment are separate aggregate candidates; final boundaries depend on real invariants and workflows.

### Exercise 2 — Finding Dangerous Cascades

Evaluate:

```java
@Entity
class SalesOrder {
    @ManyToOne(cascade = CascadeType.ALL)
    Customer customer;

    @OneToMany(cascade = CascadeType.ALL, orphanRemoval = true)
    List<OrderLine> lines;
}
```

Explain why cascading to Customer is usually inappropriate, while cascading to OrderLine can fit if lines belong to the order's lifecycle. Identify the owning side and methods needed to sync both sides of the relationship.

### Exercise 3 — Decoupling a List Endpoint from the Entity Graph

An endpoint displaying 50 orders with `id`, `status`, `createdAt`, `total` currently calls `findAll()` and loops through order lines and products to compute totals.

Design a DTO, an aggregate query over `orders`/`order_lines`, a pagination strategy, and a reasonable SQL count. Explain why `OrderLine.product` is unnecessary to compute totals if the order already stored `unitPrice` at purchase time.

### Exercise 4 — Consistency Between Order and Inventory

Suppose placing a new order must deduct stock quantities. Consider two options:

- Both Order and Inventory reside in the same database.
- Inventory is managed by a separate service.

For each option, determine how to check and update stock, race condition risks, transaction boundaries, and overselling prevention. Explain why a `@ManyToOne Inventory` field does not solve concurrency.

### Exercise 5 — Refactoring a Legacy Graph

Suppose `Customer` has `@OneToMany(mappedBy = "customer", fetch = EAGER) List<Order>`, and Order has EAGER links to Product and Supplier. Write a step-by-step improvement plan:

- List use cases that genuinely need a customer's order list.
- Move list endpoints to projections by `customerId`.
- Retain DB constraints on `orders.customer_id` if appropriate.
- Remove unneeded associations/cascades once callers are updated.
- Observe SQL and business behavior after changes.

## 18. Self-Check Questions

1. **Why might a database have a foreign key while the JPA entity holds only an ID?** Because the FK checks referential integrity, whereas a JPA association governs Java navigation and persistence management.
2. **What does an aggregate root do?** Acts as the entry point for changes that must protect invariants of a cluster of entities/value objects.
3. **Should OrderLine be edited directly via an independent repository?** Not by default, if line changes must obey Order's status and rules.
4. **Should `REMOVE` cascade from Order to Product?** Generally no; Product has an independent lifecycle and is referenced by many orders.
5. **Without `Customer customer`, how do you retrieve a customer's name on a reporting screen?** Use a read query by ID, SQL join, batch lookup, or suitable read model.
6. **Why can fetch-joining a collection during pagination cause issues?** Joins multiply rows per child, making SQL limit/offset difficult to apply accurately to roots.
7. **Does `@Version` on the root guarantee every child edit increments version?** Do not assume so; verify provider behavior and design concurrency for the invariant.
8. **Is a bounded context the same as an aggregate?** No. A context is a model/language scope; inside it there can be multiple aggregates.
9. **Does dropping an object association mean dropping the DB FK?** No. You can keep data constraints on the ID column.
10. **When is eventual consistency used?** When a workflow coordinates boundaries that can progress independently and business requirements accept multi-step synchronization, common in multi-service systems.

**Takeaway:** **Draw boundaries around business rules first, then pick JPA relationships.** Use associations and cascades when objects share a lifecycle and must protect invariants inside an aggregate. Use IDs to reference independent aggregates, keep FKs in the database where appropriate, and build DTOs/read queries for display needs. This keeps the JPA model understandable, avoids uncontrolled object graphs, and places transactions and update responsibilities where they belong.
