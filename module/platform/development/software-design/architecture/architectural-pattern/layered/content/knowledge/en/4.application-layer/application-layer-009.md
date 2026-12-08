# Tracing the Order Creation Flow from Presentation to Persistence

An order creation request passes through several responsibilities before data is written to the database. The presentation layer receives HTTP communication; the application layer orchestrates the use case; the business model decides whether the order is valid; the data access layer converts and persists state. Understanding the complete path helps determine where to place logic, transaction boundaries, and how to test each part.

This lesson traces a POST /api/orders request in a Java application using Spring. The example illustrates organizing software with layered architecture: distinguishing logical layers from deployment processes, clarifying contracts between layers, and following both calls and data. An application may use a different number of layers or naming conventions; the roles below are a useful division of responsibilities, not a mandatory formula for every system.

## 1. Roles Along the Request Path

The order placement example has four responsibility groups:

| Component | Responsibility in the Order Creation Flow |
|---|---|
| Presentation layer | Receives HTTP request, validates input structure, converts transport data into an application command, and builds HTTP response |
| Application layer | Orchestrates use case, fetches needed information via ports, defines transaction boundaries, and requests saving the order |
| Domain layer | Represents the order and enforces business rules such as valid quantities, order requiring line items, and valid state |
| Infrastructure/data access layer | Implements persistence ports, maps business models to persistence entities, and interacts with JPA/database |

These are **logical layers**. In a typical Spring Boot application, controllers, services, domain objects, and JPA adapters can all run in one process and be packaged into a single JAR file. Splitting into layers does not automatically mean splitting into separate servers or deployment services.

A request traverses the components in roughly the following order:

~~~mermaid
sequenceDiagram
    actor Client
    participant Web as Filter chain / DispatcherServlet
    participant C as OrderController
    participant A as PlaceOrderService
    participant P as PricingPort
    participant D as Order domain
    participant R as JpaOrderRepository
    participant J as Spring Data JPA
    participant DB as Database

    Client->>Web: POST /api/orders
    Web->>C: Invoke controller after routing
    C->>C: Bind JSON and validate request
    C->>A: place(PlaceOrderCommand)
    A->>P: Fetch current prices by SKU
    P-->>A: Priced order lines
    A->>D: Order.place(...)
    D-->>A: Valid order
    A->>R: save(order) via repository port
    Note over A,R: Runtime dispatch to JPA adapter injected by Spring
    R->>J: Convert and call save(entity)
    J->>DB: Execute SQL on flush
    DB-->>J: Write result
    J-->>R: Persistence operation complete
    R-->>A: save complete
    Note over A,DB: Transaction interceptor commits when application method completes successfully
    A-->>C: PlaceOrderResult
    C-->>Client: 201 Created + response body
~~~

The diagram shows the typical path of a synchronous request. Details such as security, caching, logging, tracing, or message brokers can be added to the system as needed.

## 2. Step 1 — HTTP Request Enters the Presentation Layer

The client sends JSON to the endpoint:

~~~http
POST /api/orders
Content-Type: application/json

{
  "customerId": "4a88b6b0-6a2a-4ec7-9a9e-bda8b5c9f0a1",
  "items": [
    { "sku": "BOOK-101", "quantity": 2 },
    { "sku": "PEN-205", "quantity": 3 }
  ]
}
~~~

In a Spring MVC application, the request typically passes through the servlet filter chain before DispatcherServlet selects the matching controller. Filters may handle authentication, request-level authorization, CORS, or recording correlation info. DispatcherServlet locates the handler based on controller mappings and dispatches the request to the corresponding method.

The controller is the entry point of HTTP communication. It understands paths, JSON, status codes, and API data types. The controller can validate input structure using Bean Validation, but it should not decide business rules itself, such as whether the customer may buy this item or whether total quantity exceeds an order limit.

Example request DTOs:

~~~java
public record CreateOrderRequest(
    @NotNull UUID customerId,
    @NotEmpty List<@Valid OrderItemRequest> items
) {}

