# Entity Lifecycle, State, and Valid Behavior

In Domain-Driven Design (DDD), an **Entity** is a business object with its own identity that is continuously tracked over time. An entity's attributes may change, yet its identity remains the same. An order can transition from draft to confirmed, then to shipped or cancelled; it is still the same order.

Therefore, an entity is not merely a data structure with an identifier and getters/setters. It has a lifecycle, state, and behaviors permitted in each circumstance. The domain model needs to express clearly when the object is created, how it can transition states, which conditions must hold before an action occurs, and when its lifecycle ends.

Managing the entity lifecycle well helps protect business rules in the right place, prevent invalid states, and make the domain model speak the language domain experts use. This is an important part of tactical design, connecting Entity with Value Object, Aggregate, Repository, and Domain Event.

## 1. What Is an Entity and Why Does It Need Identity?

An entity is recognized by identity rather than merely by its current set of values. Two entities can have the same name, address, or status and still be two different objects. Conversely, one entity can change many attributes and still remain itself.

For example, two customers may share the name "Nguyễn An" and the same address, yet be two separate customer profiles. If a customer changes their address or phone number, the system still needs to recognize them as the same prior customer profile.

### Identity and Attributes

| Aspect | Entity | Value Object |
|---|---|---|
| Means of identification | Stable identity within the model scope | Value determined by its attributes |
| Equality comparison | Usually based on identity | Based on all relevant values |
| Mutability | Attributes may change over the lifecycle | Usually immutable; changes are represented by a new value |
| Lifecycle | Can be created, transition states, and end | Usually has no independent lifecycle |
| Examples | `Customer`, `Order`, `Shipment` | `Money`, `Address`, `DateRange` |

Do not turn every object into an entity just because you can assign it an ID. A shipping address can usually be a Value Object if its meaning lies in the address components. An order is an entity because the business needs to track that exact order across many events and changes.

### Identity Has Scope

Identity needs to be understood within the scope of a bounded context. The same customer might have a code in Customer Management, an account code in Billing, and a recipient code in Shipping. These codes can be mapped to one another, yet you should not assume every context must share one ID type or the same customer model.

Within a context, identity is usually represented by a dedicated type such as `OrderId` or `CustomerId` instead of using `String` or `Long` everywhere. Dedicated types help prevent passing the wrong ID and clarify the domain language.

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }
}
```

IDs can be generated on the application side, in a domain factory, or by the database depending on requirements. What matters is that identity must be stable and not depend on mutable attributes such as name, email, or status.

## 2. The Entity Lifecycle

A lifecycle describes the stages an entity goes through from creation until it is no longer active in the business. Each entity type has its own lifecycle. Avoid imposing the same state sequence on every entity solely for technical uniformity.

A lifecycle typically includes these milestones:

1. **Creation:** the entity is instantiated when a new business object arises.
2. **Active:** the entity exists and can perform behaviors suitable for its current state.
3. **State transitions:** an action or event changes the state and may update related data.
4. **Business termination:** the entity reaches an inactive state, such as a closed order or terminated contract.
5. **Historical retention:** information may continue to be kept for auditing, lookup, or legal obligations.

Ending the business lifecycle does not necessarily mean deleting the record from the database. A delivered order may still need to be looked up, refunded, or audited. The business lifecycle and the storage lifecycle are two related but distinct concepts.

### Order Lifecycle Example

An online order might go through the following states:

| Status | Meaning | Potentially Valid Behaviors |
|---|---|---|
| `DRAFT` | Order is being created and edited | Add, remove, or modify line items; submit for confirmation |
| `PENDING_CONFIRMATION` | Confirmation requested and awaiting required conditions | Continue confirmation processing; cancel per policy |
| `CONFIRMED` | Order has been accepted by the business | Begin fulfillment; request cancellation if policy permits |
| `FULFILLING` | Order is being prepared or fulfilled | Update progress; handle exceptions |
| `PARTIALLY_FULFILLED` | Part of the items have been fulfilled | Continue remaining part; close unfulfillable portion per policy |
| `FULFILLED` | Order fulfillment obligation is complete | Look up; handle post-sales or refunds under separate rules |
| `CANCELLED` | Order has been cancelled | Look up; process refund or release resources if still needed |

This is an illustrative model. A business may have different states, or separate payment, delivery, and order statuses into distinct lifecycles. What must be clarified is which state belongs to which entity and who has the right to change it.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_CONFIRMATION: submit
    PENDING_CONFIRMATION --> CONFIRMED: confirm
    PENDING_CONFIRMATION --> CANCELLED: reject or cancel
    CONFIRMED --> FULFILLING: start fulfillment
    CONFIRMED --> CANCELLED: cancel if allowed
    FULFILLING --> PARTIALLY_FULFILLED: partial dispatch
    FULFILLING --> FULFILLED: complete dispatch
    PARTIALLY_FULFILLED --> FULFILLED: complete remaining items
    PARTIALLY_FULFILLED --> CANCELLED: cancel remaining items if allowed
    FULFILLED --> [*]
    CANCELLED --> [*]
```

