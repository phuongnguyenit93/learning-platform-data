# Aggregate: A Cluster of Objects Forming a Consistency Boundary

In Domain-Driven Design (DDD), a business process often involves multiple entities and value objects. However, not every related object needs to be loaded, modified, and saved as a single block. A team needs to determine which objects must adhere to a set of rules together at the time of change, and where the boundary responsible for protecting those rules lies.

An **Aggregate** is a cluster of entities and value objects treated as a consistency unit within the domain model. Each aggregate has an **aggregate root** as its external entry point. The aggregate root protects invariants and controls changes to the objects inside its boundary.

Aggregates help a team answer key questions: which data must be immediately consistent, who has the authority to change it, how external objects should be referenced, and which changes can be coordinated asynchronously. Proper aggregate design allows the domain model to enforce business rules without creating overly large object groups that are hard to load and modify.

## 1. What Is an Aggregate?

An aggregate is a cluster of domain objects grouped around a consistency boundary. Objects in the cluster may include:

- An entity acting as the aggregate root.
- Internal entities that have their own identity but are managed only through the root.
- Value objects describing values, rules, or attributes of objects.
- Internal data structures required to execute behavior and protect invariants.

For example, an `Order` may contain order lines (`OrderLine`), a shipping address, and currency information. When adding or removing an order line, the order total must be updated accurately. When confirming an order, the system needs to ensure the order has at least one valid line and that confirmation conditions are met.

These objects can belong to the same aggregate because the related rules need to be protected within the same consistency boundary. However, the customer, warehouse, payment transaction, and shipping carrier do not automatically belong to the `Order` aggregate simply because they are related to the order.

An aggregate is not:

- A collection of every object related to one another in a class diagram.
- A verbatim copy of table relationships in a database.
- A way to bundle all data needed for a single screen into one object.
- A transaction spanning every external service and system.
- A reason to create a giant class containing the entire application's logic.

An aggregate is a modeling decision based on business rules and consistency requirements.

## 2. Aggregate Root: The Single Entry Point

The **aggregate root** is the root entity representing the aggregate. All external interactions with the aggregate go through the root. The root is responsible for maintaining the aggregate's invariants and deciding which behaviors are permitted.

For example, callers may ask `Order` to add a line, change a quantity, or confirm the order. Callers should not grab an internal `OrderLine` and modify its quantity directly, because that operation could leave the order total or order status inconsistent.

```text
Order aggregate

        +---------------------------+
        |       Order (root)        |
        |---------------------------|
        | orderId                   |
        | status                    |
        | total                     |
        |---------------------------|
        | addLine(...)              |
        | changeQuantity(...)       |
        | confirm()                 |
        +-------------+-------------+
                      |
          +-----------+-----------+
          |                       |
          v                       v
  +---------------+       +------------------+
  |   OrderLine   |       | ShippingAddress |
  |---------------|       |------------------|
  | productId     |       | street           |
  | quantity      |       | city             |
  | unitPrice     |       | postalCode       |
  +---------------+       +------------------+
```

In this example, `OrderLine` is managed inside `Order`; `ShippingAddress` can be a value object. The aggregate root is what the application layer or domain service calls to perform changes.

### 2.1. Why Do We Need a Root?

If multiple external components were allowed to modify internal objects directly, each place might skip part of the rules. For example, an API might change a line's quantity while forgetting to update the order total; a background job might confirm an order with no lines; a consumer might update the status without checking whether the order was already cancelled.

When the root is the entry point, all changes must go through behaviors provided by the root. The root can check the current state, verify conditions, update internal objects, and record appropriate domain events.

### 2.2. Having a Root Does Not Mean Holding Every Attribute

The aggregate root does not need to hold all data related to a workflow. It only manages the objects that belong within the aggregate's consistency boundary. Information needed for reading or reporting can be retrieved via a read model. Data belonging to another aggregate is referenced by ID or queried through an appropriate port.

## 3. Invariants and Consistency Boundaries

