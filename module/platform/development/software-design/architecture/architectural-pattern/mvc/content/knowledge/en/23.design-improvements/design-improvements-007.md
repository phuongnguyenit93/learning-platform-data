# Replacing Direct Dependencies with Necessary Abstraction Boundaries

In an MVC application, the Controller receives requests and calls an application service; the application service orchestrates a use case and may call repositories or external services; the View receives prepared data for presentation. These direct calls are not automatically wrong. They become risky when one component must know implementation details of another, or when changing one detail forces many unrelated parts to change as well.

An abstraction boundary lets a consumer depend on a **contract of what it needs**, rather than on how the provider implements it. The order-creation use case needs the ability to save an order; it does not need to know whether the app uses PostgreSQL, JPA, or a remote storage API. The Controller needs the ability to execute the use case; it does not need to know which concrete service class implements it.

However, not every direct call should be replaced with an interface. Abstractions carry costs: extra types, mappings, configuration, navigation hops when reading code, and contracts to maintain. The goal is to place boundaries where independent change occurs or where a stable policy needs protection.

## 1. What Is a Direct Dependency?

A class has a direct dependency when it references the concrete type or implementation details of the component it calls. In Java, dependencies typically appear via fields, constructor parameters, method calls, inheritance, framework imports, or global state access.

Example of a Controller depending directly on a service:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderService service;

    public OrderController(CreateOrderService service) {
        this.service = service;
    }

    @PostMapping
    public OrderResponse create(@RequestBody CreateOrderRequest request) {
        OrderCreated result = service.create(request);
        return new OrderResponse(result.orderId(), result.orderNumber());
    }
}
~~~

This is not necessarily bad design. If `CreateOrderService` is stable, has a single implementation, and has no reason to be swapped, a concrete dependency can be appropriate. Yet if the Controller needs independent testing, multiple adapters invoke the use case, or execution details are likely to change, a small contract can protect the boundary better.

### 1.1. When Does a Direct Dependency Become a Problem?

- The Controller must know the concrete implementation class of the application service.
- The application service imports third-party vendor libraries.
- Business rules depend directly on HTTP clients or JPA implementations.
- A technology change forces edits across many unrelated modules.
- Tests must spin up a database just to verify a small rule.
- One module reaches deep into internal packages of another module instead of using a public contract.

Look at both dependency direction and change impact. One class depending on another does not automatically create bad coupling; coupling becomes a problem when it crosses responsibility boundaries or causes changes to ripple widely.

## 2. Abstraction as a Contract of Needed Capabilities

An abstraction describes what a component needs from the outside, not everything about how the outside works.

For example, the create-order use case only needs the ability to save an order:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

This contract says nothing about which database, how many tables, which ORM, or what SQL is used. One implementation might use JPA; another might use JDBC, an in-memory store for tests, or another storage service.

### 2.1. Abstractions Must Express the Caller's Needs

A useful interface reflects the consumer's language and needs. The application service needs `OrderRepository`, not a generic interface with dozens of methods managing transactions, entity managers, query builders, and caches. The smaller the contract, the less the caller knows about the implementer.

### 2.2. Abstraction Is Not Only Interfaces

Boundaries can be created with interfaces, abstract classes, commands/queries, stable DTOs, functions/callbacks, message contracts, or build-enforced module APIs. Interfaces are common in Java, yet a concrete, stable data type can also act as a contract. There is no need to create interfaces for every record or DTO.

### 2.3. Distinguishing Abstraction from Indirection

An abstraction is meaningful when it protects a contract or hides details likely to change. Indirection merely adds a forwarding step.

~~~java
public interface OrderService {
    OrderResult create(CreateOrderCommand command);
}

public class DefaultOrderService implements OrderService {
    // Merely forwards to CreateOrderManager
}
~~~

If `DefaultOrderService` has no distinct responsibility, policy, or substitutability, this interface and implementation class may just force readers to open another file. Create abstractions because there is a real boundary to protect, not because every class must have an interface with the same name.

## 3. Dependency Inversion in MVC Applications

The Dependency Inversion Principle (DIP) states that high-level policies should not depend on low-level details; both should depend on abstractions. Implementation details depend on the abstractions that policies need.

