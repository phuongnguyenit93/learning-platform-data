# Placing Interfaces and Implementations by Need and Contract Owner

When dividing an application into layers or modules, an important design question is: where should interfaces live, and where should the classes implementing those interfaces live? If both are placed in the same location out of habit, the business layer may depend directly on database or HTTP libraries; conversely, if an interface is created for every class without reason, the codebase gains many layers of indirection without creating useful boundaries.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning software organization with layered architecture — this lesson presents how to place contracts and implementations based on the owner of the need, the semantics of the contract, and the desired dependency direction. This approach supports dependency inversion, yet does not impose a single interface placement for every project.

## 1. Interfaces Are Contracts, Implementations Are Ways to Fulfill Them

An interface describes a capability that a component needs to use or provide. It defines operation names, inputs, outputs, and commitments meaningful to the caller. An implementation provides the means to fulfill those commitments using algorithms, databases, HTTP APIs, files, or another mechanism.

For example, an order placement use case needs to save an order. The use case cares that it can save and look up an order by ID; it does not need to know whether data is written using JPA, JDBC, or sent to another service.

```java
public interface OrderRepository {
    void save(Order order);

    Optional<Order> findById(OrderId id);
}
```

This interface describes the contract for saving and retrieving orders. One implementation may use Spring Data JPA; another implementation may use JDBC or an in-memory fake in tests. Method names express business language, without leaking SQL statements or ORM types.

```java
public final class PlaceOrderService {
    private final OrderRepository orderRepository;

    public PlaceOrderService(OrderRepository orderRepository) {
        this.orderRepository = Objects.requireNonNull(orderRepository);
    }

    public OrderId place(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());
        order.place();
        orderRepository.save(order);
        return order.id();
    }
}
```

`PlaceOrderService` depends only on the `OrderRepository` contract. It does not instantiate a concrete repository, create an `EntityManager`, or open a database connection itself. Choosing the implementation is done where the application is composed.

An interface is not a mirror of an implementation. It should contain only the operations the consumer genuinely needs and commitments the provider can fulfill. An interface with dozens of generic CRUD methods can expose storage structure rather than expressing a clear need.

## 2. The Owner of the Need Usually Owns the Port

When a component requires an external capability to carry out its policy, that component can define an interface describing the need. In hexagonal architecture or when applying dependency inversion, such a contract is commonly called a **port**; the implementation on the outside is an **adapter**.

For example, a pricing service needs an exchange rate on a specific date. Pricing rules should not depend on a particular exchange rate provider or HTTP library.

```java
// Lives near the use case needing exchange rates, in the application layer.
public interface ExchangeRateProvider {
    ExchangeRate rateFor(Currency source, Currency target, LocalDate date);
}
```

The use case uses this port:

```java
public final class CalculateOrderTotalService {
    private final ExchangeRateProvider exchangeRateProvider;

    public CalculateOrderTotalService(ExchangeRateProvider exchangeRateProvider) {
        this.exchangeRateProvider = exchangeRateProvider;
    }

    public Money calculate(Money subtotal, Currency target, LocalDate date) {
        ExchangeRate rate = exchangeRateProvider.rateFor(
            subtotal.currency(), target, date
        );
        return subtotal.convertTo(target, rate);
    }
}
```

Infrastructure provides an adapter calling the external provider:

```java
public final class HttpExchangeRateAdapter implements ExchangeRateProvider {
    private final ExchangeRateHttpClient client;

    public HttpExchangeRateAdapter(ExchangeRateHttpClient client) {
        this.client = client;
    }

    @Override
    public ExchangeRate rateFor(Currency source, Currency target, LocalDate date) {
        ProviderRateResponse response = client.getRate(
            source.getCurrencyCode(), target.getCurrencyCode(), date
        );

        return new ExchangeRate(
            source,
            target,
            response.rate(),
            response.effectiveDate()
        );
    }
}
```

Here, `ExchangeRateProvider` resides near the side needing exchange rates because the contract reflects how the use case wants to receive rates. The adapter resides in infrastructure because it knows the HTTP client, the provider's response structure, and how to translate external data into internal types. If the provider changes its JSON or is replaced with another data source, changes remain mainly in the adapter.

