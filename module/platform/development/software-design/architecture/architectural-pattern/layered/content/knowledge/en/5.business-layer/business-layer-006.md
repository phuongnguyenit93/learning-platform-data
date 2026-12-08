# Handling State Transitions and Critical Business Decisions

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module (Learning to organize software using layered architecture), the business layer is responsible for protecting the rules that decide what is allowed to happen in the system. This lesson uses an order-processing workflow to explain how to model state, validate state-transition conditions, and make critical business decisions.

An order cannot transition arbitrarily from one state to another. An unpaid order cannot be shipped; a delivered order cannot revert to processing; a cancelled order should not continue to be paid. Those restrictions are business rules. They must be enforced consistently whether a request comes from a REST API, a background job, a payment webhook, or a message consumer.

## 1. What does state express?

State describes the current condition of a business object at a point in time. For an order, state tells the system whether the order is awaiting payment, paid, being prepared, shipped, or completed.

For example, an order workflow might use these states:

| State | Meaning |
|---|---|
| `PENDING_PAYMENT` | Order has been created and is awaiting payment |
| `PAID` | Payment has been confirmed |
| `PROCESSING` | Order is being prepared for shipment |
| `SHIPPED` | Order has been handed over to the carrier |
| `DELIVERED` | Order has been successfully delivered |
| `CANCELLATION_PENDING` | Cancellation request has been accepted for processing, awaiting compensating steps such as refund |
| `CANCELLED` | Order cancellation is complete |

Not every application needs all of these states. A simple store might only need `NEW`, `PAID`, `SHIPPED`, and `CANCELLED`. Choose states based on differences that matter to rules, actions, permissions, or subsequent workflows. If two states always share the exact same conditions and behaviors, they likely do not need to be separated.

State is not just a label for UI display. It governs what users are allowed to do, which services the system must invoke, and which data may be modified.

## 2. State transition is a business decision

A state transition is the action of moving an object from its current state to a new state when defined conditions are met.

For an order, valid transitions might include:

- `PENDING_PAYMENT → PAID`: payment gateway confirms receipt of the required amount.
- `PENDING_PAYMENT → CANCELLED`: order payment expires and is cancelled per policy.
- `PAID → PROCESSING`: system is ready to begin order preparation.
- `PROCESSING → SHIPPED`: parcel has been handed over to the carrier.
- `SHIPPED → DELIVERED`: delivery confirmation is received.
- `PAID → CANCELLATION_PENDING`: cancellation request is accepted and requires refund processing and resource release.
- `CANCELLATION_PENDING → CANCELLED`: required cancellation and compensation steps are complete.

The diagram below illustrates a workflow with a pending cancellation step:

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: valid payment
    PENDING_PAYMENT --> CANCELLED: expired / cancelled before payment
    PAID --> PROCESSING: start preparation
    PAID --> CANCELLATION_PENDING: cancellation request accepted
    PROCESSING --> SHIPPED: hand over for shipping
    PROCESSING --> CANCELLATION_PENDING: cancel before shipping
    CANCELLATION_PENDING --> CANCELLED: refund and resource release complete
    SHIPPED --> DELIVERED: delivered successfully
    DELIVERED --> [*]
    CANCELLED --> [*]
```

This diagram does not imply every order must follow this exact sequence. For instance, a digital product may have no shipping step; a service may have scheduled and completed states. What matters is that states and transitions reflect the actual workflow.

### Identifying state transition conditions

A transition typically needs to check multiple conditions, not just the current state:

- **Source state:** is the action permitted in the current state?
- **Related data:** does the payment have the right amount and currency?
- **Permissions:** is the actor authorized to confirm, cancel, or hand over?
- **Timing:** has the payment deadline expired? Has the order already been handed to the carrier?
- **Invariants:** after the transition, will the object remain in a valid state?
- **Coordination conditions:** have required resources such as inventory been reserved?

For example, receiving a webhook reporting a successful payment does not automatically mean any order can transition to `PAID`. The system must verify the webhook comes from a trusted source, references the right order, and matches the amount and currency; meanwhile, the order must be awaiting payment or the event must be recognized as an idempotent duplicate.

## 3. Protecting rules inside the business model

An error-prone approach is letting any caller assign state directly:

```java
order.setStatus(OrderStatus.DELIVERED);
```

This code does not state who is allowed to deliver, whether the order was shipped, or whether a tracking number exists. If controllers, batch jobs, and message consumers can all call the setter, each place may enforce different rules.

Instead, the business model should expose meaningful actions:

- `confirmPayment(...)`
- `beginFulfillment(...)`
- `markShipped(...)`
- `markDelivered(...)`
- `requestCancellation(...)`
- `confirmCancellation(...)`

Each action checks preconditions itself and preserves related invariants. The caller requests an action; the business object decides whether that action is valid.

### Java Order model example

The following snippet focuses on several core rules. Types `Money`, `PaymentConfirmation`, `Shipment`, and exceptions are illustrative application types.

```java
public enum OrderStatus {
    PENDING_PAYMENT,
    PAID,
    PROCESSING,
    SHIPPED,
    DELIVERED,
    CANCELLATION_PENDING,
    CANCELLED
}
```

```java
public final class Order {
    private final UUID id;
    private final Money total;
    private OrderStatus status;
    private String paymentReference;
    private String trackingNumber;

