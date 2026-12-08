# Drawing Layer Diagrams, Contracts, and Dependency Rules

When designing an order management system, merely drawing boxes labeled Controller, Service, and Repository is not enough. A useful diagram must tell readers what each component is responsible for, which contracts carry data across boundaries, which component is allowed to depend on which, and which operations must succeed or fail together. If these rules are unclear, a controller may call the database directly, a domain model may depend on JPA, or a use case may save an order while failing on a related step with no way to recover.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at learning to organize software using a layered architecture. In the **Order Management Practice** chapter, we practice drawing layer diagrams, defining contracts between layers, and writing verifiable dependency rules. Examples use Java/Spring for an order creation use case, though the principles apply to other layered applications.

## Start from the use case and boundaries

Before drawing packages or classes, describe a concrete behavior. For example: a customer submits a request to create an order containing products and quantities. The system must validate the data, load product and customer information, calculate the price according to policy, create the order, persist it, and return the order ID along with the total amount.

Business-level inputs and outcomes can be described as follows:

| Element | Content |
|---|---|
| Actor | Authenticated customer |
| Use case | Place order (`PlaceOrder`) |
| Input data | Customer ID, list of product IDs and quantities, idempotency key if the API supports safe retries |
| Key rules | Order has at least one line; quantities are valid; products are sellable; price is calculated under current policy |
| Success result | Order ID, total amount, and initial status |
| Rejection result | Meaningful reason code such as product not sellable or invalid order data |
| Data impact | Create the order and related records within the defined transaction scope |

The example scope does not assume every store must share the same inventory, payment, or approval rules. When a system adds inventory reservation, payment, or shipping, bring those steps into the model after clearly establishing data ownership and consistency requirements.

## Layer responsibility diagram

A suitable organization for this use case can include Presentation/API, Application, Domain, and Infrastructure/Data Access. This is a logical separation of responsibilities; the components may run inside the same Spring Boot application.

```mermaid
flowchart TD
    C[Client / Web UI] -->|HTTP request| API[OrderController\nPresentation]
    API -->|PlaceOrderCommand| APP[PlaceOrderService\nApplication]
    APP -->|invoke behavior| DOM[Order, OrderLine, PricingPolicy\nDomain]
    APP -->|OrderRepository port| PORT[OrderRepository\nContract]
    ADAPTER[JpaOrderRepositoryAdapter\nInfrastructure] -.implements.-> PORT
    ADAPTER -->|JPA / SQL| DB[(Order database)]
    APP -->|PlaceOrderResult| API
    API -->|HTTP response| C
```

Each part has an easily articulated responsibility:

- **Presentation/API:** receives HTTP, validates request structure, maps DTOs to commands, invokes the use case, and maps results to responses. It does not decide prices or update order tables itself.
- **Application:** executes the use case sequence: loads required facts, invokes domain logic, saves results, orchestrates transactions, and emits follow-on effects per contract.
- **Domain:** represents concepts of orders, money, order lines, and business policies; enforces invariants such as non-empty orders or disallowing arbitrary status transitions.
- **Infrastructure/Data Access:** implements access ports via JPA/JDBC, maps persistence models, and communicates with databases or external services.

Not every application must have exactly four layers or these exact package names. In small applications, application and domain may sit closer together; another project may separate a dedicated query/read model. Diagrams must reflect boundaries that genuinely matter in the system.

## Distinguish runtime call flow from source-code dependency direction

A common point of confusion is that arrows in a runtime diagram do not always match source-code dependency direction. At runtime, an application service invokes methods on `OrderRepository`. However, if `OrderRepository` is an interface owned by application, the JPA adapter depends on that interface to implement the contract.

```mermaid
flowchart LR
    subgraph Runtime[Runtime call flow]
        A[Controller] --> B[Application service]
        B --> C[Domain model]
        B --> D[OrderRepository interface]
        D -.dispatch.-> E[Jpa adapter]
        E --> F[(Database)]
    end
```

```mermaid
flowchart BT
    P[Presentation] --> A[Application]
    A --> D[Domain]
    I[Infrastructure adapter] --> A
    I --> D
```

The second dependency diagram shows the source-code dependency perspective: presentation depends on the application contract; application uses domain and required ports; infrastructure adapters depend on ports and inner models to implement them. Domain does not import controllers, HTTP, Spring Data, or JPA classes. Depending on where interfaces live, either application or domain can own a port; what matters is that the side needing the contract does not have to depend directly on implementation details.

In diagrams, you can use solid arrows for runtime calls and dashed arrows labeled `implements` or `depends on` for implementation/dependency relationships. Always annotate arrow meanings so readers do not misunderstand.

