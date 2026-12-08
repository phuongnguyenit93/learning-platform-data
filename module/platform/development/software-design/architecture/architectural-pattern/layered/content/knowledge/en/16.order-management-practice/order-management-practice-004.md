# Adding State Transition Rules and Business Error Handling

In an order system, changing a `status` field looks simple, yet every state transition carries business meaning. A delivered order cannot revert to awaiting payment; a cancelled order should not be shipped; a duplicate payment request must not record money twice. If these rules sit only in controllers or are scattered across multiple services, different call paths can produce invalid states.

When adding state transition rules and business error handling, three things must be clarified: **which states exist, which transitions are allowed, and how the system should respond when an operation is invalid**. In a layered architecture, the domain model protects invariants and state transitions; the application service orchestrates use cases and transactions; presentation maps errors into appropriate responses; and the infrastructure layer handles technical errors from databases or external systems.

## 1. Model the order lifecycle

Before writing `if` or `switch`, describe the order lifecycle with meaningful states. Example of a basic sales workflow:

| Current status | Event/command | Next status | Key condition |
|---|---|---|---|
| `DRAFT` | Submit order (`submit`) | `PENDING_PAYMENT` | Order has at least one line and valid shipping details |
| `PENDING_PAYMENT` | Payment succeeded | `CONFIRMED` | Valid payment result matching the right order and amount |
| `PENDING_PAYMENT` | Payment declined | `PAYMENT_FAILED` | Result from payment gateway confirms failure |
| `PAYMENT_FAILED` | Retry payment | `PENDING_PAYMENT` | Order is still valid and has not exceeded retry limits |
| `DRAFT`, `PENDING_PAYMENT`, `PAYMENT_FAILED` | Cancel order | `CANCELLED` | Order has not started delivery processing |
| `CONFIRMED` | Start preparation | `PREPARING` | Warehouse confirms it can fulfill the order |
| `PREPARING` | Hand over for shipping | `SHIPPED` | Valid handover/tracking information exists |
| `SHIPPED` | Confirm completion | `COMPLETED` | Delivery proof exists per policy |

The statuses and conditions in the table are examples. A system may also have `ON_HOLD`, `PARTIALLY_FULFILLED`, `RETURN_REQUESTED`, or other states. Choose states based on the actual workflow and avoid adding states merely to represent a temporary technical detail.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submit
    DRAFT --> CANCELLED: cancel
    PENDING_PAYMENT --> CONFIRMED: paymentSucceeded
    PENDING_PAYMENT --> PAYMENT_FAILED: paymentDeclined
    PENDING_PAYMENT --> CANCELLED: cancel
    PAYMENT_FAILED --> PENDING_PAYMENT: retryPayment
    PAYMENT_FAILED --> CANCELLED: cancel
    CONFIRMED --> PREPARING: startPreparation
    PREPARING --> SHIPPED: dispatch
    SHIPPED --> COMPLETED: confirmDelivery
    COMPLETED --> [*]
    CANCELLED --> [*]
