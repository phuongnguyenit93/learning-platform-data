# Designing Methods Around Business Actions Instead of Arbitrary Setters

In Domain-Driven Design (DDD), an Entity is not merely a structure holding data. An Entity has identity, a lifecycle, and is often responsible for protecting the rules that determine which of its states are valid. Therefore, an Entity's public interface should express the actions that the business permits, such as `confirm()`, `cancel()`, or `markShipped()`, instead of exposing every attribute to external mutation via generic setters.

A method like `setStatus(OrderStatus.SHIPPED)` only tells us what value will be assigned to the field. It does not express who or what allows the state transition, the conditions that must be satisfied, or what related data must be updated simultaneously. A method `markShipped(ShipmentId shipmentId)` can clearly express intent, verify the current state, and protect the rules for moving an order into the shipped state.

Designing methods around business actions keeps code close to the Ubiquitous Language, holds invariants inside the model, and prevents different flows from changing Entities in inconsistent ways. This is especially important for Aggregate Roots, where all state changes need to go through behaviors protecting the consistency boundary.

## 1. The Problem with Arbitrary Setters on Entities

A setter is a public method allowing a caller to assign a value to an attribute. For example:

```java
order.setStatus(OrderStatus.SHIPPED);
order.setTotalAmount(new BigDecimal("0.00"));
order.setCancelled(true);
```

These calls show which attribute is being changed, yet fail to express business rules. Another piece of code might call `setStatus(SHIPPED)` even when the order has not been confirmed or lacks shipping details. Another might set `cancelled = true` while forgetting to release reserved inventory or record a cancellation reason.

Arbitrary setters commonly cause the following problems:

- **Broken invariants:** the object can end up in a state not allowed by the business.
- **Scattered rules:** each caller checks conditions before calling a setter; a new caller can forget to check.
- **Unclear intent:** `setStatus()` does not indicate whether this is a confirmation, cancellation, rejection, or completion of a process.
- **Non-atomic changes at the model level:** multiple related attributes are updated separately and may only be partially updated.
- **Hard to test by business behavior:** tests tend to focus on field values instead of behaviors and validity conditions.

The problem does not lie in setter syntax itself. The problem arises when setters become the primary interface for modifying an Entity that carries business rules.

## 2. What Is Designing Methods Around Business Actions?

A business-action method expresses what a role or process wants to perform on an Entity. The method is responsible for checking conditions, executing valid transitions, and preserving invariants belonging to the object or Aggregate.

For example:

| Generic Setter | Business Action | Clearer Meaning |
| --- | --- | --- |
| `setStatus(CONFIRMED)` | `confirm()` | Confirm the order after confirmation conditions are met. |
| `setStatus(CANCELLED)` | `cancel(reason)` | Cancel the order per conditions and record the reason. |
| `setAddress(address)` | `changeDeliveryAddress(address)` | Change the delivery address during the permitted stage. |
| `setAssignedTo(userId)` | `assignTo(employeeId)` | Assign processing responsibility to an employee. |
| `setApproved(true)` | `approve(approverId)` | Approve a request by an authorized person. |
| `setBalance(balance)` | `deposit(amount)` or `withdraw(amount)` | Change balance according to transaction rules. |
| `setQuantity(quantity)` | `increaseQuantity()` or `adjustQuantity(...)` | Adjust quantity per inventory policy. |

Method names should use verbs and terminology agreed upon within the Bounded Context. A good method lets readers understand the intent without needing to know how internal attributes will change.

### 2.1. An Action Consists of Conditions and Outcomes

A business action usually has three parts:

1. **Preconditions:** what state is the object in, what data is needed, and who has permission to execute?
2. **Behavior:** what changes does the object perform according to the rules?
3. **Outcome:** what is the new state, what data is recorded, and what events may arise?

For example, `confirm()` may require the order to be in the draft state and have at least one line item. When valid, the method transitions the state to confirmed. If conditions are not satisfied, the method rejects the action and leaves the state unchanged.

### 2.2. Methods Must Reflect the Right Scope of Responsibility

Not every action belongs on an Entity. If an action protects an Aggregate's invariant, it should go through the Aggregate Root. If a rule does not naturally belong to a single Entity or Value Object, a Domain Service can be used. If an operation mainly coordinates multiple components or external systems, the Application Service is responsible for orchestration.

