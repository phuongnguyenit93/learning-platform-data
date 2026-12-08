# Application Layer

## Identifying Oversized Services and Meaninglessly Split Use Cases

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — **Learning Software Organization with Layered Architecture** — the application layer orchestrates use cases and connects the business model with the ports the system needs. A service in this layer needs enough responsibility to complete a business goal, while having clear enough boundaries not to become a dumping ground for every operation in the system.

Two design patterns often cause trouble: bloated services embracing many unrelated goals, and use cases split into too many tiny classes that merely forward calls. Both obscure boundaries: the first bundles different reasons to change into one place; the second forces readers through many classes without revealing additional policy or business meaning.

This lesson uses an order management example in Java/Spring to spot both extremes, choose appropriate boundaries, and refactor while keeping business flows easy to test.

## 1. What Is an Application Layer Service Responsible For?

A **use case** describes a goal an actor or external process wants to achieve, such as placing an order, cancelling an order, or issuing a refund. It typically has inputs, an outcome, orchestration steps, and business conditions that must be upheld.

An **application service** executes or orchestrates that use case. It typically:

- Receives input data in the form of a command or request model suited to the application.
- Loads required objects or data via repositories/ports.
- Invokes the domain model to apply business rules.
- Coordinates ports such as persistence, payments, or messaging.
- Defines transaction boundaries and returns the use case result.

An application layer service should not become the home for all domain rules simply because it is the easiest place to call. Rules belonging to an entity, value object, or domain service should live in the domain model when appropriate. The application service primarily decides **the order and coordination** of use case steps.

For example, `PlaceOrderService` can load a cart, ask the domain model to create an order, reserve inventory, call a payment port, and persist the result. Computing the total or checking a valid state transition may belong to `Order` or a domain policy object, depending on the model.

There is no rule that every use case must be its own class, or that a service may only have a single method. A group of operations can live together if they genuinely share responsibilities, policies, and reasons to change. Conversely, a complex use case may need multiple collaborators with distinct responsibilities.

## 2. Identifying Oversized Services

An oversized service is not simply a class with many lines. A long class may still focus on one complex workflow; a short class may bundle unrelated operations. Observe responsibilities, dependencies, conditional flows, and the reasons causing the class to change.

### Common Warning Signs

| Warning Sign | Why Worth Examining |
| --- | --- |
| Multiple operations aimed at different goals, such as placing orders, cancelling orders, refunding, and issuing invoices | Operations may have independent policies and reasons to change |
| Depends on multiple unrelated collaborator groups, such as inventory, payments, shipping, invoicing, and customer profiles | The service may be bundling multiple responsibilities or orchestrating separate workflows |
| Many branches based on operation type, status, or mode flags | One method may be handling multiple use cases or confusing business variants |
| Changing one feature forces editing unrelated parts in the same class | Cohesion may be low |
| Testing one operation requires constructing many collaborators unneeded for that operation | Responsibility boundaries may be too broad |
| Transactions span multiple operations lacking a shared goal or hold locks too long | Transaction boundaries may not align with the use case |

For example, a single `OrderService` has methods `place`, `cancel`, `refund`, `changeDeliveryAddress`, `dispatch`, `issueInvoice`, and `resendInvoice`. It requires the order repository, payment port, inventory, shipping carrier, invoice service, and notification service. When refund rules change, the team has to read and test a class that is also responsible for order creation and shipping dispatch. The snippet below omits constructors and method bodies to highlight the scope of responsibilities:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final ShippingPort shipping;
    private final InvoicePort invoices;
    private final NotificationPort notifications;

    // place(...), cancel(...), refund(...), dispatch(...),
    // changeDeliveryAddress(...), issueInvoice(...), resendInvoice(...)
}
```

The code above only illustrates the sign of concentrated responsibility. A service having many dependencies does not automatically prove poor design: a single use case like placing an order can legitimately need to coordinate inventory, payments, and persistence. Check whether dependencies serve the same goal or were grouped together merely for convenience.

### Questions to Determine Boundaries

When inspecting a service, ask:

1. Do the methods serve a single business goal or a tightly related group of goals?
2. Do they share policies, state, and business invariants?
3. Do they typically change together for the same reason?
4. Does one operation need to know collaborators or state that only serve another operation?
5. Can one use case be tested without setting up the service's entire dependency ecosystem?

If the answers show that operations belong to independent goals, that is a basis for splitting. If methods are merely related steps of the same workflow protecting a shared invariant, keeping them close together may keep the design clearer.

## 3. Identifying Meaninglessly Split Use Cases

At the opposite extreme, a simple workflow gets split into many services or handlers where each class simply renames a call and forwards it. The condensed example below illustrates the dependency structure; constructors and collaborator types are omitted:

```java
@Service
class ValidateOrderService {
    public void validate(PlaceOrderCommand command) {
        validator.validate(command);
    }
}