An **invariant** is a rule that must always hold true whenever the model exposes a valid observable state. An aggregate is designed to protect a set of invariants that must remain consistent within the same business change.

For example, with an order:

- A confirmed order must have at least one order line.
- Each order line's quantity must be greater than 0.
- Order lines in an order must use a currency that matches the order's policy.
- A cancelled order cannot continue to be edited like a draft order.
- The total amount must reflect the order lines and the pricing rules applied.

These rules can be protected inside the `Order` aggregate. When a behavior changes the state, the root checks the conditions and only performs the change if the resulting state remains valid.

### 3.1. Not Every Rule Is an Aggregate Invariant

An ordering process may involve conditions such as:

- Is the customer allowed to buy on credit?
- Does the warehouse have enough stock?
- Has the payment gateway accepted the transaction?
- Is the shipping address within the service area?

These conditions may belong to different bounded contexts or aggregates. `Order` should not directly access the warehouse database, call the payment gateway, and read the credit profile just to check everything inside a `confirm()` method.

Instead, an application service or orchestration workflow gathers the necessary results and then sends the appropriate command to the aggregate. Each aggregate protects the invariants it owns. Cross-aggregate workflows are coordinated via events, policies, sagas, or an appropriate orchestration mechanism.

### 3.2. Immediate Consistency and Eventual Consistency

Within an aggregate, invariants need to be protected synchronously when a change is executed. Between aggregates, teams often accept asynchronous updates and eventual consistency if the business allows it.

For example, when an order is confirmed, a domain event can be emitted for the warehouse to reserve stock. The warehouse's processing of that request can occur afterward. During the waiting period, the system should represent an appropriate state such as `AwaitingStockReservation` or another coordination state if required by the business.

Do not assume that all related data must be updated within a single database transaction. Aggregate boundaries define the scope of immediate consistency, while larger processes require dedicated coordination policies.

## 4. Rules for Accessing Objects Inside an Aggregate

A common design principle is that external objects hold references only to the aggregate root, not directly to internal entities.

For example, an application service loads `Order` via a repository and calls `order.changeQuantity(...)`. It does not load `OrderLine` separately and call `line.setQuantity(...)`.

```text
Application Service
        |
        v
OrderRepository
        |
        v
Order (Aggregate Root)
        |
        +---- OrderLine (internal entity)
        |
        +---- Money (value object)
        |
        +---- ShippingAddress (value object)
```

Internal entities may have their own IDs to distinguish them within the aggregate, but that ID does not mean they can be accessed independently from outside. If an object needs to be loaded and modified independently, with its own lifecycle and invariants, the team should consider whether it ought to become the aggregate root of another aggregate.

### 4.1. Reference Other Aggregates by ID

When one aggregate needs to relate to another aggregate, it should reference it by identifier rather than holding the entire object graph.

For example, `Order` can hold `CustomerId` instead of containing the entire `Customer` entity. `PickingTask` can hold `OrderId` to know which order the picking task was created from.

```java
public record CustomerId(UUID value) {}
public record OrderId(UUID value) {}

public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
}
```

Referencing by ID helps limit boundaries, reduce coupling, and avoid loading a large object graph. When information from another aggregate is needed, the application service can query it via a repository or an appropriate read model and pass the required data into the use case.

### 4.2. Do Not Use Object References to Create Cross-Aggregate Transactions

If `Order` holds the entire `Customer`, `Inventory`, `Payment`, and `Shipment`, a small change could trigger loading and locking large amounts of data. The model would become tightly coupled and difficult to manage concurrently.

Referencing by ID does not mean related data cannot be queried. It simply emphasizes that each aggregate owns its own lifecycle and invariants; coordination must occur explicitly across boundaries.

## 5. Designing Aggregates Small Enough

An overly large aggregate often increases update contention, load times, lock scope, and testing difficulty. An overly small aggregate can scatter invariants that need to be protected together, forcing multi-step coordination.