```

The diagram shows the supported transition paths. There is no arrow from `COMPLETED` back to `PREPARING`, nor from `CANCELLED` to `CONFIRMED`. If the business needs to adjust a completed order, model a separate adjustment/return workflow rather than silently reverting the order to an older state.

## 2. Distinguish order status from payment status

Do not force every aspect of the workflow into a single `OrderStatus` enum. The order lifecycle and payment lifecycle are related, but not identical. For example, an order may already be cancelled while the payment is awaiting refund; later the refund succeeds or fails.

They can be modeled separately:

| Order status | Payment status | Meaning |
|---|---|---|
| `PENDING_PAYMENT` | `PENDING` | Order is awaiting payment |
| `CONFIRMED` | `CAPTURED` | Payment has been captured; order can proceed |
| `CANCELLED` | `NOT_PAID` | Order was cancelled before collecting payment |
| `CANCELLED` | `REFUND_PENDING` | Order is cancelled; refund workflow is in progress |
| `CANCELLED` | `REFUNDED` | Order is cancelled and money has been refunded |

Separating the two state machines avoids creating bloated enums such as `CANCELLED_BUT_REFUND_PENDING`, `CANCELLED_AND_REFUNDED`, or `PAID_AND_PREPARING`. However, the states still need to be coordinated with explicit rules: only eligible orders can be confirmed; preparation must not start before payment meets policy; a refund must never be executed twice.

## 3. Protect state transitions in the domain model

State is part of the business model. Controllers or application services should not assign `order.status = SHIPPED` directly after receiving a request. Provide methods expressing meaningful actions so the aggregate checks its own current state and transition conditions.

```java
public enum OrderStatus {
    DRAFT,
    PENDING_PAYMENT,
    CONFIRMED,
    PAYMENT_FAILED,
    PREPARING,
    SHIPPED,
    COMPLETED,
    CANCELLED
}
```

```java
public class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<OrderLine> lines;

    public void submit() {
        requireStatus(OrderStatus.DRAFT, "ORDER_CANNOT_BE_SUBMITTED");
        if (lines.isEmpty()) {
            throw new BusinessRuleViolation(
                    "ORDER_EMPTY", "Order must have at least one product");
        }
        status = OrderStatus.PENDING_PAYMENT;
    }

    public void paymentSucceeded() {
        requireStatus(OrderStatus.PENDING_PAYMENT,
                "PAYMENT_RESULT_NOT_EXPECTED");
        status = OrderStatus.CONFIRMED;
    }

    public void paymentDeclined() {
        requireStatus(OrderStatus.PENDING_PAYMENT,
                "PAYMENT_RESULT_NOT_EXPECTED");
        status = OrderStatus.PAYMENT_FAILED;
    }

    public void retryPayment() {
        requireStatus(OrderStatus.PAYMENT_FAILED,
                "ORDER_NOT_ELIGIBLE_FOR_PAYMENT_RETRY");
        status = OrderStatus.PENDING_PAYMENT;
    }

    public void startPreparation() {
        requireStatus(OrderStatus.CONFIRMED,
                "ORDER_NOT_READY_FOR_PREPARATION");
        status = OrderStatus.PREPARING;
    }

    public void dispatch() {
        requireStatus(OrderStatus.PREPARING,
                "ORDER_NOT_READY_FOR_DISPATCH");
        status = OrderStatus.SHIPPED;
    }

    public void complete() {
        requireStatus(OrderStatus.SHIPPED,
                "ORDER_NOT_SHIPPED");
        status = OrderStatus.COMPLETED;
    }

    public void cancel() {
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.PENDING_PAYMENT
                && status != OrderStatus.PAYMENT_FAILED) {
            throw new BusinessRuleViolation(
                    "ORDER_CANNOT_BE_CANCELLED",
                    "Order is no longer in a stage eligible for direct cancellation");
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected, String code) {
        if (status != expected) {
            throw new BusinessRuleViolation(
                    code, "Operation is invalid for current status: " + status);
        }
    }
}
```

This is illustrative code; constructors, getters, persistence mapping, and ID types are omitted. The key point is that only business methods change state. Every caller — whether a REST controller, message handler, or background task — must pass through the same aggregate rules.

Using a state machine framework is not mandatory. For workflows with a moderate number of states, an enum and explicit transition methods are usually clear enough. When workflows involve many branches, events, deadlines, and compensating actions, consider a transition table, dedicated policy, or state machine library. Tools do not replace defining the rules properly.

## 4. Separate transition conditions from protocol details

A controller should only validate that the request is structurally valid, authenticate the caller, and pass a command to the use case. It should not check `status == PENDING_PAYMENT` and assign `CONFIRMED` itself, because another endpoint or message consumer might bypass those same rules.

The application service orchestrates loading aggregates, invoking domain behavior, and saving changes:

```java
@Service
class ConfirmPaymentService {
    private final OrderRepository orders;
    private final PaymentRepository payments;

    ConfirmPaymentService(
            OrderRepository orders,
            PaymentRepository payments) {
        this.orders = orders;
        this.payments = payments;
    }

