# Distinguishing Process Orchestration from Business Rule Decisions

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at helping learners organize software using layered architecture. In the **Application Layer** chapter, we focus on the boundary between two kinds of responsibilities that are frequently mixed together: orchestrating a workflow to complete a use case and deciding what is allowed under business rules.

## 1. Two Different Questions

When handling a request, separate two questions:

- **What steps does the process need to perform, and in what order?** This is a question of orchestration. The application layer is usually responsible for loading necessary data, invoking appropriate objects or services, opening transaction boundaries, saving results, and coordinating with external systems.
- **In the business, is this action valid and what must the outcome be?** This is a question of business rules. This decision belongs to the domain model or the business component that owns that rule.

For example, when a customer requests to cancel an order, the workflow might be to find the order, ask the order to process the cancellation itself, save the new status, and emit a notification for refund processing. Whether a delivered order can be cancelled, or whether the customer is still within the cancellation window, is a business decision.

The application layer answers the question of **which steps to perform and how to coordinate them**. The business domain answers the question of **what is right according to system policy**. This is a separation of responsibilities, not a requirement that every project have a fixed number of classes or package layout.

## 2. Responsibilities of the Application Layer

A use case or application service usually represents an action the system provides, such as `CancelOrder`, `PlaceOrder`, or `RegisterCustomer`. It orchestrates the steps so that action completes.

Common responsibilities include:

| Responsibility | Example |
|---|---|
| Receive use case data | Receive `CancelOrderCommand` containing order ID and cancellation reason |
| Load data through ports | Call `OrderRepository.findById(...)` |
| Orchestrate business calls | Call `order.cancel(...)` to ask the domain object to enforce rules |
| Manage transaction boundaries | Ensure status change and saving the order happen within an appropriate transaction |
| Coordinate external systems | Write an event to an outbox or ask a payment gateway for a refund per workflow |
| Return use case outcome | Return order ID, result, or error matching the application contract |

An application service should not become the place holding every rule just because it is the entry point of the processing flow. If the service checks statuses, deadlines, limits, and entitlements itself and directly mutates data, rules become hard to protect when another flow also needs to use them.

## 3. Responsibilities of the Business Domain

Business rules describe policies and invariants that the system must uphold, regardless of whether a request arrives via HTTP, a background job, a command-line interface, or another service. They typically include:

- Which statuses can transition to which statuses.
- Whether an order can be cancelled at the current time.
- Whether an order quantity is valid and whether it exceeds allowed limits.
- Whether a discount applies to this customer or product category.
- Whether a balance is sufficient to perform a transaction.

A rule should live where there is enough data and semantics to express it. If a rule pertains to one domain object, consider placing the behavior on that object itself. If a rule coordinates multiple objects or does not naturally belong to a single object, a domain service or a domain policy can be used. Not every rule necessarily has to live inside an entity.

A syntax check such as an order ID string not being blank typically belongs to the presentation layer or use case input validation. An invariant such as a delivered order not being allowed to transition to cancelled is a domain rule. The distinction rests on the meaning and scope of applicability of the rule, not merely on whether a statement contains an `if`.

## 4. Java Example: Orchestrating Order Cancellation

Suppose the system allows cancelling an order if the order has not yet been delivered and the request is sent before the cancellation deadline. This rule must be protected in the business domain so every call path complies with it.

### Domain Model Holding the Decision

```java
package com.example.orders.domain;

import java.time.Instant;

public class Order {
    private final OrderId id;
    private final Instant cancellationDeadline;
    private OrderStatus status;
    private CancelReason cancellationReason;

    public void cancel(CancelReason reason, Instant requestedAt) {
        if (!status.canBeCancelled()) {
            throw new OrderCannotBeCancelledException(status);
        }

        if (requestedAt.isAfter(cancellationDeadline)) {
            throw new CancellationWindowExpiredException(id);
        }

        status = OrderStatus.CANCELLED;
        cancellationReason = reason;
    }
}
```

`Order.cancel(...)` is where it is decided whether cancellation is valid and where state is updated when valid. The example omits constructors, getters, and some supporting types to focus on the responsibility boundary. Passing the timestamp into the method helps test rules at specific moments without depending on the system clock.

### Application Service Orchestrating the Workflow

```java
package com.example.orders.application;

import com.example.orders.domain.Order;
import com.example.orders.domain.OrderRepository;
import java.time.Clock;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CancelOrderService {
    private final OrderRepository orders;
    private final Clock clock;

    public CancelOrderService(OrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public void handle(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        order.cancel(command.reason(), clock.instant());
        orders.save(order);
    }
}
```

The service above knows to load the order, invoke the domain behavior, and save the result. It does not check status or the cancellation deadline itself. `Clock` is provided via constructor so it can be replaced with a fixed clock in tests; in the actual application, a bean using `Clock.systemUTC()` can be configured.

`OrderRepository` is a contract used by the application layer. Depending on the architecture, this contract may be owned by the domain or the application layer; a persistence adapter implements it in the infrastructure layer. The key point of the example is that the application service relies only on the needed contract and does not directly depend on JPA or SQL details.

### A Style That Easily Blurs Responsibilities

A less suitable implementation puts the cancellation decision inside the application service:

```java
// Illustrating an approach to avoid
if (!order.status().equals(OrderStatus.PENDING)
        || clock.instant().isAfter(order.cancellationDeadline())) {
    throw new CannotCancelOrderException();
}

order.setStatus(OrderStatus.CANCELLED);
orders.save(order);
```