public record OrderItemRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}
~~~

The controller converts the transport DTO into a use case command:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        var command = new PlaceOrderCommand(
            request.customerId(),
            request.items().stream()
                .map(item -> new RequestedItem(item.sku(), item.quantity()))
                .toList()
        );

        var result = placeOrder.place(command);
        var response = new CreateOrderResponse(result.orderId());
        var location = URI.create("/api/orders/" + result.orderId());
        return ResponseEntity.created(location).body(response);
    }
}
~~~

CreateOrderRequest and CreateOrderResponse belong to the HTTP contract. PlaceOrderCommand and PlaceOrderResult belong to the use case contract. Converting in the controller keeps the application layer from depending on Spring MVC annotations or JSON structures.

In the example, the controller only translates data and formats the result. If the request is structurally invalid, Bean Validation can reject it before invoking the use case. Authentication or business rule errors will be mapped to HTTP responses in an appropriate place, usually @RestControllerAdvice.

## 3. Step 2 — Application Layer Orchestrates the Use Case

The application layer receives a request meaningful to the business: create an order for a customer with the requested SKUs and quantities. It decides which capabilities to call, in what order, and within what transaction scope.

For instance, selling prices must be retrieved from an authoritative server-side source. Never blindly use unit prices sent by the client, because callers can tamper with JSON. The application layer can ask a pricing port to provide current prices, then pass the priced data to the domain model.

Command and result types:

~~~java
public record RequestedItem(String sku, int quantity) {}

public record PlaceOrderCommand(
    UUID customerId,
    List<RequestedItem> items
) {}

public record PlaceOrderResult(UUID orderId) {}
~~~

The pricing port and order repository port describe capabilities the use case needs:

~~~java
public interface ProductPricing {
    List<OrderLine> price(List<RequestedItem> items);
}

public interface OrderRepository {
    void save(Order order);
}
~~~

Example orchestrating service:

~~~java
public interface PlaceOrderUseCase {
    PlaceOrderResult place(PlaceOrderCommand command);
}

@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductPricing pricing;
    private final OrderRepository orders;

    public PlaceOrderService(ProductPricing pricing, OrderRepository orders) {
        this.pricing = pricing;
        this.orders = orders;
    }

    @Override
    @Transactional
    public PlaceOrderResult place(PlaceOrderCommand command) {
        var pricedLines = pricing.price(command.items());
        var order = Order.place(command.customerId(), pricedLines);
        orders.save(order);
        return new PlaceOrderResult(order.id());
    }
}
~~~

The service does not need to know which table data comes from, what JPA entity names are, or how SQL queries are written. It knows the ProductPricing and OrderRepository contracts and orchestrates them to complete the use case.

Depending on the system, use case interfaces and ports may reside in an application package or a dedicated contracts module. A small project might not need interfaces for every service. What matters is that dependencies make clear who provides which capability and the application layer is not tied to concrete storage details.

## 4. Step 3 — Domain Model Enforces Order Rules

After obtaining pricing from the server-side source, the application layer asks the domain to create the order. The domain is responsible for protecting order invariants, regardless of whether the request came from HTTP, a background job, or another processing flow.

Minimal example:

~~~java
public record OrderLine(String sku, int quantity, Money unitPrice) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (unitPrice == null || unitPrice.isNegative()) {
            throw new IllegalArgumentException("Unit price is invalid");
        }
    }
}

public class Order {
    private final UUID id;
    private final UUID customerId;
    private final List<OrderLine> lines;

    private Order(UUID id, UUID customerId, List<OrderLine> lines) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
    }

    public static Order place(UUID customerId, List<OrderLine> lines) {
        if (customerId == null) {
            throw new IllegalArgumentException("Customer is required");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("An order needs at least one item");
        }
        return new Order(UUID.randomUUID(), customerId, lines);
    }

    public UUID id() {
        return id;
    }

    public UUID customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return lines;
    }
}
~~~

