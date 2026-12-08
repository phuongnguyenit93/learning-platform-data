# Aggregate Boundaries

## 1. Aggregates in a Domain Model

In Domain-Driven Design (DDD), an **aggregate** is a cluster of domain objects treated as a single unit of consistency when modifying data. This cluster may contain one or more entities and value objects. Each aggregate has exactly one **aggregate root**, which serves as the public entry point for the rest of the system to request state changes inside the cluster.

**Aggregate boundaries** define which objects belong to the same consistency unit, which business rules must be protected together, and which operations must go through the aggregate root. This is a crucial domain-modeling decision: it affects business correctness, transaction organization, concurrency handling, and application performance.

Examples in a sales system:

- An `Order` can be an aggregate root.
- `OrderLine` instances belong to the order and cannot be modified independently from outside.
- `Money` can be a value object used in the order and each order line.
- `Customer`, `Product`, and `Inventory` can be separate aggregates, each with its own root and lifecycle.

Not every object connected to another has to sit inside the same aggregate. Boundaries should be drawn around the rules that must be kept consistent immediately within the same change.

## 2. Aggregate Root and Internal Objects

### 2.1. Aggregate Root

The aggregate root is the entity representing the aggregate. It is responsible for:

- Serving as the external access gateway to the aggregate's state.
- Checking and protecting the aggregate's invariants (business invariants).
- Coordinating changes across internal entities and value objects.
- Determining which business operations are valid at the current moment.
- Being the object persisted and loaded by a repository as a domain unit.

External code should invoke methods on the root rather than retrieving a child object and modifying it directly. For example, instead of letting a controller modify `orderLine.quantity`, the system calls `order.changeQuantity(lineId, newQuantity)`. The root can validate order status, valid quantity, and impact on the total amount before accepting the change.

### 2.2. Entities and Value Objects Inside an Aggregate

An aggregate can contain multiple kinds of objects:

- **Entity:** has a stable identity and lifecycle. `OrderLine` can be an entity if each line item needs its own identifier for updating or tracking.
- **Value object:** defined by its values and usually immutable. `Money`, `Address`, or `Quantity` can be value objects.
- **Supporting objects:** internal structures or rules meaningful only within that aggregate.

Internal objects must not expose a public path allowing the system to mutate them outside the root's control. This does not mean every field has to live directly inside the root; the root may delegate part of the behavior to child entities as long as overall invariants remain protected.

### 2.3. Structural Illustration

```text
                 Order Aggregate
        +--------------------------------+
        | Order (Aggregate Root)         |
        | - orderId                      |
        | - status                       |
        | - lines                        |
        | - total                        |
        |                                |
        |   +------------------------+   |
        |   | OrderLine              |   |
        |   | - productId            |   |
        |   | - quantity             |   |
        |   | - unitPrice: Money     |   |
        |   +------------------------+   |
        |                                |
        |   Money / Address / ...        |
        +--------------------------------+
                  ^
                  | referenced by ID
                  |
        +--------------------+   +--------------------+
        | Customer Aggregate |   | Product Aggregate  |
        | Customer (root)    |   | Product (root)     |
        +--------------------+   +--------------------+
```

The diagram is merely an illustrative model. Another design might make the shipping address a value object in `Order`, even though the address was initially obtained from `Customer`. The decision depends on the domain's rules and data lifecycle.

## 3. What Do Aggregate Boundaries Protect?

### 3.1. Business Invariants

An invariant is a condition that must always hold for the domain model at specified points in time. Examples:

- A confirmed order must have at least one order line.
- The quantity in each order line must be greater than 0.
- The order total must match its order lines and applied pricing rules.
- A delivered order cannot transition back to draft status.
- An account cannot have a balance below its allowed limit.

If multiple objects must change together to preserve an invariant, that is a sign they may belong to the same aggregate. The root is where behaviors are exposed to update them through a controlled process.

For example, when adding a line item to an order, the system must update the line list and recalculate the total. If the total is stored data, the root must ensure these two changes cannot leave an invalid state once the transaction completes.

### 3.2. Consistency and Transaction Boundaries

Aggregates are commonly used as transactional consistency boundaries: an update operation must take the aggregate from one valid state to another valid state. Under a common DDD approach, a business transaction should be designed to update only a single aggregate. This is a design principle aimed at reducing locking, concurrency contention, and coupling between data clusters.

This does not mean every system is strictly forbidden from writing more than one aggregate in a database transaction. Some requirements demand immediate consistency across multiple pieces of data; a team may choose a wider transaction if infrastructure supports it and the trade-offs are acceptable. However, doing so introduces tighter coupling and makes scaling harder. In many business domains, invariants can be kept inside individual aggregates while changes across aggregates are coordinated via domain events and eventual consistency workflows.

