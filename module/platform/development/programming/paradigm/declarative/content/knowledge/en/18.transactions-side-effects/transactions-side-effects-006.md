# Separating Pure Decisions from Data Writes or Service Calls

## 1. Why separate decisions from side effects?

A business workflow typically has to answer "what should we do?" and also carry out that decision. For instance, upon receiving an order, the system must decide whether the order qualifies for acceptance, calculate the amount to charge, choose a fulfillment warehouse, and then persist data, call a payment gateway, and emit events.

Mixing everything into one method easily couples decision logic to the database, network, system clock, random generators, and external state. A simple rule check may require booting an entire Spring context or mocking multiple services. When a failure occurs mid-way, it becomes hard to tell whether the business decision was wrong or an I/O step failed.

A useful design separates two parts:

- **Pure decision:** accepts already-fetched data and returns a conclusion or plan as a value. Given the same inputs, it yields the same output; it writes no database records, sends no requests, and alters no external state.
- **Effect execution:** reads/writes data, calls services, sends notifications, writes logs, or coordinates transactions according to the produced decision.

The decision part can be expressed like a declarative function. The execution part handles interactions with the outside world. This separation makes rules independently testable, clarifies transaction boundaries, and makes I/O error handling cleaner.

## 2. Distinguishing decisions, commands, and side effects

Three related yet non-synonymous concepts:

| Concept | Question | Example |
| --- | --- | --- |
| Decision | Given the facts, what does the system conclude? | Order accepted; additional verification required |
| Command | What action is the system instructed to perform? | `ReserveInventory`, `CapturePayment` |
| Side effect | How does the outside world change? | Persist reservation, charge card, send email |

A decision can produce one or more commands. A command is handled by a handler or adapter and can cause side effects.

Example:

~~~text
Order facts
    |
    v
Pure decision function
    |
    +--> Reject(reason)
    |
    +--> Accept(total, reservation request, events)
                         |
                         v
                  Effect coordinator
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
          Database   Payment API   Event outbox
~~~

Do not call an object a "decision" if it already writes directly to the database or makes HTTP calls. A decision value should describe what needs to be done; another component performs the actual work.

## 3. Functional Core and Imperative Shell

A common architectural pattern is Functional Core, Imperative Shell:

- **Functional Core:** business functions receiving data and returning results; minimizing or eliminating I/O and external mutation.
- **Imperative Shell:** reads data, obtains timestamps, generates IDs, opens transactions, invokes the core, persists results, and coordinates external services.

~~~text
                IMPERATIVE SHELL
       Read / Clock / ID / Transaction / I/O
                         |
                         v
                 FUNCTIONAL CORE
              Decide / Validate / Calculate
                         |
                         v
                Decision as a value
                         |
                         v
                IMPERATIVE SHELL
       Persist / Publish / Call service / Respond
~~~

This does not require turning the entire application into functional programming. The goal is placing decision logic where it can be reasoned about and tested purely with data, while keeping I/O at intentional boundaries.

## 4. What characterizes a pure function?

A pure function has two primary properties:

1. Its result depends solely on its input arguments.
2. Calling it causes no side effects observable outside the function.

Example:

~~~java
public static Money calculateTax(Money subtotal, TaxRate rate) {
    return subtotal.multiply(rate.value());
}
~~~

Given the same `subtotal` and `rate`, the function returns the same result. It reads no database, calls no API, reads no current time, and mutates no shared object.

Impure example:

~~~java
public Money calculateTax(Order order) {
    TaxRate rate = taxClient.fetchRate(order.region());
    auditRepository.save(new AuditRecord("tax-calculated"));
    return order.subtotal().multiply(rate.value());
}
~~~

The second function depends on the network and database. Results can vary across calls; calling it also causes side effects. It is difficult to test as an isolated calculation rule.

### Pure does not mean avoiding objects

A function can still accept and return objects, collections, or records. What matters is not mutating inputs, not sharing mutable state, and performing no hidden I/O.

~~~java
public static List<Line> eligibleLines(List<Line> lines) {
    return lines.stream()
        .filter(Line::isEligible)
        .toList();
}
~~~

This function produces a new result without mutating the input list. If `Line` is mutable and the filter predicate has side effects, purity breaks; therefore, inspect the behavior of invoked methods too.

## 5. Making environmental data explicit inputs

A rule may depend on time, IDs, exchange rates, or configuration. To keep decisions pure, read those values in the shell and pass them into the core.

Avoid:

~~~java
public static boolean isExpired(Subscription subscription) {
    return subscription.expiresAt().isBefore(Instant.now());
}
~~~

`Instant.now()` causes the same subscription to yield different results depending on when it is called.

Prefer:

~~~java
public static boolean isExpired(
        Subscription subscription,
        Instant now) {
    return subscription.expiresAt().isBefore(now);
}
~~~

The shell obtains the timestamp:

~~~java
Instant now = clock.instant();
boolean expired = SubscriptionPolicy.isExpired(subscription, now);
~~~

Similarly, instead of generating a UUID inside a decision function, have the shell generate and pass the ID in. Instead of fetching exchange rates inside the core, have the shell fetch an exchange-rate snapshot and pass determined data into the core.

## 6. Modeling decisions as data types

Instead of letting a decision function write data immediately, represent its outcome with an explicit data type:

~~~java
public sealed interface OrderDecision
        permits AcceptOrder, RejectOrder {
}

public record AcceptOrder(
        Money total,
        List<DomainEvent> events
) implements OrderDecision {
}

public record RejectOrder(
        String reasonCode
) implements OrderDecision {
}
~~~

Decision function:

~~~java
public static OrderDecision decide(
        OrderFacts facts,
        PricingPolicy pricingPolicy,
        Instant now) {

    if (facts.items().isEmpty()) {
        return new RejectOrder("ORDER_EMPTY");
    }

    if (facts.customerBlocked()) {
        return new RejectOrder("CUSTOMER_BLOCKED");
    }

    Money total = pricingPolicy.calculate(facts.items());
    if (total.isZeroOrNegative()) {
        return new RejectOrder("INVALID_TOTAL");
    }

    return new AcceptOrder(
        total,
        List.of(new OrderAccepted(facts.orderId(), now))
    );
}
~~~

The decision is data. It can be logged, unit-tested, stored, or passed to a coordinator. The function does not publish `OrderAccepted` to an event bus itself; it merely states that accepting produces that domain event.

## 7. Domain facts differ from raw database records

The core should accept a fact model sufficient to decide, without knowing whether facts came from SQL, REST, files, or caches.

Example:

~~~java
public record OrderFacts(
        String orderId,
        List<OrderLine> items,
        boolean customerBlocked,
        Money creditAvailable,
        Instant requestedAt) {
}
~~~

The shell is responsible for fetching data:

~~~java
Customer customer = customerRepository.findById(customerId)
    .orElseThrow();
List<OrderLine> lines = orderRepository.findLines(orderId);

OrderFacts facts = new OrderFacts(
    orderId,
    lines,
    customer.isBlocked(),
    customer.creditAvailable(),
    clock.instant()
);
~~~

The core does not need to know how `customerRepository` works. It only needs well-typed facts sufficient to decide.

If data can change concurrently, the shell must establish which snapshot or version underlies the decision. Do not gather facts at one moment and write outcomes based on stale data without concurrency checks.

## 8. Ports and Adapters: placing communication at boundaries

Ports and Adapters (Hexagonal Architecture) organizes code so the core has no direct dependency on I/O technologies.

- **Port:** an interface describing what the application needs or provides.
- **Adapter:** an implementation of a port using a database, HTTP, message broker, filesystem, or another service.

~~~text
              HTTP Controller
                    |
                    v
             Application Service
                    |
          +---------+---------+
          |                   |
          v                   v
     Pure Domain Core      Ports
                              |
                    +---------+---------+
                    |         |         |
                    v         v         v
                 SQL DB   Payment API  Message Broker
                 Adapter   Adapter      Adapter
~~~

The core can define needed interfaces or the application layer can own ports. What matters is that business rules are not locked to a specific implementation.

Example:

~~~java
public interface OrderRepository {
    Optional<OrderSnapshot> find(String orderId);
    void save(Order order);
}

public interface PaymentGateway {
    AuthorizationResult authorize(PaymentRequest request);
}

public interface EventOutbox {
    void append(List<DomainEvent> events);
}
~~~

A JDBC adapter implements `OrderRepository`; an HTTP adapter implements `PaymentGateway`; a database adapter implements `EventOutbox`. The pure core or policy does not invoke these adapters.

## 9. Separating domain decisions from application orchestration

Two layers carry distinct responsibilities:

**Domain policy** answers business questions based on facts.

**Application service** orchestrates the flow: reads facts, calls the policy, opens transactions, persists aggregates, and writes to the outbox.

Example:

~~~java
public class OrderPolicy {
    public OrderDecision decide(OrderFacts facts, Instant now) {
        if (facts.items().isEmpty()) {
            return new RejectOrder("ORDER_EMPTY");
        }
        return new AcceptOrder(
            calculateTotal(facts.items()),
            List.of(new OrderAccepted(facts.orderId(), now))
        );
    }
}
~~~

Application service:

~~~java
@Service
public class SubmitOrderService {
    private final OrderRepository orders;
    private final OrderPolicy policy;
    private final EventOutbox outbox;
    private final Clock clock;