The goal is not to create the largest or smallest aggregate, but to find boundaries that align with business invariants and behaviors.

### 5.1. Group by Invariants, Not by Ownership Relationships

Two objects with a one-to-many relationship in the database do not necessarily belong to the same aggregate. For example, a customer has thousands of orders. If every order lived inside the `Customer` aggregate, placing or updating an order could require loading and locking a huge customer aggregate every time.

In many models, `Customer` and `Order` should be two separate aggregates. `Order` references `CustomerId`; each order is modified independently. Credit limit rules or customer purchasing eligibility can be verified through an appropriate workflow, synchronously or asynchronously according to business requirements.

### 5.2. Group by Atomic Changes

If two objects must always change together to preserve an invariant and the business requires an immediate result, they may need to live in the same aggregate. For example, an order line's quantity and subtotal may need to be updated together when the quantity changes.

Conversely, if two objects can be updated independently and can tolerate a window where they are not yet synchronized, consider separating them into different aggregates.

### 5.3. Ask Questions About Concurrency

Consider whether multiple users can update the same aggregate at the same time. If an aggregate is large, unrelated operations may collide on the same version. Splitting aggregates by invariant helps reduce contention and clarifies where concurrency control is needed.

## 6. Java Example: Order Aggregate Protecting Order Rules

Suppose the business requires:

- An order has its own ID and status.
- Each order line has a product, quantity, and unit price.
- Quantity must be greater than 0 and unit price must be non-negative.
- Only draft orders can have lines added or modified.
- Only orders with at least one line can be confirmed.
- The total amount is calculated from the order lines.

An illustrative implementation:

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}

public record ProductId(String value) {
    public ProductId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ProductId is required");
        }
    }
}

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }
}

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}

public final class OrderLine {
    private final ProductId productId;
    private int quantity;
    private final Money unitPrice;

    OrderLine(ProductId productId, int quantity, Money unitPrice) {
        this.productId = Objects.requireNonNull(productId);
        this.unitPrice = Objects.requireNonNull(unitPrice);
        changeQuantity(quantity);
    }

    void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.quantity = newQuantity;
    }

    Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}

public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(OrderId id, CustomerId customerId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
    }

    public void addLine(ProductId productId, int quantity, Money unitPrice) {
        ensureDraft();
        lines.add(new OrderLine(productId, quantity, unitPrice));
    }

    public void changeLineQuantity(int lineIndex, int quantity) {
        ensureDraft();
        if (lineIndex < 0 || lineIndex >= lines.size()) {
            throw new IllegalArgumentException("Order line not found");
        }
        lines.get(lineIndex).changeQuantity(quantity);
    }

    public Money total() {
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order has no total");
        }
        Money total = new Money(BigDecimal.ZERO, lines.getFirst().subtotal().currency());
        for (OrderLine line : lines) {
            total = total.add(line.subtotal());
        }
        return total;
    }

    public void confirm() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Cannot confirm an empty order");
        }
        total(); // Check currency and total consistency.
        status = OrderStatus.CONFIRMED;
        // An OrderConfirmed domain event can be recorded here.
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be changed");
        }
    }
}
```

This example focuses on the aggregate boundary, not complete production code for a commerce system. In Java 21 and later, `List.getFirst()` is available; on older versions, `get(0)` can be used. A real implementation would need to add an ID for order lines if individual referencing is needed, handle price changes, currency rounding, order-level currency, price snapshots, order cancellation, event collection, and other business policies.

The key point is that `OrderLine` does not expose a public API for external callers to modify directly. `Order` controls adding lines and changing quantities, thereby protecting the aggregate's rules.

## 7. Repositories Work with the Aggregate Root

In DDD, a repository is typically defined for the aggregate root. It provides a way to load and save an aggregate by identity while hiding persistence details.

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

An application service loads `Order` through the repository, invokes behavior on the root, and saves the aggregate. The repository should not expose an API that lets external callers load and update individual internal entities directly if doing so breaks the boundary.

```java
public final class ChangeOrderLineQuantityService {
    private final OrderRepository orders;

