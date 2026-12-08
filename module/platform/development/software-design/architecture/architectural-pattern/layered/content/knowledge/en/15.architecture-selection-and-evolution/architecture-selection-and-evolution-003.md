# Comparing layered and hexagonal architectures by boundaries and infrastructure isolation

Layered architecture and hexagonal architecture (also known as Ports and Adapters) both help organize an application into parts with clear responsibilities. They are often compared as two competing alternatives, yet in practice they focus on two different perspectives. Layered emphasizes how responsibilities are divided into layers; hexagonal emphasizes the boundary between the application core and the outside world through ports and adapters.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module—learning to organize software using layered architecture—this lesson compares both approaches by boundaries and infrastructure isolation capability. The goal is to understand dependency direction, call paths, where to place interfaces and adapters, testing cost, and when to keep a simple layered structure or add hexagonal-style boundaries.

The two architectures are not mutually exclusive. An application can be divided into presentation, application, domain, and infrastructure layers while using ports and adapters to keep the application core independent of HTTP, databases, message brokers, or external providers. There is no requirement that every application adopt full DDD or move to microservices in order to use hexagonal.

## 1. Layered architecture focuses on layer responsibilities

Layered architecture divides an application by groups of responsibilities. A common split includes:

- Presentation: handles communication such as HTTP, UI, command line, or messages.
- Application: orchestrates use cases, manages transactions, and invokes required components.
- Domain/business: models business concepts, behaviors, and rules.
- Data access/infrastructure: accesses databases, files, message brokers, and external services.

Typical call flow in a Spring application:

~~~mermaid
flowchart TD
    HTTP[HTTP Controller] --> APP[Application Service]
    APP --> DOMAIN[Domain Model / Policy]
    APP --> REPO[Repository]
    REPO --> DB[(Database)]
~~~

For example, an order placement endpoint receives a request DTO, converts it into a command, and calls an application service. The service loads or creates the domain entity, executes behavior, and asks the repository to persist the data. The Controller handles HTTP; the service orchestrates; the domain protects rules; the repository handles persistence.

A package structure might look like this:

~~~text
com.example.shop
├── presentation
│   └── OrderController
├── application
│   └── PlaceOrderService
├── domain
│   ├── Order
│   └── OrderPolicy
└── infrastructure
    └── JpaOrderRepository
~~~

The strength of layered architecture is that it is easy to explain and easy to start with. The team can look at a layer's name to tell what work a class generally performs. For small or medium applications, a few packages and repository interfaces may be enough to keep the structure clear.

However, layer names alone do not guarantee good dependency direction. If domain imports Spring Data JPA, application services instantiate HTTP clients directly, or controllers access internal entities and repositories, the layers become coupled to implementation details. A project with `presentation`/`domain`/`infrastructure` packages can still be tightly coupled if there are no rules protecting boundaries.

## 2. Hexagonal architecture focuses on the core and external boundaries

Hexagonal architecture organizes the application around a core containing the application's behavior and policies. The core does not need to know whether it is called from HTTP, a message broker, a command-line interface, or a test. Nor does it need to know whether data is stored in PostgreSQL, MongoDB, a file, or a remote service.

External components connect to the core through contracts called **ports**. A concrete component that implements or uses such a contract is called an **adapter**.

- Inbound/primary ports describe how an external actor asks the application to execute a use case.
- Outbound/secondary ports describe capabilities the core needs from the outside, such as saving an order, sending a notification, or fetching an exchange rate.
- Inbound adapters translate an external protocol into a port call, such as an HTTP controller or message listener.
- Outbound adapters implement a port using concrete technology, such as a JPA repository, JDBC, Kafka producer, or HTTP client.

~~~mermaid
flowchart TD
    HTTP[HTTP Adapter] --> IN[Inbound Port / Use Case]
    CLI[CLI Adapter] --> IN
    MSG[Message Adapter] --> IN
    IN --> CORE[Application and Domain Core]
    CORE --> OUT[Outbound Port]
    OUT -.implemented by.-> DBAD[Database Adapter]
    OUT -.implemented by.-> APIAD[External API Adapter]
    DBAD --> DB[(Database)]
    APIAD --> EXT[External Service]