This is an application of the **dependency inversion** principle: high-level policy defines the needed contract; low-level details implement that contract. Application-layer source code does not have to import HTTP classes or the provider's library.

## 3. Compile-Time Dependency Direction vs. Runtime Call Direction

When reading architecture diagrams, two directions must be distinguished:

- **Source-code dependency direction:** which module imports, references, or needs which module to compile.
- **Runtime call direction:** which object actually invokes methods on which object when the application runs.

With a consumer-owned port, the source-code dependency diagram may look like this:

```mermaid
flowchart LR
    APP[Application layer\ndefines port] --> PORT[ExchangeRateProvider]
    INFRA[Infrastructure layer\nHTTP adapter] --> PORT
    BOOT[Composition root\nwires application] --> APP
    BOOT --> INFRA
```

At runtime, the use case invokes a method on the interface; the actual object receiving the call is the injected adapter:

```mermaid
sequenceDiagram
    participant UseCase as CalculateOrderTotalService
    participant Adapter as HttpExchangeRateAdapter
    participant API as Exchange rate provider
    UseCase->>Adapter: rateFor(source, target, date)
    Adapter->>API: HTTP request
    API-->>Adapter: Rate response
    Adapter-->>UseCase: ExchangeRate
```

The second diagram expresses polymorphism: the caller knows only the interface type, while the runtime mechanism dispatches to the wired implementation. Therefore, the runtime call direction can flow from application out to the adapter, while the adapter's source-code dependency points inward to the contract defined by application.

## 4. Not Every Interface Is Defined by the Consumer

The rule "the consumer owns the interface" is very helpful when designing ports for internal needs, yet it is not an absolute law. There are cases where an interface is a public contract that a providing module intentionally commits to for multiple consumers. In such cases, **the provider may own the contract**.

For instance, an `identity` module publishes token verification capability to multiple other modules. A `TokenVerifier` interface can be part of the identity module's public API because that module is responsible for defining the semantics, security, versioning, and support commitments of that API. Calling modules depend on this public API, while the concrete implementation can change inside the identity module.

Several questions help determine ownership:

| Question | Ownership Hint |
|---|---|
| Who decides which methods are needed to complete the use case? | Consumer usually owns the need port |
| Who defines the semantics, security, versioning, and commitments of the published capability? | Provider usually owns the public API |
| Does the interface contain terminology specific to one use case or rules specific to one module? | Usually should be placed near the module owning that language |
| Do multiple consumers have different needs yet share a very broad interface? | Consider splitting into small ports owned by each consumer |
| Is the contract shared across multiple independent modules with separate release lifecycles? | May need a well-governed contract/shared API module |

What matters is that contract ownership is clear. If a provider alters an interface to suit its internal needs and breaks multiple consumers, that is a dependency trade-off to weigh. If a consumer defines an interface itself yet puts provider-specific details into the signature, the inversion exists only in name.

## 5. Where Should Interfaces and Implementations Live in Package Structure?

For a layered application applying dependency inversion, a simple structure might look like this:

```text
com.example.orders
├── application
│   ├── PlaceOrderService.java
│   └── port
│       └── out
│           └── OrderRepository.java
├── domain
│   ├── Order.java
│   ├── OrderLine.java
│   └── OrderId.java
├── infrastructure
│   └── persistence
│       └── JpaOrderRepositoryAdapter.java
└── bootstrap
    └── OrderConfiguration.java
```

This is only one way of organizing. A team may place ports in `domain.repository`, `application.port.out`, or another package if it fits module boundaries. Base the placement on semantics and contract ownership, not solely on folder names.

Example adapter using Spring Data JPA:

```java
@Repository
@RequiredArgsConstructor
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpaRepository;
    private final OrderMapper mapper;

    @Override
    public void save(Order order) {
        jpaRepository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
            .map(mapper::toDomain);
    }
}
```

`SpringDataOrderJpaRepository`, JPA entities, and mappers belong to infrastructure details. They do not need to appear in the `OrderRepository` signatures used by the application layer. The adapter translates between the storage model and the model understood by the caller.

