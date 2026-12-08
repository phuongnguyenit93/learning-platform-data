# Accessing Internal Objects Through the Aggregate Root

In Domain-Driven Design (DDD), an Aggregate is a cluster of objects treated as a business consistency unit. The **Aggregate Root** is the Entity standing at the boundary of that cluster and acting as its external entry point. Any operation that changes the state of internal objects should be requested through the Root so the Aggregate's rules and invariants are always protected.

This principle helps development teams know where responsibility for a change resides. An external object can ask Order to add a line, change a quantity, or confirm the order; it should not grab an OrderLine directly and edit the line's properties. Order checks state and conditions before permitting the change.

This lesson focuses on how to design the Aggregate Root's API, how to access internal data for reading, how to maintain control over collections and child entities, and how to coordinate across multiple Aggregates without breaking consistency boundaries.

## Learning Objectives

After this lesson, you will be able to:

- Explain why external objects must access an Aggregate through the Aggregate Root.
- Distinguish an Aggregate Root from child Entities, Repositories, and Application Services.
- Design Root methods to execute behavior on internal objects.
- Protect collections and child entity state from direct modification.
- Distinguish read access from state-mutation authority.
- Determine how to reference other Aggregates by ID.
- Recognize design mistakes such as repositories for child Entities, public setters, or returning mutable collections.
- Apply this principle in Java examples and testing workflows.

## 1. The Aggregate Root Is the Aggregate's Entry Point

An Aggregate is a consistency boundary surrounding a Root and internal objects. Those internal objects can be Entities or Value Objects. The Root has global identity within the model scope; child Entities generally only need to be identified within the Aggregate they belong to.

For example, an Order may contain multiple OrderLines. Order is the Aggregate Root because it represents the order and controls changes related to its order lines. OrderLine may have its own ID to identify a specific line, yet its lifecycle and rules are managed by Order.

```mermaid
flowchart TD
    Caller["Application Service / Actor"] -->|"Sends business request"| Root["Order<br/>Aggregate Root"]
    Root -->|"Manages and validates"| LineA["OrderLine A"]
    Root -->|"Manages and validates"| LineB["OrderLine B"]
    Root -->|"Owns value"| Total["Money / Order Total"]
    Caller -.->|"Do not modify directly"| LineA
    Caller -.->|"Do not modify directly"| LineB
```

External objects interact with the Aggregate through the Root. The Root is responsible for:

- Checking whether the current state allows the behavior.
- Validating input data and business conditions.
- Coordinating changes across internal Entities or Value Objects.
- Protecting invariants that must hold after each operation.
- Publishing results or Domain Events when noteworthy business events occur.

The Root does not need to perform every calculation itself or contain every line of code. It can delegate part of the processing to internal objects, while external callers still request changes through the Root.

### A Root Is Not Just a Parent Class in an Object Structure

An Aggregate Root is not simply an object holding references to other objects. A class with a List attribute and getters does not automatically become a Root. A Root is meaningful because it is the boundary controlling changes that must remain consistent.

Nor is a Root synonymous with an Application Service. An Application Service orchestrates a use case at the application level—for example, loading an Order from a Repository, calling order.confirm(), and saving it back. An Aggregate Root is a domain object protecting rules within its scope.

## 2. Why Must Access Go Through the Root?

If external callers could modify child Entities directly, the Aggregate's rules would depend on every caller remembering to check the right conditions. When multiple APIs, background jobs, message handlers, or use cases mutate the same data, repeating checks easily leads to inconsistencies.

Suppose Order has these rules:

- Only orders in DRAFT status may change order lines.
- Each line's quantity must be greater than 0.
- All order lines in an Order use the same currency.
- An order must have at least one line when confirmed.
- Confirmed orders do not accept adding or removing lines through standard editing flows.

If a caller could retrieve an OrderLine and call setQuantity(), Order's status rules could be bypassed. If a caller could insert an element directly into the list, Order would have no opportunity to verify currency or other conditions.