~~~

The diagram highlights that adapters are how the outside world connects to the core. The core defines the needed contracts; adapters depend on those contracts and provide execution mechanisms.

An illustrative package structure:

~~~text
com.example.shop
├── domain
│   ├── Order
│   └── OrderPolicy
├── application
│   ├── port
│   │   ├── in
│   │   │   └── PlaceOrderUseCase
│   │   └── out
│   │       └── OrderRepository
│   └── service
│       └── PlaceOrderService
└── adapter
    ├── in
    │   └── web
    │       └── OrderController
    └── out
        └── persistence
            └── JpaOrderRepositoryAdapter
~~~

This package layout is only one option. Ports can reside in application or domain depending on which side's needs the contract serves. What matters is that the contract lives on the side that owns the need and does not pull adapter details into the core.

## 3. Key difference: how boundaries and dependencies are viewed

| Perspective | Layered | Hexagonal |
|---|---|---|
| Primary organizational axis | Group responsibilities into layers | Separate the application core from external actors and technologies |
| Central question | Which responsibility layer does this component belong to? | What capabilities does the core need and through which ports does the outside connect? |
| Dependency direction | Typically top-down across layers; needs rules to prevent reverse dependencies | Adapters depend on core ports; the core does not depend on adapters |
| External communication | Usually placed in presentation or infrastructure | Explicitly represented by inbound/outbound adapters |
| Infrastructure isolation | Achievable if interfaces and dependency direction are well designed | Directly expressed as an explicit goal via ports and adapters |
| Testing the core | Unit testable if not tightly coupled to frameworks | Typically easy to swap adapters with fakes to test the core |
| Initial complexity | Usually lower | Adds ports, adapters, and wiring rules |
| Best suited for | Applications with clear workflows and moderate isolation needs | Applications needing multiple entry channels, multiple data sources, or protection of the core from infrastructure changes |

Layered answers how responsibilities are divided; hexagonal answers how the core is isolated from the outside world. An architecture can use both: layers are organized inside the core, while adapters sit at the edges and connect only through ports.

## 4. Comparing compile-time dependency direction and runtime call direction

A common misconception is assuming runtime call direction must match source-code dependency direction. In hexagonal architecture, these two directions often differ.

Suppose the application layer defines a port:

~~~java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
~~~

The application service depends on the port:

~~~java
public final class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderId place(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());
        order.place();
        orders.save(order);
        return order.id();
    }
}
~~~

The infrastructure adapter implements the port using Spring Data JPA:

~~~java
@Repository
@RequiredArgsConstructor
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return repository.findById(id.value()).map(mapper::toDomain);
    }
}
~~~

Source-code dependency direction:

~~~mermaid
flowchart LR
    APP[Application Service] --> PORT[OrderRepository port]
    ADAPTER[JPA Adapter] --> PORT
    BOOT[Composition Root] --> APP
    BOOT --> ADAPTER
~~~

At runtime, the application service invokes methods through an `OrderRepository` reference. The actual object injected is `JpaOrderRepositoryAdapter`; runtime dispatches the call to that adapter. Thus, the runtime call flows from the core out to the adapter, while the adapter's source code depends on the port defined by the core.

This is how the Dependency Inversion Principle is applied. Infrastructure details depend on a stable abstraction owned by the consumer that needs it, rather than the core depending on concrete JPA or JDBC classes.

## 5. Example of the same use case in both organizations

Consider an order creation feature. A client sends an HTTP request; the application validates data, creates the order, persists it to the database, and returns the order ID.

### Simple layered organization

The Controller calls the application service; the service depends on a repository interface:

~~~java
@RestController
@RequiredArgsConstructor
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderService placeOrderService;

    @PostMapping
    ResponseEntity<OrderResponse> place(@Valid @RequestBody PlaceOrderRequest request) {
        OrderId id = placeOrderService.place(request.toCommand());
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new OrderResponse(id.value()));
    }
}
~~~