### 3.3. Do Not Equate with Storage Boundaries

An aggregate is a domain-modeling concept, not a database table. One aggregate may be stored across multiple tables, or stored as a document in a document database. Conversely, a single table may hold data serving multiple query models.

The fact that an ORM allows navigation from one entity to another also does not determine aggregate boundaries. Boundaries must derive from invariants and business rules, and only then be mapped to suitable storage structures.

## 4. Principles for Designing Boundaries

### 4.1. Place Invariants Needing Immediate Consistency Inside One Aggregate

Look for rules the system must guarantee as soon as an operation finishes. If a rule spans multiple objects and all of them must be updated atomically so the rule is never violated, consider putting them in the same aggregate.

For example, if `Order` must always have a total matching its `OrderLine` list, those two parts usually belong to the same aggregate. The root can add, remove, or change line quantities and update the total within the same transaction.

### 4.2. Keep Aggregates Small and Focused

A large aggregate forces every change to load and potentially lock a large amount of data. It increases the likelihood of two independent operations contending on the same aggregate, and makes invariants harder to understand. Include only the objects needed to protect the aggregate's consistency rules.

Small size is not an absolute goal. If splitting an object out prevents an important invariant from being enforced on time, keeping it inside the aggregate may make more sense. Balance correctness against data-loading cost and concurrency.

### 4.3. Reference Other Aggregates by Identifier

When one aggregate needs to know about another aggregate, it is usually better to store the other root's identifier rather than holding an object reference that allows deep traversal across the entire graph. For example, `OrderLine` stores `productId`, and `Order` stores `customerId`.

This approach gives each aggregate a clear lifecycle and data ownership. When product details are needed for display, the application can query `Product` through a repository or a read model. If an order must preserve the price at the time of ordering, it should store a locked-in `unitPrice` snapshot rather than always reading the current price from `Product`.

### 4.4. Access Only Through the Aggregate Root

External code should not directly mutate child entities or persist child entities independently as if they were roots. Repositories are typically defined for aggregate roots—for example, `OrderRepository`—rather than creating an `OrderLineRepository` so components can arbitrarily update line items.

This keeps business commands flowing through one place where invariants can be checked. For read queries, the application can use projections or dedicated read models to retrieve data efficiently without loading the entire aggregate.

### 4.5. Do Not Pull Data In Just Because a Relationship Exists

A relationship in a class diagram or a foreign key in a database does not automatically mean two objects belong in the same aggregate. Ask: do they need to change together to uphold an immediate invariant? If the answer is no, they probably belong in two separate aggregates.

For example, an order may reference a customer, yet changing a customer's phone number does not necessarily have to update or lock every past order. Current contact details can belong to `Customer`; finalized shipping details for an order can be a snapshot owned by `Order`.

## 5. Example: Designing Aggregates for a Sales System

### 5.1. Identify the Rules

Suppose the system has the following requirements:

1. An order must have at least one order line before confirmation.
2. Each order line has a positive quantity and a locked-in unit price.
3. A confirmed order cannot have lines arbitrarily added or removed.
4. Inventory quantity cannot drop below 0.
5. Customer details can change independently of past orders.

Rules 1–3 are closely tied to an order's status and line items, so they fit the `Order` aggregate. Rule 4 concerns product inventory, which can belong to a separate `Inventory` aggregate. Rule 5 indicates that `Customer` has its own lifecycle and does not belong inside `Order`.

An overview model:

| Aggregate | Aggregate Root | Core Data and Invariants |
|---|---|---|
| Order | `Order` | Order status, order lines, total; confirmation and editing rules |
| Inventory | `InventoryItem` or `Stock` | Available quantity; negative stock disallowed |
| Customer | `Customer` | Customer details and status |
| Product | `Product` | Description, SKU, and product details |

Specific root names depend on the domain language. In some systems, inventory is modeled by warehouse and product, so the aggregate might be named `StockItem` or `InventoryPosition`.

### 5.2. Implementing the Order Root Behavior