For example, `order.cancel()` can protect cancellation rules belonging to the order. Yet sending a refund request to a payment gateway and notifying the shipping carrier are integration steps that belong in Application orchestration or event-driven handling with corresponding services.

## 3. Encapsulation — Hiding State Behind Behavior

Encapsulation is the principle of hiding internal details and allowing interaction only through a controlled interface. For Entities, this means:

- Mutable attributes are usually `private`.
- Do not expose public setters for every field.
- Only expose methods representing valid actions.
- Do not return mutable structures that callers can modify directly.
- Validate input data and state transition conditions right where protection responsibility lives.

For example, if `Order` returns a mutable `lines` list, a caller can add or remove line items without going through `addLine()` or `removeLine()`. In doing so, rules like "only draft orders may be edited" could be bypassed.

```java
public List<OrderLine> lines() {
    return List.copyOf(lines);
}
```

`List.copyOf` creates a list that cannot be modified via the returned reference. If the elements are also immutable Value Objects, callers cannot mutate internal state through that list.

Encapsulation does not mean every attribute must be hidden completely. Read-only getters or query methods can be provided when needed. The goal is to control the paths that modify state, not make the object hard to use.

## 4. Example: Designing the Order Entity with Business Actions

Suppose a sales system has the following illustrative rules:

- Draft orders can add line items and change the delivery address.
- Only orders with at least one line item can be confirmed.
- Draft or confirmed orders can be cancelled before shipping.
- Only confirmed orders can be marked as handed over to the shipping carrier.
- Shipped orders cannot be cancelled through the pre-shipment cancellation flow.

These are hypothetical rules to illustrate design. Each business must confirm real policies, such as payment checks, inventory reservation, partial cancellation, and role permissions.

### 4.1. Weak Design: Exposing Setters for State

```java
public class Order {
    private OrderStatus status;
    private boolean cancelled;
    private BigDecimal totalAmount;

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public void setCancelled(boolean cancelled) {
        this.cancelled = cancelled;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

The class above fails to express:

- Which states can transition to one another.
- When cancellation is allowed and when confirmation is allowed.
- Why the total amount changes and how it is calculated.
- The relationship between `status` and `cancelled`.
- Which actions require recording a reason or related information.

For example, `status = SHIPPED` and `cancelled = true` can coexist because the two fields are mutated independently. If the business forbids this combination, the model must prevent it.

### 4.2. Action-Oriented Design

A better design keeps state private and provides clearly named behaviors:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private Address deliveryAddress;
    private OrderStatus status = OrderStatus.DRAFT;
    private ShipmentId shipmentId;
    private CancellationReason cancellationReason;

    private Order(OrderId id, Address deliveryAddress) {
        this.id = Objects.requireNonNull(id);
        this.deliveryAddress = Objects.requireNonNull(deliveryAddress);
    }

    public static Order draft(OrderId id, Address deliveryAddress) {
        return new Order(id, deliveryAddress);
    }

    public void addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT);
        lines.add(Objects.requireNonNull(line));
    }

    public void changeDeliveryAddress(Address newAddress) {
        requireStatus(OrderStatus.DRAFT);
        deliveryAddress = Objects.requireNonNull(newAddress);
    }

    public void confirm() {
        requireStatus(OrderStatus.DRAFT);
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void cancel(CancellationReason reason) {
        if (status != OrderStatus.DRAFT && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("Only unshipped orders can be cancelled");
        }
        cancellationReason = Objects.requireNonNull(reason);
        status = OrderStatus.CANCELLED;
    }

    public void markShipped(ShipmentId shipmentId) {
        requireStatus(OrderStatus.CONFIRMED);
        this.shipmentId = Objects.requireNonNull(shipmentId);
        status = OrderStatus.SHIPPED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public Address deliveryAddress() {
        return deliveryAddress;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new IllegalStateException(
                    "Expected status " + expected + " but was " + status
            );
        }
    }

    public record OrderId(String value) {
        public OrderId {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Order ID is required");
            }
        }
    }

    public record Address(String street, String city, String country) {
        public Address {
            Objects.requireNonNull(street);
            Objects.requireNonNull(city);
            Objects.requireNonNull(country);
        }
    }

    public record ProductId(String value) {
        public ProductId {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Product ID is required");
            }
        }
    }

    public record OrderLine(ProductId productId, int quantity) {
        public OrderLine {
            Objects.requireNonNull(productId);
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
        }
    }

    public record ShipmentId(String value) {
        public ShipmentId {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Shipment ID is required");
            }
        }
    }

    public record CancellationReason(String value) {
        public CancellationReason {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Cancellation reason is required");
            }
        }
    }

    public enum OrderStatus {
        DRAFT, CONFIRMED, CANCELLED, SHIPPED
    }
}
```