~~~java
@Service
@RequiredArgsConstructor
class PlaceOrderService {
    private final OrderRepository orderRepository;

    @Transactional
    public OrderId place(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());
        order.place();
        orderRepository.save(order);
        return order.id();
    }
}
~~~

This approach already provides a level of infrastructure isolation because the service depends on a repository interface. If the interface is defined in the application package and the JPA adapter implements it, the dependency direction is close to hexagonal. If the service depends directly on a Spring Data repository or ORM entity, isolation is lower.

### Hexagonal expression

Inbound and outbound ports can be made explicit:

~~~java
public interface PlaceOrderUseCase {
    OrderId place(PlaceOrderCommand command);
}

public interface SaveOrderPort {
    void save(Order order);
}
~~~

The service implements the inbound port and uses the outbound port:

~~~java
public final class PlaceOrderService implements PlaceOrderUseCase {
    private final SaveOrderPort saveOrder;

    public PlaceOrderService(SaveOrderPort saveOrder) {
        this.saveOrder = saveOrder;
    }

    @Override
    public OrderId place(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());
        order.place();
        saveOrder.save(order);
        return order.id();
    }
}
~~~

The HTTP controller is an inbound adapter calling `PlaceOrderUseCase`. `JpaOrderRepositoryAdapter` is an outbound adapter implementing `SaveOrderPort`. The composition root wires them together using Spring configuration or dependency injection.

The main difference does not lie in the number of classes. It lies in having contracts that explicitly express how actors invoke the core and what capabilities the core needs from infrastructure. If the application has only one HTTP path and one simple repository, creating two separate port interfaces may not yield enough benefit yet. If the application has HTTP, a message consumer, batch jobs, and multiple storage adapters, ports help keep the core independent and easier to test.

## 6. Infrastructure isolation capability

Infrastructure isolation means changing a database, HTTP client, broker, or framework does not force changes to core business rules as long as the business contract remains intact.

Some signs that the core is not well isolated:

- Domain imports JPA annotations or Hibernate-specific types.
- Application services directly instantiate `WebClient`, `RestTemplate`, or vendor SDKs.
- Business logic reads environment variables or fetches credentials itself.
- Controllers return ORM entities directly and serialization depends on lazy relationships.
- Unit tests must boot a Spring context and database just to test a simple rule.
- Switching databases forces edits across many services because they call driver or ORM APIs directly.

Hexagonal clarifies where adapters live so these details stay concentrated there. Layered can still isolate well if there are boundary interfaces, proper DTOs, dependency direction, and clear package rules.

### Isolation does not mean banning every library

An application does not need to forbid every library in every layer. For instance, using Spring in controllers or Bean Validation at the HTTP boundary is reasonable. The question is whether a library makes the core depend on a detail it does not need to know about.

Some systems accept JPA annotations on the domain model to reduce mapping and complexity. That is a trade-off: the domain model is coupled more closely to persistence, but it can be simpler for the application. If you need to swap ORMs, share the domain model across multiple adapters, or test the core independently, separating the persistence model may be worth it.

There is no requirement that hexagonal must have an absolutely pure-Java domain model. Decide the acceptable level of coupling and document its consequences.

## 7. Testability and adapter substitution

Both approaches can be tested well. The difference is that hexagonal makes substitution points explicit via ports, allowing fakes or stubs to be passed directly into application services.

Example of testing a use case without Spring or a database:

~~~java
final class InMemorySaveOrder implements SaveOrderPort {
    private final Map<OrderId, Order> saved = new HashMap<>();

    @Override
    public void save(Order order) {
        saved.put(order.id(), order);
    }

    Optional<Order> find(OrderId id) {
        return Optional.ofNullable(saved.get(id));
    }
}