The Java snippet below illustrates how the root controls changes. This is simplified skeletal code to explain the model; constructors, ID types, and persistence details are abbreviated.

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;
    private Money total = Money.zero("VND");

    public void addItem(ProductId productId, int quantity, Money unitPrice) {
        ensureDraft();
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        lines.add(new OrderLine(productId, quantity, unitPrice));
        recalculateTotal();
    }

    public void changeQuantity(OrderLineId lineId, int quantity) {
        ensureDraft();
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        OrderLine line = findLine(lineId);
        line.changeQuantity(quantity);
        recalculateTotal();
    }

    public void confirm() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order needs at least one line");
        }

        recalculateTotal();
        status = OrderStatus.CONFIRMED;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order can no longer be changed");
        }
    }

    private void recalculateTotal() {
        total = lines.stream()
            .map(OrderLine::subtotal)
            .reduce(Money.zero("VND"), Money::add);
    }

    // findLine, getters and persistence details are omitted.
}
```

The key point in this example is that `addItem`, `changeQuantity`, and `confirm` belong to `Order`. The root checks status, validates quantity, and updates the total. If `OrderLine` has a method to change quantity, that method should be restricted to the model package so outside code cannot call it directly and bypass `Order`'s checks.

### 5.3. Coordinating Between Order and Inventory

When confirming an order, the system may need to reserve or deduct inventory. If `Order` and `Inventory` are two aggregates, `Order` should not reach deep into the inventory object and modify it directly. An application workflow can:

1. Call the confirmation behavior or create a reservation request on `Order`.
2. Publish a domain event such as `OrderConfirmationRequested` or a reservation command.
3. Have a handler execute the request on the `Inventory` aggregate via `reserve(quantity)`.
4. If reservation succeeds, emit an `InventoryReserved` event; the workflow proceeds to finalize the order.
5. If stock is insufficient, the workflow can reject the order or move it to a state requiring handling, per business policy.

Exact event names and ordering depend on the workflow. A saga or process manager can coordinate multi-step flows, and a transactional outbox can ensure events are emitted reliably after data changes commit.

Because the two aggregates may be updated at different times, the system needs to model intermediate states such as `PENDING_INVENTORY`, `CONFIRMED`, or `REJECTED` if the business requires them. This makes eventual consistency explicit rather than assuming the entire workflow always happens in a single atomic operation.

## 6. Aggregate Boundaries and Eventual Consistency

### 6.1. When an Invariant Spans Multiple Aggregates

Some business rules involve multiple aggregates. For example, a customer cannot have more than three active orders in progress. If orders are separate aggregates, concurrent checks and order creations can let two requests read the current count simultaneously and both slip past the limit.

This is a sign to revisit the model:

- Does the rule truly need to be strictly guaranteed at the exact moment of order creation?
- Can the count or decision authority be moved into a coordinating aggregate such as `CustomerOrderQuota`?
- Can asynchronous processing with compensation when limits are exceeded be accepted?
- Is a database transaction spanning multiple aggregates necessary, and is that coupling acceptable to the system?

There is no universal answer for every domain. What matters is not pretending an inter-aggregate invariant is guaranteed merely because each individual aggregate validates itself.

### 6.2. Domain Events and Coordinating Workflows

When an aggregate completes a change, it can record a domain event describing what happened, such as `OrderPlaced`. The application layer or an event handler can use the event to instruct another aggregate to perform a corresponding behavior.

A domain event typically represents a fact in the domain; a command represents a request to perform an action. Distinguishing the two keeps the workflow clear:

```text
Order.place()
    |
    v
OrderPlaced (domain event)
    |
    v
Handler / Process Manager
    |
    +----> Inventory.reserve()
    |           |
    |           +----> InventoryReserved
    |
    +----> Payment.requestAuthorization()
                |
                +----> PaymentAuthorized / PaymentRejected