## Define contracts at each boundary

A contract specifies what a component receives, what it returns, which errors can occur, and which conditions must hold. A contract is not just a method signature; it also includes semantics, data rules, consistency, and compatibility commitments.

| Boundary | What the contract should express | Avoid exposing |
|---|---|---|
| Client → Controller | HTTP method/path, request/response DTOs, validation, error codes, API version | JPA entities or internal domain objects |
| Controller → Application | Use case command/query and result types | `HttpServletRequest`, `ResponseEntity`, raw headers, or `EntityManager` |
| Application → Domain | Entities/value objects/policies and business behavior | HTTP details, SQL, or persistence frameworks |
| Application → Repository port | Data operations in use case/domain language | Specific SQL queries, table names, or `JpaRepository` types if keeping application independent |
| Adapter → Database | Mapping, queries, transaction resources, and schema | Do not let the schema become a public contract for clients |

### HTTP contract and application command

Request DTOs represent the communication contract with clients. Commands represent the intent of a use case. The two types may share similar fields without needing to be the exact same class:

```java
public record CreateOrderRequest(
        @NotNull UUID customerId,
        @NotEmpty List<@Valid CreateOrderItemRequest> items) {}

public record CreateOrderItemRequest(
        @NotNull UUID productId,
        @Positive int quantity) {}
```

```java
public record PlaceOrderCommand(
        CustomerId customerId,
        List<RequestedOrderLine> lines,
        String idempotencyKey) {}

public record RequestedOrderLine(ProductId productId, int quantity) {}
```

The controller converts from DTO to command:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<?> create(
            @Valid @RequestBody CreateOrderRequest request,
            @RequestHeader(value = "Idempotency-Key", required = false)
            String idempotencyKey) {

        PlaceOrderCommand command = new PlaceOrderCommand(
            new CustomerId(request.customerId()),
            request.items().stream()
                .map(item -> new RequestedOrderLine(
                    new ProductId(item.productId()), item.quantity()))
                .toList(),
            idempotencyKey
        );

        PlaceOrderResult result = placeOrder.handle(command);
        return OrderHttpResponseMapper.toResponse(result);
    }
}
```

Types such as `CustomerId`, `ProductId`, `PlaceOrderUseCase`, `PlaceOrderResult`, and the mapper are illustrative types. `@Valid` checks structure and input constraints at the HTTP boundary; application/domain must still enforce rules with business meaning. Do not trust a client-supplied `customerId` merely because its format is valid: permission to act on behalf of a customer must be verified against the authenticated actor.

### Use case and result contract

Application can expose an inbound port:

```java
public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}
```

Results can express success and expected business rejections using explicit data types:

```java
public sealed interface PlaceOrderResult
        permits PlaceOrderResult.Created, PlaceOrderResult.Rejected {

    record Created(OrderId orderId, Money total)
            implements PlaceOrderResult {}

    record Rejected(PlaceOrderErrorCode code)
            implements PlaceOrderResult {}
}
```

Example error codes might include `PRODUCT_NOT_SELLABLE`, `CUSTOMER_NOT_ELIGIBLE`, or `ORDER_RULE_VIOLATION`. Do not use `HttpStatus` as a return type in application/domain; the HTTP adapter maps error codes to status codes and response bodies per the API contract. Unexpected infrastructure failures such as database timeouts should be handled according to an exception policy at the appropriate boundary, rather than turned into a generic business rejection.

### Repository port contract

Application needs to work with orders through an abstraction with clear semantics:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The contract must clarify whether `save` persists a new aggregate or updates an existing one, whether `findById` is scoped by tenant/actor, and how significant data errors are represented. If a use case needs idempotency guarantees, you can define a separate port to look up or record results by idempotency key; do not cram every responsibility into `OrderRepository` just because it relates to orders.

Adapter implementing the port with JPA:

```java
@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;
    private final OrderPersistenceMapper mapper;

    JpaOrderRepositoryAdapter(
            SpringDataOrderJpaRepository jpa,
            OrderPersistenceMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value()).map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        jpa.save(mapper.toEntity(order));
    }
}
```

The snippet is an outline; the mapper needs to handle value objects, relationships, and versions completely. Application does not receive `OrderJpaEntity` and does not call `SpringDataOrderJpaRepository` directly. As a result, the adapter can change how data is stored while the use case contract preserves its semantics.

## Write explicit dependency rules

A diagram is only valuable when the team agrees on which dependencies are permitted. For the example above, you can write rules such as:

1. Presentation only calls application use cases and DTO mappers; it does not call repositories or query the database directly.
2. Application orchestrates use cases and depends on domain and required ports; it does not import JPA adapters, controllers, or HTTP types.
3. Domain holds business rules and types; it does not depend on Spring, JPA, servlets, database drivers, or external APIs.
4. Infrastructure implements ports, converts data, and handles technical integrations; it does not become the owner of business policies.
5. Other modules only use the public contract of Ordering; they do not arbitrarily access internal entities, repositories, or tables.
6. Do not create dependency cycles between packages/layers. If two sides need to call each other, revisit contract ownership or use events/appropriate application orchestration.

These are guiding rules for the example. An application may choose a different package layout or layer count, but it should document exceptions and rationales. Do not leave rules only in documentation; you can use code reviews, module boundaries, or architecture tests to verify them automatically.

Example using ArchUnit to forbid domain from depending on outer layers:

```java
@AnalyzeClasses(packages = "com.example.shop")
class OrderArchitectureTest {
    @ArchTest
    static final ArchRule domainDoesNotDependOnOuterLayers =
        noClasses().that().resideInAPackage("..ordering.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..ordering.api..",
                "..ordering.application..",
                "..ordering.infrastructure.."
            );

