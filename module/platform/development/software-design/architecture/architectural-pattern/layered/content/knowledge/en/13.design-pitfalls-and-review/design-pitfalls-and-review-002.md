# Avoiding God Services and Pass-Through Middle Layers

In a layered application, `Service` classes are often the easiest place for responsibilities to accumulate. A service that initially handles one use case can gradually take on creating, editing, cancelling, searching, reporting, sending emails, and integrating payments. The result is a class that knows too much about too many parts of the system, is hard to test, and where a change in one feature can break another.

At the opposite extreme, some applications create too many intermediate layers where each class merely forwards calls to the next without introducing a meaningful boundary, policy, or transformation. Processing paths become longer and navigation becomes harder, while actual dependencies remain unchanged.

These two problems often appear together when a team interprets layered architecture as requiring a class for every operation or a fixed number of layers. Layered architecture aims to separate presentation responsibilities, use case orchestration, business rules, and data access. The number of classes and the thickness of each layer should reflect the actual needs of the system.

## 1. Identifying a God Service

A God Service (or God Class) is not defined solely by line count. A class with many lines can still have a clear responsibility; conversely, a short class can hold orchestration control over many unrelated parts. Look at the cohesion of responsibilities and the reasons that force the class to change.

Common symptoms:

- One class contains methods for many different use cases, such as placing orders, cancelling orders, refunds, searching, exporting reports, and sending notifications.
- The constructor accepts too many dependencies across unrelated areas: order, customer, inventory, payment, email, file storage, reporting, and configuration repositories.
- Many methods contain large conditional branches based on status, customer type, or transaction type; similar rules are duplicated across branches.
- A minor change in inventory or payment policy forces modifying a class that also contains read and reporting logic.
- Unit tests have to mock a large number of dependencies, set up complex data, and often only verify a small branch of the class.
- Different teams edit the same class simultaneously, causing merge conflicts and making it unclear who owns which rules.

Example of a service tending to become a central dumping ground:

```java
@Service
class OrderService {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final EmailPort email;
    private final ReportRepository reports;
    private final FileStoragePort files;

    OrderService(
            OrderRepository orders,
            CustomerRepository customers,
            InventoryPort inventory,
            PaymentPort payments,
            EmailPort email,
            ReportRepository reports,
            FileStoragePort files) {
        this.orders = orders;
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.email = email;
        this.reports = reports;
        this.files = files;
    }

    // placeOrder(), cancelOrder(), refund(), search(), exportReport(), ...
}
```

A service having many dependencies does not automatically prove a bad design. However, if those dependencies serve independent use cases, the class has multiple reasons to change and its responsibility boundaries are no longer clear. That is a signal to reconsider how behavior is grouped.

## 2. Separating Responsibilities by Use Case and Business Concept

In a layered architecture, each part should hold the appropriate kind of decision:

| Part | Should Be Responsible For | Should Not Become a Place For |
|---|---|---|
| Presentation/controller | HTTP, boundary input validation, request/response conversion and status codes | Business rules or SQL queries |
| Application service | Orchestrating a use case, calling ports and domain behavior, defining transaction boundaries | All calculations and business invariants for every feature |
| Domain model/domain service | Invariants, behavior, and policies with business meaning | HTTP, JPA, sending emails, or protocol details |
| Infrastructure adapter | Performing I/O via JPA, JDBC, HTTP, SMTP, file/object storage | Business decisions on whether placing/cancelling/refunding is allowed |

A commonly useful organization is grouping application services by action or use case: `PlaceOrderService`, `CancelOrderService`, `GetOrderDetailsService`. The class name tells you what it orchestrates. However, there is no need to create a separate class for every single line of code. If several small operations belong to the same use case, share the same reason to change, and are easy to understand side by side, they can live in the same class.

For example, placing and cancelling an order can be separated because they have different workflows, dependencies, and policies:

```java
@Service
class PlaceOrderService {
    private final ProductRepository products;
    private final OrderRepository orders;
    private final InventoryPort inventory;

    PlaceOrderService(
            ProductRepository products,
            OrderRepository orders,
            InventoryPort inventory) {
        this.products = products;
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public OrderId place(PlaceOrderCommand command) {
        var product = products.findSellableById(command.productId())
                .orElseThrow(ProductNotAvailableException::new);

        inventory.reserve(product.id(), command.quantity());

        var order = Order.place(
                command.customerId(), product, command.quantity());
        orders.save(order);
        return order.id();
    }
}
```

```java
@Service
class CancelOrderService {
    private final OrderRepository orders;
    private final RefundPort refunds;
    private final InventoryPort inventory;

    CancelOrderService(
            OrderRepository orders,
            RefundPort refunds,
            InventoryPort inventory) {
        this.orders = orders;
        this.refunds = refunds;
        this.inventory = inventory;
    }

    @Transactional
    public void cancel(CancelOrderCommand command) {
        var order = orders.findById(command.orderId())
                .orElseThrow(OrderNotFoundException::new);

        var cancellation = order.cancel(command.reason());
        if (cancellation.requiresRefund()) {
            refunds.request(cancellation.paymentReference(), cancellation.refundAmount());
        }
        inventory.release(order.productId(), order.quantity());
        orders.save(order);
    }
}
```

This is illustrative code demonstrating use case boundaries, omitting error handling and certain integration details. Both services can share repositories and ports, without having to be lumped into a single `OrderService` just because they both operate on orders. In a real system, calling an external refund or inventory gateway does not become an atomic part of the database transaction merely because of `@Transactional`; retry, idempotency, outbox, or compensation workflows must be designed according to consistency requirements.

## 3. Moving Rules Back to Their Rightful Owner

Splitting a large service into multiple application services will not fully solve the problem if all rules still reside inside the new services. Examine which rules belong to the state of an entity or value object and move behavior to the place that owns that data.

For example, checking whether an order can be cancelled is a rule of the order:

```java
public class Order {
    private OrderStatus status;
    private final List<OrderLine> lines;

    public Cancellation cancel(String reason) {
        if (status == OrderStatus.SHIPPED || status == OrderStatus.CANCELLED) {
            throw new OrderCannotBeCancelledException();
        }

        status = OrderStatus.CANCELLED;
        return Cancellation.from(this, reason);
    }
}
```

The application service loads `Order`, calls `order.cancel(...)`, and then coordinates persistence and related steps. That way, controllers or background jobs cannot bypass invariants just because they invoke a different entry path.

A rule involving multiple objects that does not naturally belong to one entity can live in a domain service or policy. For instance, a shipping fee calculation policy may require membership tier, address, and order total. The domain service expresses that rule; the application service remains responsible for fetching data and deciding when to invoke it.

Do not create an `OrderDomainService` just to forward `order.cancel()` or an `OrderApplicationService` just to call `OrderRepository.save()`. When behavior naturally belongs to an entity, let the entity perform it. When an operation is purely I/O, the repository adapter performs it. A service should exist when it orchestrates a use case or expresses a meaningful domain rule.

## 4. Identifying Pass-Through Middle Layers

A pass-through layer typically receives parameters, calls another class with the same parameters, receives the result, and returns it unchanged. If multiple consecutive layers do this, the call path of a request becomes long without adding any responsibility.

Example:

```java
@RestController
class OrderController {
    private final OrderFacade facade;

    @GetMapping("/orders/{id}")
    OrderResponse get(@PathVariable UUID id) {
        return facade.get(id);
    }
}

@Service
class OrderFacade {
    private final OrderService service;

    OrderFacade(OrderService service) {
        this.service = service;
    }

    OrderResponse get(UUID id) {
        return service.get(id);
    }
}

@Service
class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderResponse get(UUID id) {
        return repository.findById(id)
                .map(OrderResponse::from)
                .orElseThrow(OrderNotFoundException::new);
    }
}
```

If `OrderFacade` applies no policy, performs no contract translation, orchestrates no additional use case, and creates no independent boundary, it only adds an extra navigation step. This class can be removed so the controller calls the application service directly.

However, do not equate a thin class with a useless class. A controller is typically thin because its responsibility is translating the HTTP protocol to a use case; a repository adapter can be thin because its responsibility is implementing a port using JPA; an application service may be only a few lines long yet still be meaningful because it defines transaction scope or step ordering. Code length is not the sole criterion.

