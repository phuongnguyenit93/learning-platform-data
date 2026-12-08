# Existing System Refactoring

## Splitting Overloaded Services by Business Behavior

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — **Learning Software Organization with Layered Architecture** — an application-layer service can grow steadily as features are added over time. Initially it handles a single use case; later the team adds order cancellation, refunds, shipping, invoicing, and notifications to the same class because all operations relate to orders. The result is a service with many reasons to change, many dependencies, and complex conditional branches that are hard to control.

A sustainable way to improve it is to split the service by **business behavior**: group operations that serve the same goal, share the same policies, and change at the same cadence; separate behaviors that have distinct goals or conditions. The split must preserve existing behavior, data boundaries, and transactions while remaining incrementally deployable in a running system.

This lesson explains how to recognize an overloaded service, discover behavior groups, design new services, and migrate safely in Java/Spring. The goal is not to maximize class count, but to give each use case an entry point, responsibility, and collaborators that are easy to understand.

## 1. Recognizing a service handling too many behaviors

A large class is not necessarily an overloaded service. Examine **the reasons it changes**, the business goals it fulfills, and the policies it must know.

Suppose a legacy system has an `OrderService` with these methods:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final ShippingPort shipping;
    private final InvoicePort invoices;
    private final NotificationPort notifications;

    public OrderId place(PlaceOrderCommand command) { /* ... */ }
    public void cancel(CancelOrderCommand command) { /* ... */ }
    public void refund(RefundCommand command) { /* ... */ }
    public void dispatch(DispatchCommand command) { /* ... */ }
    public void changeAddress(ChangeAddressCommand command) { /* ... */ }
    public void issueInvoice(InvoiceCommand command) { /* ... */ }
    public void resendInvoice(InvoiceCommand command) { /* ... */ }
}
```

This service may be handling several distinct behaviors:

| Behavior | Business goal | Typically involved policies/collaborators |
| --- | --- | --- |
| Place order | Create a valid order and confirm purchase request | Pricing, inventory, payment, saving order |
| Cancel order | Transition order to a cancellable state | Owner, status, deadline, releasing inventory |
| Refund | Return an eligible collected amount | Payment transaction, captured amount, refund history |
| Dispatch | Hand over order to carrier | Packaging, address, carrier, order status |
| Change address | Update delivery point while still allowed | Shipping status, address verification |
| Issue invoice | Generate regulatory document | Tax details, invoice template, invoice provider |

Signals indicating the class deserves scrutiny:

- Public methods serve different goals and can change independently.
- Each group of methods needs a different subset of dependencies; changing one integration forces unrelated parts inside the class to recompile or retest.
- Heavy branching on `action`, `operationType`, or status decides which workflow to run.
- One operation must know policies belonging to other behaviors even though it does not need them to fulfill its own goal.
- Testing one use case requires setting up many unrelated mocks and test data.
- Bugs or changes in one behavior frequently affect other behaviors in the same class.

Counting lines, methods, or dependencies is only an initial signal. A complex order-placement use case may need many collaborators while still being one focused responsibility. Conversely, a short class can bundle two unrelated policies.

## 2. Finding boundaries through business behavior

Do not start by moving each method into a new class. First understand what users or external systems want to achieve, which conditions must hold, and which data is mutated.

### Mapping existing behaviors

For each active public method or entry point, record:

1. **Actor and goal:** who requests the operation and what business outcome must be achieved?
2. **Preconditions:** which state, permissions, and data must exist?
3. **Decision rules:** which policies decide whether the operation is allowed or rejected?
4. **Mutated data:** which aggregate, table, or resource is updated?
5. **Side effects:** does it call payment, inventory, shipping, emit events, or send notifications?
6. **Consistency:** which steps must succeed/fail together in one transaction, and which are external processes?
7. **Reasons to change:** do rule changes for this behavior usually happen alongside other behaviors?

For example, `cancel` and `refund` both relate to money, yet they are not necessarily the same behavior. Cancelling an order decides whether the order may still proceed; refunding decides and executes returning a collected payment. Sometimes an unpaid order is cancelled without a refund; sometimes a partial refund occurs without cancelling the order. Both behaviors may coordinate, yet each retains its own goal and policies.

### Grouping by reasons to change and invariants

Operations belong near each other when they:

- Serve the same business goal or a workflow that cannot be understood in isolation.
- Protect the same set of invariants and states.
- Typically change together due to the same policy.
- Share similar transaction boundaries and data ownership.

Operations should be considered for splitting when their goals, policies, dependencies, or rates of change differ. For example, `issueInvoice` and `resendInvoice` may belong in the same invoicing group because they share the invoice provider contract and document policy. `place` and `cancel` may be two separate use cases even though both operate on `Order`.

An initial grouping table might look like this:

| Proposed service group | Methods from legacy service | Primary responsibility |
| --- | --- | --- |
| `PlaceOrderService` | `place` | Orchestrate order creation and confirmation |
| `CancelOrderService` | `cancel` | Check eligibility and cancel order |
| `RefundOrderService` | `refund` | Orchestrate refund workflow |
| `FulfillOrderService` | `dispatch`, possibly part of `changeAddress` | Prepare and hand over order for shipping |
| `InvoiceService` | `issueInvoice`, `resendInvoice` | Issue and resend invoices |

This is only an initial hypothesis. While investigating the domain, `changeAddress` might belong in an independent use case if it has distinct rules; `dispatch` might need to separate preparation and handover if they have different lifecycles. Let behaviors and invariants decide boundaries—not class names chosen upfront.

## 3. Distinguishing orchestration services from domain objects

When splitting a large service, do not move all legacy code into multiple application services and leave complex business rules inside each service.

- **Application service** accepts use case requests, loads needed data, invokes domain models or policies, coordinates ports, and defines transaction boundaries.
- **Domain model** protects invariants and decides valid state transitions of business objects.
- **Domain service/policy** holds meaningful business rules that do not naturally belong to one specific entity.
- **Infrastructure adapter** communicates with JPA, HTTP clients, message brokers, or external providers.

For example, `CancelOrderService` orchestrates loading and saving the order; `Order.cancelBy(...)` decides whether the order can be cancelled. Services should not directly mutate the `status` field in multiple places when the domain model can protect that transition.

```java
public class Order {
    private OrderStatus status;
    private final CustomerId customerId;