The Value Objects are nested inside `Order` so the example fits in one code block; in real projects, they are usually separated into their own types following the package structure. The example also omits some rules such as payment verification, inventory checks, cancellation authorization, and raising Domain Events. The key point is that callers cannot set state arbitrarily; they must request an action with a business name and let `Order` validate the conditions.

### 4.3. Comparing the Public Interfaces

| Case | Setter Interface | Action Interface |
| --- | --- | --- |
| Confirm order | `setStatus(CONFIRMED)` | `confirm()` |
| Cancel order | `setStatus(CANCELLED)` and `setCancelled(true)` | `cancel(reason)` |
| Hand over for shipping | `setStatus(SHIPPED)` and `setShipmentId(id)` | `markShipped(shipmentId)` |
| Change address | `setDeliveryAddress(address)` | `changeDeliveryAddress(address)` |

The action interface groups related changes and protects conditions in one place. Callers express what they want to do; the Entity decides whether the action is valid.

## 5. Action Methods and Entity Lifecycle

Entities typically have a lifecycle with business-defined states and transitions. Method design should make those transitions explicit.

### 5.1. Describing Valid State Transitions

Simple order lifecycle example:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm()
    DRAFT --> CANCELLED: cancel(reason)
    CONFIRMED --> CANCELLED: cancel(reason)
    CONFIRMED --> SHIPPED: markShipped(shipmentId)
    CANCELLED --> [*]
    SHIPPED --> [*]