    @Transactional
    public void confirm(ConfirmPaymentCommand command) {
        var payment = payments.findByProviderReference(command.providerReference())
                .orElseThrow(PaymentNotFoundException::new);

        if (!payment.matches(command.orderId(), command.amount(), command.currency())) {
            throw new BusinessRuleViolation(
                    "PAYMENT_DETAILS_MISMATCH",
                    "Payment details do not match the order");
        }

        if (payment.isAlreadyConfirmed()) {
            return; // Duplicate callback: handle idempotently if already confirmed with same outcome.
        }

        var order = orders.findById(command.orderId())
                .orElseThrow(OrderNotFoundException::new);

        payment.confirm();
        order.paymentSucceeded();

        payments.save(payment);
        orders.save(order);
    }
}
```

The example assumes the callback signature was already verified in an adapter or appropriate security layer. Checking `providerReference`, order ID, amount, and currency prevents applying a valid-signature callback to the wrong order. The idempotent branch must compare the stored result against the new callback; if a duplicate callback carries different contents, raise a conflict or escalate for investigation rather than silently ignoring it.

## 5. Classify errors before handling them

Not every error is a business error. Categorization is needed so calling layers know whether to fix data, notify the user, retry, or report a technical incident.

| Error category | Example | Where it typically arises | Typical handling |
|---|---|---|---|
| Input structure / validation error | Missing product ID, negative quantity, malformed date | Presentation/API boundary | Return validation error, typically HTTP `400` |
| Business error | Delivered order cannot be cancelled, insufficient stock, payment declined | Domain or application policy | Return a stable business error code and appropriate message |
| Resource not found | No order exists with requested ID | Application/repository result | Typically mapped to HTTP `404` |
| State or concurrency conflict | Two requests transition status together, version changed | Domain check or persistence concurrency | Typically return HTTP `409`, asking client to reload or retry per use case |
| Transient technical error | Database timeout, cache unavailable, partner API temporary failure | Infrastructure | Bounded retry if the operation is safe; may return `503` |
| Unexpected technical error | Bug, broken mapping, unexpected null | Any layer | Log with correlation ID, return generic `500` error |

Input validation and business rules differ. `@Valid` can check that quantity is positive or required fields are present. However, the condition "an order can only be cancelled before preparation begins" depends on current state and must be checked in the domain/use case. A syntactically valid request can still be invalid in business terms.

## 6. Use business errors with stable codes

Business errors should carry machine-readable codes so clients, logs, and tests do not have to parse human-readable message strings. You can use a shared exception carrying an error code, or specific exceptions per case. For example:

```java
public class BusinessRuleViolation extends RuntimeException {
    private final String code;

    public BusinessRuleViolation(String code, String message) {
        super(message);
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Codes such as `ORDER_CANNOT_BE_CANCELLED`, `ORDER_EMPTY`, or `PAYMENT_DETAILS_MISMATCH` are part of the API error contract when returned to clients. Keep names stable and avoid changing codes merely because message wording is edited. Never include internal data, SQL, stack traces, or secrets in messages.

Some systems prefer result types over exceptions for frequent business rejections. That approach is also valid when the contract is clear, such as `Either<BusinessError, OrderResult>` or a result type with `success` and `errorCode`. What matters is not turning expected business failures into `NullPointerException`, generic `IllegalStateException`, or hard-to-distinguish strings.

## 7. Map errors to HTTP responses

Presentation is responsible for translating application errors into the HTTP protocol. With Spring, you can use `@RestControllerAdvice` and `ProblemDetail`:

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ProblemDetail handleNotFound(OrderNotFoundException ex) {
        var problem = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Order not found");
        problem.setDetail("The requested order does not exist or is unavailable");
        problem.setProperty("code", "ORDER_NOT_FOUND");
        return problem;
    }

    @ExceptionHandler(BusinessRuleViolation.class)
    ProblemDetail handleBusinessRule(BusinessRuleViolation ex) {
        var problem = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setTitle("Operation cannot be performed");
        problem.setDetail(ex.getMessage());
        problem.setProperty("code", ex.code());
        return problem;
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ProblemDetail handleValidation(MethodArgumentNotValidException ex) {
        var problem = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Invalid request data");
        problem.setProperty("code", "REQUEST_VALIDATION_FAILED");
        return problem;
    }
}
```

The example illustrates mapping; not every business error has to be `409`. Status codes depend on the rule and API contract: an action conflicting with current state typically fits `409 Conflict`; syntactically valid input failing domain conditions may be documented by the API as `422 Unprocessable Content`. Choose consistently and document it clearly in the contract. `404` also warrants security consideration: some systems return the same response for non-existent resources and unauthorized resources to avoid leaking resource existence.

Do not catch every `Exception` and return `400`, because database failures or server bugs are not user errors. Technical errors must be logged server-side with stack trace and correlation ID; client responses should contain only safe information and a tracking ID if needed.

## 8. Guarantee correct state transitions under concurrent requests

Checking status in Java and then saving is not enough to stop two concurrent requests. For instance, two staff members open a `CONFIRMED` order at the same time; both read that status, one starts preparation, and the other performs the same action. Without concurrency control, both may overwrite each other or trigger duplicate side effects.

A common option with JPA is optimistic locking using `@Version`:

```java
@Entity
class OrderEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private long version;
}
```

When updating, the ORM checks the version that was read. If another transaction updated first, the later operation can fail with an optimistic locking exception. Application can translate that failure into a business conflict, typically HTTP `409`, so the client reloads the fresh state and decides again.

Do not blindly auto-retry a command that has external side effects. Retrying can make sense when re-running pure database operations where logic can recompute from the fresh state without duplicate side effects. For payments, sending emails, or creating shipping labels, use idempotency keys, record outcomes, and coordinate via outbox/saga or an equivalent workflow.

Beyond optimistic locking, pessimistic locks or conditional database updates can be used for high-contention hotspots. Choose based on conflict frequency, throughput, and conflict-handling capability. Database constraints such as unique constraints remain necessary to protect data across multiple write paths.

## 9. Handle events and side effects after state transitions

When an order transitions from `PENDING_PAYMENT` to `CONFIRMED`, the system may need to send notifications, update inventory, or emit an event to the shipping system. Domain entities should not send HTTP requests or emails themselves. Domain can express business events; application coordinates persisting changes and publishing events; adapters perform external communication.

When you need to ensure order status and messages are recorded together, the transactional outbox is one option:

```mermaid
sequenceDiagram
    participant A as Application service
    participant DB as Database
    participant O as Outbox dispatcher
    participant MQ as Message broker
    participant C as Consumer

