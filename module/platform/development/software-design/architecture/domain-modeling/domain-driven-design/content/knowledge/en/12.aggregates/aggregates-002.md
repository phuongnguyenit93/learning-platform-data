# Aggregate Root and Control Over Internal Changes

In Domain-Driven Design (DDD), an **Aggregate** is a cluster of domain objects treated as a consistency unit. The **Aggregate Root** is the root object representing that cluster and serving as the external entry point. Any change that can affect the Aggregate's invariants should go through the Root so rules are enforced in one authoritative place.

For example, an order may contain multiple order lines. External callers should send requests to `Order` to add a line, change a quantity, or confirm the order. They should not grab an `OrderLine` and modify its quantity directly while bypassing rules on minimum quantity, total amount, or order status. `Order` controls those actions because it is responsible for protecting the validity of the entire order.

## 1. What Problem Does an Aggregate Solve?

A domain model typically has many related objects. If every component could be loaded and modified independently, the rules tying them together would easily become scattered.

Consider an order containing the following information:

- Order ID and the customer who placed the order.
- A list of order lines, each with SKU, quantity, and unit price.
- Order status.
- Confirmation conditions and editing restrictions.

Several rules must be protected across the entire order:

- An order must have at least one line before being submitted.
- Each line's quantity must be greater than 0.
- Order lines cannot be modified after the order has been confirmed.
- The total amount must be calculated from the lines according to the agreed policy.
- A cancelled order cannot subsequently be confirmed.

If controllers, application services, or multiple repositories modify internal objects on their own, each place can miss a rule. An Aggregate creates a consistency boundary: objects within the cluster follow invariants protected by a single Root.

## 2. What Is an Aggregate Root?

An Aggregate Root is the object responsible for:

- Representing the Aggregate in external interactions.
- Providing business methods to request changes.
- Checking state and conditions before changing internal objects.
- Ensuring the Aggregate's invariants remain true after every accepted operation.
- Serving as the reference point and typically the load/save point for a Repository.

The Root is usually an Entity because it has a stable identity and its own lifecycle. However, not every Entity is an Aggregate Root. A child Entity may have its own ID while still only being accessed and modified through the Root.

For example, `Order` is the Root; `OrderLine` can be an Entity inside the Aggregate. Each order line has an `OrderLineId` to distinguish lines within the same order, but external callers must not load `OrderLine` on their own and edit it if that operation could break `Order` rules.

```mermaid
classDiagram
    class Order {
        OrderId id
        OrderStatus status
        addLine()
        changeLineQuantity()
        removeLine()
        confirm()
    }
    class OrderLine {
        OrderLineId id
        Sku sku
        Quantity quantity
        Money unitPrice
    }
    class Money {
        BigDecimal amount
        Currency currency
    }
    Order "1" *-- "1..*" OrderLine
    OrderLine *-- Money
```

The diagram shows `Order` as the cluster's entry point. `OrderLine` and `Money` do not need to be exposed as objects that can be edited independently from outside the Aggregate.

## 3. Control Over Internal Changes

The Root's control is expressed through its public API. External callers request a business-meaningful action; the Root decides whether that action is valid and updates internal components when conditions are met.

For example, instead of providing:

```java
order.getLines().get(0).setQuantity(0);
order.setStatus(OrderStatus.CONFIRMED);
```

provide behaviors:

```java
order.changeLineQuantity(lineId, Quantity.of(3));
order.confirm(confirmationRequirements);
```

The second approach expresses business intent and allows the Root to verify:

- Whether the order is currently editable.
- Whether the line belongs to this order.
- Whether the new quantity is valid.
- Whether confirmation conditions are satisfied.
- Which attributes need to be updated together.

The Root does not have to perform every calculation itself. It can delegate internal work to a child Entity or Value Object, provided external callers cannot bypass the Root to alter state and the Root still protects the cluster's invariants.

## 4. Identifying Invariants the Aggregate Must Protect

An invariant is a business condition that must always hold true whenever the system observes the Aggregate in a consistent state. This is an important criterion for deciding which objects belong in the same Aggregate.

For an order, invariants might include:

1. An order in `DRAFT` status can be edited; a `CONFIRMED` order cannot change its lines.
2. Every order line has a positive quantity.
3. An order can only be confirmed when it has at least one line and business conditions are met.
4. The order total is calculated from the lines under the same policy.
5. An order line being modified must belong to that order.