When all changes pass through the Root, callers simply request behavior. The Root decides whether the operation is valid and keeps the Aggregate's state consistent.

| Operation | Unsafe Direct Access | Requesting Through Root |
| --- | --- | --- |
| Add order line | order.getLines().add(line) | order.addItem(productId, quantity, unitPrice) |
| Change quantity | line.setQuantity(5) | order.changeLineQuantity(lineId, 5) |
| Remove order line | order.getLines().remove(line) | order.removeLine(lineId) |
| Confirm order | order.setStatus(CONFIRMED) | order.confirm() |
| Calculate total | Caller iterates lines and sums prices manually | order.totalAmount() |

Method names in the table are examples. Exact names and conditions should follow the ubiquitous language and actual policies of the domain.

## 3. External Callers Reference the Root, Not Child Entities

A commonly used referencing rule in DDD is: **objects outside an Aggregate hold references to the Aggregate Root; the Root can hold references to internal objects**.

For example, OrderService or another Aggregate can hold OrderId to request changes to the order. It does not need to hold a long-lived reference to an internal OrderLine. When operating on a specific line, the caller passes OrderId and OrderLineId to the use case; the application loads Order and invokes the corresponding method on the Root.

This establishes a clear path:

1. Caller identifies the target Aggregate using the Root ID.
2. Repository loads the Root along with required internal state.
3. Caller invokes a business behavior on the Root.
4. Root locates the internal object and enforces rules.
5. Repository saves the Aggregate after the behavior completes.

A child ID can appear in a command or URL to specify which order line needs modification. That does not mean the caller has authority to load and edit the child Entity independently. The Root remains the place that verifies the line belongs to the Aggregate and whether the behavior is valid.

### Other Aggregates Should Be Referenced by ID

If Order needs to relate to Customer, Payment, or InventoryReservation belonging to another Aggregate, Order typically holds the identifier of that Aggregate rather than holding an object graph that can be mutated directly.

For example, Order can store CustomerId. When customer information is needed, an Application Service or query model loads the appropriate details. Order should not modify Customer by traversing a shared object reference.

Referencing by ID helps bound consistency boundaries. Each Aggregate protects its own invariants and can be loaded and saved in a transaction suited to the design.

## 4. Designing the Root's API Around Business Behavior

The Aggregate Root's public API should express actions recognized by the business. The caller states what it wants to happen; the Root takes responsibility for checking and executing it.

For example, with Order:

- addItem(...) adds an item while the order is still a draft.
- changeLineQuantity(...) changes a line's quantity.
- removeLine(...) removes a line according to policy.
- confirm() confirms the order when conditions are met.
- totalAmount() provides the total amount under current rules.

Avoid opening public setters for protected state such as status, confirmedAt, or the lines list. A generic setter like setStatus(CONFIRMED) lets callers transition state without passing through business conditions.

### Pass Intent, Not Structural Mutation Commands

An API like addItem(ProductId, quantity, unitPrice) conveys business intent. An API like addLine(OrderLine line) can expose internal structure and let callers construct a child entity in an invalid state.

Not every method accepting an object is wrong. You can pass an immutable Value Object or a validated input data object. Avoid letting callers instantiate and inject into an Aggregate a child Entity that can be mutated from outside or carries an improper lifecycle.

### The Root Can Delegate to Child Entities

The Root does not have to hold all detailed logic itself. It can locate an order line and invoke an internal behavior on that line:

- Root verifies Order is still in DRAFT status.
- Root confirms OrderLine belongs to Order.
- OrderLine verifies the new quantity is valid.
- Root keeps the Aggregate in a valid state and coordinates the change.

In this way, access control still flows through the Root, while internal responsibilities sit in the proper objects.

## 5. Protecting Collections and Internal State

A common mistake is providing a getter that returns a mutable list:

```java
public List<OrderLine> getLines() {
    return lines;
}
```

Callers can mutate the list directly:

```java
order.getLines().clear();
order.getLines().add(new OrderLine(...));
```

Those operations bypass the Root and can break invariants. There are three common ways to protect it:

### Keep Mutable Collections in Private Scope

The internal list can only be modified by Root methods. Do not provide a setter for the whole collection.

### Return Read-Only Snapshots or Views

When callers only need to inspect order lines, the Root can return an unmodifiable copy or a list of immutable views. This prevents callers from modifying the internal collection.

### Return Dedicated Query Data

If a screen needs aggregated data or pagination, it is not necessary to load the Aggregate just for display. A query service can return DTOs or read models. This is a read path serving the application; it does not grant authority to mutate domain state.

Distinguish a read-only collection from the objects inside the collection. Collections.unmodifiableList() only prevents modifying the list structure; if the elements remain Entities with public setters, callers can still mutate child Entities. Therefore, combine read-only collections with encapsulated child entity APIs and immutable snapshots where needed.

## 6. Java Example: Order Controlling OrderLine

The following example illustrates Order as the Aggregate Root. OrderLine is an internal Entity, not exposed for callers to mutate directly. Callers only see an immutable OrderLineView when reading details.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Currency;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

record OrderId(UUID value) {
    OrderId {
        Objects.requireNonNull(value);
    }
}

record OrderLineId(UUID value) {
    OrderLineId {
        Objects.requireNonNull(value);
    }
}

record ProductId(String value) {
    ProductId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Product id is required");
        }
    }
}

record Money(BigDecimal amount, Currency currency) {
    Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }

    Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }

    Money add(Money other) {
        Objects.requireNonNull(other);
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency must match");
        }
        return new Money(amount.add(other.amount), currency);
    }
}

enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}

record OrderLineView(
    OrderLineId id,
    ProductId productId,
    int quantity,
    Money unitPrice,
    Money subtotal
) {}

final class Order {
    private final OrderId id;
    private final Currency currency;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    Order(OrderId id, Currency currency) {
        this.id = Objects.requireNonNull(id);
        this.currency = Objects.requireNonNull(currency);
    }

    public void addItem(ProductId productId, int quantity, Money unitPrice) {
        ensureDraft();
        requireOrderCurrency(unitPrice);
        lines.add(new OrderLine(
            new OrderLineId(UUID.randomUUID()),
            productId,
            quantity,
            unitPrice
        ));
    }

    public void changeLineQuantity(OrderLineId lineId, int quantity) {
        ensureDraft();
        requireLine(lineId).changeQuantity(quantity);
    }

    public void removeLine(OrderLineId lineId) {
        ensureDraft();
        OrderLine line = requireLine(lineId);
        lines.remove(line);
    }