The diagram only shows a subset of key state transitions. Actions such as refunds, returns, or complaints may belong to other entities or bounded contexts, rather than endlessly expanding `Order` statuses.

## 3. State Must Reflect Business Reality

State is a way to summarize the entity's current situation. A useful state needs clear meaning to the business and helps determine which behaviors are allowed.

Do not create a state merely because a technical step ran. For example, `PAYMENT_API_CALLED` may be an operational state of an integration process, yet it is not necessarily a business state of the order. If customers care about whether payment has been approved, the model should express that meaning, such as `PAYMENT_AUTHORIZED`, within the context that owns payments.

### Order State vs. Related Aspect States

An order may simultaneously have:

- Order status: confirmed, fulfilling, completed.
- Payment status: unpaid, authorized, captured, refunded.
- Shipping status: not handed over, in transit, delivered, delivery failed.

Combining all of them into a single enum causes the number of state combinations to grow rapidly and become hard to control. For example, `CONFIRMED_AND_PAID_AND_SHIPPED`, `CONFIRMED_AND_PAID_AND_NOT_SHIPPED`, or `CONFIRMED_AND_UNPAID_AND_NOT_SHIPPED` is not a scalable modeling approach.

Determine which entity or context owns each state. `Order` can reference payment results or handle domain events from the Payment context to update necessary information. It should not manage the entire payment lifecycle itself if that is the responsibility of another bounded context.

### Current State and State Transition History

A `status` field tells us the current situation, yet does not explain how the entity got there. For businesses needing auditing or investigation, state transition history can be recorded, including:

- Previous and next state.
- Action or event that caused the transition.
- Timestamp of occurrence.
- Actor or request source.
- Reason or relevant business data.
- Correlation ID for tracing across systems.

Not every entity needs to store its full history in the same table. You can use an audit log, a domain event store, or a dedicated history table depending on requirements. Wherever it is stored, history must have clear meaning and provenance.

## 4. Valid Behavior and Entity Invariants

An entity should provide behaviors expressing what the business allows. Instead of letting external code arbitrarily mutate every field, define meaningful methods such as `confirm()`, `cancel()`, or `changeDeliveryAddress()`.

### Behavior Must Be Conditional

Whether a behavior is valid depends on the current state and other business conditions. Examples:

| Behavior | Example Conditions | Outcome |
|---|---|---|
| `addLine()` | Order is in `DRAFT` state; quantity is positive | Add line item |
| `submit()` | Order has at least one valid line | Transition to pending confirmation |
| `confirm()` | Order is pending confirmation; confirmation conditions are met | Transition to `CONFIRMED` |
| `cancel()` | Order has not reached a non-cancellable state; policy allows it | Transition to `CANCELLED` and trigger related handling |
| `markFulfilled()` | Fulfilled quantity satisfies remaining obligation | Transition to `FULFILLED` |