~~~mermaid
flowchart TB
    Web[Web Controller]
    UseCase[Application Use Case]
    Port[Application Port / Contract]
    Domain[Domain Model]
    Adapter[Infrastructure Adapter]
    DB[(Database)]

    Web --> UseCase
    UseCase --> Port
    UseCase --> Domain
    Adapter -. implements .-> Port
    Adapter --> DB
~~~

The application use case defines the port it needs. The persistence adapter implements that port. The Controller calls the application use case via a contract. The Domain does not need to know the database or web framework.

DIP does not mean every dependency must go through an interface. It requires that dependency direction respects policies and boundaries. A module may use concrete types internally when they belong to the same responsibility and create no unwanted constraints.

### 3.1. Dependency Injection Is Not the Same as Dependency Inversion

- **Dependency Inversion:** a design principle regarding the direction of dependencies between policies and details.
- **Dependency Injection (DI):** a technique for supplying dependencies from outside, typically via constructor, setter, or method.

~~~java
public class CreateOrderService {
    private final OrderRepository orders;

    public CreateOrderService(OrderRepository orders) {
        this.orders = orders;
    }
}
~~~

If `OrderRepository` is a poorly designed abstraction or merely mirrors an implementation, using DI still does not yield a clean boundary. Conversely, a well-designed abstraction obtained via a static global locator can still be hard to test and hide dependencies. Designing the contract and supplying dependencies are two related but separate decisions.

## 4. Placing Abstractions on the Side That Owns the Need

A helpful rule is to place a port close to the component that needs that capability. The application service needs to persist orders, so the application can define `OrderRepository`. Infrastructure implements that interface.

~~~text
order/
  application/
    port/
      in/
        CreateOrderUseCase.java
      out/
        OrderRepository.java
    service/
      CreateOrderService.java
    model/
      CreateOrderCommand.java
      OrderCreated.java
  domain/
    Order.java
    OrderId.java
  infrastructure/
    persistence/
      JpaOrderRepositoryAdapter.java
      SpringDataOrderJpaRepository.java
  web/
    OrderController.java
    CreateOrderRequest.java
    OrderResponse.java
~~~

- `CreateOrderUseCase` is the capability the application exposes to input adapters.
- `OrderRepository` is the capability the application needs from persistence.
- `JpaOrderRepositoryAdapter` is an implementation detail.
- `OrderController` is an HTTP adapter.

Some architectures place repository interfaces inside `domain` rather than `application`, especially when repositories are treated as part of the domain language. Both approaches can make sense. Place contracts where their meaning and policy are owned, rather than picking packages purely out of habit.

## 5. Separating Inbound Ports and Outbound Ports

In Ports and Adapters (Hexagonal Architecture):

- **Inbound port:** a use case that the application exposes for external callers to invoke.
- **Inbound adapter:** a Controller, message listener, or CLI translating external requests into use case calls.
- **Outbound port:** a capability that the application needs from external systems.
- **Outbound adapter:** a JPA repository, HTTP client, message publisher, or file adapter implementing that capability.

~~~mermaid
flowchart LR
    Browser[Browser / API Client] --> Controller[MVC Controller]
    Controller --> InPort[CreateOrderUseCase]
    InPort --> App[CreateOrderService]
    App --> Domain[Order Domain]
    App --> OutPort[OrderRepository Port]
    Jpa[JpaOrderRepositoryAdapter] -. implements .-> OutPort
    Jpa --> DB[(Database)]
~~~

The Controller does not need to know which implementation `CreateOrderService` is. The application service does not need to know `JpaOrderRepositoryAdapter` or Spring Data. Adapters are wired together at the composition root when the application starts.

### 5.1. Do Not Create Ports for Every Internal Call

If `CreateOrderService` calls a stable `OrderNumberFormatter` within the same module, a concrete dependency may be clearer than an interface with no substitution purpose. Ports bring more value when there is a module/layer boundary, implementations may evolve independently, external systems must be isolated, policies must be tested without starting infrastructure, or the contract represents a meaningful capability.

## 6. Example: MVC Calling a Use Case Through an Abstraction

### 6.1. Application Contract

~~~java
public interface CreateOrderUseCase {
    OrderCreated handle(CreateOrderCommand command);
}

public record CreateOrderCommand(
    CustomerId customerId,
    UserId actorId,
    List<OrderLineInput> lines
) {}