    public void confirm() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }
        status = OrderStatus.CONFIRMED;
    }

    public Money totalAmount() {
        Money total = new Money(BigDecimal.ZERO, currency);
        for (OrderLine line : lines) {
            total = total.add(line.subtotal());
        }
        return total;
    }

    public List<OrderLineView> lines() {
        return lines.stream()
            .map(OrderLine::toView)
            .toList();
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    private OrderLine requireLine(OrderLineId lineId) {
        Objects.requireNonNull(lineId);
        return lines.stream()
            .filter(line -> line.id().equals(lineId))
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException(
                "Order line does not belong to this order"
            ));
    }

    private void requireOrderCurrency(Money unitPrice) {
        Objects.requireNonNull(unitPrice);
        if (!currency.equals(unitPrice.currency())) {
            throw new IllegalArgumentException(
                "Order lines must use the order currency"
            );
        }
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be changed"
            );
        }
    }

    private static final class OrderLine {
        private final OrderLineId id;
        private final ProductId productId;
        private final Money unitPrice;
        private int quantity;

        private OrderLine(
            OrderLineId id,
            ProductId productId,
            int quantity,
            Money unitPrice
        ) {
            this.id = Objects.requireNonNull(id);
            this.productId = Objects.requireNonNull(productId);
            this.unitPrice = Objects.requireNonNull(unitPrice);
            changeQuantity(quantity);
        }

        private void changeQuantity(int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }
            this.quantity = quantity;
        }

        private OrderLineId id() {
            return id;
        }

        private Money subtotal() {
            return unitPrice.multiply(quantity);
        }

        private OrderLineView toView() {
            return new OrderLineView(
                id,
                productId,
                quantity,
                unitPrice,
                subtotal()
            );
        }
    }
}
```

In this example:

- Order keeps the OrderLine collection in private scope.
- Callers cannot instantiate or modify OrderLine directly.
- All operations to add, change quantity, and remove lines go through Order.
- Root checks status before modifying.
- Root verifies the order line belongs to that specific order.
- Root verifies the order has at least one line before confirming.
- The lines() method returns OrderLineView instances, without exposing the child Entity.
- Order controls currency so the total cannot sum incompatible values.

The example omits ORM mapping and constructors for reconstituting the Aggregate from persistence. In a real system, an ORM may need appropriate constructors or mappings to reconstruct child entities; that requirement does not change the principle that application code must modify the Aggregate through the Root.

## 7. Application Services Access Child Entities Through the Root

An Application Service orchestrates a use case. When needing to update an order line, it loads Order using OrderRepository, calls the method on Order, and then saves the Root.

```java
public final class ChangeOrderLineQuantity {
    private final OrderRepository orders;

    public ChangeOrderLineQuantity(OrderRepository orders) {
        this.orders = orders;
    }

    public void execute(
        OrderId orderId,
        OrderLineId lineId,
        int newQuantity
    ) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        order.changeLineQuantity(lineId, newQuantity);
        orders.save(order);
    }
}

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The caller passes OrderId and OrderLineId to identify the target. The Repository loads only the Aggregate Root. The Application Service does not need a separate OrderLineRepository to update a line. Order is responsible for verifying the line belongs to it and checking status.

If a use case needs to display a list of order lines, a query service can read a dedicated projection. There is no need to call a repository to load individual child entities just to build a screen.

## 8. Read Access vs. Write Access

The principle of accessing through the Root focuses on change control and invariants. It does not mean every piece of read data must go through a chain of nested getters or every query must load the entire Aggregate.

We can distinguish:

| Need | Appropriate Approach |
| --- | --- |
| Modify OrderLine | Invoke behavior on Order Root |
| Confirm Order | Call order.confirm() |
| Read lines of an Order | Root provides read-only snapshot/view |
| Search orders with filters and pagination | Query service or read model |
| Read multi-Aggregate revenue report | Query/reporting model |
| Modify Customer independently | Load Customer Root via CustomerRepository |

If the caller only needs data for display, a DTO may be more suitable than returning a domain object. But if business state needs to change, it must go through the Root of the Aggregate that owns that state.

### Do Not Turn the Root Into a Giant Query API

The Root can provide simple read operations needed for the model, such as status(), totalAmount(), or lines() as snapshots. However, do not add dozens of query methods serving every screen into the Root. Complex queries, filtering, pagination, or cross-Aggregate aggregations belong on the query side.

This keeps the Aggregate focused on its responsibility of protecting invariants and business behavior.

## 9. When a Behavior Involves Multiple Aggregates

A use case may require multiple Aggregates to participate. For example, confirming an order may require checking or reserving stock in Inventory and processing payment in Payment. Do not let Order access Inventory's internal objects and mutate them directly.

Instead, the Application Service coordinates Roots through each context's Repository or application interface:

```mermaid
sequenceDiagram
    participant App as Application Service
    participant Order as Order Root
    participant Stock as Inventory Root
    App->>Order: load(orderId)
    App->>Stock: requestReservation(items)
    Stock-->>App: reservation result
    alt reservation successful
        App->>Order: confirm()
        App->>Order: save()
    else reservation failed
        App->>App: report business failure
    end
```