    public Order(UUID id, Money total) {
        this.id = Objects.requireNonNull(id);
        this.total = Objects.requireNonNull(total);
        this.status = OrderStatus.PENDING_PAYMENT;
    }

    public boolean confirmPayment(PaymentConfirmation payment) {
        Objects.requireNonNull(payment);

        // Repeated webhook for the same payment is an idempotent operation.
        if (paymentReference != null) {
            if (paymentReference.equals(payment.reference())
                    && total.equals(payment.amount())) {
                return false;
            }
            throw new BusinessRuleViolation(
                "Order has already recorded a different payment");
        }

        requireStatus(OrderStatus.PENDING_PAYMENT);

        if (!total.equals(payment.amount())) {
            throw new BusinessRuleViolation(
                "Payment amount does not match the order");
        }

        this.paymentReference = payment.reference();
        this.status = OrderStatus.PAID;
        return true;
    }

    public void beginFulfillment() {
        requireStatus(OrderStatus.PAID);
        this.status = OrderStatus.PROCESSING;
    }

    public void markShipped(Shipment shipment) {
        Objects.requireNonNull(shipment);
        requireStatus(OrderStatus.PROCESSING);

        if (shipment.trackingNumber() == null
                || shipment.trackingNumber().isBlank()) {
            throw new BusinessRuleViolation(
                "Tracking number is required before shipping");
        }

        this.trackingNumber = shipment.trackingNumber();
        this.status = OrderStatus.SHIPPED;
    }

    public void markDelivered() {
        requireStatus(OrderStatus.SHIPPED);
        this.status = OrderStatus.DELIVERED;
    }

    public void requestCancellation() {
        if (status == OrderStatus.PENDING_PAYMENT) {
            status = OrderStatus.CANCELLED;
            return;
        }

        if (status == OrderStatus.PAID
                || status == OrderStatus.PROCESSING) {
            status = OrderStatus.CANCELLATION_PENDING;
            return;
        }

        throw new BusinessRuleViolation(
            "Cannot request cancellation in current status");
    }

    public void confirmCancellation() {
        requireStatus(OrderStatus.CANCELLATION_PENDING);
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new BusinessRuleViolation(
                "Action invalid for status " + status);
        }
    }

    public UUID id() { return id; }
    public Money total() { return total; }
    public OrderStatus status() { return status; }
}
```

Several points to note:

1. The constructor creates the order in a valid initial state.
2. There is no public setter to arbitrarily change status.
3. Each method represents a business action and validates the source state.
4. Confirming payment also verifies the amount.
5. Shipping requires a tracking number.
6. Cancelling a paid or processing order enters a pending state so the application can coordinate refunds and resource release.
7. Duplicate webhooks with the same payment reference are handled idempotently in this example.

In a real system, `Money` must include both amount and currency; comparison must check both. Webhook authenticity must be verified in the adapter or security layer before constructing `PaymentConfirmation`. The `Order` model accepts an already-verified confirmation rather than calling the payment gateway or validating HTTP signatures itself.

## 4. Distinguishing business decisions from workflow orchestration

The business layer holds decisions such as:

- Can an order in its current state be cancelled?
- Does the received amount match the order total?
- Is a customer eligible for a discount tier?
- Can an order transition to shipped without a tracking number?
- Can a delivered order have its shipping address edited?

The application layer orchestrates the steps needed to carry out a decision or complete a use case:

- Load the order from the repository.
- Obtain verified payment data.
- Invoke business methods to validate and transition state.
- Persist changes within an appropriate transaction.
- Record events or send requests to external systems.
- Return a result to the calling adapter.

An example application service handling payment confirmation:

```java
@Service
@RequiredArgsConstructor
public class ConfirmOrderPaymentService {
    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;