public record OrderLineInput(ProductId productId, int quantity) {}

public record OrderCreated(OrderId orderId, String orderNumber) {}
~~~

The command describes the business request without HTTP dependencies. Do not put Spring MVC's `HttpServletRequest`, `ResponseEntity`, `Model`, or `CreateOrderRequest` into application contracts.

### 6.2. Outbound Port

~~~java
public interface OrderRepository {
    void save(Order order);
}
~~~

The port has only the method needed by the use case. If another use case needs to find an order by ID, the contract can be expanded or an appropriate query port created. Avoid building a giant repository interface just because every operation involves `Order`.

### 6.3. Application Service Implementation

~~~java
public class CreateOrderService implements CreateOrderUseCase {

    private final OrderRepository orders;
    private final OrderPricing pricing;

    public CreateOrderService(
            OrderRepository orders,
            OrderPricing pricing) {
        this.orders = orders;
        this.pricing = pricing;
    }

    @Override
    public OrderCreated handle(CreateOrderCommand command) {
        Order order = Order.create(
            command.customerId(),
            command.actorId(),
            command.lines(),
            pricing
        );

        orders.save(order);
        return new OrderCreated(order.id(), order.number());
    }
}
~~~

`OrderPricing` is an injected dependency. If it is a stable domain policy, a concrete type works well. If pricing is fetched from an external service or has multiple independent sources, a separate port can be defined. Do not abstract prematurely before there is a reason.

### 6.4. Controller Depending on the Inbound Port

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final CreateOrderUseCase createOrder;
    private final OrderHttpMapper mapper;
    private final CurrentUserProvider currentUser;

    public OrderController(
            CreateOrderUseCase createOrder,
            OrderHttpMapper mapper,
            CurrentUserProvider currentUser) {
        this.createOrder = createOrder;
        this.mapper = mapper;
        this.currentUser = currentUser;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        CreateOrderCommand command = mapper.toCommand(
            request,
            currentUser.requireUserId()
        );

        OrderCreated result = createOrder.handle(command);
        OrderResponse response = mapper.toResponse(result);
        URI location = URI.create("/api/orders/" + response.id());

        return ResponseEntity.created(location).body(response);
    }
}
~~~

The Controller depends on the `CreateOrderUseCase` contract. It neither knows the implementation is `CreateOrderService` nor needs to know whether data is persisted via JPA or another adapter.

### 6.5. Persistence Adapter Implementing the Outbound Port

~~~java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {

    private final SpringDataOrderJpaRepository jpaRepository;
    private final OrderPersistenceMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderJpaRepository jpaRepository,
            OrderPersistenceMapper mapper) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        OrderJpaEntity entity = mapper.toEntity(order);
        jpaRepository.save(entity);
    }
}
~~~

The adapter knows Spring Data and JPA Entities. The application service only knows `OrderRepository`. The persistence mapper converts between domain models and persistence entities.

### 6.6. Wiring Implementations at Startup

~~~java
@Configuration
public class OrderModuleConfiguration {

    @Bean
    CreateOrderUseCase createOrderUseCase(
            OrderRepository orders,
            OrderPricing pricing) {
        return new CreateOrderService(orders, pricing);
    }
}
~~~

If using explicit configuration, the `JpaOrderRepositoryAdapter` implementation must be registered as a bean, such as via `@Repository`. The composition root is where both abstractions and implementations are known so they can be wired together; the application core does not look up implementations itself.

## 7. Abstractions Enable Independent Testing

A use case depending on ports can be tested with fakes or stubs without a real database.

~~~java
class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}
~~~

Unit tests can instantiate `CreateOrderService` with a fake repository and fixed pricing policy. Tests verify that the use case creates the expected order and requests saving data.

### 7.1. Fakes, Stubs, and Mocks Have Different Purposes

- **Stub:** returns canned data to steer a test scenario.
- **Fake:** a simplified implementation with sufficient working behavior for tests, e.g., an in-memory repository.
- **Mock:** records interactions to verify specific calls or ordering when that is part of the contract.

Do not mock every class just because an interface was created. If a test only checks that the implementation called the right mock methods without verifying meaningful outcomes or behavior, the test can become tightly coupled to internal structure.

### 7.2. Testing the Controller with a Fake Use Case

