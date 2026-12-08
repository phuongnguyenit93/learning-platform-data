# Detecting Cyclic Dependencies, Unauthorized Layer Bypasses, and Persistence Model Leakage

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module — **Learning to organize software using a layered architecture**, in the **Design Pitfalls and Review** chapter. When reviewing a layered system, three symptoms to watch out for are cyclic dependencies between packages or modules, unauthorized shortcut access paths across defined boundaries, and persistence models leaking into other layers. They often appear together: one module directly accesses another module's repository, then reuses JPA entities as the data exchange format, making boundaries hard to change and hard to test.

The goal of a review is not to prohibit every relationship between components. The goal is to determine who owns which responsibilities, who is allowed to depend on which contracts, and what data is permitted to cross each boundary. A design can have a different number of layers or modules depending on scale; what matters is that dependency rules are consistent, easy to explain, and verifiable.

## 1. Identifying Cyclic Dependencies

**Source-code dependency** occurs when a package, module, or class needs to know the types/APIs of another component in order to compile. If A depends on B, denote it as A → B. A chain A → B → C → A forms a cycle: there is no independent starting point when considering that group of components as a whole.

For example, the orders module needs to check inventory before confirming; the inventory module imports the order class to update status:

~~~text
orders.application  ───────> inventory.application
       ^                             |
       |                             |
       └─────────────────────────────┘
~~~

Or at the package level:

~~~java
// orders/application/OrderService.java
import com.example.shop.inventory.InventoryService;

public class OrderService {
    private final InventoryService inventory;
    // ...
}
~~~

~~~java
// inventory/application/InventoryService.java
import com.example.shop.orders.Order;

public class InventoryService {
    public void reserve(Order order) {
        // read order data to reserve stock
    }
}
~~~

In this example, the orders application layer needs `InventoryService`, while inventory needs the `Order` type owned by orders. The two modules are therefore forced to know each other's internal structure. A change in `Order` can force the inventory module to recompile or adapt; a change in inventory can also impact `OrderService`.

### Distinguishing Source-Code Cycles from Call Cycles

Not every runtime call cycle is a source-code dependency cycle:

- **Source-code cycle:** package or module A references B, while B references A. It intertwines build and change boundaries.
- **Call cycle:** in a runtime flow, A calls B and then B calls back into A. It can cause unintended recursion, hard-to-trace execution, or processing loops.
- **Data cycle:** records or events reference one another, or two processes wait on each other's data. This must be analyzed separately according to data and workflow semantics.

A callback can create a call back into the originating component without creating a source-code dependency cycle, if the callback is expressed via an interface owned by the caller. Conversely, two packages can have a cyclic dependency even if a single request does not traverse both directions. When reviewing, clarify which kind of graph you are inspecting.

### Why Cyclic Dependencies Cause Trouble

- **Propagating changes:** modifying a type or contract in one module can drag the other module along.
- **Hard to test in isolation:** instantiating one module often requires standing up the other module or mocking many classes.
- **Hard to reuse:** one module cannot easily be used in another application because it pulls in the rest of the cycle.
- **Complex builds and distribution:** modules may not compile independently; in some build systems, dependency cycles are rejected immediately.
- **Unclear ownership:** two modules appear to jointly own parts of a rule or data, making it hard for the team to decide where to make edits.

Not every bidirectional relationship at the business level is wrong. Two concepts can relate to each other in the domain. What should be avoided is letting the source code of modules depend directly on each other to the point where boundaries and ownership cannot be determined.

## 2. How to Find Dependency Cycles

Start from the actual structure, not just package names:

1. Identify which packages or modules are under review and the intended dependency rules.
2. Trace imports, fields, constructor parameters, method signatures, `extends`/`implements`, and build configurations.
3. Draw arrows from the consumer to the used type or module.
4. Find paths returning to the starting component; record the shortest cycle and the classes creating it.
5. Check whether the relationship is genuinely necessary or only exists because one module is accessing another module's data or implementation.

Example dependency graph:

~~~mermaid
flowchart LR
    O[Orders] --> I[Inventory]
    I --> O
    P[Payments] --> O
~~~

Here, Orders and Inventory form a strongly connected component: each has a dependency path to the other. Payments only depends on Orders, so it does not form a cycle in this part of the graph.