    @Transactional
    public void handle(VerifiedPaymentSucceeded event) {
        var order = orderRepository.getById(event.orderId());

        boolean newlyConfirmed = order.confirmPayment(new PaymentConfirmation(
            event.reference(),
            event.amount()
        ));

        if (!newlyConfirmed) {
            return;
        }

        orderRepository.save(order);

        outboxRepository.append(new OrderPaid(
            order.id(),
            event.reference()
        ));
    }
}
```

In this example, the adapter has already verified the event source before constructing `VerifiedPaymentSucceeded`. Application loads the order, invokes business behavior, and saves the result. The outbox records the event in the same database transaction so another process can publish the event after commit. An outbox structure is a design choice; not every application needs to implement it.

The domain model should not send HTTP requests, access Spring Data repositories, or open transactions. The domain model focuses on business decisions; application is responsible for coordinating components and execution boundaries.

## 5. Simple rules, policies, and data-heavy decisions

Not every decision lives inside a single entity method. Placement depends on scope and required data.

**Rules belonging to a single object.** For example, an order must have at least one line; a delivered order cannot revert to processing. Putting behavior in `Order` lets the object protect its own state.

**Rules involving multiple objects.** For example, a customer may only redeem a promo code if they have not exceeded their usage limit and the campaign is still active. A domain service or policy can fit if the decision coordinates multiple objects and does not naturally belong exclusively to one entity.

**Decisions requiring external data.** For example, whether a product is still for sale may require querying a catalog; credit limits may require calling a credit system. Application loads data through abstractions and passes the needed information into the policy/domain model. Do not let an entity query the database itself to fetch missing data.

Example of a policy deciding whether an order can be cancelled:

```java
public final class CancellationPolicy {
    public boolean canRequestCancellation(
            Order order,
            FulfillmentSnapshot fulfillment) {

        if (order.status() == OrderStatus.PENDING_PAYMENT) {
            return true;
        }

        return (order.status() == OrderStatus.PAID
                    || order.status() == OrderStatus.PROCESSING)
            && !fulfillment.handedToCarrier();
    }
}
```

This policy illustrates a decision requiring both order state and fulfillment data. The application is responsible for loading `FulfillmentSnapshot`, calling the policy, and invoking `order.requestCancellation()` only when the policy approves. If carrier handover can occur concurrently with a cancellation request, the system must also protect this decision against race conditions during persistence; an in-memory check alone does not guarantee consistency.

There is no need to create a domain service or policy for every `if` statement. If a rule is short and clearly belongs to one object, placing it directly on that object is usually easier to understand.

## 6. Handling order cancellation and external side effects

Cancelling an order after payment is rarely just flipping one status column. The system may need to:

1. Confirm the order is still at a stage where cancellation can be requested.
2. Mark `CANCELLATION_PENDING` to stop fulfillment from proceeding.
3. Request a refund from the payment gateway.
4. Release reserved inventory.
5. Record outcomes and transition the order to `CANCELLED` once required steps complete.

These steps may span multiple systems and cannot be covered by a single ordinary database transaction. If the refund request fails temporarily, the order must stay in a pending state so it can be retried. If releasing inventory fails, the system must also record and retry it.

A multi-step workflow across services is often implemented using a saga or workflow. Each step has a forward action and possibly a compensating action. For example, if inventory reservation succeeds but payment fails, the system can release the reserved stock. Intermediate states and failure handling must be clearly defined; never assume external systems roll back alongside the database.

For simple operations within a single database, one transaction may suffice. Only when a workflow truly spans multiple independent resources is a distributed coordination mechanism needed.

## 7. Preventing arbitrary state updates and handling concurrency

Two requests can arrive almost simultaneously. For instance, a customer submits a cancellation request while a payment webhook arrives; or two workers receive the same shipping event. Both might read the same stale state and attempt to write two conflicting outcomes.

Common techniques:

- **Optimistic locking:** add a version column, such as JPA `@Version`. When two transactions edit the same record, the write based on the stale version fails and must reload, re-evaluate, or report a conflict.
- **Conditional update:** update conditionally based on current status—for example, changing from `PENDING_PAYMENT` to `PAID` only when the record is still in that status. Check the affected row count to detect whether another transaction already changed the state.
- **Pessimistic locking:** lock the record during the transaction when there is a clear reason to serialize operations. This reduces conflicts but increases lock hold times and contention risk.
- **Idempotency:** re-sending the same request or event does not produce unintended duplicate business effects. Stored event IDs, payment references, or idempotency keys can detect duplicates.

Example JPA entity with version:

```java
@Entity
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;
}
```

Optimistic locking detects concurrent updates at the storage layer. It does not automatically decide the business outcome upon conflict. Application must handle the version error: reload fresh state and re-evaluate the request, or return an appropriate conflict error. Avoid blindly retrying indefinitely on a decision that may no longer be valid.

Idempotency must also be designed around business semantics. A duplicate payment webhook with the same reference can be ignored; a new payment with a different reference for the same order may be a case to reject and investigate. Not every repeated call to an endpoint can be treated identically as a success.

## 8. Recording history and business events

In many systems, storing only the current state is not enough to explain what happened. An order may need a state-transition history containing:

- Prior and new states.
- Action or reason for transition.
- Timestamp when it occurred.
- User or system that performed it.
- Reference ID of the related event, such as payment reference or tracking number.

History aids customer support, auditing, and incident investigation. A state history table can be saved in the same transaction that updates the order.

A domain event represents something meaningful that has happened, such as `OrderPaid`, `OrderShipped`, or `OrderCancelled`. Events can notify other components, update reports, or trigger downstream workflows.

Distinguish an event that has occurred from a command requesting an action. `CancelOrder` is a command/request; `OrderCancelled` is an event that should only be emitted once the order is actually cancelled. If the refund is not finished and the state is only `CANCELLATION_PENDING`, do not emit `OrderCancelled` as though the workflow had completed.

Not every application needs event sourcing. Storing current state alongside a change history or outbox usually meets needs. Event sourcing is a separate architectural choice carrying costs in storage, event versioning, replay, and read models; it is not a prerequisite for handling state transitions properly.

## 9. Testing transitions and decisions

Testing should cover both allowed paths and rejected paths. A transition table helps define scope:

| Current State | Action | Expected Outcome |
|---|---|---|
| `PENDING_PAYMENT` | Confirm payment with exact amount | `PAID` |
| `PENDING_PAYMENT` | Confirm payment with wrong amount | Rejected, state unchanged |
| `PENDING_PAYMENT` | Expire or cancel before payment | `CANCELLED` |
| `PAID` | Begin fulfillment | `PROCESSING` |
| `PAID` | Request cancellation | `CANCELLATION_PENDING` |
| `PROCESSING` | Hand over with valid tracking number | `SHIPPED` |
| `SHIPPED` | Confirm successful delivery | `DELIVERED` |
| `DELIVERED` | Request cancellation | Rejected, state unchanged |
| `CANCELLATION_PENDING` | Confirm cancellation steps complete | `CANCELLED` |

Unit tests for the business model do not need to start Spring or a database:

```java
@Test
void cannotShipAnOrderBeforeItIsBeingProcessed() {
    var order = new Order(
        UUID.randomUUID(),
        Money.of("120.00", "VND")
    );

    assertThrows(
        BusinessRuleViolation.class,
        () -> order.markShipped(new Shipment("TRACK-001"))
    );

    assertEquals(OrderStatus.PENDING_PAYMENT, order.status());
}
```

Test suites to include:

- **Domain unit tests:** valid states, forbidden states, payment conditions, tracking numbers, invariants, and idempotent repeats.
- **Application tests:** loading right data, calling domain, saving state, writing outbox, and handling adapter failures.
- **Persistence integration tests:** state mapping, optimistic locking, transaction rollback, and conditional updates working against the database.
- **Workflow/integration tests:** duplicate webhooks, failed-then-retried refunds, two competing requests, and out-of-order events.

Concurrency tests must verify a consistent outcome when two operations attempt to modify the order simultaneously. Unit tests alone cannot prove the database prevents lost updates; integration tests matching the locking or conditional-update mechanism in use are required.

## 10. Common design mistakes

**Allowing setters to mutate state everywhere.** This scatters rules across controllers, services, batch jobs, and listeners. Turn valid actions into meaningful methods in the business model.

**Checking state only in the UI.** Hiding the cancel button on a delivered order does not protect the system; APIs, background jobs, or manual requests can still issue the command. Rules must be enforced server-side.

**Stuffing all decisions into one giant service.** The application service can turn into a container for every policy, calculation, and condition. Place rules near the object or policy they describe so application focuses on orchestration.

**Treating every state change as a simple database transaction.** Refunds, emails, shipping, and inventory updates may occur in other systems. Use intermediate states, retries, and compensating actions when workflows cannot commit atomically.

**Ignoring duplicate or out-of-order events.** Webhooks and message brokers frequently redeliver messages. Use idempotency, state checks, and records of processed events.

**Creating too many states.** Every new state increases transition paths and test cases. Split states only when there is a real difference in behavior, permissions, or workflow.

## 11. How to review a business decision

When adding an action like refunding, shipping, or cancelling an order, ask yourself:

1. Which states can the object be in, and which states are terminal?
2. From which states is the action allowed?
3. What data, permission, and timing conditions must be checked?
4. Which invariants must hold before and after the transition?
5. Does the rule belong to a single object or need a policy coordinating multiple inputs?
6. Which ports or services must Application call to complete the workflow?
7. What happens if an external step fails or is redelivered?
8. How are two concurrent updates to the same state detected?
9. What history or events must be stored to explain the decision?
10. Are valid transitions, forbidden transitions, duplicates, and concurrent contention all tested?

A good design ensures every business action has clear preconditions, state cannot be modified arbitrarily, and external side effects are coordinated intentionally. Thus, different adapters share one consistent rule set while the business layer retains its central role in deciding what the system is permitted to do.