    public ChangeOrderLineQuantityService(OrderRepository orders) {
        this.orders = orders;
    }

    public void change(OrderId orderId, int lineIndex, int quantity) {
        Order order = orders.findById(orderId).orElseThrow();
        order.changeLineQuantity(lineIndex, quantity);
        orders.save(order);
    }
}
```

A repository is not a generic CRUD API for every table. It supports retrieving aggregates according to the domain model's needs. Reporting screens or list views can use a dedicated query service/read model instead of loading batches of aggregates just for reading.

## 8. Transactions and Concurrency Within an Aggregate

An aggregate is a consistency boundary, so a change that protects invariants is usually persisted within a single transaction suited to that aggregate. When multiple users update an aggregate concurrently, the system must detect conflicts so a valid change is not overwritten with stale data.

### 8.1. Optimistic Concurrency

A common approach is using a version number. When loading the aggregate, the repository reads the current version. When saving, the system updates only if the version in the database still matches the version that was read. If another transaction has saved first, the update fails and the application must reload, re-evaluate the command, or return a conflict error.

```text
Transaction A reads Order version 5
Transaction B reads Order version 5

Transaction A saves version 6  -> success
Transaction B saves version 6  -> conflict
```

Optimistic concurrency fits well when conflicts are infrequent. For hotspots with heavy concurrent updates, the team needs to evaluate locking strategies, partitioning, or changing the aggregate boundaries.

### 8.2. Pessimistic Locking

Pessimistic locking locks the data while a transaction executes to prevent competing operations. It can be suitable for certain workflows, but long-held locks or overly large aggregates easily reduce throughput and cause deadlocks. Lock usage should be based on actual load and consistency requirements.

### 8.3. Do Not Hold Transactions Open While Waiting on External Systems

An aggregate should not hold a database transaction open while waiting for a slow payment gateway or shipping service response. Network calls can time out, lag, or fail. Save an intermediate state, emit an event, or use an orchestration workflow to continue when the result arrives.

## 9. Coordinating Across Multiple Aggregates

A large workflow often modifies multiple aggregates. For example, confirming an order may involve `Order`, `InventoryItem`, `Payment`, and `Shipment`. Each aggregate owns its own invariants; do not combine everything into a single aggregate just to get one large transaction.

A common coordination flow:

1. The `Order` aggregate is confirmed and records `OrderConfirmed`.
2. The application layer publishes the event or triggers a policy.
3. The warehouse context processes the stock reservation request and updates the inventory aggregate.
4. Inventory emits `StockReserved` or `StockReservationRejected`.
5. The orchestration workflow receives the outcome and proceeds or performs an appropriate compensating action.

```mermaid
flowchart TD
    A[Confirm Order] --> B[Order aggregate]
    B --> C[OrderConfirmed]
    C --> D[Reservation policy]
    D --> E[Inventory aggregate]
    E --> F{Stock available?}
    F -->|Yes| G[StockReserved]
    F -->|No| H[StockReservationRejected]
    G --> I[Continue fulfillment]
    H --> J[Apply shortage policy]