```

The diagram only describes a subset of the stated rules. A real system might need `PAYMENT_PENDING`, `PARTIALLY_SHIPPED`, `DELIVERED`, `RETURNED`, or other states. Avoid adding states merely to represent every technical detail; states should have business meaning and affect business decisions.

### 5.2. Disallowing Arbitrary State Transitions

An action method needs to check the current state and other conditions. If invalid, it should reject explicitly instead of silently ignoring or forcing the state.

For example:

- `confirm()` only works when the order is `DRAFT` and has at least one line.
- `cancel(reason)` only works in states where policy permits cancellation.
- `markShipped(shipmentId)` requires the order to be confirmed and have shipment details.

These checks should be centralized in the responsible Entity or Aggregate, avoiding repetition across multiple controllers or Application Services.

### 5.3. State and Related Attributes Must Be Consistent

If an action updates multiple related fields, the method should perform them as one logical change. For instance, `markShipped()` can both record `shipmentId` and transition status to `SHIPPED`. Callers do not need to remember to invoke two setters in the right order.

However, if an action requires updating data across multiple Aggregates or external systems, avoid cramming everything into one Entity. An Aggregate protects invariants inside its own boundary; the Application or a domain process coordinates the rest.

## 6. Designing Method Names and Signatures

Method names are part of the Ubiquitous Language. They should express business intent, have a clear scope, and avoid exposing implementation details.

### 6.1. Use Specific Business Verbs

Some common verbs:

| Verb | Example | Semantics |
| --- | --- | --- |
| `place` | `placeOrder()` | Record an order placement request. |
| `confirm` | `confirm()` | Confirm after conditions are satisfied. |
| `cancel` | `cancel(reason)` | Cancel according to policy. |
| `approve` | `approve(approverId)` | Approve by an authorized person. |
| `reject` | `reject(reason)` | Reject and record the reason. |
| `assign` | `assignTo(employeeId)` | Assign responsibility to a person. |
| `reserve` | `reserve(quantity)` | Reserve an amount of a resource. |
| `release` | `releaseReservation()` | Release what was reserved. |
| `reprice` | `reprice(pricingPolicy)` | Recalculate price according to a specific policy. |

Generic words like `process()`, `update()`, `handle()`, or `setValue()` may suit a technical layer, yet usually lack sufficient meaning for domain behavior.

### 6.2. Use Domain Types Instead of Primitives When Meaningful

If a method takes `String`, `int`, or `BigDecimal` for a concept that has its own rules, consider a Value Object.

For example:

```java
order.cancel(new Order.CancellationReason("Customer request"));
order.markShipped(new Order.ShipmentId("SHP-1042"));
```

`CancellationReason` can validate non-emptiness or length limits; `ShipmentId` helps avoid mixing up shipment codes with order codes. Immutable Value Objects also prevent callers from altering values after passing them into the Entity.

There is no need to create a Value Object for every string or number. Create one only when the concept carries domain meaning, validation rules, comparison semantics, or significant reuse.

### 6.3. Choose Signatures That Reflect Complete Actions

A method with a good signature supplies enough information to carry out the action, without requiring callers to manually coordinate internal changes.

For example, `markShipped(ShipmentId)` is clearer than requiring the caller to call `setShipmentId(id)` and then `setStatus(SHIPPED)`. If timestamp or actor needs to be recorded, `Instant` or an appropriate Value Object can be passed, provided the parameters belong to the business semantics.

### 6.4. Avoid Ambiguous Control Flags

Signatures like `updateStatus(status, force, validate, notify)` often bundle multiple intents and open the door to unclear paths. Split them into distinctly named actions or use a policy/parameter object expressing intent. If a special administrative case is allowed to override a rule, model its authorization and reason explicitly.

## 7. The Role of the Aggregate Root

In DDD, an Aggregate is a consistency boundary composed of one or more objects. The **Aggregate Root** is the external entry point and is responsible for protecting the invariants of the entire Aggregate.

For example, `Order` is the Aggregate Root managing `OrderLine` instances. External code should call `order.addLine(line)` or `order.removeLine(productId)` rather than retrieving the line list and modifying it directly.

```java
public void removeLine(ProductId productId) {
    requireStatus(OrderStatus.DRAFT);

    OrderLine line = lines.stream()
            .filter(candidate -> candidate.productId().equals(productId))
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException(
                    "Product is not part of this order"
            ));
    if (lines.size() == 1) {
        throw new IllegalStateException("An order must contain at least one line");
    }
    lines.remove(line);
}
```

This illustrates how an Aggregate Root controls changes to child objects. The rule "an order must not be empty" must be applied consistently with other behaviors such as order creation and cancellation; if the business allows empty draft orders, adjust the condition according to the actual lifecycle.

Do not add public setters on child objects so callers can mutate data without going through the Root. Also avoid letting the Root turn into a massive class holding unrelated rules. Aggregate boundaries should be designed around the invariants that must be enforced together.

## 8. Distinguishing Behavior in Entities, Domain Services, and Application Services

Not every business action should become a method on an Entity. Placing behavior in the right location prevents the model from becoming scattered or overly centralized.

| Behavior Location | When Appropriate | Example |
| --- | --- | --- |
| **Entity / Aggregate** | Behavior mutating state or protecting invariants belonging to that object. | `order.confirm()`, `account.withdraw(amount)`. |
| **Value Object** | Calculation or validation behavior belonging to the value itself. | `money.add(other)`, `dateRange.overlaps(other)`. |
| **Domain Service** | Important domain rules that do not naturally belong to a specific Entity or Value Object. | `PricingPolicy.calculateQuote(customer, items)`. |
| **Application Service** | Orchestrating use cases, loading Aggregates, calling ports, and managing transactions. | `CancelOrderService.cancel(orderId, reason)`. |

For example, `order.cancel(reason)` can verify status and move the order to `CANCELLED`. Yet sending a refund request, releasing inventory in another Aggregate, and sending notifications can belong to an Application workflow or event handling. Do not cram all of them into one Entity method merely because they happen after cancellation.

## 9. Domain Events and Business Actions

A successful action can raise a Domain Event so other parts of the system know a business fact occurred. Event names usually use the past tense, while action methods use verbs expressing requests.

| Action | Potential Event Raised |
| --- | --- |
| `order.confirm()` | `OrderConfirmed` |
| `order.cancel(reason)` | `OrderCancelled` |
| `order.markShipped(shipmentId)` | `OrderShipped` |
| `account.withdraw(amount)` | `MoneyWithdrawn` |

An Entity can record domain events in an internal collection for the Application or persistence mechanism to retrieve after changes are saved. Entity methods should not send emails or call message brokers directly. Publishing events externally needs to be coordinated with transactions and appropriate infrastructure mechanisms.

For example, when `Order` is cancelled, it can record `OrderCancelled`. The Application saves the Aggregate and publishes the event via a Transactional Outbox; relevant consumers can process refunds or release inventory under separate contracts.

## 10. Are Setters Always Wrong?

No. Setters can be appropriate for DTOs, form models, simple data structures, or objects without significant lifecycle rules. Some data-mapping frameworks may also require setters or special constructors. Distinguish the purpose of each object kind.

| Object Type | Are Setters Appropriate? | Reason |
| --- | --- | --- |
| Request/Response DTO | Yes | Primarily transports data; business rules are handled elsewhere. |
| Form or binding model | Yes | Frameworks need to populate input data before passing to a use case. |
| Immutable Value Object | Usually no | Values should be established at creation and not change afterward. |
| Entity with lifecycle and invariants | Restrict public setters | Changes should go through business actions to protect rules. |
| Aggregate Root | Avoid exposing setters for internal state | The Root must control changes affecting the entire Aggregate. |
| Entity that is simple reference data | Worth considering | If there are no significant rules or lifecycle, a simple design may make sense. |

If using JPA or an ORM, field access, `protected` constructors, or separate mapping mechanisms can let the persistence framework reconstitute objects without opening public business setters. Some projects choose annotations directly on the Entity; that is a decision about framework coupling, and does not change the principle that the business API should control important transitions.

## 11. Testing Action-Oriented Methods

Tests should focus on permitted behaviors, rejected behaviors, and state after the action. Test names should use business language.

Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderTest {
    @Test
    void draftOrderCanBeConfirmedWhenItContainsALine() {
        Order order = Order.draft(
                new Order.OrderId("ORD-1"),
                new Order.Address("1 Main Street", "HCMC", "VN")
        );
        order.addLine(new Order.OrderLine(new Order.ProductId("SKU-1"), 2));

        order.confirm();

        assertEquals(Order.OrderStatus.CONFIRMED, order.status());
    }

    @Test
    void emptyOrderCannotBeConfirmed() {
        Order order = Order.draft(
                new Order.OrderId("ORD-2"),
                new Order.Address("1 Main Street", "HCMC", "VN")
        );

        assertThrows(IllegalStateException.class, order::confirm);
        assertEquals(Order.OrderStatus.DRAFT, order.status());
    }

    @Test
    void shippedOrderCannotBeCancelled() {
        Order order = Order.draft(
                new Order.OrderId("ORD-3"),
                new Order.Address("1 Main Street", "HCMC", "VN")
        );
        order.addLine(new Order.OrderLine(new Order.ProductId("SKU-1"), 1));
        order.confirm();
        order.markShipped(new Order.ShipmentId("SHP-1"));

        assertThrows(
                IllegalStateException.class,
                () -> order.cancel(new Order.CancellationReason("Customer request"))
        );
        assertEquals(Order.OrderStatus.SHIPPED, order.status());
    }
}
```