This is an illustrative model, not a complete order model for production. Systems may need rules for inventory, customer limits, currency, taxes, discounts, shipping addresses, or status. Rules belonging to the correctness of the order should sit in the domain model or a clearly owning business component, rather than being checked only in controllers.

Not every application needs a rich domain model. For simple business logic, the model can consist of data types and small validation functions. When rules are complex and change frequently, centralizing invariants in domain objects ensures different call paths comply consistently.

## 5. Step 4 — From Repository Port to JPA Adapter

Once the order is validly created, the application layer asks OrderRepository to save the order. This is a contract for the ability to store and retrieve orders; it does not dictate using JPA, SQL, or a specific database engine.

The infrastructure layer provides an adapter implementing the contract:

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    public JpaOrderRepository(SpringDataOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public void save(Order order) {
        jpa.save(OrderEntity.from(order));
    }
}
~~~

OrderEntity is the persistence model, which can carry JPA annotations and relational structures matching the database:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLineEntity> lines = new ArrayList<>();

    protected OrderEntity() {}

    public static OrderEntity from(Order order) {
        var entity = new OrderEntity();
        entity.id = order.id();
        entity.customerId = order.customerId();
        entity.lines = order.lines().stream()
            .map(line -> OrderLineEntity.from(line, entity))
            .collect(Collectors.toCollection(ArrayList::new));
        return entity;
    }
}
~~~

The snippet only illustrates mapping direction; accessors, constructors, and the line item entity must be completed per the project's concrete JPA configuration. The point to notice is that the adapter is responsible for converting from the domain model to the storage model. Controllers and application services do not need to import OrderEntity or SpringDataOrderJpaRepository.

Spring Data JPA provides repository operations at the persistence level. When the adapter calls save, JPA may manage the entity inside the persistence context. Actual SQL statements may be sent immediately or deferred until flush time. Therefore, save() returning does not necessarily mean the transaction has committed or that data is durably confirmed in the database.

## 6. Step 5 — Understanding Transaction Boundaries and When Data Is Written

In the example, @Transactional is placed on the application service method. When the method is called via Spring's proxy, the transaction interceptor starts or joins a transaction according to propagation configuration. If the method exits normally, the interceptor commits; if an exception matching rollback rules occurs, the transaction rolls back.

The typical sequence is:

1. Spring opens or joins a transaction before invoking the application method.
2. The service fetches pricing and creates the order.
3. The adapter calls JPA to save the entity; the entity becomes managed in the persistence context.
4. On flush, JPA synchronizes changes into SQL statements and sends them to the database.
5. The transaction manager commits the transaction when the application method completes successfully.
6. Control returns to the controller after the proxy call finishes; the controller builds the HTTP response.

When SQL is issued depends on the operation, ID generation strategy, flush mode, and JPA provider. Some operations may force an early flush; some are synchronized only at transaction commit. Database constraints may also be checked only at flush or commit time, depending on constraint type and configuration.

Therefore, do not interpret repository.save() as proof that data is already committed. If a constraint error must be verified at a specific point, an intentional flush can be considered, though flush is still not equivalent to commit.

Spring's @Transactional is usually proxy-based. An internal call from one method to another inside the same bean may not pass through the proxy and thus will not trigger transaction boundaries as expected. Placing transactions on externally invoked application methods generally makes boundaries easier to reason about. Transactions also cover only resources managed by the transaction manager; calling an external API or sending an email does not automatically become an atomic part of the database transaction.

## 7. Step 6 — Returning Results to the Presentation Layer

When the service returns PlaceOrderResult, the application layer supplies only the data needed for the use case, such as the order ID. The controller converts that outcome into the HTTP contract:

~~~java
public record CreateOrderResponse(UUID orderId) {}
~~~

For a successful creation request, the API typically returns 201 Created, optionally with a Location header pointing to the newly created resource and a response body containing the order ID. The exact representation depends on the system's API contract.

Errors at each step also need intentional mapping:

| Error Source | Example | Common HTTP Response |
|---|---|---|
| Binding/validation in presentation | Wrong JSON type, missing SKU, quantity less than 1 | 400 Bad Request |
| Business rules | Customer ineligible to order, item unsellable | 409 Conflict or 422 Unprocessable Content, per contract |
| Resource not found | Customer or SKU not found | 404 Not Found if API models this as missing resource |
| Infrastructure/database | Database temporarily unavailable | Usually server error like 5xx; do not return SQL details to client |

A @RestControllerAdvice can translate defined exceptions into consistent responses. Do not catch every exception and return 400, because configuration errors or database failures are not always caused by invalid client requests. Detailed technical information should be logged server-side with a correlation ID, avoiding sensitive data or internal SQL queries in responses.

## 8. Testing the Flow Across Each Boundary

Each responsibility can be tested independently, then supplemented with integration tests for the end-to-end path:

| Test Type | Scope | What to Verify |
|---|---|---|
| Domain unit tests | Order, OrderLine, business rules | Empty orders, bad quantities, or invalid prices are rejected; valid orders retain proper data |
| Application unit tests | PlaceOrderService with mocked ports | Pricing called, order created, and save requested in order; result returns right order ID |
| Web/MVC tests | Controller with mocked use case | Endpoint mapping, JSON binding, validation, status codes, and response body |
| Persistence integration tests | JpaOrderRepository, JPA mapping, and test database | Entities and order lines map, persist, and reload accurately |
| End-to-end/integration tests | HTTP request through Spring context to test database | Components wire up properly; transactions and HTTP responses match contract |

For instance, unit tests for the service can use fake or mock ProductPricing and OrderRepository to verify orchestration without starting Spring or a database. Persistence tests should use a database compatible with the behavior being tested, especially when relying on specific data types, constraints, or SQL. A test that only mocks the repository does not prove JPA mappings work.

Not every change needs to run the entire slow end-to-end suite. Choose test levels based on the risk of what changed, while keeping at least some integration tests to catch configuration and wiring errors across layers.

## 9. Common Design Mistakes When Tracing the Flow

- **Controller does too much:** the controller computes prices, checks stock, builds entities, and calls repositories itself. HTTP communication then owns business logic and makes reusing the use case from other sources hard.
- **Application service knows JPA details:** the service imports concrete Spring Data entities or repositories. This couples orchestration to storage technology and makes swapping adapters harder.
- **Putting every rule in the application service:** letting the service just orchestrate is good, yet if order invariants are scattered across service branches, other creation or update flows may miss them. Rules belonging to order state should be protected by the appropriate business model.
- **Trusting price data from the client:** callers can modify prices in JSON. Prices and authoritative data must be determined from server-side sources.
- **Confusing save with commit:** saving in a repository may only update the persistence context. Errors may surface only on flush or commit.
- **Placing transaction boundaries wrong:** too small a transaction may fail to cover all business changes needing atomicity; too wide a transaction holds connections and locks too long. Choose boundaries around the use case requiring consistency.
- **Letting persistence entities leak to the API:** schema or mapping changes can force HTTP layers to change. API DTOs should reflect the communication contract, not table structures.

## 10. Practical Considerations

An order creation flow can be implemented with controllers, application services, domain objects, repository ports, and persistence adapters as shown in the example. However, not every system needs a separate use case interface, a DTO at every layer crossing, or a complex domain model. In small applications, some components can be leaner; in large domains, boundaries may need to be clearer and stricter.

Choose the degree of separation based on what needs to change independently and which rules need protection. Presentation should handle communication; application should orchestrate; the business model should uphold needed invariants; infrastructure adapters should handle technical details. If a component is doing another layer's job, review contracts and dependency directions.

When tracing a real request, be able to answer six questions: where is the request received, where is data converted into a command, who orchestrates the use case, where are order rules checked, who converts the model to storage data, and when is the transaction committed. Answering these clearly lets you read code along the business flow rather than merely chasing class or package names.