    public void cancelBy(CustomerId actor) {
        if (!customerId.equals(actor)) {
            throw new OrderAccessDeniedException();
        }
        if (status != OrderStatus.PLACED) {
            throw new OrderCannotBeCancelledException(status);
        }
        status = OrderStatus.CANCELLED;
    }
}
```

```java
@Service
public class CancelOrderService {
    private final OrderRepository orders;

    public CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void handle(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.cancelBy(command.customerId());
        orders.save(order);
    }
}
```

This illustrative snippet omits constructors and mapping details. If cancellation deadlines, customer-tier policies, or refund rules are more complex, a dedicated domain policy/service can be introduced and called explicitly from the use case.

## 4. Splitting incrementally without changing external behavior

In an active system, controllers, background jobs, or other modules may already call `OrderService`. Renaming the class or changing public signatures immediately can break many callers at once. A safe migration strategy is to retain a compatible façade while migrating callers.

### Step 1: Protect current behavior

Before making changes, create characterization tests for active flows. These tests describe current outcomes, including success cases, business errors, and important side effects. You do not need to record every implementation detail; protect the contracts callers rely on.

For example, for order cancellation:

- An order in a cancellable state owned by the requester transitions to `CANCELLED`.
- An already shipped order or one not owned by the requester is rejected.
- On successful cancellation, inventory is released according to current policy.
- No cancellation notification is emitted if cancellation fails.

If the legacy system has unclear behavior or bugs that callers rely on, explicitly decide whether that is a contract to preserve or a bug to fix in a separate change. Avoid accidentally mixing structural refactoring with major business changes.

### Step 2: Create a new service for a clearly bounded behavior

Pick a behavior with a small scope, easily identifiable callers, and sufficient existing test coverage. Move orchestration for that behavior into the new service. Do not move helpers simply because they sit next to the extracted method; determine which behavior each helper belongs to or whether it is a shared component with a stable contract.

### Step 3: Keep the old façade and delegate

If `OrderService` is an API used by many callers, keep the old methods and delegate to the new services:

```java
@Service
@Deprecated(forRemoval = false)
public class OrderService {
    private final PlaceOrderService placeOrder;
    private final CancelOrderService cancelOrder;
    private final RefundOrderService refundOrder;