The tests use the nested types from the `Order` example. They verify both valid outcomes and that state remains unchanged when an action is rejected. In a real project, add scenarios for policies such as cancellation permissions, payment, partial shipment, and expected domain events.

### 11.1. Testing Invariants Instead of Merely Checking Setters

With a setter design, tests may only verify that a field is assigned a value. With an action-oriented design, tests should answer:

- In which state is the action permitted?
- Which conditions must be satisfied?
- When the action succeeds, how do state and related data change?
- When the action is rejected, does the object keep its state unchanged?
- Are any domain events recorded?

## 12. Common Mistakes

### 12.1. Renaming Setters Without Adding Rules

Renaming `setStatus()` to `confirm()` while still assigning state directly without checking conditions does not improve the model. Actions must actually protect rules.

### 12.2. Putting Every Behavior into One Entity

An Entity should not call payment gateways, send emails, query databases, or orchestrate multiple systems. Keep invariant-protecting behavior in the domain model and let Application/Infrastructure handle external coordination.

### 12.3. Creating Overly Generic Methods

Methods like `update(data)`, `change(values)`, or `process(command)` can hide many distinct actions. If a method branches heavily on flags or state, consider splitting it into explicit business actions.

### 12.4. Allowing Child Objects to Be Mutated Outside the Aggregate Root

