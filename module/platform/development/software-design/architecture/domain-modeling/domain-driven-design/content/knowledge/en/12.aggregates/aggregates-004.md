# Designing Small Aggregates Based on Actual Consistency Needs

In Domain-Driven Design (DDD), an **Aggregate** is a consistency boundary surrounding a group of domain objects. All external changes go through the **Aggregate Root**, the object responsible for protecting the invariants of the entire Aggregate. When designing an Aggregate, the goal is not to bundle as many related Entities together as possible, but to determine which group of data and behaviors genuinely needs to change as one consistent unit.

A small Aggregate is usually easier to understand, easier to test, reduces update conflicts, and allows different parts of the system to evolve more independently. However, "small" does not merely mean having few attributes or few objects. The right boundary must protect the rules that need to be true right at transaction time. If split too small, invariants are pushed outward, requiring coordination across multiple Aggregates for a change that should be atomic. If grouped too large, unrelated changes compete over the same consistency boundary.

Therefore, start from **actual consistency needs**: which rules must be guaranteed immediately, who owns those rules, which data must change together, and what can be processed later through events or coordination workflows.

## 1. Aggregates and Consistency Boundaries

An Aggregate is a cluster of objects treated as a unit when performing a business change. External callers interact with the cluster solely through the Aggregate Root. Objects inside may be Entities or Value Objects depending on their role and lifecycle.

For example, an order may include:

- **Order**: Aggregate Root, carrying identity and managing the order lifecycle.
- **OrderLine**: order line item containing product, quantity, and price recorded for the transaction.
- **Money**: Value Object representing an amount and currency.
- **Address**: Value Object representing the shipping address at the time of placement.

When adding an order line, Order checks whether the order is still editable and whether the line data is valid. External callers do not directly edit the line list or update status. Changes must pass through the Root's behaviors so rules remain protected.

### 1.1. What Is a Consistency Boundary?

A consistency boundary defines the scope within which invariants must be upheld immediately within a single change. If an action alters the Aggregate's state, once the transaction completes, the Aggregate must be in a valid state according to its rules.

For example, if the business requires the order total to always equal the sum of its line values, changing a quantity or adding a line must update the total calculation within the same logical operation. A simple approach is to compute the total from the lines rather than storing a total field that could drift out of sync. If storing the total is required for query performance, the Root must ensure every relevant line change updates it consistently.

Not every data relationship needs to live inside the same Aggregate. The customer placing an order, products appearing on the order, and warehouse stock reservations are all related in business terms, yet that does not automatically mean they belong in one Aggregate.

### 1.2. An Aggregate Is Not an Object Graph Tree

An object-oriented model can have many nested references. An Aggregate is defined by consistency rules, not by whether objects can call one another.

For example, Order may relate to Customer, Product, and Shipment. However, if each object has its own lifecycle, rules, and rate of change, bundling them all into one Aggregate makes the boundary too wide. Usually it suffices to store the identifier of the other Aggregate and coordinate via contracts or events.

## 2. Why Design Small Aggregates?

Large Aggregates mean a local change can end up loading, locking, or rewriting lots of unrelated data. When multiple users update objects within the same Aggregate simultaneously, optimistic conflicts or lock contention can rise. Testing is also harder because it requires constructing large datasets and understanding rules spanning multiple responsibilities.

Designing small Aggregates brings several benefits:

- **Smaller transaction scope:** only load and modify data necessary to protect relevant invariants.
- **Lower update contention:** independent operations can target different Aggregates.
- **Clearer ownership:** each Root is responsible for a specific set of rules.
- **Reduced coupling:** a change does not require loading an entire object graph.
- **Easier testing:** behaviors and invariants of an Aggregate can be tested within a clear data scope.
- **Better scalability:** parts changing at different cadences can be stored, processed, or deployed more independently.

Still, do not pursue small size at all costs. If a rule must be guaranteed synchronously and the team splits the data across multiple Aggregates, the system may have to deal with intermediate states, partial failures, and eventual consistency. That cost can outweigh the benefits of splitting.

## 3. Start from Invariants, Not from Database Tables

A common but misleading approach is creating one Aggregate per table or grouping tables connected by foreign keys. DDD calls for teams to start from business rules.

Ask:

1. Which conditions must always hold true after a business action completes?
2. Which actions can affect those conditions?
3. Which data must be read and updated together to guarantee them?
4. Who has authority to decide whether the change is valid?
5. Must the rule be guaranteed inside the transaction, or can it be completed afterward?