## 5. When Does a Middle Layer Have Value?

A forwarding layer may be worth keeping if it provides one of the following values:

| Value | Example | Why Keeping the Layer Helps |
|---|---|---|
| Stable communication boundary | Controller calls `GetOrderUseCase`, adapter implements `OrderRepository` | The caller does not depend on technology or implementation details |
| Model translation | HTTP request DTO to command; JPA entity to domain object | Each layer keeps data types suited to its responsibility |
| Use case orchestration | Load order, check policy, request refund, and save result | There is a single place expressing the sequence and errors of the use case |
| Shared policy | Check access permissions, normalize input, or apply tenant scope | Multiple entry points follow the same rule |
| Transaction boundary | `@Transactional` wrapping read/mutate/save operations | The consistency scope of the use case is clearly expressed |
| Substitutability and testability | Port for payment gateway or shipping system | Adapters can be swapped and use cases tested without calling real systems |
| Observability or resource protection | Timeout, retry, metrics, tracing, or circuit breaker at the adapter | Technical concerns are centralized in the right place |

For example, `OrderRepository` might only have `findById` and `save`, yet the interface still has value if it is a contract owned by the application while `JpaOrderRepositoryAdapter` translates entities and performs persistence. Conversely, if `OrderService` merely calls `repository.findById(id)` and returns the raw entity without any policy or use case contract, check whether the controller is directly depending on the persistence model or whether the service exists solely to rename a method.

## 6. Do Not Accidentally Remove Presentation and Data Access Boundaries

A thin controller is not a pass-through layer to eliminate. The controller receives requests, validates input structure, extracts authentication info, invokes the use case, and maps the result to HTTP. It is the boundary between external protocols and the application. Containing no business rules is a good sign.

Similarly, a repository adapter may forward a call from a port to a Spring Data repository. That forwarding can be necessary to map between domain models and entities, add tenant filters, handle queries, or hide storage technology. If there is no difference and sharing one interface causes no harm, simplification can be considered, but layer dependencies must be evaluated before removing an adapter.

Do not create `Manager`, `Helper`, `Facade`, `Delegate`, or `Processor` classes merely because the names sound structured. Describe the specific responsibility in class and method names. `PlaceOrderService` indicates the use case; `OrderJpaAdapter` indicates the technology and role; `OrderManager` does not tell the reader what it manages.

## 7. Refactoring a God Service Step by Step

Splitting a large service is safer when starting from existing behavior and preserving external contracts initially:

1. **List use cases and dependencies.** Group methods by actual actions, recording the data and systems each group uses.
2. **Locate business rules.** Identify invariants belonging to entities/value objects and policies spanning multiple concepts; do not copy them into the new services.
3. **Choose one use case to extract first.** Prioritize parts with clear boundaries, low cross-dependencies, and existing test coverage.
4. **Create the new application service.** Move the orchestration of the use case, preserving business ordering and error handling.
5. **Move behavior to the domain where appropriate.** Replace code that mutates fields directly with methods that enforce invariants.
6. **Update the composition root or dependency injection.** Have controllers, jobs, or message handlers call the new use case.
7. **Delete old methods once all callers have migrated.** Do not keep two parallel execution paths around long-term if their behavior can diverge.
8. **Repeat per responsibility group.** Avoid one massive refactor that changes many use cases simultaneously and is hard to control.

If a temporary API must be maintained for legacy callers, a compatibility facade forwarding to the new use case can be used. Treat it as a time-boxed transition step with an owner and a removal plan. If the facade stays permanently with no remaining distinct role, it becomes a pass-through layer.

## 8. Before and After Refactoring Example

Suppose `OrderService` initially contains `place`, `cancel`, `search`, and `export`. Upon review, we observe:

| Old Behavior | New Responsibility | Reason |
|---|---|---|
| `place()` | `PlaceOrderService` + `Order.place()` | Orchestrates order placement and protects order invariants |
| `cancel()` | `CancelOrderService` + `Order.cancel()` | Cancellation workflow differs from placement; may trigger refunds and release inventory |
| `search()` | `SearchOrdersService` and query port | Read queries have dedicated filtering/pagination; no need to load aggregates if only displaying projections |
| `export()` | `ExportOrdersService` and file/report adapter | Report export is a separate use case depending on format and file destination |

After splitting, use cases can still share `OrderRepository`, `OrderPolicy`, or a meaningful calculation component. The goal is not to eliminate all sharing, but to place shared parts where the concept is owned and keep each use case focused on a single objective.

If two use cases always change together, share the same policies, and differ only in method name, splitting them may fragment the code unnecessarily. In that case, a single application service with a cohesive group of related behaviors remains reasonable. Decisions should be based on cohesion, reasons to change, and use case independence.

## 9. Testing to Confirm Boundaries After Refactoring

After splitting classes, verify both behavior and the new structure:

| Test Level | What to Verify | Example |
|---|---|---|
| Domain unit tests | Invariants and behavior independent of I/O | Shipped orders cannot be cancelled; line item quantity must be valid |
| Application unit tests | Orchestration order and use case branches | Order cancellation requests a refund exactly once when status permits |
| Controller tests | HTTP contract, validation, and error mapping | Invalid request returns `400`, missing order returns `404` |
| Adapter integration tests | Translation and integration with real technology | JPA adapter saves/loads the aggregate properly |
| Architecture tests | Dependencies flow in the right direction, no forbidden packages | Application does not import infrastructure; controllers do not call repository adapters |

Application service tests should not have to mock dozens of dependencies just to verify a simple use case. If a test requires many mocks, examine whether the use case is orchestrating too much or whether ports are designed too broadly. However, mock count is not an absolute metric: a use case that genuinely coordinates multiple systems can reasonably have multiple collaborators.

Architecture tests like ArchUnit can help enforce rules: controllers depend on use cases, domain does not depend on Spring or persistence, and application does not depend on concrete adapters. These checks complement unit/integration tests; they do not replace verifying business outcomes.

## 10. Questions for Design Review

When reviewing a new service or middle layer, ask:

1. Which use case or business concept does this class serve? Does the class name clearly state that responsibility?
2. What independent reasons could force this class to change? Do its methods share one goal and the same group of dependencies?
3. Which rules belonging to entities/value objects currently sit in the service or controller?
4. Does the middle layer translate contracts, orchestrate, enforce policy, define transactions, or provide a substitution point?
5. If this class were removed, would callers have to know technology details or take on additional responsibilities?
6. If this class is kept, does it introduce an extra navigation step without adding any value?
7. Can the use case and domain be tested at the right boundary without booting the entire application?

| Symptom | Direction to Examine |
|---|---|
| One service has multiple unrelated use case groups and dense dependencies | Split by use case or capability with clear cohesion |
| Application service contains many rules manipulating entity state | Move behavior to the appropriate domain model or domain policy |
| Controller calls repositories directly and coordinates multiple steps itself | Introduce an application service responsible for orchestration |
| Multiple layers merely receive and forward the same parameters/results | Consider merging or removing layers that provide no useful boundary |
| Thin adapter implementing a port and translating models | Usually worth keeping because it protects the infrastructure boundary |
| Thin service defining a transaction and orchestrating a use case | Can be kept; thinness does not negate the value of the responsibility |

## 11. Balancing Concentration and Fragmentation

A good design is not the one with the fewest or the most classes. A God Service makes multiple responsibilities depend on a single point; too many forwarding layers force readers to traverse many classes without learning anything new. Both make changes unpredictable.

Group code by reason to change and the concept it serves. Keep controllers focused on protocol, application services on use cases, domain models protecting rules, and adapters performing I/O. Introduce a middle layer when it expresses a useful contract, translation, orchestration, or policy. When a class only forwards calls, consider removing it; when a class shoulders multiple independent goals, split it by responsibility.

In a layered architecture, what matters is that every boundary helps readers know where each decision belongs and which parts a change may affect. When reviewing and refactoring by these criteria, the codebase can maintain a clear structure without turning every operation into a long chain of services or cramming the entire application into a single class.