Returning mutable collections or giving callers references to child Entities with public setters allows Aggregate invariants to be bypassed. Every change must go through the Root when rules belong to the Aggregate boundary.

### 12.5. Using Exceptions for Every Business Outcome

Exceptions fit when an action violates a precondition or invalid state by design. For expected business outcomes such as "insufficient stock" or "request declined", the team can use an explicit result type instead of treating every case as a technical failure. The choice depends on language, conventions, and how the Application needs to handle results.

### 12.6. Designing Actions That Are Too Small and Granular

Avoid creating a method for every assignment if they lack business meaning. `setStreet()`, `setCity()`, and `setCountry()` can leave an address partially updated. If the business views an address as a complete value, `changeDeliveryAddress(Address)` with a valid Value Object is a better fit.

### 12.7. Treating All Attributes as Immutable

Entities can change over their lifecycle. DDD does not require Entities to be immutable like Value Objects. What matters is that changes are meaningful, controlled, and preserve related invariants.

## 13. Process for Moving from Setters to Business Actions

When refactoring an existing Entity, you can follow these steps:

1. **List public setters:** find where important state and data are currently mutated.
2. **Find callers:** identify in which flows and for what purposes each setter is called.
3. **Group by intent:** distinguish confirmation, cancellation, approval, address changes, quantity adjustments, and other actions.
4. **Clarify rules:** ask domain experts about conditions, exceptions, execution permissions, and expected outcomes.
5. **Design clearly named methods:** use terms from the Ubiquitous Language and domain-typed parameters when needed.
6. **Place invariants in the right location:** put rules in the Entity, Aggregate Root, Value Object, or Domain Service depending on responsibility.
7. **Reduce direct mutation:** narrow setters, encapsulate collections, and avoid returning mutable references.
8. **Update callers and tests:** replace setter sequences with action calls, verifying both valid and invalid flows.
9. **Check persistence mapping:** ensure the ORM or mapper can still save and reconstitute objects without exposing arbitrary business-mutation APIs.

Do not mechanically convert every setter into a new method. Prioritize attributes that affect invariants, lifecycle, and business decisions; DTOs or simple data objects can keep direct updates where appropriate.

```mermaid
flowchart TD
    A[List setters and callers] --> B[Identify business intent]
    B --> C[Clarify conditions and exceptions]
    C --> D[Design action methods]
    D --> E[Place rules in the right Entity/Aggregate]
    E --> F[Encapsulate state and collections]
    F --> G[Update callers and tests]
    G --> H[Check persistence mapping]
```

## 14. Entity Method Design Checklist

- [ ] Method names express a specific business action or intent.
- [ ] Terminology is used consistently with the Bounded Context's Ubiquitous Language.
- [ ] Methods verify necessary state and preconditions.
- [ ] Related changes are executed together to preserve invariants.
- [ ] Callers cannot set state arbitrarily using public setters.
- [ ] Collections or child objects do not permit internal mutation outside the Aggregate Root.
- [ ] Parameters use Value Objects when a concept has its own meaning and rules.
- [ ] Behavior is placed in the right location: Entity, Value Object, Domain Service, or Application Service.
- [ ] External integrations and side effects are not stuffed into the Entity.
- [ ] Tests cover valid actions, rejected actions, and post-action state.
- [ ] Persistence can save and reconstitute the object without exposing arbitrary business APIs.
- [ ] Setters are still used intentionally for DTOs or suitable data objects.

## 15. Conclusion

Entities in DDD should expose an interface reflecting the actions permitted by the business. Methods such as `confirm()`, `cancel(reason)`, or `markShipped(shipmentId)` express intent clearly, check conditions, and keep state consistent. Public setters for every attribute often scatter rules and allow callers to produce invalid states.

Action-oriented design does not mean eliminating every setter or putting all logic inside Entities. Place each rule where it belongs, let the Aggregate Root protect invariants within its boundary, let the Application orchestrate use cases, and let Infrastructure handle technical details. When an Entity's interface uses business language and controls transitions, the model becomes easier to understand, easier to test, and safer against change.