For inventory, for example:

- Sellable quantity must not be negative.
- Cannot reserve more than available quantity.
- A stock reservation request must be accepted as a whole or rejected per policy.

These rules belong to inventory management capabilities. An Aggregate such as InventoryItem can manage on-hand quantity, reserved quantity, and reserve/release behaviors. Order does not need to load entire warehouse data to adjust stock quantities itself.

## 4. Distinguishing Immediate Invariants from Rules That Can Complete Later

This is the most important step when choosing Aggregate boundaries.

### 4.1. Invariants That Must Be Guaranteed Immediately

A rule requires immediate consistency when the business cannot accept an intermediate state after an action completes. Examples:

- An order cannot be confirmed without valid order lines.
- An order line cannot have a quantity less than or equal to zero.
- An account cannot record a withdrawal that leaves a negative balance if overdraft is disallowed by policy.
- A stock reservation cannot push reserved quantity above reservable quantity.

If the necessary data belongs to the same Aggregate, the Root can validate and update it in one transaction. If an invariant demands data spanning multiple Aggregates, revisit how responsibilities are split or confirm whether the rule genuinely requires immediate enforcement.

### 4.2. Rules That Can Be Coordinated Later

Some rules can tolerate a brief intermediate state, provided the workflow eventually brings the system to the right state and handles failures. Examples:

- Sending a notification email after an order is confirmed can happen later.
- Revenue reports can be updated after the transaction finishes.
- A Search Index can receive product changes via events and update asynchronously.
- Customer service can be notified of a cancelled order after Order persists its new state.

These tasks do not need to live inside the Order Aggregate. Domain Events, message brokers, Transactional Outbox, or an appropriate coordination workflow can be used.

### 4.3. Do Not Turn Eventual Consistency Into an Excuse to Ignore Invariants

Eventual consistency suits rules that allow deferred completion. It is not a workaround to dodge a critical invariant. For instance, if the business strictly forbids overselling inventory, merely emitting OrderPlaced and hoping Inventory updates later can lead to accepting more orders than stock actually available.

In that case, Inventory must perform an atomic reservation operation to decide which requests are accepted. Order can remain in a waiting state until it receives the result. Coordination between the two Aggregates should be modeled explicitly rather than assuming both mutate in a single transaction.

## 5. Process for Designing a Small Aggregate

You can follow these steps:

### Step 1: Choose a Specific Business Behavior

Do not start with "Which Entities exist?" Pick a behavior such as confirming an order, reserving stock, approving a request, or withdrawing money. Describe who initiates it, the goal, and the required outcome.

### Step 2: List Related Invariants

Write down the conditions that must hold before and after the action. Avoid vague statements like "data must be valid." Express verifiable conditions, such as "reserved quantity of an item does not exceed sellable quantity."

### Step 3: Identify the Rule Owner

Ask which concept is responsible for protecting the invariant. If the rule concerns order lifecycle, Order may be the Root. If the rule concerns stock reservation capacity, InventoryItem or a suitable stock Aggregate may be the owner.

### Step 4: Gather the Minimum Data Needed for the Invariant

Include in the Aggregate only the objects and values required for the Root to protect the rules. Do not add Customer, Product, or the entire Shipment just because they are linked in the database.

### Step 5: Design Behaviors on the Aggregate Root

All external changes must go through methods named in the business language. The Root validates conditions, updates child objects, and records domain events if needed.

### Step 6: Define How Other Aggregates Are Referenced

Typically use IDs rather than holding direct object references to another Root. When data or behavior from another Aggregate is needed, an Application or Domain Service coordinates via Repositories, ports, or integration contracts.

### Step 7: Define Transactions and Contention Handling

Clarify transaction scope, how two concurrent requests are handled, optimistic locking, or an appropriate locking mechanism. Verify whether invariants can be broken by concurrent updates.

### Step 8: Identify Parts That Can Be Processed Asynchronously

Work that does not need to complete in the same transaction can be triggered via Domain Events and handled afterward. Define retries, idempotency, ordering, and error handling.

### Step 9: Validate Against Real-World Scenarios

Test the happy path, rejections, boundary data, and two concurrent requests. If protecting one rule requires excessive queries or coordination, revisit the boundary.

## 6. Example: Order as a Small Aggregate

Suppose the business establishes these rules:

- Draft orders can add or remove order lines.
- An order must have at least one valid line before confirmation.
- Order lines record the price at placement time so history does not change when the Catalog updates prices.
- The order total is calculated from the order lines.
- Confirmed orders cannot modify the line list through the standard ordering flow.