    public SubmitOrderService(
            OrderRepository orders,
            OrderPolicy policy,
            EventOutbox outbox,
            Clock clock) {
        this.orders = orders;
        this.policy = policy;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public OrderDecision submit(String orderId) {
        OrderSnapshot snapshot = orders.find(orderId).orElseThrow();
        OrderFacts facts = OrderFacts.from(snapshot);
        OrderDecision decision = policy.decide(facts, clock.instant());

        if (decision instanceof AcceptOrder accepted) {
            Order updated = snapshot.accept(accepted.total());
            orders.save(updated);
            outbox.append(accepted.events());
        }

        return decision;
    }
}
~~~

Here, the pure policy can be tested without Spring. The application service still performs side effects, yet I/O points are expressed through ports and wrapped in a transaction.

Transactions protect only resources participating in the corresponding transaction manager. Calling a payment gateway or sending messages directly inside the same method does not automatically become an atomic part of the database transaction.

## 10. Why avoid calling external services inside decision functions?

Suppose a policy calls a credit-checking service directly:

~~~java
public Decision decide(Order order) {
    CreditResult credit = creditClient.check(order.customerId());
    if (!credit.approved()) {
        return Decision.reject("CREDIT_DENIED");
    }
    return Decision.accept();
}
~~~

The decision now depends on network state and the credit service. Tests must mock HTTP; the same order data can yield different answers depending on time and service state.

Split into two steps:

1. Shell calls credit service, receiving `CreditSnapshot`.
2. Core receives `OrderFacts` and `CreditSnapshot`, returning a decision.

~~~java
CreditSnapshot credit = creditGateway.fetch(customerId);
Decision decision = orderPolicy.decide(orderFacts, credit, now);
~~~

The core can evaluate limit logic, status, and rules deterministically. The shell decides how to handle timeouts, retries, or unreachable data.

Not every system can snapshot all external state cleanly. For decisions requiring a commitment from a service—such as reserving stock or authorizing a card—that is a side-effecting command needing its own workflow rather than pretending to be a pure function.

## 11. Distinguishing pure validation from system-dependent checks

Validation can be categorized into:

- **Structural validation:** does the data match required types, mandatory fields, and value domains?
- **Domain validation:** is the data combination valid under business rules?
- **External validation:** does an external resource or condition exist and permit the action?

Examples:

| Check | Can be pure? | Reason |
| --- | --- | --- |
| Quantity greater than 0 | Yes | Needs only input data |
| End date after start date | Yes | Rule over data |
| Total does not exceed snapshot limit | Yes | Snapshot is passed in |
| Email exists in identity system | Not pure if calling API | Depends on external service |
| SKU has stock right at reservation | Not pure if holding stock | Requires synchronous/write operation |

Do not disguise a remote existence check or quota lookup as a pure function by hiding I/O behind an interface. Interfaces decouple dependencies, not side effects.

## 12. Decisions can describe an effect plan

A complex decision can return a plan:

~~~java
public record FulfillmentPlan(
        String warehouseId,
        List<ReservationLine> reservations,
        List<DomainEvent> events) {
}
~~~

Pure function:

~~~java
public static FulfillmentPlan planFulfillment(
        OrderFacts order,
        List<WarehouseSnapshot> warehouses) {

    WarehouseSnapshot selected = warehouses.stream()
        .filter(w -> w.canFulfill(order.items()))
        .min(Comparator.comparing(WarehouseSnapshot::distance))
        .orElseThrow(() -> new NoWarehouseAvailable());

    List<ReservationLine> lines = order.items().stream()
        .map(item -> new ReservationLine(item.sku(), item.quantity()))
        .toList();

    return new FulfillmentPlan(
        selected.id(),
        lines,
        List.of(new FulfillmentPlanned(order.orderId(), selected.id()))
    );
}
~~~

The plan does not reserve warehouse stock. It only describes a selection based on a current snapshot. The shell must send a reserve command to the inventory service; the service might reject it because stock changed since the snapshot was read.

This is the difference between a **decision** and a **guarantee**. A snapshot-based decision cannot replace a synchronous operation that claims a resource.

## 13. Race conditions between decision and execution

When the core decides from facts, external state can change before the shell executes the command:

~~~text
T1: Read inventory = 5
T2: Pure decision says reserve 4
T3: Another order reserves 3
T4: This workflow tries to reserve 4
T5: Inventory service rejects: insufficient stock
~~~

The initial decision was not necessarily buggy; its input facts became stale. The adapter or service owning the resource must re-check conditions at write time.

Common techniques:

- Optimistic concurrency/version checks.
- Conditional updates in the database.
- Atomic reservation APIs.
- Compare-and-set.
- Re-reading and re-deciding on conflict.
- Workflow state machines for long-running operations.

Never treat an earlier decision as proof that a side effect is guaranteed to succeed.

## 14. Transactions cover only managed resources

A database transaction can make multiple writes on the same resource atomic:

~~~java
@Transactional
public void approveOrder(Order order) {
    orderRepository.save(order);
    auditRepository.save(AuditRecord.approved(order.id()));
}
~~~

If both repositories share the same transaction manager and transaction, both writes commit or roll back together.

However:

~~~java
@Transactional
public void approveOrder(Order order) {
    orderRepository.save(order);
    emailClient.sendApproval(order.customerEmail());
}
~~~

An email gateway does not automatically participate in the database transaction. If the email sends and the database rolls back, the customer receives an approval email for an uncommitted order. If the database commits and the process crashes before sending the email, no email is sent.

This is the dual-write problem: two independent systems must change without a shared atomic transaction.

## 15. How does Transactional Outbox solve dual writes?

The Outbox pattern records business updates and events to publish within the same database transaction:

~~~text
Application service
       |
       v
  DB transaction
       |
       +--> Update order
       |
       +--> Insert outbox event
       |
       v
     COMMIT
       |
       v
 Outbox publisher
       |
       v
 Message broker
       |
       v
 Consumer
~~~

If the transaction rolls back, neither the order update nor the outbox row exists. If it commits, the outbox event is durably persisted and the publisher can resend once the service recovers.

Publishers usually read unsent rows, publish messages, and then mark them sent. If the process crashes after the broker receives a message but before marking the row, the publisher may resend. Thus consumers need idempotency or deduplication.

Outbox does not magically create exactly-once delivery. It ensures events are not lost between database commit and publishing; duplicates can still happen and must be handled.

## 16. Example writing outbox inside the same transaction

~~~java
@Transactional
public void approve(String orderId) {
    Order order = orderRepository.findById(orderId).orElseThrow();
    OrderDecision decision = policy.decide(OrderFacts.from(order), clock.instant());

    if (decision instanceof RejectOrder rejected) {
        throw new OrderRejectedException(rejected.reasonCode());
    }

    AcceptOrder accepted = (AcceptOrder) decision;
    order.approve(accepted.total());
    orderRepository.save(order);

    for (DomainEvent event : accepted.events()) {
        outboxRepository.insert(OutboxMessage.from(event));
    }
}
~~~

The outbox publisher is a separate component:

~~~java
public void publishPending() {
    List<OutboxMessage> batch = outboxRepository.claimBatch();

    for (OutboxMessage message : batch) {
        broker.publish(message.type(), message.payload(), message.id());
        outboxRepository.markPublished(message.id());
    }
}
~~~

The publisher needs a safe claiming strategy across multiple workers—leases or locks—to avoid unintended concurrent processing. How rows are marked published and per-batch transactions must match the specific database and broker.

## 17. Idempotency: repeating execution without duplicating results

In distributed systems, requests or messages may be re-sent due to timeouts, retries, or process restarts. An idempotent operation for a given identity produces no additional business effect when processed repeatedly.

For example, a client sends a payment request with an idempotency key:

~~~http
POST /payments
Idempotency-Key: order-1007-capture-v1
~~~

The payment service stores the key alongside its outcome. If the same request arrives again with that key, the service returns the existing outcome rather than capturing again.

A good key should:

- Tie to a specific business intent.
- Stay stable across retries.
- Have a documented uniqueness scope, such as per merchant or account.
- Be retained long enough for retry windows and audit requirements.
- Detect cases where the same key carries a different payload.

Never generate a new random key on each retry. If the key changes, the server may treat it as a brand-new transaction.

## 18. Inbox and consumer-side deduplication

Consumers can receive the same event multiple times. An inbox table tracks processed message IDs:

~~~text
Receive message
     |
     v
Begin DB transaction
     |
     v
Check inbox by message ID
     |
     +--> Already processed --> Commit/no-op
     |
     +--> New message
              |
              v
       Apply domain update
              |
              v
       Insert inbox record
              |
              v
            Commit
~~~

Writing the inbox record and updating domain state must sit inside the same database transaction. If the process crashes before commit, both roll back and the message can be retried. Once committed, future redeliveries are identified as duplicates.

If a consumer performs additional side effects against external services, the inbox does not automatically make those external side effects exactly-once. External calls still need idempotency keys, downstream outbox, or sagas.

## 19. Retries are safe only when side effects are understood

Retries help transient errors such as timeouts, connection resets, or service unavailability. However, retrying non-idempotent operations can duplicate effects.

Examples:

- Reading a catalog: usually safe to retry.
- Sending an email: retrying may send duplicate emails.
- Capturing a payment: retrying may double-charge if the gateway lacks idempotency.
- Creating a resource: retrying may create two resources without a unique request ID.

Error classification:

| Error type | Example | Handling |
| --- | --- | --- |
| Permanent | Invalid data, permission denied | Do not auto-retry |
| Transient | Timeout, 503, network reset | Bounded retry if operation is safe |
| Conflict | Version changed, resource already updated | Re-read and re-decide |
| Unknown outcome | Timeout after request may have been processed | Look up by idempotency key before resending |

Unknown outcomes are especially dangerous: the client does not know whether the server applied the side effect. Query status by request ID or use an idempotency contract instead of sending a new command with a fresh identity.

## 20. Do not hold database transactions open during long network waits

An anti-pattern:

~~~java
@Transactional
public void checkout(String orderId) {
    Order order = repository.findById(orderId).orElseThrow();
    paymentGateway.authorize(order.paymentRequest());
    inventoryGateway.reserve(order.items());
    order.markPaid();
    repository.save(order);
}
~~~

The database transaction may hold connections, locks, and snapshots while waiting on two network services. If either service is slow, transaction duration grows, raising contention and timeouts.

Moreover, database rollback cannot undo successful authorizations or reservations in external systems.

Split into a multi-step workflow:

1. Persist `PENDING` status and workflow ID.
2. Commit the transaction.
3. Call payment/inventory services with idempotency keys.
4. Persist each step's result in a short transaction.
5. Once conditions are met, transition the order to `CONFIRMED`.
6. If a later step fails, run compensation or move the workflow to an intervention state.

This is a saga or process manager. It models distributed progress rather than pretending a single ACID transaction spans all systems.

## 21. Sagas and compensation

A Saga breaks a long-running process into local transactions. Each step can define a compensating action if a later step fails.

~~~text
Create order
    |
    v
Reserve inventory
    |
    v
Authorize payment
    |
    v
Confirm order

If authorize fails:
Release inventory
Mark order as rejected
~~~

Compensation is not a physical rollback like a database transaction. It is a new business action designed to reach an acceptable state.

For example, refunding payment does not delete the charge history; it records a refund transaction. Releasing a reservation does not pretend the reservation never existed; it records the release.

Each saga step requires:

- Durable state and workflow ID.
- Idempotency for commands.
- Retry policy and timeouts.
- Predefined compensation.
- Rules for when compensation itself fails.
- Observability so operators see which step the workflow is in.

## 22. Distinguishing Domain Events from Integration Events

A decision can produce a domain event:

~~~java
public record OrderApproved(
    String orderId,
    Instant approvedAt) implements DomainEvent {
}
~~~

A domain event describes something that happened within the domain. An integration event is an externally published message, potentially carrying its own schema, version, routing, and consumer-oriented payload.

Not every domain event needs to be published to a broker. The application layer can map domain events into integration events and write them to the outbox.

Example:

~~~text
Pure decision
    |
    v
OrderApproved (domain event)
    |
    v
Application mapping
    |
    v
OrderApprovedV1 (integration event)
    |
    v
Transactional outbox
    |
    v
Message broker
~~~

Separating the two prevents coupling the domain model directly to messaging schemas or broker technologies.

## 23. Command and Query Separation

Commands change state; queries read data without causing business mutations. Separating both paths helps control side effects:

| Component | Responsibility |
| --- | --- |
| Query service | Read data and return projections |
| Decision/policy | Evaluate facts and return conclusions |
| Command handler | Coordinate state-change requests |
| Repository | Persist or load aggregates |
| External adapter | Call external services |

Commands should not return an arbitrary projection pretending the operation completed if side effects are still running. For asynchronous workflows, responses can return a workflow ID and `PENDING` status.

CQRS is a broader architecture that can split read and write models. Full CQRS is unnecessary merely to separate pure decisions from I/O.

## 24. Errors as data: rejection decisions need not be exceptions

A business decision can reject normally:

~~~java
public sealed interface ApprovalDecision
        permits Approved, Rejected {
}

public record Approved(Money amount)
        implements ApprovalDecision {
}

public record Rejected(String code, String message)
        implements ApprovalDecision {
}
~~~

`Rejected` is a valid policy outcome, not necessarily a system error.

Conversely, database timeouts or programming bugs can be represented via exceptions or error results at application boundaries. Distinguish:

- Business rejection: business rules decide not to approve.
- Validation failure: inputs violate the contract.
- Conflict: snapshot is no longer valid.
- Infrastructure failure: unable to read/write or call a service.
- Unexpected failure: unforeseen error requiring investigation.

Using exceptions for every business rejection makes normal control flow harder to follow. Turning every infrastructure failure into an ordinary decision can hide errors needing retries or alerts.

## 25. Audit logs are a separate side effect

Audit trails may be legal or operational requirements. Never let pure decisions write audit records directly to the database.

Instead, decisions or application workflows can emit an audit intent:

~~~java
public record AuditIntent(
    String actorId,
    String action,
    String resourceId,
    Instant occurredAt) {
}
~~~

The shell writes audits in an appropriate transaction or via an outbox. Distinguish:

- Domain event: an event with business meaning.
- Audit record: who did what, when, and in what context.
- Application log: technical information for debugging.

Do not place secrets or unnecessary sensitive data into audits/logs. If an audit must commit alongside business changes, store it in the same database transaction or via an outbox.

## 26. Testing pure decisions is straightforward

Pure functions can be unit-tested without Spring, databases, or mock servers:

~~~java
@Test
void rejectsOrderWhenCustomerIsBlocked() {
    OrderFacts facts = new OrderFacts(
        "O-100",
        List.of(new OrderLine("SKU-1", 2)),
        true,
        Money.of(1000),
        Instant.parse("2026-01-01T00:00:00Z")
    );

    OrderDecision decision = policy.decide(facts, fixedNow);

    assertEquals(
        new RejectOrder("CUSTOMER_BLOCKED"),
        decision
    );
}
~~~

Tests focus purely on rules and outputs. No repository mocking is needed because the policy does not know repositories exist.

Test cases should cover:

- Min/max boundaries.
- Empty or missing inputs.
- Valid and invalid states.
- Multiple interacting rules.
- Precedence when multiple rejection reasons apply.
- Dates/times around timezone boundaries or deadlines.
- Monetary values and rounding.

## 27. Property-based testing for pure rules

Because decision functions perform no I/O, many inputs can be generated to assert invariants:

- Total allocated quantity never exceeds requested quantity.
- Totals are never negative.
- Blocked customers can never receive `Approved`.
- If credit limit is below requested amount, orders cannot be accepted.
- Identical facts and policies always produce identical decisions.

Property example:

~~~text
For all valid order facts:
  customerBlocked = true
  => decision = Reject(CUSTOMER_BLOCKED)
~~~

Property-based testing explores a wider input space than hand-crafted examples alone. Build domain-appropriate generators for valid and boundary inputs.

## 28. Testing shells and adapters separately

A pure core is easy to test, yet application shells and adapters still require testing:

| Layer | Test type | What to verify |
| --- | --- | --- |
| Pure policy | Unit/property test | Correct decisions for given facts |
| Application service | Unit or integration test | Reads right data, calls policy, coordinates right commands |
| Repository adapter | Integration test | Mapping, transactions, and concurrency |
| HTTP/message adapter | Contract/integration test | Schema, timeouts, auth, and error mapping |
| Outbox publisher | Integration test | Publish, retry, claiming, and duplicates |
| Consumer | Integration test | Inbox deduplication and idempotency |

Mocks help at the application layer to verify orchestration. However, never verify mock call order alone and conclude transactions or broker semantics work; those require integration tests with real resources or compatible test containers.

## 29. Testing failures between steps

Workflows with multiple side effects need failure-point tests:

1. Database commit fails.
2. Outbox insert fails.
3. Publisher sends message successfully but crashes before marking sent.
4. Consumer receives the same message twice.
5. Payment service times out after authorizing.
6. Inventory reservation succeeds but payment fails.
7. Compensation fails.
8. Process restarts while workflow is `PENDING`.

Each case must define the durable post-failure state, next retry action, and how duplicate side effects are prevented.

This is workflow testing and cannot be replaced by unit tests on pure decisions.

## 30. Dependency injection sets boundaries; it does not make I/O pure

Constructor injection clarifies dependencies:

~~~java
public class CheckoutService {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final Clock clock;
    private final CheckoutPolicy policy;