@Service
class SaveOrderService {
    public void save(Order order) {
        repository.save(order);
    }
}

@Service
class PlaceOrderService {
    private final ValidateOrderService validation;
    private final CreateOrderService creation;
    private final SaveOrderService saving;

    public OrderId place(PlaceOrderCommand command) {
        validation.validate(command);
        Order order = creation.create(command);
        saving.save(order);
        return order.getId();
    }
}
```

If these classes do not own distinct policies, offer no useful contract for multiple consumers, and establish no needed transaction or testing boundary, they merely force readers to trace extra hops. The class names look like separate use cases, yet `ValidateOrder` and `SaveOrder` here are just internal steps of the `PlaceOrder` goal.

### Signs of Over-Fragmentation

- Each class calls exactly one method on a repository or collaborator and returns the result untouched.
- Class names are technical verbs like `LoadX`, `SaveX`, `MapX`, `ValidateX`, rather than goals recognized by users or business processes.
- To understand a simple use case, a reader must open multiple classes without seeing additional rules, decisions, or boundaries.
- Classes have no independent callers; only one service invokes them immediately in a fixed chain.
- Splitting forces data through extra DTOs or intermediate parameters with no clear benefit.
- Testing requires mocking nearly every class in the chain, when the behavior under test is just one small workflow.

These signs do not mean small helpers or collaborators are bad. A shared validator, a complex converter, an integration port, or an independently testable policy can all be useful components. What must be evaluated is **whether the class owns a meaningful responsibility or boundary, or exists solely to add another layer of forwarding**.

## 4. Choosing Use Case Granularity Around Business Goals

Start from the outcome the system needs to achieve, then identify the coordinated steps to reach that outcome. An internal step does not automatically become a separate use case.

| Question | Leans Toward an Independent Use Case | Leans Toward an Internal Step |
| --- | --- | --- |
| Does it have its own business goal? | Produces an outcome an actor or process can request independently | Only serves a larger goal |
| Does it have distinct policies or conditions? | Has rules and failure outcomes to manage separately | Only performs a simple technical action |
| Does it have its own transaction or consistency boundary? | May need independent commit and error handling | Needs the same transaction as the parent workflow |
| Are there multiple callers or genuine reuse? | Multiple flows need the same capability with a stable contract | Single caller with no independent need |
| Does it have an independent reason to change? | Rules change under separate policies | Usually changes alongside the parent workflow |

Not every criterion needs to hold. Weigh the full context: business semantics, data ownership, consistency, operations, and testing needs. Splitting because "it might be reused later" often produces abstractions with no real users.

### Example: Placing and Cancelling Orders

`PlaceOrder` and `CancelOrder` are usually two separate goals. Placing an order may check products, calculate prices, reserve stock, and request payment. Cancelling an order may check current status, release stock, and request a refund per policy. They have different reasons to change and coordinate different ports, so having two application services usually makes sense.

Conversely, `LoadOrderForPlacement`, `CalculateOrderSubtotalStep`, and `PersistOrderAfterPlacement` are likely just internal steps of `PlaceOrder`. Split them into collaborators only when a part has concentrated logic, can change independently, or has a boundary worth testing separately.

## 5. Refactoring Oversized Services While Keeping Use Cases Clear

A practical approach is classifying public operations by business goal, then splitting by responsibility groups rather than by individual lines of code.

Suppose `OrderService` currently handles both placing and cancelling orders. It can be split into two application services with the ports each flow needs:

```java
@Service
public class PlaceOrderService {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentPort payments;