Order can be the Aggregate Root, with OrderLine as an internal component. Product is referenced by ProductId; Order does not need to hold the entire Product Aggregate.

~~~mermaid
classDiagram
    class Order {
      +OrderId id
      +OrderStatus status
      +addLine(line)
      +removeLine(productId)
      +confirm()
      +total()
    }
    class OrderLine {
      +ProductId productId
      +ProductName nameSnapshot
      +Money unitPrice
      +Quantity quantity
      +subtotal()
    }
    class Money {
      +amount
      +currency
      +add(other)
      +multiply(quantity)
    }
    Order "1" *-- "1..*" OrderLine
    OrderLine --> Money
~~~

The diagram shows that Order owns the lifecycle of its order lines within the order's scope. Value Objects like Money and Quantity represent values with their own rules.

### 6.1. Java Code Example

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public void addLine(OrderLine line) {
        requireDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public void removeLine(ProductId productId) {
        requireDraft();
        OrderLine line = lines.stream()
                .filter(item -> item.productId().equals(productId))
                .findFirst()
                .orElseThrow(() -> new IllegalArgumentException("Line not found"));

        lines.remove(line);
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public Money total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(Money.zero("VND"), Money::add);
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

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be changed");
        }
    }

    public record OrderId(String value) {
        public OrderId {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Order ID is required");
            }
        }
    }

    public record ProductId(String value) {
        public ProductId {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Product ID is required");
            }
        }
    }

    public record Quantity(int value) {
        public Quantity {
            if (value <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
        }
    }

    public record Money(BigDecimal amount, String currency) {
        public Money {
            Objects.requireNonNull(amount);
            Objects.requireNonNull(currency);
            if (amount.signum() < 0 || currency.isBlank()) {
                throw new IllegalArgumentException("Invalid money value");
            }
        }

        public static Money zero(String currency) {
            return new Money(BigDecimal.ZERO, currency);
        }

        public Money add(Money other) {
            requireSameCurrency(other);
            return new Money(amount.add(other.amount), currency);
        }

        public Money multiply(Quantity quantity) {
            return new Money(
                    amount.multiply(BigDecimal.valueOf(quantity.value())),
                    currency
            );
        }

        private void requireSameCurrency(Money other) {
            if (!currency.equals(other.currency)) {
                throw new IllegalArgumentException("Currency mismatch");
            }
        }
    }

    public record OrderLine(
            ProductId productId,
            String nameSnapshot,
            Money unitPrice,
            Quantity quantity
    ) {
        public OrderLine {
            Objects.requireNonNull(productId);
            Objects.requireNonNull(nameSnapshot);
            Objects.requireNonNull(unitPrice);
            Objects.requireNonNull(quantity);
        }

        public Money subtotal() {
            return unitPrice.multiply(quantity);
        }
    }

    public enum OrderStatus {
        DRAFT, CONFIRMED
    }
}
~~~

This is a self-contained illustrative example of boundaries and behaviors. In a real application, the types can be split into separate files; policies for taxes, discounts, rounding, editing permissions, domain events, and persistence would need to be added. The example also assumes order lines share the same currency.

### 6.2. Why Does Product Not Belong Inside the Order Aggregate?

Order needs to know which product was ordered, but does not need to own all current information about Product. Product can be managed in the Catalog Context and change independently. Order stores ProductId along with snapshot data required for the transaction, such as name and price at placement time.

If Order held a direct reference to the Product Aggregate, reading or modifying an order could drag in loading and coupling to Catalog. When a product's price changes, order history could also risk reflecting the wrong value if it simply read live data.

### 6.3. Why Is the Total Calculated from Order Lines?

In the example, the total is derived from the lines, so it is computed when needed. This prevents the total from drifting out of sync after adding or removing lines. If performance requires storing the total, Order must update the total alongside every line change and have tests protecting that invariant.

## 7. Example: Inventory as a Separate Aggregate

Suppose inventory has the following rules:

- Available quantity must not be negative.
- Cannot reserve more than sellable quantity.
- A stock reservation request must be decided atomically.
- Reservations can expire and need to be released.

Inventory has a lifecycle and rate of change independent of Order. Many orders can concurrently request reservations for the same product, so inventory data needs an ownership point capable of handling contention.

An illustrative model:

~~~java
public final class InventoryItem {
    private final ProductId productId;
    private int onHand;
    private int reserved;