In a small application using Spring Data JPA directly, a service can depend on a repository interface in the data access package that extends `JpaRepository`. This approach is simple and reasonable if the team accepts the application layer depending on Spring Data. If the goal is keeping the application layer independent of the ORM, define a separate port with application- or domain-owned signatures and place a translating adapter in infrastructure. The decision depends on required isolation, scale, and maintenance cost.

## 6. Do Not Let Contracts Leak Implementation Details

An interface can bear a neutral name yet still expose technology through its signatures. For example:

```java
// Contract coupled to ORM details.
public interface CustomerStore {
    JpaRepository<CustomerJpaEntity, UUID> repository();
    EntityManager entityManager();
}
```

An application layer using this interface still must know Spring Data JPA and JPA. Wrapping an implementation with an interface does not automatically invert dependencies if data types and contracts still belong to infrastructure details.

A better contract can return types understood by the caller:

```java
public interface CustomerLookup {
    Optional<CustomerProfile> findProfile(CustomerId id);
}

public record CustomerProfile(
    CustomerId id,
    String displayName,
    String email
) {}
```

`CustomerProfile` can be an application-owned DTO if it serves only a read use case; if it is a meaningful domain concept with its own rules, a corresponding domain type can be used. Do not turn every projection into a value object or entity if it is merely query data.

A good contract typically has these traits:

- Uses the terminology of the need owner or public API.
- Provides only the operations genuinely required.
- Does not return `Connection`, `ResultSet`, `EntityManager`, `Session`, ORM types, or provider-specific DTOs.
- Clearly states error semantics, empty results, consistency, and other necessary conditions.
- Can be fulfilled by multiple implementations without requiring consumer changes.

In particular, avoid creating a `GenericRepository<T, ID>` with dozens of operations that every module must depend on even when unneeded. Methods such as `save`, `find`, and `delete` can be helpful, yet business contracts sometimes need more specific, meaningful operations such as `findOpenOrdersForCustomer` or `reserveInventory`. Choose the abstraction level according to real needs.

## 7. Wiring Implementations at the Composition Root

When consumers depend only on interfaces, the application still needs a place to select concrete implementations. That place is typically called the **composition root**: the initialization and wiring point for application components.

With Spring, the composition root can be expressed via `@Configuration` classes and beans:

```java
@Configuration
class OrderConfiguration {

    @Bean
    OrderRepository orderRepository(
            SpringDataOrderJpaRepository jpaRepository,
            OrderMapper mapper) {
        return new JpaOrderRepositoryAdapter(jpaRepository, mapper);
    }

    @Bean
    PlaceOrderService placeOrderService(OrderRepository orderRepository) {
        return new PlaceOrderService(orderRepository);
    }
}
```

Spring can inject the `OrderRepository` bean into `PlaceOrderService` through the constructor. There are two ways to register an adapter: declaring the bean explicitly in configuration as shown above, or annotating the adapter with `@Repository`/`@Component` so component scanning registers it. Choose one approach for a given adapter; if you both use `@Bean` and component-scan the same class, the application may end up with two beans implementing the same port. When only one matching implementation exists, Spring can resolve the dependency automatically; explicit configuration is useful when multiple implementations exist or when you want wiring decisions clearly visible.

If two adapters implement the same port, such as `JpaOrderRepositoryAdapter` and `InMemoryOrderRepositoryAdapter`, you must specify which bean is used. You can select via `@Qualifier`, `@Primary`, profiles, or environment-based configuration. Do not let implementation selection depend on package scan order or an obscure implicit rule.

### Example Selecting Adapters by Environment

```java
@Configuration
class ExchangeRateConfiguration {

    @Bean
    @Profile("production")
    ExchangeRateProvider productionRateProvider(ExchangeRateHttpClient client) {
        return new HttpExchangeRateAdapter(client);
    }

    @Bean
    @Profile("test")
    ExchangeRateProvider testRateProvider() {
        return new FixedExchangeRateAdapter();
    }
}
```

The example illustrates configuring two different implementations. Ensure the proper profile is activated in the runtime environment; do not use a test profile as a mechanism for faking data in production. For more complex selections, a factory or dedicated deployment configuration can be used.

## 8. Interfaces Aid Testing, Not Just Mocking

When consumers depend on a port, tests can swap the real adapter with a fake implementation having deterministic behavior. This allows testing application logic without needing a database or network service.

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