Dependency analysis tools or architecture tests can be used to detect cycles. With ArchUnit, for example, checking package slices:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class ModuleDependencyTest {
    @ArchTest
    static final ArchRule modulesShouldBeFreeOfCycles =
            slices()
                    .matching("com.example.shop.(*)..")
                    .should()
                    .beFreeOfCycles();
}
~~~

This rule requires slices identified by the package pattern to have no cyclic dependencies. Adjust the package pattern so it matches the actual structure of the application; if the pattern groups classes that do not share a boundary, the result may not reflect the intended architecture. Architecture tests detect source-code relationships according to their configuration; they do not prove that runtime flows or business workflows are correct.

## 3. How to Break Cyclic Dependencies

Do not resolve cycles by arbitrarily moving imports into a shared package or adding an interface for every class. First identify **concept ownership**: which data and rules belong to which module, and what capability the other module actually needs.

### Inverting Dependencies via Contracts

If Orders needs the capability to reserve stock, it can define a port tailored to the use case's needs:

~~~java
// orders/application/InventoryReservation.java
public interface InventoryReservation {
    ReservationResult reserve(
            OrderId orderId,
            List<RequestedItem> items);
}
~~~

The application service only depends on the contract:

~~~java
public class PlaceOrderService {
    private final InventoryReservation inventory;

    public PlaceOrderService(InventoryReservation inventory) {
        this.inventory = inventory;
    }

    public PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.place(command);
        ReservationResult reservation =
                inventory.reserve(order.id(), order.requestedItems());

        if (!reservation.accepted()) {
            return PlaceOrderResult.rejected(reservation.reason());
        }

        // Save order and return result according to use case policy.
        return PlaceOrderResult.accepted(order.id());
    }
}
~~~

The inventory module provides an adapter implementing the port without importing the `Order` class:

~~~java
public class InventoryReservationAdapter
        implements InventoryReservation {
    private final StockReservationService stock;

    public InventoryReservationAdapter(StockReservationService stock) {
        this.stock = stock;
    }

    @Override
    public ReservationResult reserve(
            OrderId orderId,
            List<RequestedItem> items) {
        return stock.reserve(
                new ReservationRequest(orderId.value(), items));
    }
}
~~~

Then, the source-code dependency direction is:

~~~mermaid
flowchart LR
    O[Orders application] --> P[InventoryReservation port]
    I[Inventory adapter] --> P
    I --> S[Inventory domain/service]
~~~

Orders owns the contract because it describes the capability the use case needs. The inventory adapter knows the contract in order to implement it. There is no need for the inventory module to import the `Order` aggregate. In a modular monolith, the composition root can wire the adapter into the port via dependency injection; if modules are split into services, the adapter can become an HTTP or message client.

### Using Events When Two Modules Need Event Notifications

If one module only needs to know what happened, events may fit better than direct calls. For example, Orders publishes `OrderPlaced`; Inventory receives the event and creates a reservation. Inventory then publishes `InventoryReserved` or `InventoryReservationRejected`. Each module owns its own data and communicates through event contracts.

Events reduce direct dependencies but do not eliminate all coupling: event schemas remain contracts to manage, consumers must handle duplicates and ordering, and asynchronous workflows require state for tracking. Do not convert every synchronous call into an event if the caller needs an immediate result to continue making decisions.

### Extracting Shared Concepts When Ownership Is Truly Shared

Sometimes both modules depend on a stable concept that neither module should exclusively own. A small contract or value object can be extracted into an API/shared kernel module. However, the shared module must have a clear scope, be versioned, and not turn into a dumping ground for utility classes. If the shared module depends back on the modules using it, the cycle has only been relocated.

### Re-examining Module Boundaries

If two parts always change together, splitting them into two independent modules may not accurately reflect the business domain. In that case, merging them under a larger module with a clear internal API may be more sensible. The goal is boundaries reflecting ownership and reasons to change, not maximizing module count.

## 4. Identifying Unauthorized Layer Bypasses

A layer bypass occurs when a component skips the responsible API or layer and calls directly into a behind-the-scenes implementation. The path may still work in a single scenario, but it removes the centralized place to check permissions, apply rules, manage transactions, or record side effects.

Example of a controller calling a repository directly:

~~~java
@RestController
public class OrderController {
    private final OrderRepository orders;

    public OrderController(OrderRepository orders) {
        this.orders = orders;
    }