    public InventoryItem(ProductId productId, int onHand) {
        if (onHand < 0) {
            throw new IllegalArgumentException("On-hand quantity cannot be negative");
        }
        this.productId = productId;
        this.onHand = onHand;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (onHand - reserved < quantity) {
            throw new IllegalStateException("Insufficient available inventory");
        }
        reserved += quantity;
    }

    public void release(int quantity) {
        if (quantity <= 0 || quantity > reserved) {
            throw new IllegalArgumentException("Invalid release quantity");
        }
        reserved -= quantity;
    }

    public int available() {
        return onHand - reserved;
    }
}
~~~

This is a simplified illustration for a single InventoryItem; a real system needs to distinguish warehouses, locations, batches, in-transit stock, and reservation expiration times. Concurrent updates must be protected by transactions and concurrency control mechanisms such as optimistic locking or appropriate locks.

Order only sends a reservation request through a port or Application Service. Inventory decides whether to accept or reject it. Order must not directly mutate Inventory's reserved count.

## 8. Coordinating Multiple Aggregates Without Merging Them

When a use case needs to modify multiple Aggregates, the Application can orchestrate the steps and use events to announce outcomes. Do not expand an Aggregate just to get one large transaction if the rules actually belong to different owners.

Example ordering workflow:

1. Order is created in a waiting-for-reservation state.
2. Application sends a request to Inventory to reserve each item.
3. Inventory checks reservation capacity and returns the result.
4. If reservation succeeds, Order can transition to awaiting payment or confirmed per policy.
5. If reservation fails, Order is rejected or cancelled per the workflow.
6. If payment fails after reservation, Application asks Inventory to release the reserved quantity.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant O as Order Aggregate
    participant I as Inventory Aggregate
    participant P as Payment
    A->>O: place()
    O-->>A: OrderPlaced
    A->>I: reserve(items)
    alt Stock sufficient
        I-->>A: InventoryReserved
        A->>P: requestPayment()
        P-->>A: PaymentReceived
        A->>O: confirm()
    else Insufficient stock
        I-->>A: ReservationRejected
        A->>O: reject(reason)
    end
~~~

The diagram shows an illustrative flow. If steps execute asynchronously, the system must model waiting states and handle duplicate, late, or failed events. For long-running multi-step workflows, a Saga or Process Manager can coordinate and run compensating actions.

### 8.1. Referencing Other Aggregates by ID

One Aggregate usually references another Aggregate by identifier instead of holding a direct object reference. For example:

- Order stores CustomerId and ProductId.
- Shipment stores OrderId.
- Payment stores OrderId.

When data is needed, Application loads the relevant Aggregate via a Repository or uses an appropriate read model. This avoids large object graphs and clarifies ownership.

### 8.2. Do Not Use a Large Transaction to Hide Wrong Boundaries

If an action must load dozens of Aggregates and update them all in one transaction, the team may be bundling too many responsibilities or failing to distinguish immediate invariants from rules that can complete afterward. Re-examine the policy before enlarging the Aggregate.

However, if the business genuinely requires an invariant guaranteed atomically over the same dataset, the team should consider placing them in the same Aggregate or choosing another deliberately designed consistency mechanism. Do not split purely to satisfy a "one Entity per Aggregate" criterion.

## 9. Repositories and Aggregate Access Rights

A Repository is normally designed around the Aggregate Root. Callers load the Root and invoke its behaviors; they do not directly access child objects to alter state.

Example:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

An OrderLineRepository is not necessary if OrderLine exists solely inside the Order Aggregate and has no independent lifecycle. Creating separate Repositories for each table or child Entity can leak storage structure and bypass consistency boundaries.

Repositories allow the model to work with Aggregates without knowing database details. Implementations can persist an entire Aggregate across multiple tables or documents, provided required rules and transactions are upheld.

## 10. Controlling Concurrent Updates

Small Aggregates reduce contention scope, but do not eliminate the problem of two requests updating the same Aggregate simultaneously.

For example, two customers buy the last item at the same time. Both requests may read available = 1. If both subsequently write reserved = reserved + 1 without concurrency control, the system could reserve two units even though only one exists.

Common mechanisms include:

- **Optimistic locking:** store a version on the Aggregate; on write, accept only if the version has not been modified by another transaction.
- **Pessimistic locking:** lock the record or resource during the transaction when contention levels and consistency needs make it appropriate.
- **Atomic conditional update:** execute a conditional update in the database, e.g., increment reserved only if available quantity remains sufficient.
- **Idempotency:** recognize duplicate requests so a reservation or payment command is not applied multiple times.