    A->>DB: Update order + insert outbox event
    DB-->>A: Commit in same transaction
    O->>DB: Read unsent outbox
    O->>MQ: Publish event
    MQ-->>O: Acknowledge
    O->>DB: Mark as sent
    MQ->>C: Deliver event
    C->>C: Process idempotently
```

The database transaction writes the order state and outbox record in the same commit. The dispatcher may resend if it encounters errors, so consumers must be idempotent and messages should have unique event IDs. Outbox does not create an atomic transaction spanning database and broker; it prevents losing events between data commit and publishing, with at-least-once delivery semantics.

For non-critical or reproducible side effects, `@TransactionalEventListener(phase = AFTER_COMMIT)` may be sufficient to run after the transaction commits. However, in-process listeners can still lose events if the process stops after commit before completing execution. Use an outbox when reliability must survive restarts.

## 10. Test state transition rules

Every transition should have tests for both allowed and rejected cases. A test table can be built directly from the state transition table:

| Current status | Action | Expected result |
|---|---|---|
| `DRAFT` | `submit()` | `PENDING_PAYMENT` |
| `PENDING_PAYMENT` | `paymentSucceeded()` | `CONFIRMED` |
| `PENDING_PAYMENT` | `cancel()` | `CANCELLED` |
| `PAYMENT_FAILED` | `retryPayment()` | `PENDING_PAYMENT` |
| `CONFIRMED` | `startPreparation()` | `PREPARING` |
| `PREPARING` | `dispatch()` | `SHIPPED` |
| `SHIPPED` | `complete()` | `COMPLETED` |
| `COMPLETED` | `cancel()` | Error `ORDER_CANNOT_BE_CANCELLED` |
| `CANCELLED` | `paymentSucceeded()` | Error `PAYMENT_RESULT_NOT_EXPECTED` |

Example domain unit test:

```java
class OrderStateTransitionTest {
    @Test
    void cannot_cancel_a_completed_order() {
        var order = OrderFixture.completed();

        var error = assertThrows(
                BusinessRuleViolation.class,
                order::cancel);

        assertEquals("ORDER_CANNOT_BE_CANCELLED", error.code());
        assertEquals(OrderStatus.COMPLETED, order.status());
    }
}
```

In addition to unit tests, include:

- Application tests proving domain errors do not trigger unintended calls to payment/refund/inventory ports.
- Integration tests proving status and version are persisted correctly, and rolled back when a transaction fails.
- Concurrency tests for two competing commands targeting the same order.
- API tests confirming stable HTTP status codes and error codes.
- Callback/idempotency tests proving redelivered payment notifications do not create duplicate side effects.
- Outbox tests proving events are written in the same transaction and the dispatcher can retry.

## 11. Review checklist when adding rules

Before completing a change involving order state, verify:

1. Do all statuses have clear business meaning and clear names?
2. Are both valid and invalid transitions listed?
3. Are invariants protected in the domain model rather than checked only in controllers?
4. Are order, payment, shipping, and refund states prevented from being merged into an unmanageable single enum?
5. Do business errors have stable codes, safe messages, and consistent HTTP mappings?
6. Are technical errors distinguished from business errors, with proper retry/timeout handling?
7. Do transactions wrap data changes that must commit together? Do non-database side effects have a coordination mechanism?
8. Could two concurrent requests or duplicate callbacks put an order into an invalid state or cause duplicate side effects?
9. Do tests cover valid transitions, forbidden transitions, rollbacks, conflicts, and idempotency?

A well-designed state model does more than prevent invalid operations; it clarifies the workflow for developers, operators, and API consumers. When rules are protected in the domain, application services orchestrate transactions, and errors are classified and mapped consistently, the order system can evolve with new features without different processing paths creating contradictory states.