    @ArchTest
    static final ArchRule applicationDoesNotDependOnInfrastructure =
        noClasses().that().resideInAPackage("..ordering.application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..ordering.infrastructure..");
}
```

This is an example of package rules; adjust package matchers and imports to match your actual project structure. Architecture tests do not prove business rules are correct, but they catch early when a change reverses or crosses dependency boundaries.

## Mark transaction boundaries and data consistency

On use case diagrams, mark where transactions begin and end. For creating an order in a single database, the application service is usually the right place for the boundary because it understands the entire use case:

```java
@Service
class PlaceOrderService implements PlaceOrderUseCase {
    private final CustomerRepository customers;
    private final ProductCatalog products;
    private final OrderRepository orders;
    private final PricingPolicy pricing;

    PlaceOrderService(
            CustomerRepository customers,
            ProductCatalog products,
            OrderRepository orders,
            PricingPolicy pricing) {
        this.customers = customers;
        this.products = products;
        this.orders = orders;
        this.pricing = pricing;
    }

    @Override
    @Transactional
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        Customer customer = customers.getById(command.customerId());
        List<Product> productList = command.lines().stream()
            .map(line -> products.getSellableProduct(line.productId()))
            .toList();

        List<OrderLine> lines = OrderLines.from(command.lines(), productList);
        Money total = pricing.calculate(customer, lines);
        Order order = Order.place(customer.id(), lines, total);
        orders.save(order);

        return new PlaceOrderResult.Created(order.id(), order.total());
    }
}
```

This is an outline of the order-writing flow. `ProductCatalog` is a port for reading product information; if product data resides in the same database, the adapter can share the same transaction manager. If it calls another service over the network, that call does not become an atomic part of the database transaction simply by executing inside a `@Transactional` method.

The illustrative code assumes data-reading ports share the same local persistence boundary. If `ProductCatalog` calls a remote service, consider performing the read/check step before the write transaction to avoid holding a transaction and connection open while waiting on the network. However, remote data can change after the check step; for inventory requiring a reservation guarantee, use a reservation command with an identifier/idempotency key and an asynchronous or compensating result-handling workflow. Reading "in stock" does not by itself guarantee the quantity remains available when the order commits.

With Spring proxies in common configurations, a transaction is started or joined when a call passes through the proxy. When the method completes normally, the transaction manager commits; when an exception matching the rollback rules is thrown, the transaction rolls back. By default, Spring typically rolls back on `RuntimeException` and `Error`, whereas checked exceptions do not automatically roll back unless `rollbackFor` is configured. Self-invocation within the same bean may bypass the proxy and therefore fail to trigger the transaction interceptor as expected.

If all write operations belong to the same database and the same transaction manager, atomicity can be guaranteed for those changes. `flush()` sends SQL to the database within the transaction, but it is not a commit; the transaction can still roll back. Do not report an order as successfully created before the commit has actually completed.

### Do not draw one transaction spanning multiple services as automatically atomic

Suppose creating an order also requires calling a Payment Service or Inventory Service. The Ordering database's local transaction cannot automatically roll back a payment already confirmed by the Payment service. If the network times out after Payment has processed the charge, the outcome may be undetermined. Diagrams must depict distributed boundaries and the handling workflow:

```mermaid
sequenceDiagram
    participant API as Order API
    participant APP as PlaceOrderService
    participant DB as Order DB
    participant OUT as Outbox publisher
    participant PAY as Payment Service

    API->>APP: PlaceOrderCommand
    APP->>DB: BEGIN
    APP->>DB: Save order (PENDING_PAYMENT)
    APP->>DB: Save PaymentRequested outbox event
    APP->>DB: COMMIT
    OUT->>DB: Read unpublished event
    OUT->>PAY: Request payment (stable operation ID)
    PAY-->>OUT: Payment result
    OUT->>DB: Record delivery / update workflow state