    public PlaceOrderService(
            OrderRepository orders,
            InventoryPort inventory,
            PaymentPort payments) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
    }

    @Transactional
    public OrderId handle(PlaceOrderCommand command) {
        Order order = Order.place(command.items(), command.customerId());
        inventory.reserve(order.items());
        payments.authorize(order.id(), order.total());
        orders.save(order);
        return order.id();
    }
}
```

```java
@Service
public class CancelOrderService {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentPort payments;

    public CancelOrderService(
            OrderRepository orders,
            InventoryPort inventory,
            PaymentPort payments) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
    }

    @Transactional
    public void handle(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);
        order.cancel();
        inventory.release(order.items());
        payments.requestRefund(order.id());
        orders.save(order);
    }
}
```

This is illustrative code; a real system needs to handle outcomes and errors from external services, as well as decide how to coordinate local transactions with payments or inventory. Calling an external service inside `@Transactional` does not turn a distributed system into a single ACID transaction. Appropriate timeouts, retries, idempotency, or compensating workflows must be designed when business needs require them.

After splitting, each service has a clearer goal and keeps only the collaborators needed for that goal. If two services genuinely share a common fee-calculation policy, that policy can live in the domain model or a clearly responsible collaborator. There is no need to create `CalculateFeeService` just to wrap a simple call if there is no independent boundary or policy.

## 6. Avoiding Both Extremes in New Designs

Before adding a class, describe the use case in one sentence: "When [actor/process] requests [goal], the system [outcome]". Then list the rules, data, and ports the use case needs. One application service can orchestrate those steps; parts with dedicated policies go into the domain or appropriate collaborators.

When a service begins growing, examine:

1. Which methods serve different goals?
2. Is there a group of operations that changes for a different reason or requires different collaborators?
3. Are there rules that belong in the domain model instead of the application service?
4. Are there steps that merely forward without adding meaning and can be merged?
5. After splitting, can a reader recognize the use case flow from names and entry points?

Keeping related steps inside the same use case lets readers see the orchestration sequence. Split out a collaborator when there is a clear responsibility, a meaningful policy, a technical integration, or an independent testing need. A service does not need to be as tiny as possible; it needs to be focused and easy to understand.

## 7. Testing as a Lens on Boundaries

Well-chosen boundaries keep tests focused on the behavior to protect:

- Domain tests verify `Order` disallows invalid state transitions or incorrect total calculations.
- `PlaceOrderService` tests verify the use case calls ports in the right sequence and persists the needed results.
- `CancelOrderService` tests verify cancellation conditions, stock release, and refund requests.
- Adapter integration tests verify repositories, payment adapters, or inventory adapters communicate properly with external systems.

If testing one service requires creating dozens of mocks for unrelated operations, examine whether the service holds too many goals. If testing one use case requires wiring multiple forwarding-only classes to verify simple behavior, examine whether boundaries are over-fragmented. These are signals to investigate, not mechanical rules: a genuinely complex workflow may truly need multiple collaborators.

## Self-Check

1. Why are line count or dependency count insufficient to conclude an application service is oversized?
2. `ValidateOrderService` only calls one validator and is only used by `PlaceOrderService`. What additional reasons would make extracting this class meaningful?
3. Why can `PlaceOrder` and `CancelOrder` usually be two separate use cases even though both operate on `Order`?
4. When one service both orchestrates multiple operations and contains state-transition rules, which responsibilities should be considered for application vs. domain?
5. How can splitting one use case into multiple services affect transaction boundaries and testing?