The conditions in the table are examples only. Domain experts need to confirm actual policies, such as the cutoff time for customer cancellation or how partially shipped orders are handled.

### Protecting Invariants

An **invariant** is a condition that must always hold true within the model or aggregate boundary. Examples:

- An order must have at least one valid line before confirmation.
- The quantity of a line item must be greater than zero.
- A cancelled order cannot continue transitioning to fulfilling.
- The total shipped quantity does not exceed the authorized shippable quantity.
- A terminated contract cannot be renewed via an action meant only for active contracts.

Invariants need to be checked where they can be enforced for all call paths. If a rule lives only in the web UI, a message consumer or batch job can bypass it. If a rule belongs to an aggregate's scope, the aggregate root is the proper place to enforce it.

### Designing Methods Around Business Intent

Methods should describe business intent, not merely expose field mutation operations. Compare:

```java
// Approach that easily exposes internal state
order.setStatus(OrderStatus.CONFIRMED);
```

with:

```java
// Approach that expresses business intent
order.confirm(confirmationPolicy);
```

The `confirm()` method can check the current state, business conditions, update the confirmation timestamp, and record a domain event. Calling code does not need to know the internal order of field updates.

## 5. Modeling State Transitions

A state transition is an action that changes an entity's state from its current value to a new value. Source state, action, conditions, and target state must be clearly defined.

### State Transition Table

A state transition table helps spot missed cases:

| Current State | Action | Condition | Next State |
|---|---|---|---|
| `DRAFT` | `submit` | Has valid line items | `PENDING_CONFIRMATION` |
| `DRAFT` | `cancel` | Order has not been submitted | `CANCELLED` |
| `PENDING_CONFIRMATION` | `confirm` | Meets business conditions | `CONFIRMED` |
| `PENDING_CONFIRMATION` | `reject` | Has valid rejection reason | `CANCELLED` or separate rejected state |
| `CONFIRMED` | `startFulfillment` | Order can be fulfilled | `FULFILLING` |
| `CONFIRMED` | `cancel` | Policy permits and fulfillment has not started | `CANCELLED` |
| `FULFILLING` | `complete` | Full quantity has been fulfilled | `FULFILLED` |
| `FULFILLING` | `partialComplete` | Partial quantity has been fulfilled | `PARTIALLY_FULFILLED` |

No transition row means the action is not allowed in that state, unless the business specifies another behavior. Avoid automatically allowing every state to transition to every other state, as that creates many meaningless paths.

### Rejecting Invalid State Transitions

When an action is invalid, the domain model should reject it explicitly. Depending on the design, it can return a domain error, a typed failure result, or throw a business exception. The choice needs to be consistent and help the application layer translate the result into an appropriate response.

Do not silently ignore an action if the caller needs to know the request was not carried out. For example, calling `cancel()` on an already delivered order needs a clear outcome so the application does not display that the order was cancelled.

### One Behavior Can Produce Multiple Changes

A business behavior may modify multiple attributes while still constituting a single meaningful transition. For example, `confirm()` might set the status, record `confirmedAt`, store the confirmer, and create `OrderConfirmed`. These changes must be applied consistently so the entity never ends up in a half-completed state.

## 6. Java Example: An Entity Protecting Its Own Lifecycle