Not every rule related to an order is an internal invariant of the Aggregate. For instance, checking a customer's account balance or reserving inventory in the warehouse may belong to other bounded contexts. `Order` should not directly access the databases of those contexts to check them itself. The application workflow can obtain those results via contracts and pass the necessary facts into the Root's behavior.

A helpful design question is: "After an operation, which conditions must be true immediately and need to be protected together?" Objects that must change within the same consistency boundary can belong to one Aggregate. Data that only needs to become consistent after a coordinated workflow can belong to another Aggregate.

## 5. Java Example: Order Controlling OrderLine

In the example below, `Order` keeps its line collection private. It does not return a mutable collection and does not provide a setter for status. All line changes go through Root methods.

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public void addLine(OrderLine line) {
        requireDraft();
        Objects.requireNonNull(line);

        if (lines.stream().anyMatch(existing -> existing.id().equals(line.id()))) {
            throw new DuplicateOrderLine(line.id());
        }
        lines.add(line);
    }

    public void changeLineQuantity(OrderLineId lineId, Quantity quantity) {
        requireDraft();
        findLine(lineId).changeQuantity(quantity);
    }

    public void removeLine(OrderLineId lineId) {
        requireDraft();
        OrderLine line = findLine(lineId);
        if (lines.size() == 1) {
            throw new OrderMustContainAtLeastOneLine();
        }
        lines.remove(line);
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new OrderMustContainAtLeastOneLine();
        }
        status = OrderStatus.CONFIRMED;
        registerEvent(new OrderConfirmed(id));
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    private OrderLine findLine(OrderLineId lineId) {
        return lines.stream()
            .filter(line -> line.id().equals(lineId))
            .findFirst()
            .orElseThrow(() -> new OrderLineNotFound(lineId));
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeChanged(status);
        }
    }

    private void registerEvent(DomainEvent event) {
        // Hold events so the application layer persists them alongside Aggregate changes.
    }
}
```

The child Entity exposes only the behaviors used by the Root:

```java
public final class OrderLine {
    private final OrderLineId id;
    private final Sku sku;
    private final Money unitPrice;
    private Quantity quantity;

    public OrderLine(
        OrderLineId id,
        Sku sku,
        Quantity quantity,
        Money unitPrice
    ) {
        this.id = Objects.requireNonNull(id);
        this.sku = Objects.requireNonNull(sku);
        this.quantity = Objects.requireNonNull(quantity);
        this.unitPrice = Objects.requireNonNull(unitPrice);
    }

    void changeQuantity(Quantity newQuantity) {
        this.quantity = Objects.requireNonNull(newQuantity);
    }

    public OrderLineId id() {
        return id;
    }
}
```

Types such as `OrderId`, `OrderLineId`, `Quantity`, `Sku`, `Money`, `OrderStatus`, exceptions, and `DomainEvent` are simplified to focus on the Root's role. In production code, `Quantity` should enforce the positive-quantity condition itself; `Money` should have clear currency rules and arithmetic operations. `Order` and `OrderLine` can be placed in the Aggregate's internal package, restricting visibility of mutating methods and establishing a convention that classes in the same package do not modify child Entities directly. Java has no friend-class mechanism to grant method access exclusively to the Root, so package boundaries and module organization should support this convention.

The `lines()` method returns an unmodifiable copy of the collection. This is a shallow copy; it remains safe when the elements do not allow external callers to mutate their state. Do not expose mutable references or setters that create a backdoor around the Root.

## 6. The Root Does Not Have to Do Everything Alone

Control does not mean the Root must contain all logic. The Root is responsible for coordinating changes and protecting Aggregate-level invariants; internal components can own their local rules.

For example:

- `OrderLine` validates and updates the quantity of that individual line.
- `Money` performs addition/subtraction and checks currency.
- `Quantity` protects unit of measure and value range.
- `Order` decides whether lines can be added, edited, or removed in the current state, and protects rules spanning the whole order.

If a rule requires data from multiple internal objects, the Root can coordinate those behaviors. If logic is a business policy that does not naturally belong to a specific Entity, a domain service can be used, though changes to the Aggregate should still go through the Root.

## 7. External Objects Reference Only the Aggregate Root

An important design rule is that other Aggregates should reference one another by the Root's identifier rather than holding direct references to internal child Entities.

For example, `Invoice` can hold `OrderId` to know which order the invoice was issued for. It should not hold a direct reference to an `OrderLine` to arbitrarily modify the order's lines. If line details are needed, the application can query a read model or obtain the necessary data via a published interface.

```mermaid
flowchart LR
    subgraph OrderAggregate["Order Aggregate"]
        O["Order (Root)"]
        L1["OrderLine"]
        L2["OrderLine"]
        O --> L1
        O --> L2
    end
    subgraph InvoiceAggregate["Invoice Aggregate"]
        I["Invoice (Root)"]
        OID["OrderId reference"]
        I --> OID
    end
    I -. "reference by ID" .-> O