    public OrderService(
            PlaceOrderService placeOrder,
            CancelOrderService cancelOrder,
            RefundOrderService refundOrder) {
        this.placeOrder = placeOrder;
        this.cancelOrder = cancelOrder;
        this.refundOrder = refundOrder;
    }

    public OrderId place(PlaceOrderCommand command) {
        return placeOrder.handle(command);
    }

    public void cancel(CancelOrderCommand command) {
        cancelOrder.handle(command);
    }

    public void refund(RefundCommand command) {
        refundOrder.handle(command);
    }
}
```

This façade lets existing callers keep working while new callers depend directly on behavior-focused services. The illustrative code shows only three representative methods; in practice, maintain actual signatures, return types, exceptions, and compatibility rules. `@Deprecated` signals callers to migrate gradually rather than requiring immediate deletion.

### Step 4: Migrate callers in batches

Migrate controllers, schedulers, or consumers one batch at a time to the new services. After each batch, run relevant tests and observe logs/metrics if available. Once no callers use the façade, plan its removal in a separate change after confirming no external integration depends on it.

```text
Before:
Controller / Job / Consumer
            |
            v
        OrderService
       /     |      \
    place  cancel  refund

During transition:
Legacy Controller / Job / Consumer -> OrderService (façade)
New Controller / Job / Consumer    -> PlaceOrderService / CancelOrderService / RefundOrderService
                                         |                |                 |
                                         +----------------+-----------------+
                                                          v
                                            Domain + Repository + Ports