Choose a mechanism based on contention levels, latency requirements, storage technology, and the cost of accepting invalid writes. These mechanisms are implementation details of the consistency boundary; they do not replace identifying the right Aggregates.

## 11. Signs an Aggregate Is Too Large or Too Small

### 11.1. Signs an Aggregate Is Too Large

- A small change must load many unrelated objects.
- Multiple independent business flows frequently update the same Root.
- Optimistic locking conflicts happen often even for unrelated changes.
- The Aggregate contains multiple large collections or a deep object graph.
- One Root must protect rules belonging to multiple business capabilities.
- Only a small portion of the Aggregate needs updating in most use cases.
- The team struggles to explain why the objects must stay consistent in one transaction.

The fix is to find the invariants that genuinely need to be protected together, split the rest into independent Aggregates, and coordinate via IDs, events, or Application Services.

### 11.2. Signs an Aggregate Is Too Small

- A business action routinely has to update multiple Aggregates to protect an invariant that should be immediately true.
- Callers must know too many internal details and orchestrate update steps themselves.
- The system ends up with many intermediate states meaningless to the business.
- A critical rule is checked only in the Application layer and can be bypassed by another flow.
- Handling partial failures becomes more complex than the value gained from splitting.

The fix is to consider bringing the required data into the same Aggregate or redesigning the policy so the rule can be guaranteed by an atomic operation at the appropriate owner.

## 12. Common Mistakes

### 12.1. Creating One Aggregate per Table

Database tables reflect storage layout, not consistency boundaries on their own. Multiple tables can belong to one Aggregate; a single table can also hold data serving multiple concepts depending on design. Start from invariants and behaviors.

### 12.2. Grouping All Foreign-Key Relationships Into One Aggregate

Customer, Product, Order, and Shipment may link together in the database yet have different lifecycles and rules. Grouping them couples every change together.

### 12.3. Using Aggregates to Replace System-Wide Transactions

An Aggregate protects consistency within its boundary. It does not magically create ACID transactions across multiple services or databases. Cross-context workflows require dedicated coordination design.

### 12.4. Emitting Domain Events for Every Tiny Change

Events are valuable when something meaningful to the business happens or coordination between parts is needed. Emitting events for every internal assignment increases complexity and obscures the model.

### 12.5. Letting Child Objects Be Modified Directly

If callers can modify OrderLine outside the Root, Order's invariants are no longer protected. Encapsulate collections and expose only necessary behaviors.

### 12.6. Creating an Aggregate Root Just to Have a Repository

Not every object needs to become an Aggregate. Child objects can belong to a Root's lifecycle and do not need separate Repositories. Create a Root only when there is a clear consistency boundary and business responsibility.

### 12.7. Interpreting "Small" as Few Lines of Code

An Aggregate can have many behaviors while remaining small in consistency scope. Conversely, a class with few lines of code can still be an overly large Root if it owns multiple unrelated invariants. Evaluate by responsibilities and data that must change together.

## 13. Aggregate Design Checklist

- [ ] A specific business behavior was chosen as the starting point.
- [ ] Invariants that must be true right after the transaction are clearly stated.
- [ ] The Aggregate Root responsible for protecting each invariant is identified.
- [ ] Only data necessary for those invariants is included in the Aggregate.
- [ ] Child objects cannot be modified directly from outside the Root.
- [ ] Other Aggregates are referenced by ID where appropriate.
- [ ] Repositories are designed around Roots, not individual tables or child objects.
- [ ] Parts requiring immediate consistency vs. deferred processing are identified.
- [ ] Multi-Aggregate coordination and partial-failure handling are defined.
- [ ] Concurrent updates, optimistic locking, and idempotency have been considered.
- [ ] Aggregate size does not cause unnecessary data loading or contention.
- [ ] Success, rejection, and contention scenarios have been tested.

## 14. Conclusion

Designing small Aggregates is the process of finding the minimal boundary sufficient to protect invariants that must be upheld immediately within a single transaction. Start from business behavior, identify rules, find the owner, and group only the necessary data into the same Aggregate. The Aggregate Root controls all changes; other Aggregates are normally referenced by ID and coordinated via Application Services, Domain Events, or appropriate workflows.

An overly large Aggregate increases coupling and update contention; an overly small Aggregate scatters invariants and complicates coordination workflows. A good boundary balances consistency needs, business ownership, transaction cost, and how the system needs to evolve. The right size is therefore determined by actual business rules, not by the number of classes or database tables.