```

Referencing by ID allows Aggregates to maintain independent consistency boundaries. When coordination is required, an application service can load each Root and coordinate via public behaviors in an appropriate workflow.

## 8. Repositories Work with the Aggregate Root

A Repository is normally defined per Aggregate Root. It provides a way to load and save the entire Aggregate as a unit while hiding persistence details.

For example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Typically there is no need to create an `OrderLineRepository` for application components to load and save order lines independently. Lines are loaded and saved through `Order`. This ensures every change is controlled by the Root.

Repositories do not mean every query must go through the Aggregate. Read queries, reports, or searches can use a read model, query service, or appropriate projection. The "Repository per Root" rule primarily applies to loading and saving for modifying the domain model.

## 9. How Does an Operation on an Aggregate Proceed?

An application flow typically follows these steps:

1. Receive a command from an API, message, or another actor.
2. The application service identifies the Aggregate Root to change and loads it through the Repository.
3. Invoke the business method on the Root.
4. The Root checks state, conditions, and invariants; if valid, it updates internal components.
5. The Repository saves the Aggregate within an appropriate transaction.
6. Domain events are published via a consistent mechanism after the change has been saved.

Illustrative example:

```java
public final class ChangeOrderLineQuantityHandler {
    private final OrderRepository orders;
    private final UnitOfWork unitOfWork;

    public void handle(ChangeOrderLineQuantity command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFound(command.orderId()));

        order.changeLineQuantity(command.lineId(), command.quantity());