Controller tests can supply a fake implementation of `CreateOrderUseCase`, then verify request binding, command mapping, use case invocation, response DTO, HTTP status, and `Location` header. There is no need to start a database to verify the HTTP contract. Separate integration tests verify real wiring and persistence adapters work.

## 8. Abstractions at External Service Boundaries

When the application needs to call a payment gateway, email service, or shipping system, do not let domain/application depend directly on vendor SDKs.

~~~java
public interface PaymentGateway {
    PaymentResult authorize(PaymentRequest request);
}

@Component
public class AcmePaymentGatewayAdapter implements PaymentGateway {

    private final AcmePaymentClient client;

    public AcmePaymentGatewayAdapter(AcmePaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        AcmePaymentResponse response = client.authorize(
            request.amount(),
            request.currency(),
            request.reference()
        );
        return mapResult(response);
    }
}
~~~

The application only receives `PaymentResult` per its own contract. Vendor-specific error codes, exceptions, and data types are translated inside the adapter.

### 8.1. Adapters Protect Internal Models

If an SDK uses `VendorTransaction`, `VendorStatus`, or custom exceptions, do not let those types spread into the domain. The adapter converts them into internal types such as `PaymentReference`, `PaymentStatus`, or `PaymentDeclined`. This is a form of anti-corruption layer: it keeps internal models from being shaped by external systems.

### 8.2. Contracts Must Reflect Failures and Time

Ports calling external services must define timeouts, retryable errors, idempotency keys, business rejections, indeterminate outcomes when a timeout occurs after the provider already processed the call, and how to query/reconcile when state is unknown.

An interface having only `authorize()` with no conventions for timeouts and indeterminate outcomes can still be an insufficient contract. Abstractions must express the semantics consumers need, not merely hide SDK names.

## 9. Choosing the Appropriate Level of Abstraction

| Situation | Usually Appropriate Approach | Reason |
|---|---|---|
| Pure, stable helper inside the same module | Use a concrete class | No independent change boundary |
| Application calling persistence | Repository port | Decouples policy from storage technology |
| Controller calling use case | Inbound port when protecting the application boundary | Adapter does not depend on implementation |
| Application calling payment provider | Gateway port | SDK and provider can change |
| Inbound/outbound HTTP data | Concrete DTO | DTO is a data contract, no interface needed |
| ViewModel of a single screen | Concrete class/record | Presentation model, not a swappable provider |
| Stable internal algorithm | Concrete class, or small interface if multiple real strategies exist | Avoid unnecessary indirection |

### 9.1. Evaluating by Likelihood of Change

Ask:

1. Which component owns the policy or need?
2. Can the called component change independently?
3. Are there multiple real implementations or an infrastructure boundary?
4. Should changing the implementation force the consumer to change?
5. Can the contract be expressed with a small, stable set of methods?
6. Can the consumer be tested without spinning up a real provider?

If two components change together and belong to the same responsibility, an abstraction may not yield benefits yet. If they have different lifecycles or reasons to change, a clear port can reduce coupling.

### 9.2. Do Not Anticipate Every Future Variant

Do not create `StorageProviderFactory`, `RepositoryStrategyResolver`, or `AbstractOrderPersistenceCoordinator` just because you might swap databases someday. Create boundaries based on likely changes or real architectural boundaries such as databases, message brokers, or external services.

Good design enables controlled change without forcing every possible extension mechanism up front.

## 10. Designing Small, Semantically Clear Interfaces

### 10.1. Interface Segregation

Consumers should not be forced to depend on methods they do not use. A broad repository with dozens of methods can make every use case depend on an overly wide contract.

~~~java
public interface SaveOrder {
    void save(Order order);
}

public interface LoadOrder {
    Optional<Order> findById(OrderId id);
}
~~~

It is not mandatory to split every single method into its own interface. If operations belong to a cohesive repository contract and are used by the same consumer, one small interface can be easier to understand.

### 10.2. Do Not Let Interfaces Mirror Library APIs

Avoid creating an interface wrapping all of `EntityManager` and passing it into the application. The consumer does not need every capability of `EntityManager`; it needs operations like saving an order or loading an order by ID.

Similarly, do not create an `HttpClientPort` exposing every HTTP library method if the use case only needs `reserveInventory`. Ports should speak the language of business or application needs.