This is a simple illustrative flow. If operations cannot sit in the same transaction, the system must design intermediate states, events, retries, or compensating actions. Each Aggregate still protects its own invariants. One Root must not breach another Root's boundary simply because the same use case orchestrates them.

If a workflow has multiple asynchronous steps, a Saga or process manager can track progress. Coordination does not turn the Aggregates into one large Aggregate.

## 10. Repositories Work with the Aggregate Root

A Repository is typically defined per Aggregate Root. For example, OrderRepository loads and saves Order, including the internal state of its lines according to persistence mapping.

Do not create an OrderLineRepository merely so callers can edit a line inside Order. If OrderLine is an internal Entity and its invariants depend on Order, independent loading/saving weakens the Aggregate boundary.

A concept can have its own repository if it is genuinely an independent Aggregate Root. That decision depends on lifecycle, ownership, and business invariants; it does not depend solely on whether a table has its own primary key.

Repositories do not necessarily return all data every time. Query repositories or read models can be used for queries. However, write operations must reconstitute the Root and perform changes through its behaviors.

## 11. Common Mistakes

- **Allowing direct editing of child entities:** callers can bypass the Root's rules and state.
- **Returning mutable collections:** external callers can add, remove, or replace elements without the Root's control.
- **Returning child entities with public setters:** a read-only collection is not enough if elements inside remain mutable.
- **Creating repositories for every child Entity:** child entities are managed like independent objects even though their lifecycle belongs to the Aggregate.
- **Letting other Aggregates hold references to child entities:** creates cross-boundary coupling and makes change control hard.
- **Letting a Root directly access another Aggregate:** violates consistency boundaries; reference by ID and orchestrate through the application layer.
- **Cramming all queries into the Root:** bloats the Root and mixes read concerns with business mutations.
- **Confusing a Root with a technical facade:** a Root must protect domain rules, not just forward calls.
- **Making Aggregates too large so everything accesses through one Root:** transaction boundaries and data loading become heavy; split by invariants that genuinely need protection.

## 12. Process for Designing and Verifying Access Control

When designing an Aggregate, you can follow these steps:

1. Identify business invariants that must be protected within one consistency unit.
2. Select the Entity representing the Aggregate to serve as the Root.
3. Identify child Entities and Value Objects whose lifecycle or meaning depends on the Root.
4. Keep collections and internal state in private scope.
5. Design Root methods around business behavior rather than data setters.
6. Expose only necessary read data as immutable values or snapshots.
7. Use IDs to reference other Aggregates and to target child entities in commands.
8. Create a Repository for the Root; use a separate query model for complex queries.
9. Test invariants through the Root's public API.
10. Audit all callers to ensure there is no direct write path to child entities or collections.

Review checklist:

- [ ] Does the Root represent an Entity with clear identity and responsibility?
- [ ] Do changes to internal objects go through the Root?
- [ ] Does the Root check state and conditions before mutating?
- [ ] Are child entities prevented from exposing setters or mutable references outside?
- [ ] Are internal collections protected from direct manipulation?
- [ ] Can callers identify a child entity by ID while still going through the Root?
- [ ] Are other Aggregates referenced by ID and coordinated via the application layer?
- [ ] Is the Repository centered on the Aggregate Root?
- [ ] Are screen-serving queries separated from business-mutation APIs?
- [ ] Do tests prove invariants cannot be broken via the public API?

## Conclusion

The Aggregate Root is the Aggregate's entry point and the protector of its invariants. External objects request behavior through the Root; the Root locates internal objects, checks conditions, and coordinates changes. A child Entity should not have its own repository or independent mutation API if its lifecycle and rules belong to the Aggregate.

Designing faithfully to this principle keeps consistency boundaries clear, lowers the risk of callers bypassing rules, and makes source code express business intent. Keep internal state encapsulated, provide read-only snapshots when needed, reference other Aggregates by ID, and use Application Services to orchestrate workflows across multiple Roots.