    public CheckoutService(
            OrderRepository orders,
            PaymentGateway payments,
            Clock clock,
            CheckoutPolicy policy) {
        this.orders = orders;
        this.payments = payments;
        this.clock = clock;
        this.policy = policy;
    }
}
~~~

Dependency injection lets us swap adapters, configuration, and test doubles. Yet a method calling `payments.authorize` remains side-effecting even though `PaymentGateway` is an interface.

Do not equate "no `new` keyword" with "pure." Purity is a behavioral property; dependency injection is a dependency-wiring technique.

## 31. Moving clocks, ID generators, and randomness to the shell

Sources of non-determinism should be isolated:

~~~java
public interface IdGenerator {
    String nextId();
}
~~~

Shell:

~~~java
String orderId = idGenerator.nextId();
Instant requestedAt = clock.instant();
OrderCommand command = new OrderCommand(orderId, requestedAt, request);
~~~

Core:

~~~java
public static OrderDecision decide(OrderCommand command, Policy policy) {
    // Deterministic decision from explicit values.
}
~~~

Tests can supply `Clock.fixed` and deterministic ID generators. Production uses real clocks and UUID generators. That keeps decision logic deterministic and prevents flaky time-sensitive tests.

If randomness is part of the business algorithm, pass a seed or generated random values as data. If randomness creates only technical identities, generate them in the shell.

## 32. Side effects can be represented as an Effect Plan

Another pattern returns a plan of effects from the core:

~~~java
public record CheckoutPlan(
    OrderUpdate orderUpdate,
    PaymentCommand paymentCommand,
    List<DomainEvent> events) {
}
~~~

Core:

~~~java
public static CheckoutPlan planCheckout(
        OrderFacts facts,
        PricingPolicy pricing,
        Instant now) {

    Money total = pricing.calculate(facts.items());

    return new CheckoutPlan(
        new OrderUpdate(facts.orderId(), "PENDING_PAYMENT", total),
        new PaymentCommand(facts.orderId(), total),
        List.of(new CheckoutStarted(facts.orderId(), now))
    );
}
~~~

The plan does not call `PaymentGateway` itself. The application service reads the plan and executes according to the defined workflow.

This is useful for previewing impacts, auditing decisions, running simulations, or requiring approval before execution. Still, plans can become stale if external state changes; adapters must re-verify conditions and handle conflicts.

## 33. Previews and dry-runs

When decisions are separated from I/O, systems can offer preview modes:

- Show estimated amounts.
- List resources that will be created or updated.
- Explain which policy allowed or rejected the request.
- Diff current state against projected state.
- Require approval before execution.

Dry-runs must not execute real side effects. Nor do they guarantee subsequent execution will succeed, because data can change between preview and apply.

A preview should record the snapshot/version used, creation timestamp, and validity window if applicable. At execution time, the shell can verify the version; if changed, re-read and build a new plan.

## 34. When are pure decisions not enough?

Not every process can be reduced to a single pure calculation:

- Reserving resources to prevent contention.
- Verifying credentials live with an identity provider.
- Processing payments via external gateways.
- Running multi-step workflows with intermediate states.
- Reacting to asynchronous incoming events.

In such cases, separate **local decisions** from **side-effecting commands** and model the workflow explicitly. Do not force operations requiring external commitments into fake pure functions.

For instance, a decision may state "authorize 500,000 VND." Only the payment gateway confirms whether authorization succeeded. That result then becomes input to the next decision step.

## 35. Common anti-patterns

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Policy calls repository directly | Decisions depend on I/O | Pass facts into policy |
| Calculation function calls `Instant.now` | Results depend on hidden time | Pass `Instant` explicitly |
| Decision function generates UUIDs | Hard to reproduce in tests | Generate IDs in shell |
| Domain rule sends emails | Side effects mixed into policy | Return events/commands and handle separately |
| Calling payment in a long DB transaction | Long locks and rollback cannot undo payment | Split workflow/saga |
| Retrying non-idempotent commands | Creates duplicate side effects | Idempotency keys and deduplication |
| Assuming snapshot guarantees reservation succeeds | Race condition | Atomic reservation or version check |
| Mocking all adapters and skipping integration tests | Real semantics go untested | Test transactions, outbox, and contracts separately |
| Using exceptions for every business rejection | Normal flow hard to follow | Model rejections as data |
| Treating interfaces as pure | Hides I/O and time dependencies | Evaluate actual runtime behavior |

## 36. Refactoring process from a mixed method to two parts

For an existing method that reads, computes, and writes simultaneously:

1. List data the method reads from repositories, clocks, config, and external services.
2. Identify which subset constitutes the facts needed to decide.
3. Write a policy function taking facts and returning a decision.
4. Make time, IDs, and randomness explicit inputs.
5. Keep repositories and clients in the application service or adapters.
6. Convert side effects into commands, repository writes, or events.
7. Choose transaction boundaries matching genuinely participating resources.
8. If publishing messages, consider an outbox.
9. For retries, define idempotency and unknown-outcome handling.
10. Write unit tests for the policy and integration tests for the workflow.
11. Run old and new behaviors in parallel in tests or shadow mode if high-risk.
12. Delete duplicated legacy logic once equivalence is verified.

You need not refactor the whole system at once. Start with one decision having clear rules and few external dependencies.

## 37. End-to-end example: order acceptance and payment processing

### Input facts

~~~java
public record CheckoutFacts(
    String orderId,
    String customerId,
    List<OrderLine> lines,
    boolean customerBlocked,
    Money creditLimit,
    Money outstandingBalance,
    Instant requestedAt) {
}
~~~

### Pure decision

~~~java
public sealed interface CheckoutDecision
        permits CheckoutRejected, CheckoutAccepted {
}

public record CheckoutRejected(String code)
        implements CheckoutDecision {
}

public record CheckoutAccepted(
        Money amount,
        String idempotencyKey,
        List<DomainEvent> events)
        implements CheckoutDecision {
}

public final class CheckoutPolicy {
    public CheckoutDecision decide(CheckoutFacts facts) {
        if (facts.customerBlocked()) {
            return new CheckoutRejected("CUSTOMER_BLOCKED");
        }

        if (facts.lines().isEmpty()) {
            return new CheckoutRejected("ORDER_EMPTY");
        }

        Money amount = facts.lines().stream()
            .map(line -> line.unitPrice().multiply(line.quantity()))
            .reduce(Money.zero(), Money::add);

        Money available = facts.creditLimit()
            .subtract(facts.outstandingBalance());

        if (amount.compareTo(available) > 0) {
            return new CheckoutRejected("CREDIT_LIMIT_EXCEEDED");
        }

        return new CheckoutAccepted(
            amount,
            facts.orderId() + "-capture-v1",
            List.of(new CheckoutRequested(
                facts.orderId(),
                facts.requestedAt()
            ))
        );
    }
}
~~~

### Application workflow

~~~java
@Service
public class CheckoutApplicationService {
    private final CheckoutFactsReader factsReader;
    private final CheckoutPolicy policy;
    private final OrderRepository orders;
    private final EventOutbox outbox;
    private final Clock clock;