Tests can instantiate `PlaceOrderService` with the in-memory repository, invoke the use case, and verify behavior. A separate integration test uses `JpaOrderRepositoryAdapter` and a test database to verify mappings, queries, and transactions. Thus, tests focus on the right boundaries.

However, do not create interfaces for every class solely to enable mocking. If a class is a stable internal detail, has a single consumer, and has no reason for technology isolation, constructor injection with the concrete class may suffice. Interfaces are useful when they express meaningful contracts, module boundaries, substitutability, or a needed dependency control point. Mocking should not become the sole goal making the architecture overly complex.

## 9. When Multiple Consumers Have Different Needs

An overly broad interface often arises when multiple consumers with different purposes are grouped into one shared contract. For instance, `OrderRepository` may gradually accumulate methods serving reporting screens, payment processing, expiration jobs, and administration. Consumers are forced to depend on many unneeded operations.

Ports can be split by need:

```java
public interface OrderWriter {
    void save(Order order);
}

public interface OrderFinder {
    Optional<Order> findById(OrderId id);
}

public interface ExpiredOrderQuery {
    List<OrderId> findIdsExpiredBefore(Instant cutoff, int limit);
}
```

One adapter can implement multiple interfaces if the operations share the same mechanism and appropriate ownership. Or each port can have its own adapter if querying styles and lifecycles differ. Splitting interfaces does not mean splitting into multiple deployable services or multiple databases.

Avoid splitting too early. When differing needs do not yet exist, one small, clear port can be easier to understand than three nearly identical interfaces. Split only when responsibilities, change reasons, or consumers genuinely differ.

## 10. Signs That Dependency Placement Is Wrong

- The application layer imports `org.springframework.data`, `jakarta.persistence`, JDBC drivers, or external service DTOs merely to execute business rules.
- An interface is placed in the data layer, yet the application layer must depend on the data package to call it, while the architectural goal is keeping inner layers independent of infrastructure.
- Implementations contain business-policy decision logic because the interface fails to express the full contract or consumers push rules into adapters.
- Interfaces have many methods unused by most consumers, causing small changes to affect multiple modules.
- Multiple implementations exist without anyone clearly specifying how beans are selected at runtime.
- A `common` or `shared` package holds every interface merely because multiple modules import it, with no clear owner or versioning policy.
- Interfaces merely rename a concrete class, creating neither a stable contract nor a meaningful point of substitution.

When encountering these signs, review who needs the capability, who holds authority over the contract, and which side is responsible for changing it. Then move or narrow contracts so dependency direction reflects true ownership.

## 11. Process for Deciding Interface and Implementation Placement

When adding a new dependency, you can walk through these questions:

1. **Identify the consumer:** which component needs to invoke this capability to fulfill its responsibility?
2. **Describe the need in the consumer's language:** which operations does the consumer need, and in what shape should it receive results?
3. **Determine contract ownership:** is this a consumer-specific port or a public API governed by a provider?
4. **Place the interface at the right boundary:** typically near the consumer for ports; in the providing module for public APIs. Avoid placing a contract in a package merely because an implementation already lives there.
5. **Place the implementation near the required technical details:** JDBC/JPA adapters in data infrastructure, HTTP adapters in external integrations, in-memory implementations in tests or appropriate environments.
6. **Keep data types across boundaries stable:** use domain or application types, avoiding exposing libraries and adapter-specific DTOs.
7. **Wire at the composition root:** configure beans, qualifiers, profiles, or factories to make implementation selection explicit.
8. **Test both sides:** unit test the consumer with fakes, integration test the adapter against real technology, and check dependency rules if needed.

There is no mandatory package layout or interface count for every application. A small CRUD system can let services call Spring Data repositories directly and accept the framework dependency. A system with an important business domain, multiple adapters, or infrastructure swap requirements can benefit from application/domain-owned ports and outer adapters. Choose an isolation level proportionate to need, while knowing clearly who owns each contract and why.

When interfaces accurately reflect needs or published capabilities, implementations live where technical details are understood, and the composition root takes responsibility for connecting them, layers can evolve more independently. Dependency direction then becomes a deliberate decision, making the architecture easier to test, swap, and explain to the entire development team.