This snippet makes the application service know policy details and how state changes. When a background job or an admin API also needs to cancel orders, the same rules may get copied. Later, when policy changes, the copies risk falling out of sync. Letting the domain object perform `cancel(...)` consolidates the decision and protects state in one place.

## 5. Not Every Conditional Branch Is a Domain Rule

Separating responsibilities does not mean the application layer cannot contain conditional statements. An application service still has to orchestrate based on step outcomes and the technical status of the workflow.

| Scenario | Appropriate Handling Location | Reason |
|---|---|---|
| Order not found by requested ID | Application layer | This is the result of the data loading step in the use case; application decides to return an appropriate error |
| Order already delivered so cannot be cancelled | Business domain | This is a policy on order status |
| Cancellation deadline has passed | Business domain | This is a validity condition of the cancel action |
| Payment gateway call fails transiently | Application layer or adapter per operational policy | Needs a decision to retry, record the error, or continue per technical workflow |
| Whether customer qualifies for a promotion | Business domain or domain policy | This is an entitlement policy that multiple use cases may use |
| Request missing required field or malformed | Presentation layer / input validation | Data has not met the communication contract |

A use case can inspect results returned from a port, choose the next step, or turn a technical error into an application outcome. That is still orchestration. However, if an `if` branch decides whether a customer qualifies for a discount, whether an order may be cancelled, or whether a transaction violates a limit, that is a business policy and belongs in the domain.

## 6. Rules Involving Multiple Objects

One entity does not always have enough information to decide. For instance, applying a discount rate may depend on membership tier, cart subtotal, and active promotions. The application layer can load the needed data through the respective ports and then call a `DiscountPolicy` in the domain to make the decision.

```java
// Sketch: policy encapsulates a multi-fact business decision.
public class DiscountPolicy {
    public Discount calculate(
            CustomerMembership membership,
            ShoppingCart cart,
            Promotion promotion) {
        // Check conditions and compute discount per policy.
    }
}
```

The application service can coordinate fetching `CustomerMembership`, `ShoppingCart`, and `Promotion`, then ask the policy to calculate the discount. Retrieving data is part of the workflow; concluding what discount is permitted is a business decision. If input data is incomplete, the policy needs a clear contract for errors or ineligible outcomes.

A domain service should not become a place that arbitrarily calls every repository and external API. Keep policies receiving the required domain concepts and let the application layer coordinate data gathering, unless a specific architecture has another clear reason.

## 7. From Use Case to External Systems

A real workflow may need to save order status and then request a refund. The application layer coordinates those steps, but transaction boundaries require attention: a database transaction cannot automatically guarantee that a network call to a payment gateway succeeds or fails atomically at the same time.

A common approach is to save the order change and an event such as `OrderCancelled` to an outbox in the same transaction. Another process reads the event and calls the payment gateway to refund; if the external service fails transiently, the process can retry according to operational policy. Whether the order is allowed to be cancelled is still decided by the domain. Application and infrastructure are responsible for coordinating event emission and reliable communication with external services.

This also shows that an application service does not necessarily execute every step synchronously within one method. It can initiate the workflow, save state, and emit an event so subsequent steps are processed asynchronously. The boundary between orchestration and business decisions remains intact.

## 8. Testing the Right Responsibilities

Clear separation of responsibilities helps tests focus on what needs to be verified:

- **Domain tests:** verify which statuses permit cancellation, on-time vs. expired timestamps, and the resulting state after successful cancellation. These tests do not need to start Spring or connect to a database.
- **Application layer tests:** use fake repositories to verify the use case loads the right order, invokes `cancel`, saves when valid, and returns an error when the order is not found. Tests can also verify external ports are called in order or events are recorded.
- **Infrastructure integration tests:** verify the repository adapter maps and stores data correctly; test the outbox or payment adapter at their respective integration boundaries.

If testing an application service requires creating lots of Spring, JPA, and HTTP objects just to verify call ordering, the service may depend on too many details. If testing the domain requires spinning up a database or mocking a dozen repositories, business rules may be misplaced or the model may lack clear boundaries.

## 9. How to Review an Application Service

When reviewing a use case, ask these in order:

1. Which steps is the service orchestrating, and which contract does each step belong to?
2. Are conditions in the service workflow conditions, or are they policies deciding whether an action is valid in the business?
3. Are rules protected if the same action is invoked from another API, background job, or interface?
4. If policy changes, must multiple use cases be edited, or just one domain behavior or policy?
5. Are transactions, events, and external service calls handled at appropriate boundaries?

A sign worth revisiting is an application service packed with conditional branches on statuses, limits, prices, entitlements, or deadlines while mutating domain fields directly. Another sign is entities holding only data while every rule is piled into one shared service. Still, do not apply this dogmatically: a small application or simple business workflow can use a lean procedural model. The goal is for each decision to have a clear owner and to avoid duplicating policies.

## 10. Key Takeaways

The application layer orchestrates use cases: receiving requests, loading data, invoking necessary behaviors, managing transactions, coordinating external systems, and returning results. The business domain owns decisions about validity, policies, and invariants of business operations. An application service may contain conditional branches to control workflow, but it should not make business decisions itself that other flows must also obey. Place rules where sufficient semantics exist to protect them, then test domain decisions and use case orchestration separately.