### 10.3. Avoid Generic Types That Strip Meaning

An interface like `GenericProcessor` can be used in many places yet fails to express what is being processed. If the consumer needs `ReserveInventory`, an interface bearing that clear meaning is easier to understand and test.

### 10.4. Contracts Must Have Clear Semantics

Beyond method signatures, define whether a method can return empty, which exceptions may be thrown, whether the operation is idempotent, whether transactions are guaranteed, whether concurrent calls are safe, whether results reflect committed data, and whether timeouts can leave state indeterminate.

A short interface with vague semantics still creates coupling because consumers must understand the implementation to use it safely.

## 11. Abstractions Must Not Leak Frameworks

An abstraction boundary loses value if its interface still contains types from the framework it intends to hide.

~~~java
public interface CreateOrderUseCase {
    ResponseEntity<OrderResponse> create(
        HttpServletRequest request
    );
}
~~~

This contract forces the application to know Spring MVC and HTTP. Instead:

~~~java
public interface CreateOrderUseCase {
    OrderCreated handle(CreateOrderCommand command);
}
~~~

The Controller converts HTTP requests into commands and converts results into status/responses. The application does not know whether requests come from a browser, a REST client, or a message listener.

Similarly, outbound ports should not return `JpaRepository`, `EntityManager`, `RestClientResponseException`, or vendor response types. Adapters are responsible for converting them.

## 12. Dependency Injection and the Composition Root

After creating ports and adapters, the application needs to wire them together. This wiring point is often called the composition root. In Spring, the composition root typically lives in `@Configuration`, component scanning, and bean definitions. This is the place allowed to know both interfaces and implementation classes.

~~~mermaid
flowchart TB
    Config[Composition Root / Spring Configuration]
    Port[OrderRepository]
    Adapter[JpaOrderRepositoryAdapter]
    UseCase[CreateOrderService]
    Controller[OrderController]

    Config -->|inject adapter| UseCase
    Config -->|inject use case| Controller
    Adapter -. implements .-> Port
    UseCase --> Port
~~~

### 12.1. Constructor Injection

~~~java
public class CreateOrderService {
    private final OrderRepository orders;

    public CreateOrderService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }
}
~~~

Constructor injection makes dependencies explicit, permits `final` fields, lets unit tests pass fakes, and prevents constructing objects missing dependencies.

### 12.2. Avoid Service Locator

~~~java
OrderRepository repository =
    ApplicationContextHolder.getBean(OrderRepository.class);
~~~

This approach hides dependencies and forces tests to configure global state. Let the composition root create objects and pass dependencies into constructors.

### 12.3. Do Not Pass the Container into the Application

Application services should not accept `ApplicationContext`, `BeanFactory`, or a service locator to look up implementations by name. If a strategy must be selected, define a semantically clear abstraction such as `PaymentMethodResolver` and inject it.

## 13. Abstractions and Transaction Boundaries

A port can describe a persistence operation without misleading consumers about transaction scope. `OrderRepository.save()` does not by itself prove that the entire order-creation use case is atomic.

Transactions are usually placed on the application service or an appropriate decorator:

~~~java
@Service
public class TransactionalCreateOrderService
        implements CreateOrderUseCase {

    private final CreateOrderService delegate;

    public TransactionalCreateOrderService(CreateOrderService delegate) {
        this.delegate = delegate;
    }

    @Transactional
    @Override
    public OrderCreated handle(CreateOrderCommand command) {
        return delegate.handle(command);
    }
}
~~~

This illustrates the decorator pattern; in Spring, `@Transactional` can be placed directly on the use case implementation if the structure and proxy setup suit it. There is no need to create a separate decorator if an annotation on the application service already meets requirements.

Across multiple independent services, an HTTP port cannot turn separate database transactions into one shared ACID transaction. Contracts must reflect timeouts, retries, idempotency, and workflow states instead of hiding distributed differences.

## 14. Design Mistakes When Creating Abstractions