```

Workflows can involve multiple steps, partial failures, retries, and compensations. For example, if payment fails after stock is reserved, the system must issue a command to release inventory. Therefore, aggregate design should go hand in hand with workflow state and error-handling design.

### 6.3. Eventual Consistency Does Not Mean Ignoring Correctness

Eventual consistency means aggregates may temporarily reflect different points in time and converge after coordinating events or commands are processed. It does not permit ignoring internal invariants. Each aggregate must still protect the rules within its own scope.

If the UI needs to display status while processing is pending, represent the pending state explicitly. Define timeouts, retries, duplicate event handling, and compensating actions so workflows do not get stuck.

## 7. Aggregate Boundaries and Data Access

### 7.1. Repositories Are for Aggregate Roots

A repository provides a way to load and save an aggregate as a domain unit. Example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

An application service orchestrates the use case, loads the root, invokes domain behavior, and requests saving:

```java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;

    public void handle(ConfirmOrder command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.confirm();
        orders.save(order);
    }
}
```

The example omits transaction management and domain event dispatching to focus on boundaries. In a real application, loading the root, mutating it, and saving typically run inside a transaction managed by the application layer or framework.

### 7.2. Queries Do Not Always Need to Load Aggregates

The rule of accessing through the root applies primarily to state modification. Read screens often need aggregated data from multiple aggregates. You can use a query service, projection, view, or CQRS read model to return suitable data without loading the entire domain object graph.

For example, an order history screen can query order ID, creation date, product names, and total amount directly from a read model. Reading this way does not grant permission to update `OrderLine` directly in the database.

### 7.3. Mapping to a Database

An ORM can map `Order` and `OrderLine` to two tables with a foreign-key relationship. The repository loads the root along with required child objects; when saving, the ORM or persistence layer writes the corresponding changes. If an aggregate is too large, loading all its data every time incurs significant overhead.

Some implementation notes:

- Load only the components needed to execute the aggregate's behavior.
- Use persistence cascading intentionally; avoid having a save operation accidentally delete or modify another aggregate's data.
- Avoid allowing child entities to be updated via multiple independent repositories.
- Consider optimistic locking with a version field to detect two transactions editing the same aggregate concurrently.
- For concurrent updates, define conflict handling: prompt the user to retry, reload and reapply the command, or use an appropriate locking strategy.

## 8. Common Mistakes

### 8.1. Packing Every Related Object into One Large Aggregate

An `Order` directly containing full `Customer`, `Product`, `Inventory`, `Payment`, and delivery history may look convenient because every piece of data can be traversed. However, every change may have to load or lock too many objects; parts with independent lifecycles become tightly coupled to the order.

Distinguish data that needs to be snapshotted in the order from live data belonging to other aggregates. For example, store the product name and unit price at the time of purchase if historical invoices must be preserved; there is no need to embed the entire `Product` aggregate inside `Order`.

### 8.2. Splitting Too Finely, Scattering Invariants

If every `OrderLine` is an independent aggregate while rules require the whole order's total and confirmation state to stay consistent, the system must coordinate multiple aggregates for a routine operation. That can increase complexity and introduce unwanted intermediate states.

Keep objects participating in the same immediate invariant inside a single aggregate when sensible.

### 8.3. Bypassing the Root and Editing Child Entities Directly

If a controller, repository, or any service is allowed to fetch an `OrderLine` and update its quantity directly, it can bypass order status checks and total recalculation. Expose behavior on the root and restrict direct modification of child objects.

### 8.4. Using ORM Relationships to Dictate the Domain Model

Two entities having a `@OneToMany` or `@ManyToOne` relationship only describes storage mapping. It does not prove the two entities belong to the same aggregate. If boundaries are designed solely for ORM convenience, the model easily becomes driven by table structure rather than business logic.

### 8.5. Assuming Eventual Consistency Solves All Conflicts Automatically

Splitting aggregates reduces the scope of immediate consistency, yet the system must still handle duplicate requests, out-of-order events, timeouts, retries, and compensating actions. Every inter-aggregate workflow needs clear states and failure policies.

### 8.6. Placing Invariants in Application Services Instead of the Domain

An application service can orchestrate use cases, but it should not become the sole protector of an aggregate's invariants. If a rule lives only inside one handler, another call path can bypass it. Place core behaviors and validity checks inside the root or domain objects controlled by the root.

## 9. Process for Defining Aggregate Boundaries

When modeling a new domain, you can follow these steps:

1. **List business rules:** record conditions that must hold before and after every major action.
2. **Identify atomic changes:** find data that must be updated together so invariants are not violated.
3. **Group objects by consistency:** form candidate clusters; pick a representative entity as each cluster's root.
4. **Define the root's API:** describe valid business behaviors, inputs, preconditions, and outcomes.
5. **Separate references to other aggregates:** prefer root identifiers; identify snapshot data to retain at the business moment.
6. **Define transactions and concurrency:** decide transaction scope, locking or versioning mechanisms, and conflict handling.
7. **Design inter-aggregate workflows:** use commands, domain events, process managers, or sagas when coordinating multiple steps.
8. **Test with realistic scenarios:** try concurrent modifications, mid-process failures, cancellations, and large datasets to check whether boundaries fit.

Aggregate boundaries can be adjusted as domain understanding deepens. If you frequently have to load multiple aggregates just to uphold a single invariant, the current boundaries may not be suitable. If an aggregate carries too much data and experiences high update contention, it may need splitting alongside redesigning the related rules.

## 10. Conclusion

Aggregate boundaries define the scope within which the domain model protects consistency during change. The aggregate root serves as the access gateway and is responsible for protecting the cluster's invariants; internal components are modified through root-controlled behaviors. Other aggregates are typically referenced by identifier and coordinated via commands, domain events, or business workflows.

When designing, start from invariants and business lifecycles. Keep data that must change consistently together in the same aggregate, while keeping aggregates focused to reduce dependencies and concurrency conflicts. Well-chosen boundaries make the model easier to understand, transactions clearer, and the system able to evolve without weakening domain rules.