        orders.save(order);
        unitOfWork.commit();
    }
}
```

This is Java-style pseudocode illustrating responsibilities: the handler orchestrates, the Root enforces domain rules, and the Repository persists the Aggregate. How transactions are opened and committed depends on the framework; in many applications, transactions are managed via annotations or middleware.

## 10. An Aggregate Is a Consistency Boundary, Not a Large Object Graph

A common mistake is putting every object with a reference relationship into the same Aggregate. That forces the Root to load and check too much data, stretches transactions, and locks unrelated operations together.

Aggregates should be defined around invariants that must be protected consistently. Do not include an object merely because it has a `has-a` relationship or appears on the same screen.

For example, `Order` and `InventoryItem` are related because an order needs goods for fulfillment. However, inventory can be contended by many orders simultaneously and has its own reservation and release rules. Putting all inventory items into the `Order` Aggregate creates an overly large boundary and fails to resolve contention across orders. Usually, Inventory should be a separate Aggregate, coordinated via reservations and contracts between contexts.

## 11. One Transaction per Aggregate

An Aggregate is typically the boundary of a single write transaction: changes inside it are persisted together so there is no half-finished state. This is a common design approach that helps control consistency and limit lock scope.

When a workflow must update multiple Aggregates, do not default to opening one giant transaction spanning everything, especially when those Aggregates live in different services or bounded contexts. Orchestration workflows, domain events, and eventual consistency can be used to coordinate. In such cases, the system must model waiting states, failures, and compensating actions.

For example, confirming an order may require reserving stock in Inventory and authorizing payment in Payment. Each context protects its own Aggregate; the application workflow coordinates the outcomes. If payment succeeds but order confirmation fails, a policy must handle voiding the authorization or another appropriate compensating action.

## 12. Protecting the Aggregate Under Concurrent Updates

Two requests may load the same Aggregate concurrently, both observe a valid state, and both make changes. Without concurrency control, the second write can overwrite the earlier change or lose an update.

A common solution is optimistic concurrency control: store a version on the Aggregate and accept an update only if the version in the database still matches the version the request read. If the version has changed, the operation must fail or reload and re-evaluate against business rules.

For example, two staff members edit the same order concurrently. The first request saves version 7 as version 8. The second request is still based on version 7, so when saving it receives a conflict. The application must handle the conflict instead of silently overwriting.

Optimistic locking protects against competing writes at the storage layer; it does not replace business checks inside the Root. Both are necessary.

## 13. Signs an Aggregate Is Too Large or Too Small

An Aggregate may be too large when:

- A simple operation must load many Entities unrelated to the invariant being protected.
- Multiple users frequently collide when editing independent parts.
- Transactions run long and contain operations that do not require immediate consistency.
- The Root has too many methods orchestrating disparate workflows.
- A small change in one component forces saving an entire massive cluster.

An Aggregate may be too small or its boundary misaligned when:

- An important business invariant is not protected in any Root.
- Multiple places must manually coordinate object updates to avoid invalid states.
- Objects are separated even though in practice they always need to change together in a single transaction.
- The Root cannot prevent direct operations on internal components.

When you see these signs, return to the invariants and business workflows. Do not split or merge Aggregates just to make the number of classes or modules look tidier.

## 14. Common Mistakes When Applying Aggregate Root

**Exposing access to mutable collections.** A getter returning an internal list lets callers add or remove elements without going through the Root. Keep collections private and return unmodifiable views/copies.

**Exposing public setters for status or critical properties.** This creates a bypass around rules. Provide specific business methods instead.

**Creating a Repository for each child Entity.** This allows modifying internal parts without checking the Aggregate's invariants. Write Repositories should focus on the Root.

**Treating every Entity as a Root.** An Entity having its own ID does not mean it needs an independent Aggregate. Determine whether it has its own lifecycle and consistency boundary.

**Grouping the entire object graph into one Aggregate.** Reference relationships do not imply sharing a transaction. Only group what needs immediate consistency.

**Putting integration logic into the Root.** The Root should not make HTTP calls, send emails, or access repositories of another context. Let application services or process managers coordinate and pass needed results into domain behavior.

**Using events as a way to dodge rules.** Emitting events does not replace protecting invariants inside the Aggregate. Events are normally recorded after a valid change and published via a consistent mechanism.

## 15. Process for Designing an Aggregate and Root

You can follow these steps:

1. **Choose a business workflow:** identify the desired outcome and key actions.
2. **List invariants:** state clearly which conditions must always hold true and be protected at the same time.
3. **Identify the object owning the invariants:** choose the appropriate Entity as the Root; remaining objects can be child Entities or Value Objects.
4. **Draw the boundary:** include in the Aggregate only objects that must change consistently to uphold those invariants.
5. **Design the public API:** provide behaviors in the business language; keep collections and internal state immutable from outside.
6. **Define referencing rules:** other Aggregates reference the Root by ID; avoid cross-boundary object references.
7. **Design the Repository:** load and save the Aggregate through the Root.
8. **Define transactions and concurrency:** select transaction scope, versioning, and conflict-handling strategies.
9. **Handle integration:** use application services, domain events, or process managers when a workflow spans multiple Aggregates.
10. **Test invariants:** verify valid behaviors, forbidden behaviors, concurrent updates, and post-save states.

## 16. Aggregate Root Review Checklist

Before finalizing the design, ask yourself:

- Can the Aggregate Root be clearly identified?
- Does the Root have a clear identity and specific business responsibility?
- Which invariants are protected inside this boundary?
- Is there any access path allowing internal components to be edited while bypassing the Root?
- Can returned collections be modified from outside?
- Do other Aggregates reference this one by the Root's ID?
- Do write Repositories work with the Root rather than individual child Entities?
- Are operations inside the Aggregate saved consistently in an appropriate transaction?
- Is there a way to handle concurrent updates and version conflicts?
- Is the boundary pulling in too many objects merely because they have reference relationships?

## 17. Key Principles to Remember

The Aggregate Root is the Aggregate's entry point and control point for changes. Callers request behaviors through the Root; the Root validates conditions, coordinates child Entities and Value Objects, and guarantees the cluster's invariants remain intact. Write Repositories generally load and save the Root as a consistency unit.

Design Aggregates around invariants that must be protected together, prevent arbitrary direct edits to internal state, reference other Aggregates by ID, and use coordination workflows when multiple Aggregates must change. A well-chosen boundary clarifies responsibilities, reduces invalid updates, and limits contention when multiple users or processes work concurrently.