The following example illustrates an `Order` with identity, state, and controlled behaviors. This is condensed code to explain design; a real project needs appropriate domain types, policies, and error handling.

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status;
    private Instant confirmedAt;

    private Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
        this.status = OrderStatus.DRAFT;
    }

    public static Order draft(OrderId id) {
        return new Order(id);
    }

    public void addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT);
        lines.add(Objects.requireNonNull(line));
    }

    public void submit() {
        requireStatus(OrderStatus.DRAFT);
        if (lines.isEmpty()) {
            throw new InvalidOrderException("Order must contain at least one line");
        }
        status = OrderStatus.PENDING_CONFIRMATION;
    }

    public OrderConfirmed confirm(Instant now) {
        requireStatus(OrderStatus.PENDING_CONFIRMATION);
        this.status = OrderStatus.CONFIRMED;
        this.confirmedAt = Objects.requireNonNull(now);
        return new OrderConfirmed(id, confirmedAt);
    }

    public void cancel(CancellationReason reason) {
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.PENDING_CONFIRMATION
                && status != OrderStatus.CONFIRMED) {
            throw new InvalidOrderTransitionException(status, OrderStatus.CANCELLED);
        }
        Objects.requireNonNull(reason);
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new InvalidOrderStateException(status, expected);
        }
    }

    public OrderId id() { return id; }
    public OrderStatus status() { return status; }
    public List<OrderLine> lines() { return List.copyOf(lines); }
}
```

Here, the constructor is restricted so the entity is only created via the `draft()` factory. The `submit()`, `confirm()`, and `cancel()` methods verify state transition conditions themselves. The line item list is returned as an unmodifiable copy, preventing external code from breaking invariants.

`confirm()` returns a domain event in the example to illustrate the event being created at the moment the business action occurs. Another design might store events in the aggregate's domain events list for the application layer to collect after processing.

### Separating State into an Explicit Type

```java
public enum OrderStatus {
    DRAFT,
    PENDING_CONFIRMATION,
    CONFIRMED,
    FULFILLING,
    PARTIALLY_FULFILLED,
    FULFILLED,
    CANCELLED
}
```

An enum works well when the set of states is relatively stable and finite. For workflows with many configurable steps or business-extensible states, a state object model or separate policy may be needed. Do not apply the State pattern merely because an entity has a few enum values; choose the simplest structure that still protects the rules.

## 7. Factories, Entity Reconstitution, and Data Changes

### Creating a New Entity

A new entity should be created in a valid initial state. A factory or constructor can validate required data, generate identity, and initialize default attributes.

For example, `Order.draft()` creates a draft order. You should not allow creating a new order directly in the `FULFILLED` state if no corresponding business scenario exists.

### Reconstituting an Entity from Persistence

Reconstitution is the process of reconstructing an entity from persisted data. This is not the same as creating a new one: a reconstituted entity needs to preserve its identity, state, and valid historical attributes.

A repository or mapper can use a specialized constructor/factory for reconstitution. This mechanism must avoid re-running side effects meant only for creation, such as raising `OrderCreated` again or sending notifications to the customer every time the entity is loaded from the database.

### Disallow Arbitrary Setters

An entity with public setters for every attribute easily turns into an anemic data model. Application code can execute invalid combinations of changes:

```java
order.setStatus(OrderStatus.FULFILLED);
order.setConfirmedAt(null);
order.setTotal(Money.zero());
```

These calls can make the state inconsistent. Instead, provide conditional business behaviors and only allow changing attributes that the entity owns.

## 8. Entities, Aggregates, and Consistency Boundaries

An entity can reside inside an aggregate and not be accessed directly from outside. The aggregate root is the root entity responsible for protecting invariants within the aggregate boundary.

For example, `Order` is the aggregate root and `OrderLine` is a child entity or internal object. If every line item change must follow order rules, external callers should invoke `order.addLine()` or `order.removeLine()` instead of loading and editing `OrderLine` independently.

```text
Order (Aggregate Root)
  - OrderId
  - Status
  - ConfirmedAt
  - OrderLine 1
  - OrderLine 2
  - OrderLine 3