    @PostMapping("/orders/{id}/cancel")
    public void cancel(@PathVariable String id) {
        Order order = orders.findById(new OrderId(id)).orElseThrow();
        order.cancel();
        orders.save(order);
    }
}
~~~

The controller is loading the aggregate, deciding behavior, and saving data itself. If order cancellation rules require permission checks, shipping status checks, refunds, or emitting events, those steps can be skipped or duplicated in another endpoint.

A better path is for the controller to call an application use case:

~~~java
@RestController
public class OrderController {
    private final CancelOrderUseCase cancelOrder;

    public OrderController(CancelOrderUseCase cancelOrder) {
        this.cancelOrder = cancelOrder;
    }

    @PostMapping("/orders/{id}/cancel")
    public void cancel(@PathVariable String id) {
        cancelOrder.handle(new CancelOrderCommand(id));
    }
}
~~~

The application service coordinates the repository and domain:

~~~java
public class CancelOrderService implements CancelOrderUseCase {
    private final OrderRepository orders;

    public CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public void handle(CancelOrderCommand command) {
        Order order = orders.getRequired(new OrderId(command.orderId()));
        order.cancel();
        orders.save(order);
    }
}
~~~

The `order.cancel()` method protects domain invariants. The application service defines the use case boundary and coordinates saving changes. For workflows involving refunds or releasing inventory, the service also coordinates the corresponding ports or initiates a saga process according to policy.

### Common Bypass Symptoms

| Symptom | Risk |
|---|---|
| Controller calls repository/DAO | Skips use cases, permission checks, or workflows |
| Domain calls JPA repositories or HTTP clients directly | Mixes business rules with I/O and frameworks |
| Module A accesses Module B's repositories or tables | Bypasses B's API and data ownership |
| Application calls concrete infrastructure implementations | Hard to swap adapters, test, and maintain dependency direction |
| Background job mutates entities or SQL directly without going through business behavior | May bypass invariants that normal requests still enforce |
| Mapper or serializer loads lazy relationships itself | Hidden queries, unpredictable performance, and unintended data exposure |

Not every call that skips an intermediate layer is wrong. A simple read query may be designed to use a dedicated query service or read model. Compare against the chosen architectural rules and determine which responsibility is being bypassed. An allowed bypass should have a clear rationale, scope, and testing approach.

## 5. Persistence Model Leakage

A **persistence model** consists of the types and structures used to read and write data—for example, JPA entities, MongoDB documents, row mappers, or database schemas. Leakage occurs when these types cross boundaries that do not belong to the receiving layer's responsibility.

Example of a controller returning a JPA entity directly:

~~~java
@GetMapping("/orders/{id}")
public OrderEntity get(@PathVariable Long id) {
    return jpaOrderRepository.findById(id).orElseThrow();
}
~~~

This approach ties the HTTP contract to the database structure. When renaming columns, entity relationships, or fetch strategies, API responses can change unintentionally. Entities can also contain internal fields, lazy relationships, Hibernate proxies, or bidirectional references that cause serialization failures, hidden queries, or exposure of data that should not be public.

Another example is a domain aggregate using JPA annotations and extending a persistence base class. This can be an intentional choice in some simple models, but it makes the domain depend on the persistence framework and can make changing persistence harder. Weigh the acceptable level of coupling rather than assuming every entity must always be separated or always be a JPA entity.

### Distinguishing Model Types

| Model | Purpose | Example |
|---|---|---|
| Request/response DTO | Communication contract with clients | `CreateOrderRequest`, `OrderResponse` |
| Command/query model | Use case inputs and results | `PlaceOrderCommand`, `OrderSummary` |
| Domain model | Behavior, state, and business invariants | `Order`, `OrderLine`, `Money` |
| Persistence model | Mapping data to a database or document store | `OrderEntity`, `OrderRow` |
| Event model | Information published between components | `OrderPlaced` |

Models may share simple values, but they should not default to being the exact same class. They have different reasons to change: APIs change with client contracts; domain changes with business rules; persistence changes with schemas and storage strategies.

### Translating at Boundaries

A persistence adapter can convert JPA entities into domain objects and vice versa:

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value())
                .map(OrderEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        jpa.save(OrderEntity.fromDomain(order));
    }
}
~~~

The controller uses a mapper or factory to convert the use case result into a response:

~~~java
public record OrderResponse(
        String id,
        String status,
        BigDecimal total
) {
    public static OrderResponse from(OrderDetails details) {
        return new OrderResponse(
                details.id(),
                details.status().name(),
                details.total().amount());
    }
}
~~~

A mapper is a place for structural translation, not for executing business rules. If you need to calculate totals or decide whether an order can be cancelled, call the corresponding domain behavior or use case instead of placing that logic in the mapper.

For read queries requiring aggregated data, a dedicated projection/read model can be used instead of loading the entire aggregate. That is not persistence leakage if the returned type is an intentional read contract independent of ORM entities or proxies. Maintain a boundary between internal read types and API responses if they have different lifecycles.

## 6. How to Review All Three Issues Systematically

When reviewing a module or use case flow, proceed in this order:

1. **Identify boundaries:** list layers, modules, public APIs, and the data owned by each module.
2. **Inspect the dependency graph:** find package/module cycles; check whether imports and type references cross boundaries.
3. **Trace runtime calls:** start from controllers, listeners, or jobs; locate where workflows and rules are executed.
4. **Trace data flow:** inspect where requests, commands, domain objects, entities, events, and responses are created or translated.
5. **Check against rules:** identify which call paths bypass application/domain policies and which persistence types leak outward.
6. **Propose root-cause fixes:** transfer contract ownership, introduce ports, use events, adjust module boundaries, or add mappers in the right adapter.
7. **Add automated checks:** architecture tests for dependencies, unit tests for use cases, and integration tests for mapping/persistence.

Do not rely solely on package diagrams. A module might have no direct imports yet still access another module's data via a shared database or native SQL. Therefore, reviews must also inspect data access code, repository configurations, migrations, and exchange contracts.

## 7. Automating Architecture Rules

ArchUnit can check certain package rules. Example:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class LayerRulesTest {
    @ArchTest
    static final ArchRule domainShouldNotDependOnInfrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..");

    @ArchTest
    static final ArchRule controllersShouldNotUseRepositories =
            noClasses()
                    .that().resideInAPackage("..presentation..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure.persistence..");
}
~~~

The rules above are examples. If repository ports live in application, controllers may be allowed to depend on use cases while forbidden from depending on persistence adapters. If the project has a dedicated query path, model it as an allowed read API and enforce checks against that API rather than banning it outright.

Beyond ArchUnit, Java's module system, build module configurations, or visibility rules can prevent implementation access. In a modular monolith, a module test can verify that only public APIs are used by other modules. These checks turn architectural decisions into rules executable in CI.

## 8. Fixes That Easily Create New Problems

- **Moving everything into a `common` package:** can hide dependency cycles inside one large shared module and blur ownership.
- **Creating an interface for every class:** increases abstraction count without creating meaningful contracts; cycles can still persist through the interfaces.
- **Using events for every call:** adds eventual consistency and operational complexity even when a simple synchronous call suffices.
- **Only renaming packages:** new names do not change dependency relationships if imports and ownership remain the same.
- **Mapping entities to DTOs while letting controllers still access repositories:** persistence leakage may decrease, but application bypass remains.
- **Banning all bidirectional relationships:** can make the domain model awkward or introduce artificial abstractions. Control source-code dependencies and responsibilities instead of applying a mechanical rule.

## 9. Review Checklist

Before approving an architectural change, check:

- Do any packages or modules form a dependency cycle?
- Which module owns the data types and rules being used by another module?
- Do controllers, jobs, or consumers bypass application services when an operation requires orchestration?
- Does one module directly access another module's repositories, tables, or internal entities?
- Do JPA entities, ORM proxies, or database types appear in API, command, or domain contracts?
- Do conversions between request DTOs, domain models, and persistence models sit at the appropriate boundaries?
- Are dependency rules automatically verified in CI?
- Do unit tests and integration tests prove that behavior, mapping, and persistence work correctly?
- Does each new abstraction or event solve a concrete need at an acceptable cost?

Cyclic dependencies make modules hard to change independently; unauthorized bypasses skip workflows and rules; persistence leakage lets schemas or storage frameworks dictate layers that should not know about them. When reviewing, draw the dependency graph, trace calls and data, determine contract ownership, and fix at the boundary causing the issue. The goal is an architecture where call and data paths are intentional, modules can be tested independently, and changing a storage detail does not ripple across the entire application.