@Test
void placesOrderThroughTheUseCase() {
    InMemorySaveOrder saveOrder = new InMemorySaveOrder();
    PlaceOrderUseCase useCase = new PlaceOrderService(saveOrder);

    OrderId id = useCase.place(validCommand());

    assertTrue(saveOrder.find(id).isPresent());
}
~~~

This test proves the use case behavior and its collaboration with a substituted port. It does not prove that JPA mappings, SQL, or database transactions are correct. Those properties require integration tests with an appropriate database.

A boundary-aligned testing strategy may include:

| Area to verify | Appropriate test |
|---|---|
| Domain entities and policies | Unit tests with real objects |
| Application use cases | Unit tests with fakes/stubs for outbound ports |
| HTTP inbound adapters | MVC tests for binding, validation, and status codes |
| JPA outbound adapters | Integration tests with a compatible database |
| Message adapters | Serialization tests and broker integration tests when needed |
| Composition root | Spring context tests to verify bean wiring |
| End-to-end flows | End-to-end tests for critical user journeys |

Do not mock the domain object you are trying to test. Nor should you use a fake repository to conclude that real SQL, constraints, or transactions work properly.

## 8. When is layered enough?

Layered is usually a reasonable choice when:

- The application has one primary communication channel and a small number of adapters.
- Business logic is relatively simple and infrastructure rarely changes.
- The team is small and needs an easy-to-understand structure with low ceremony.
- A simple repository or gateway interface is already sufficient to separate what needs to change.
- The overhead of adding inbound/outbound ports per operation outweighs the benefits.

A good layered structure still needs to uphold basic principles: clear responsibilities, understandable dependency direction, no business logic in controllers, no presentation dependencies in domain, and no unnecessary leakage of persistence details.

## 9. When does hexagonal bring clearer benefits?

Hexagonal is worth considering when:

- The same use case is invoked by multiple actors: HTTP, messaging, batch, CLI, or scheduler.
- The application has multiple data sources or needs to swap adapters per environment.
- Infrastructure changes frequently or faces vendor lock-in risks.
- You want to test the application core without booting a framework or database.
- Business logic is critical and needs protection from communication, serialization, and persistence details.
- Multiple teams develop adapters and the core under controlled contracts.

For example, a payment acceptance capability might be invoked from an HTTP API, a message consumer, and a reconciliation job. If all three entry paths call one use case, the adapters can share an inbound port. The use case uses outbound ports to store the payment attempt and invoke the payment gateway. This prevents payment processing rules from being duplicated per protocol.

## 10. Misconceptions and costs to avoid

### Thinking hexagonal requires creating a huge number of interfaces

Ports are only needed at meaningful boundaries. There is no need to create an interface for every class or every internal call. An abstraction without a substitution need, contract protection, or dependency clarification may simply add indirection.

### Thinking layered always depends on infrastructure

A layered application can place repository interfaces on the application side, JPA adapters in infrastructure, and apply dependency inversion. When it does, it is already applying many hexagonal ideas while still organizing packages by layer.

### Thinking hexagonal means microservices

Hexagonal describes how the core connects to adapters. All components can run in the same process and a single deployment. It does not require HTTP between modules or a separate database per adapter.

### Letting ports mirror framework APIs

An interface returning `EntityManager`, `ResultSet`, `JpaRepository`, or vendor-specific DTOs does not establish an independent boundary. Contracts should use the data types and operations the consumer actually needs.

### Separating adapters while letting the core know external details

If an application service still checks HTTP error codes, Kafka topic names, or vendor-specific status values, the adapter has not translated enough responsibility. Map external protocols into meaningful internal outcomes.

### Creating too many pass-through layers

If a controller calls an interface only to call a single class, which then calls another interface without adding a clear boundary or behavior, the structure can become hard to follow. Keep class counts proportional to actual responsibilities.

## 11. Combining layered and hexagonal in the same application

A common choice is to use layered to organize responsibilities inside each module and hexagonal to control inbound/outbound integration points. For example:

~~~text
orders
├── presentation
│   └── OrderController
├── application
│   ├── PlaceOrderService
│   └── port
│       ├── in
│       │   └── PlaceOrderUseCase
│       └── out
│           ├── SaveOrderPort
│           └── InventoryPort
├── domain
│   ├── Order
│   └── OrderPolicy
└── infrastructure
    ├── persistence
    │   └── JpaOrderAdapter
    └── inventory
        └── HttpInventoryAdapter
~~~

In this structure:

- Presentation acts as an inbound adapter receiving HTTP and calling the inbound port.
- Application orchestrates the use case and uses outbound ports.
- Domain contains business rules.
- Infrastructure implements outbound ports using JPA or HTTP.
- The Spring composition root wires the appropriate implementations.

This is a combination pattern, not a mandatory template. Inbound ports can live in the `application` package, while `domain` contains only the domain model. For simpler applications, controllers can call application services directly and services can depend on a repository interface without creating separate port sub-packages.

## 12. How to evolve from layered to hexagonal when needed

You do not need to rewrite an application to adopt hexagonal. You can evolve one problematic boundary at a time:

1. Identify a dependency that couples application or domain to infrastructure details, such as a service calling a payment SDK directly.
2. Specify the capability the use case actually needs, such as authorizing a payment or saving a payment attempt.
3. Define a port using internal data types, keeping SDK or framework types out of the signature.
4. Create an adapter that implements the port and translates vendor requests/responses.
5. Move adapter selection to the composition root via Spring configuration or dependency injection.
6. Write unit tests for the use case using a fake port; write separate integration tests for the adapter.
7. Add architecture rules to prevent the core from importing adapter packages or disallowed libraries.
8. Repeat for other boundaries as concrete benefits emerge.

Start with dependencies that change frequently, are hard to test, or leak external details. You do not have to turn every repository, clock, or helper into a port immediately. After each step, verify whether vendor or protocol changes are genuinely contained within the adapter.

## 13. Selection process based on needs

When choosing between layered, hexagonal, or a hybrid approach, answer:

1. How many types of actors or protocols need to invoke the same behavior?
2. How many external data sources and services exist, and how often do they change?
3. Do business rules need to be tested independently of Spring, databases, and the network?
4. Which infrastructure details are currently leaking into application or domain?
5. Do existing interfaces establish stable contracts, or merely wrap a framework class?
6. Does the team have sufficient reason and capacity to maintain additional ports, adapters, and wiring configuration?
7. Can hexagonal boundaries be applied to a few volatile points before expanding?

| Situation | Potentially suitable choice |
|---|---|
| Small CRUD, one database, one HTTP API | Simple layered |
| Layered already having repository interfaces and independent adapters | Continue layered, adding dependency rules if needed |
| Multiple types of inbound adapters calling one use case | Add inbound ports |
| Multiple data sources or replaceable providers | Add outbound ports and adapters |
| Business core needing framework-independent testing | Organize the application/domain core along hexagonal lines |
| Large system still wanting a single deployment | Combine modular monolith, layered inside modules, and ports/adapters at boundaries |

There is no mandatory number of layers, ports, or adapters. Decisions should rest on coupling risk, infrastructure volatility, testing needs, and maintenance cost.

## 14. Self-assessing architectural boundaries

Before concluding a module review, ask yourself:

- Which layer owns the behavior and rules being executed?
- Does the core import controller, ORM, driver, or vendor SDK classes?
- Do adapters genuinely translate external protocols into internal contracts?
- Do consumers depend on stable APIs or concrete storage structures?
- Can a database adapter or HTTP adapter be swapped without editing business rules?
- Which tests prove core behavior, and which prove infrastructure integration?
- Does a new abstraction solve a real need or merely increase interface count?

Layered helps divide responsibilities into layers; hexagonal helps protect the core with ports and adapters at external boundaries. An application can use either alone or combine them. Choose an isolation level proportional to actual needs: keep structures simple when dependencies are stable and low-volatility, and strengthen ports/adapters when multiple actors, infrastructure changes, or testing needs make boundaries critical. What needs protection is dependency direction and contract ownership, not adherence to a fixed diagram.