```

The aggregate root decides which behaviors are allowed and when state can change. This ensures invariants requiring simultaneous consistency are checked at a clear boundary.

Avoid putting every related entity into the same aggregate. For example, `Order` and `Payment` may have separate lifecycles and be managed by two bounded contexts. When payment succeeds, the Payment context publishes an event; the Order context processes the event to update the appropriate state. Consistency between the two contexts can be eventual consistency rather than a shared transaction.

## 9. Domain Events and Lifecycle History

When a behavior changes state in a business-meaningful way, the entity or aggregate can produce a Domain Event. Events describe what happened, usually using the past tense, such as `OrderSubmitted`, `OrderConfirmed`, or `OrderCancelled`.

Domain Events are useful for:

- Notifying other components that a business fact has occurred.
- Triggering subsequent workflows without having the entity directly call external services.
- Recording important milestones in the lifecycle.
- Asynchronously synchronizing information across bounded contexts.
- Supporting auditing and traceability when stored with appropriate metadata.

Not every field change needs a Domain Event. An event should represent a fact meaningful to the business, not a technical notification like `OrderStatusColumnUpdated`.

### Events and Current State Do Not Replace Each Other

Current state tells us where the entity is; an event tells us what happened. `Order.status = CONFIRMED` does not tell us who confirmed it, when it was confirmed, or which conditions were satisfied. `OrderConfirmed` can carry the timestamp, order ID, and necessary business details.

If the system needs full history to rebuild state, Event Sourcing can be considered. However, using Domain Events does not mean you must use Event Sourcing. Most systems can persist current state in a database and store events/outbox for integration or auditing.

## 10. Concurrency Control and State Changes

Two requests may affect an entity at the same time. Without a control mechanism, both may read the same stale state and overwrite each other.

For example, a cancel request and a start-fulfillment request arrive almost simultaneously. Both read the `CONFIRMED` state. Without concurrency control, the system might both mark the order as cancelled and create a fulfillment request.

### Optimistic Locking

Optimistic locking uses a version or timestamp to detect that data has changed since it was read. On save, the repository only updates if the version still matches the one read by the transaction. If the version differs, the operation must be retried or return a conflict for the application to handle.

```java
@Entity
public class OrderRecord {
    @Id
    private UUID id;

    @Version
    private long version;