    public CheckoutApplicationService(
            CheckoutFactsReader factsReader,
            CheckoutPolicy policy,
            OrderRepository orders,
            EventOutbox outbox,
            Clock clock) {
        this.factsReader = factsReader;
        this.policy = policy;
        this.orders = orders;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public CheckoutDecision requestCheckout(String orderId) {
        CheckoutFacts facts = factsReader.read(orderId, clock.instant());
        CheckoutDecision decision = policy.decide(facts);

        if (decision instanceof CheckoutAccepted accepted) {
            orders.markPendingPayment(orderId, accepted.amount());
            outbox.append(accepted.events());
        }

        return decision;
    }
}
~~~

### Payment worker

A worker reads events from the outbox/broker and calls the payment gateway with the generated idempotency key. Upon receiving an outcome, the worker updates payment status in a separate transaction and emits subsequent events via the outbox.

~~~text
Checkout decision
       |
       v
DB: PENDING_PAYMENT + Outbox event
       |
       v
Payment worker
       |
       v
Authorize/Capture with idempotency key
       |
       +--> Success --> DB: PAID + Outbox: PaymentCaptured
       |
       +--> Declined --> DB: PAYMENT_FAILED + Outbox: PaymentDeclined
       |
       +--> Unknown outcome --> Query gateway by idempotency key
~~~

This example shows the core deciding whether checkout is eligible to start. Only the payment gateway decides whether authorization/capture succeeds at execution time. That outcome then feeds as input into the next decision step.

In production systems, distinguish authorization from capture, refund policies, idempotency key lifetimes, retries, reconciliation, and order states. Never treat an external payment command as a database operation that can roll back.

## 38. Checklist for reviewing decision and side-effect boundaries

When reviewing a service, ask:

- Can business rules be called with plain data without Spring or a database?
- Do decision functions read clocks, randomness, environment, or hidden network state?
- Are there mutations on shared state or input objects?
- Are decision outcomes modeled with explicit data types?
- Are commands and events distinguished from decisions?
- Does the application service coordinate I/O in one easily observable place?
- Do transactions wrap only genuinely participating resources?
- Do out-of-transaction side effects address dual writes?
- Do retries cover idempotency and unknown outcomes?
- Do long-running workflows have durable state and compensation?
- Are there pure tests for policies and integration tests for adapters?
- Are logs/audits separated from decision logic and protecting sensitive data?

## Conclusion

Separating pure decisions from data writes or service calls turns business rules into testable computations over facts, while the application shell manages I/O, transactions, and workflow lifecycles. Decisions can return conclusions, commands, or effect plans as data; adapters apply those effects at controlled boundaries.

Layer separation neither eliminates side effects nor merges multiple systems into a single transaction. When databases and external services interact, address dual writes with outbox, duplicates with idempotency/inbox, and multi-step flows with sagas and intermediate states. A pure core paired with a clearly responsible shell makes decisions easy to test, side effects easy to observe, and workflows resilient when failures happen.