- **Interfaces for every class:** creating parallel interfaces and implementations for a single stable class lengthens code and obscures navigation. Ask what the abstraction protects.
- **Interfaces too broad:** consumers depend on more capabilities than needed. Split by cohesive semantic behaviors.
- **Interfaces too small:** splitting every method into its own interface bloats constructors with too many dependencies. Group behaviors sharing the same capability and reason to change.
- **Leaking external types:** ports returning provider exceptions or DTOs keep consumers coupled to the provider. Adapters must translate types and semantics.
- **Mocking everything:** tests merely verify how the implementation was written instead of behavior. Use fakes or integration tests when appropriate.
- **Premature abstraction:** generic interfaces designed from assumptions may not fit real needs. Start from current consumers.
- **Bypassing module design:** public interfaces do not create clean module boundaries if consumers still import deep into internals.

## 15. Process for Refactoring from Direct Dependencies to Abstractions

Suppose a Controller depends directly on an implementation and that implementation accesses JPA.

1. **Identify the consumer and need.** The Controller needs the ability to create orders; it does not need to know which repository the service uses.
2. **Identify independent change boundaries.** The application needs to persist data; database adapters can change without altering order-creation rules.
3. **Design small contracts.** Create `CreateOrderUseCase` for the Controller and `OrderRepository` for the application service.
4. **Move data types across boundaries.** Create `CreateOrderCommand` and `OrderCreated`; keep HTTP requests/responses and JPA entities out of application contracts.
5. **Move details into adapters.** Place Spring Data/JPA and persistence mappings in infrastructure; place HTTP mappings in web adapters.
6. **Wire dependencies at the composition root.** Configure Spring to inject implementations into ports and use cases into Controllers.
7. **Test each boundary.** Unit test the application with fake repositories; test the Controller with fake use cases; integration test persistence adapters; protect dependency directions with architecture tests.
8. **Remove old dependency paths.** Once callers use the new contracts, delete unnecessary direct dependencies.

## 16. Testing and Protecting Boundaries

| Test | Verifies |
|---|---|
| Use case unit test with fake ports | Policies and orchestration do not depend on the database |
| Controller test with fake use case | HTTP adapter does not depend on concrete implementations |
| Adapter integration test | JPA/HTTP client satisfies the contract |
| Contract test | Implementations and consumers agree on semantics |
| Architecture test | Dependency directions are preserved |
| End-to-end test | Complete MVC flow works under real wiring |

### 16.1. Architecture Tests with ArchUnit

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class DependencyRulesTest {

    @ArchTest
    static final ArchRule application_must_not_depend_on_web =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..web..",
                "jakarta.servlet..",
                "org.springframework.web.."
            );
}
~~~

Rules must be tailored to actual packages. If the application uses framework annotations such as `@Transactional`, explicitly decide whether the project accepts that dependency or wants transactions in a separate adapter/decorator. Do not mechanically ban all of Spring if the architecture deliberately allows certain annotations in the application layer.

### 16.2. Verifying Substitutable Implementations

If a port has multiple implementations, run a shared contract test suite against each implementation. Repository adapters must agree on handling missing IDs, saving entities, and transaction semantics.

If there is only one implementation, do not create dummy implementations in production just to prove the interface is swappable. Test fakes suffice as long as the contract is properly tested.

## 17. Checklist for Deciding Whether an Abstraction Is Needed

- [ ] Does the consumer depend on implementation details it does not need to know?
- [ ] Can the provider change independently of the consumer?
- [ ] Is this a boundary between layers, modules, or external systems?
- [ ] Can the contract be expressed in the consumer's language?
- [ ] Is the interface small and stable?
- [ ] Are framework/vendor types kept inside the adapter?
- [ ] Can the composition root wire implementations without putting the container into the core?
- [ ] Can the consumer be tested with meaningful fakes or stubs?
- [ ] Does the abstraction reduce real coupling more than the cost of added indirection?
- [ ] Are there architecture rules or tests protecting critical dependency directions?

If there is not yet a reason for independent change or a clear contract, keeping a direct dependency may be the simpler and better choice.

## Conclusion

Replacing direct dependencies with abstractions helps when it protects a real boundary: Controllers calling use cases without knowing implementations, applications using repository ports without knowing JPA, or domain/application using gateways without depending on vendor SDKs. Place contracts on the side that owns the need, keep interfaces small and semantically clear, let adapters translate details at boundaries, and wire dependencies at the composition root. Do not create interfaces for every class; abstract only when it helps parts change and be tested more independently without making the architecture harder to read.