    private String status;
}
```

The `@Version` annotation is a persistence detail belonging to Infrastructure. The domain model does not need to depend on that annotation; the repository adapter maps the version and translates storage conflicts into appropriate errors at the application layer.

### Pessimistic Locking

Pessimistic locking locks a record or resource for a period to prevent other transactions from modifying it concurrently. This can fit high-contention business scenarios, yet increases lock-wait and deadlock risks. Only use it after understanding load characteristics and consistency requirements.

### Re-Verifying Rules at Commit Time

Checking state in memory is not enough if data can change concurrently. Combine invariant protection in the domain model with transaction/locking mechanisms in persistence. The two parts solve two different problems: the domain model defines valid transitions, while infrastructure ensures data is not overwritten by competing operations.

## 11. Deletion, Deactivation, and Historical Retention

Not every entity ends with a physical deletion. In many businesses, it is necessary to distinguish:

- **Hard delete:** the record is removed from the data store.
- **Soft delete:** the entity is marked inactive, yet the data is retained.
- **Deactivate/retire:** the entity is no longer used for new transactions, yet its history remains meaningful.
- **Close/terminate:** the business lifecycle ends according to rules, yet the entity can still be queried.

For example, a deactivated customer account may not be allowed to log in or place new orders, yet past orders must still be able to reference that customer. If the customer were hard-deleted, the system could lose information needed for invoices, warranties, or audits.

Decisions to retain or delete data must comply with business, legal, and security policies. Do not use a single `deleted = true` field to represent every meaning such as cancelling a contract, locking an account, or discontinuing a product.

## 12. Testing Entity Lifecycle and Behavior

Entity tests should focus on meaningful behaviors and state transitions. There is no need to test trivial getters/setters if they contain no logic.

For each behavior, test:

1. Valid initial state.
2. Behavior permitted in that state.
3. State and data after the behavior succeeds.
4. Domain Event produced, if any.
5. Disallowed behavior being rejected.
6. Invariants still holding across multiple consecutive actions.

Example test table for `Order`:

| Scenario | Expectation |
|---|---|
| Create new order | Status is `DRAFT`, identity is assigned |
| Submit order with no line items | Rejected, status remains `DRAFT` |
| Submit order with valid line items | Transitions to `PENDING_CONFIRMATION` |
| Confirm pending order | Transitions to `CONFIRMED`, records timestamp and creates event |
| Confirm already confirmed order | Rejected or returns idempotent result per chosen policy |
| Add line item after confirmation | Rejected |
| Cancel fulfilled order | Rejected if policy disallows |
| Reconstitute entity from database | Preserves identity, state, and history; does not re-emit creation event |

A unit test example:

```java
class OrderTest {
    @Test
    void cannotSubmitAnOrderWithoutLines() {
        Order order = Order.draft(new OrderId(UUID.randomUUID()));

        assertThrows(
                InvalidOrderException.class,
                order::submit
        );
        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void confirmationChangesStateAndRecordsTime() {
        Order order = Order.draft(new OrderId(UUID.randomUUID()));
        order.addLine(sampleLine());
        order.submit();

        Instant now = Instant.parse("2026-01-10T10:00:00Z");
        OrderConfirmed event = order.confirm(now);

        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertEquals(now, event.occurredAt());
    }
}
```

Exception and method names in the example must align with the actual implementation. The test suite should cover both valid paths and forbidden transitions, especially around terminal states or actions with financial impact.

## 13. Common Mistakes

- **Using mutable attributes as identity:** name, email, or phone number can change and do not guarantee uniqueness. Use a stable identity.
- **Treating entities merely as data holders:** entities with only getters/setters scatter rules across services or controllers. Express business behavior on the appropriate entity or aggregate.
- **Exposing public state setters:** any code can push the entity into an invalid state. Provide conditional state transition methods.
- **Allowing every state to transition to every other state:** creates nonsensical paths and hard-to-test logic. Build a state transition table according to business rules.
- **Combining all related states into a single enum:** causes a combinatorial explosion and mixes ownership across contexts. Separate lifecycles belonging to different entities or contexts.
- **Confusing technical state with business state:** API call status or background job status is not necessarily a domain concept. Use terms reflecting what domain experts care about.
- **Emitting events merely when loading an entity:** reconstitution can accidentally trigger side effects. Only raise events when a business fact actually occurs.
- **Not controlling concurrent updates:** two competing requests can overwrite each other and break invariants. Combine transactions with appropriate optimistic or pessimistic locking.
- **Hard-deleting entities too early:** can break historical links or audit obligations. Distinguish deletion, deactivation, and ending a business lifecycle.
- **Putting all behavior into domain services:** entities lose the ability to protect their own state. Place behavior where the data and rules naturally belong.

## 14. Entity Lifecycle Design Checklist

When modeling an entity, confirm:

- Does the entity have a stable identity and clear scope within the bounded context?
- Is the reason the object needs identity clear, or is it actually a Value Object?
- Do states reflect business meaning and have clear definitions?
- Are the initial state and lifecycle termination conditions defined?
- Are valid behaviors in each state described?
- Is it clear which invariants must be protected at the entity or aggregate root?
- Do behaviors explicitly reject invalid state transitions?
- Are states belonging to other contexts merged into this entity?
- Do Domain Events reflect business facts that have occurred?
- Do factories and repositories distinguish new creation from entity reconstitution?
- Does the persistence mechanism handle concurrent updates?
- Are deletion, deactivation, and historical retention policies appropriate?
- Do unit tests cover valid behaviors, invalid behaviors, and key invariants?

An entity is meaningful when it maintains identity over time and controls the changes that belong to it. When lifecycle, state, behavior, and invariants are clearly modeled, the domain model becomes a reliable place to express business rules. That allows use cases and technical components to collaborate with the entity without arbitrarily mutating internal state or duplicating the same logic in many places.