```

The transactional outbox writes the order and the event to be published in the same database transaction. A publisher dispatches the event after commit. Because the publisher may retry when uncertain whether the previous attempt was received, consumers must process idempotently by event ID or operation ID. The outbox prevents losing the intent to emit an event between commit and publish, though it does not by itself provide exactly-once delivery.

If a workflow consists of multiple independent steps across multiple services, you can use a Saga with progress statuses and compensating actions. Compensation is a new business operation, not a physical rollback of a previously committed transaction. Represent statuses such as `PENDING_PAYMENT`, `PAID`, `PAYMENT_FAILED`, or `CANCELLATION_PENDING` so operators and clients can understand progress.

## Draw contract and data diagrams

In addition to layer diagrams, a helpful contract diagram specifies which data crosses each boundary. For example:

```mermaid
flowchart LR
    R[CreateOrderRequest\nHTTP DTO] -->|map| C[PlaceOrderCommand\nApplication input]
    C -->|use case| A[PlaceOrderService]
    A -->|domain types| D[Order / Money / OrderLine]
    A -->|port contract| P[OrderRepository]
    P -.implemented by.-> J[JpaOrderRepositoryAdapter]
    J -->|persistence mapping| E[OrderJpaEntity]
    E --> DB[(Database schema)]
    A -->|result contract| O[PlaceOrderResult]
    O -->|map| H[HTTP response DTO]
```

During review, check:

- Are external DTOs used directly as entities or domain objects?
- Does the command express the use case intent rather than unnecessarily copying the entire request?
- Does the domain depend on Spring/JPA or HTTP types?
- Does the repository port express the use case's needs and avoid leaking schema?
- Is the adapter responsible for mapping between domain and persistence models?
- Do results and errors have stable codes for adapters to translate into HTTP or other protocols?
- Are sensitive data, actor/tenant scope, and authorization rules marked at the right boundaries?

Contracts should be small and clear. You do not need to create a new DTO for every internal call if two components genuinely share a stable model; however, at boundaries that change independently such as HTTP APIs, other modules, or external services, dedicated data types help prevent change propagation.

## Process for drawing diagrams for a new use case

Follow this sequence so diagrams reflect the actual problem rather than merely describing folder structure:

1. **Write the use case in business language.** Identify the actor, intent, input data, outcome, expected errors, and side effects.
2. **Identify responsibilities.** Place protocol handling in presentation, orchestration in application, rules in domain, and storage/integration technology in infrastructure.
3. **Draw the runtime flow.** Use arrows showing call order from controller through use case to domain/ports and adapters.
4. **Draw dependency direction separately.** Specify which package imports which package, which layer owns each interface, and which adapter implements it.
5. **Annotate contracts on arrows.** Name the command, result, port, event, or DTO; avoid generic, meaningless arrows.
6. **Mark transactions and consistency boundaries.** Show which changes share a database transaction and which steps are network calls, events, or eventual consistency.
7. **Mark errors and permissions.** Note where actor, tenant, validation, timeouts, retries, and business rejections are handled.
8. **Verify the diagram against code and tests.** Every box must correspond to a real responsibility; every important dependency rule should be protected by review or tests.

## Final review checklist

| Group | Question |
|---|---|
| Responsibilities | Does each layer have a clear purpose without taking over another layer's responsibilities? |
| Contracts | Are inputs, outputs, errors, and data semantics clear at every boundary? |
| Dependencies | Is domain independent of frameworks and infrastructure? Are there dependency cycles or layer-skipping calls? |
| Persistence | Do repository ports and adapters separate the contract from JPA/SQL details? |
| Transactions | Do transactions wrap the exact local operations needing atomicity? Is flush confused with commit? |
| Distributed consistency | Are network calls, events, retries, idempotency, and compensation accurately depicted? |
| Security | Are actor, tenant, and resource permissions verified server-side at the right use case? |
| Testing | Are there unit tests for rules, integration tests for adapters, and architecture tests for dependencies? |

A good diagram does not need to depict every class or every database column. It needs to clarify the path of a use case, contracts across boundaries, dependency direction, and consistency scope. When these are expressed and verified in code, the team can add features or change storage technologies with minimal ripple effects on unrelated parts.