```

This is an illustrative asynchronous workflow. If reservation fails, the business may cancel the order, wait for restock, suggest a replacement, or issue a refund. That decision must be defined by policy and may require a saga/process manager.

### 9.1. Domain Events Enable Coordination

A domain event describes something that happened in an aggregate or bounded context. Events can be handled by policies to send commands to other aggregates. Events should be named in the business language and published only after the corresponding change has been committed according to the application's mechanism.

In distributed systems, Transactional Outbox can help save aggregate changes and event records within the same database transaction. A separate process forwards events to the message broker. This mechanism reduces the risk of saving data successfully while losing the message, though consumers still need to handle duplicates and idempotency.

### 9.2. Eventual Consistency Must Be Accepted by the Business

When aggregates update independently, there may be a period during which their states are not yet synchronized. For example, an order is confirmed, but the warehouse has not yet responded with a reservation result. The system needs to model intermediate states and define timeouts, retries, notifications, or compensating actions.

Do not choose eventual consistency merely because it is technically convenient. Business experts must confirm what delay is acceptable, which states users should see, and what happens when the workflow cannot complete.

## 10. Aggregate Design Principles

Several practical principles are commonly used when defining aggregate boundaries:

### 10.1. Protect Invariants That Truly Need Consistency

Do not group objects merely because they are related. Ask which rules must hold true immediately after a command and which data needs to change together to uphold those rules.

### 10.2. Keep Aggregates Small and Focused

Small aggregates are usually easier to load, save, test, and update concurrently. An aggregate should have clear responsibilities. If a root has dozens of unrelated behaviors or must load a massive graph, the boundary may be too wide.

### 10.3. Reference Other Aggregates by ID

Hold references to other aggregate roots by ID. When data is needed, query via a repository or read model. This approach bounds the object graph and clarifies ownership.

### 10.4. One Transaction per Aggregate When Possible

A command typically modifies one aggregate in a single transaction. If a workflow needs to update multiple aggregates, consider events, policies, or sagas and make eventual consistency explicit.

### 10.5. Modify Through Behavior, Not Arbitrary Setters

The aggregate root should expose methods expressing business behavior such as `confirm()`, `cancel()`, or `changeQuantity()`. These methods check state and protect invariants. A bunch of public setters makes it easy to produce invalid states.

### 10.6. Use Repositories for Roots

Repositories load and save aggregate roots. Avoid dedicated repositories for internal entities if independent access undermines the root's control.

### 10.7. Consider Concurrency and Rate of Change

If many independent operations frequently update the same aggregate, the boundary may be too large. If related invariants are split apart and frequently violated, the boundary may be too small or the workflow may need a different coordination policy.

## 11. When Should an Object Become Its Own Aggregate Root?

An object may need to become its own aggregate root if it has an independent identity, lifecycle, and consistency rules, or if it needs to be accessed and updated frequently without loading the current aggregate.

For example, `Order` and `Payment` often have different lifecycles:

- An order can be created, confirmed, cancelled, and completed.
- A payment can be initiated, authorized, captured, failed, voided, or refunded.
- One order may have multiple payment attempts.
- A payment transaction may need reconciliation independently of the order status.

In that case, `Payment` can be a separate aggregate holding `OrderId` as a reference. `Order` does not need to contain all payment transactions. An orchestration workflow ensures payment outcomes lead to appropriate actions on the order.

Conversely, an `OrderLine` generally does not need to be a separate aggregate root if it only makes sense within an order, has no independent lifecycle, and its changes must obey `Order` invariants.

Evaluate based on rules, lifecycle, and access needs, not based on the number of attributes or class names.

## 12. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Grouping all related objects into one aggregate | Overly large aggregate, high contention, hard to change | Group by invariants that must be protected together |
| Allowing direct modification of internal entities | Bypasses checks in the aggregate root | Expose modifying behaviors only through the root |
| Referencing entire other aggregates | Large object graphs and tight coupling | Reference by ID and query when needed |
| Using one transaction for a multi-context workflow | Hard to scale and holds locks too long | Split aggregates and coordinate via events or sagas |
| Putting every rule into the aggregate root | Root becomes bloated and depends on multiple contexts | Keep internal invariants in the aggregate; orchestrate in the application layer |
| Creating aggregates purely from database schema | Model reflects tables rather than business rules | Start from behavior and consistency boundaries |
| Exposing public setters for all attributes | Makes invalid state possible | Use behavior-expressing methods that validate conditions |
| Ignoring concurrency handling | Lost updates or invariant violations under concurrent writes | Use versioning and appropriate optimistic/pessimistic locking |
| Assuming events are delivered exactly once | Duplicate consumer processing causes side effects | Design idempotency and outbox where needed |
| Forcing eventual consistency without consulting the business | Intermediate states are unacceptable to users | Align on delays, states, and compensating actions |

## 13. Process for Identifying Aggregates in a Domain Model

Teams can use the following process when moving from domain understanding to aggregate design.

### Step 1: List Commands and Business Behaviors

Find actions that change state, such as creating an order, adding a line, confirming, cancelling, reserving stock, or recording a payment. Focus on what users want to accomplish and the required outcome.

### Step 2: Identify Invariants

For each behavior, ask what conditions must be true before and after execution. Which data must be checked and updated together to protect those conditions?

### Step 3: Group Objects by Consistency Boundary

Place entities and value objects that must stay consistent together into a candidate group. If a rule requires changing two objects within the same transaction, check whether they should belong to the same aggregate.

### Step 4: Choose the Aggregate Root

Select the entity with identity and responsibility for coordinating changes inside the group. The root should provide behaviors to protect invariants and serve as the external entry point.

### Step 5: Define References to Other Aggregates

Replace cross-aggregate object references with IDs where appropriate. Identify which additional data must be queried and who is responsible for providing it.

### Step 6: Check Size and Concurrency

Assess the number of objects, update frequency, likelihood of contention, and data loading needs. If an aggregate is too large or unrelated operations frequently collide, consider splitting the boundary.

### Step 7: Define Cross-Aggregate Workflows

If a use case needs to modify multiple aggregates, describe the command/event sequence, intermediate states, retries, and compensating actions. Confirm with the business whether the unsynchronized window is acceptable.

### Step 8: Validate with Examples and Tests

Test valid cases, invalid cases, concurrent updates, and mid-process failures. If the root cannot protect invariants or must know too many external details, revisit the boundaries and responsibilities.

## 14. Practical Principles

When designing aggregates in DDD, teams should keep in mind:

- **An aggregate is a consistency boundary.** Derive it from invariants and business behaviors.
- **The aggregate root is the entry point.** All external changes go through the root to protect rules.
- **Do not group merely by data relationships.** One-to-many relationships in a database do not dictate aggregate boundaries.
- **Keep aggregates small enough.** Include only objects that need to be protected together.
- **Reference other aggregates by ID.** Each aggregate manages its own lifecycle and invariants.
- **Repositories work with roots.** Do not open direct access paths to internal entities if doing so breaks the boundary.
- **Use behavior instead of free-form setters.** Each change should express business intent and validate conditions.
- **Coordinate across aggregates explicitly.** Use domain events, policies, or sagas when needed.
- **Design for concurrency.** Define how conflicts are detected and concurrent updates are handled.
- **Validate with the business.** Delays, intermediate states, and compensating actions must match real-world expectations.

Aggregates help teams identify where rules must be protected immediately and who holds the authority to change state. When boundaries are chosen based on invariants, aggregate roots control access, other aggregates are referenced by ID, and larger workflows are coordinated explicitly, the domain model becomes easier to understand, more consistent, and more scalable.

## 15. Self-Check Questions

1. What is an aggregate, and why should it not be viewed merely as a group of related objects?
2. What responsibilities does the aggregate root have toward the entities and value objects inside the aggregate?
3. What is an invariant? Give three invariants that could be protected inside an `Order` aggregate.
4. Why should an application service not modify an internal `OrderLine` directly?
5. Why does an `Order` typically reference `CustomerId` instead of holding the entire `Customer` entity?
6. What criteria help decide whether two objects should belong to the same aggregate?
7. Distinguish between immediate consistency inside an aggregate and eventual consistency between aggregates.
8. Which object of an aggregate does a repository in DDD typically load and save?
9. How does optimistic concurrency detect update conflicts?
10. Why should a database transaction not be held open while waiting on a payment gateway or external service?
11. How can domain events and sagas coordinate aggregates in a larger workflow?
12. Pick a business process, identify its invariants, propose an aggregate root, internal objects, and how it coordinates with other aggregates.