After migrating all callers:
Controller / Job / Consumer -> behavior-based services
```

## 5. Preserving transaction boundaries and side effects

Splitting a service can accidentally alter how transactions open or close. Before splitting, identify which operations the current transaction spans, which errors trigger rollback, and which side effects occur before commit.

For example, if `OrderService.place()` previously called a repository and saved the order within one transaction, the new service must preserve an equivalent boundary. If the façade has `@Transactional` and the delegated service also has `@Transactional`, understand Spring propagation and proxies; do not assume two annotations create two independent transactions or automatically raise isolation.

Do not make transactions overly broad just because all behaviors used to sit in one class. Conversely, do not split an atomic workflow into multiple independent transactions without designing recovery mechanisms.

Calls to external systems such as payment, shipping, or email do not participate in standard database transactions. If a workflow must coordinate multiple systems, consider:

- Writing internal state and an outbox event in the same transaction, then having a worker publish the event after commit.
- Using idempotency keys to handle duplicate requests.
- Using sagas or compensating actions when multi-step workflows can fail partway through.
- Letting the behavior-focused service own retry and error policies suited to that use case.

When separating `cancel` and `refund`, clarify whether cancelling an order automatically creates a refund request. If so, `CancelOrderService` may coordinate a workflow that includes requesting a refund or emitting an event for the refund workflow; however, do not secretly invoke `RefundOrderService` through a circular dependency chain. Choose a clear orchestration direction and record intermediate states if the workflow is asynchronous.

## 6. Handling shared logic after splitting

After splitting by behavior, duplicated code may surface. Do not immediately dump everything into a new `CommonOrderService`, because that class easily becomes the next overloaded service.

Classify shared parts instead:

| Kind of shared code | Appropriate treatment |
| --- | --- |
| Common `Order` business rules | Place in clearly named entities, value objects, or domain policies |
| Aggregate querying and saving | Place in repositories/ports and data adapters |
| Data transformation | Mappers at the boundary owning both data types |
| Technical provider integration | Dedicated adapter implementing a port |
| Pure, policy-free utilities | Small, stateless helpers if they genuinely reduce duplication and improve clarity |
| Workflow invoked by multiple use cases | Extract a collaborator with a clear goal and contract; consider whether it is its own use case |

For example, many behaviors may need to load an `Order` by ID. The repository is the right place to provide that lookup; do not create a `LoadOrderService` that merely wraps `findById` if it carries no independent policy or boundary. Likewise, a date-formatting function does not become an application service just because multiple services use it.

If multiple behaviors share a domain rule, keep the rule where it is owned to avoid duplication. If they merely happen to have a few similar lines of code with different semantics, keeping them separate can be clearer than a generic abstraction.

## 7. Testing after splitting services

Tests must verify that behavior remains intact and that new boundaries are meaningful:

- **Characterization tests:** protect key outcomes and side effects before refactoring.
- **Domain unit tests:** verify invariants and state transitions on `Order`, `Money`, or policies.
- **Unit tests per application service:** verify each service coordinates the right collaborators, handles errors, and persists data according to its behavior.
- **Adapter integration tests:** verify repositories, transactions, payment adapters, or shipping adapters work with real technology.
- **Contract tests for façade/callers:** verify legacy APIs still return compatible results and errors during migration.
- **Regression tests:** exercise related order placement, cancellation, refund, shipping, and invoicing flows to catch cross-cutting effects.

Do not check only that each new class was called. Tests must verify business outcomes: order status, amounts, inventory, emitted events, and failure handling when a step breaks. When changing transactions or external integrations, include tests for commit/rollback, retries, and duplicate side effects.

## 8. Splitting approaches that cause problems

### Splitting by method count

Turning every method into its own class without distinct responsibilities creates pass-through layers. Readers have to open many files to understand a simple behavior, while dependencies remain unchanged.

### Splitting by technology instead of behavior

Creating `OrderDatabaseService`, `OrderHttpService`, and `OrderValidationService` groups code by tool, but fails to clarify who owns placing, cancelling, or refunding business logic. Technology usually belongs in adapters/infrastructure; application services should reflect use case goals.

### Sharing mutable state across services

Do not turn one big service into several small services that mutate a shared state object or depend on an implicit call order. Each use case should accept clear inputs and load/validate needed state within an appropriate transaction.

### Creating circular dependencies

If `CancelOrderService` calls `RefundOrderService` and `RefundOrderService` calls `CancelOrderService`, responsibility boundaries are unclear. Decide which service orchestrates the higher-level workflow, or move a shared policy/port into an appropriate place. Do not solve this by injecting services into each other or using a service locator.

### Changing business rules at the same time as refactoring

If you split classes while simultaneously changing refund policies, cancellation deadlines, and shipping statuses, failing tests become hard to diagnose. Prefer behavior-preserving refactoring; perform business changes separately with dedicated tests and reviews, unless fixing a bug required to preserve an identified contract.

## 9. Step-by-step workflow in an existing system

A roadmap that can be applied across pull requests:

1. Identify a service showing signs of overload and list all callers of relevant behaviors using code search tools.
2. Document each behavior's goal, preconditions, data, transactions, and side effects.
3. Write characterization tests for critical flows and clearly define behaviors to preserve.
4. Group by policy and reason to change; select one small, well-bounded group to extract first.
5. Create the new application service, move orchestration logic, and push rules into domain/policies where appropriate.
6. Keep the old façade if needed, delegating to the new service so existing callers are unaffected.
7. Migrate callers step by step, run regression/integration tests, and monitor behavior in an appropriate environment.
8. Remove the legacy façade or abstraction once no callers remain and evidence shows removal is safe.

After each step, inspect the dependency graph: does the new service depend on the presentation layer or concrete adapters? Do two services form a cycle? Is a repository or domain policy placed in the wrong layer? New boundaries should make dependency direction and business goals easier to read.

## Self-check

1. Why should you not split a large `OrderService` by moving every method into its own class without analyzing behavior?
2. `cancel` and `refund` both involve orders and money. Which questions help determine that they are two separate behaviors?
3. What do characterization tests protect during an existing system refactoring?
4. Why does keeping an old façade and delegating to new services enable safe caller migration?
5. When splitting services, which aspects of transactions and external side effects must be re-checked?
6. If two new services call each other, how should boundaries or orchestration direction be reconsidered?
