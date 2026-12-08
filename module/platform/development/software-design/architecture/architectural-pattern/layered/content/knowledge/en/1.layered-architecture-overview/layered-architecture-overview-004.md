# End-to-End Flow from User Interaction to Business Logic and Storage

In layered architecture, a request typically travels through multiple parts of the application: the UI receives the action, the presentation layer accepts the request, the application layer orchestrates the work, the business model applies rules, and the data access layer reads or writes information. Once the result is produced, data flows back through the layers so the application can return a response to the user.

Understanding this flow helps us know where each responsibility should live, identify communication boundaries between parts, and find the right place when fixing bugs or writing tests. This is a practical perspective for organizing software with layered architecture; the number of layers and their naming can vary with scale, framework, and system requirements.

## How Does a Request Move Through the Application?

Consider an ordering feature in a Java application using Spring Boot. A user selects products, enters quantities, and clicks **Place Order**. The browser sends an HTTP `POST /api/orders` request containing the order lines. The server needs to authenticate the user, validate the input data, confirm products are sellable, calculate and create the order, save the order, and then return the order ID and status to the UI.

Typical processing flow:

```mermaid
sequenceDiagram
    actor User as User
    participant UI as UI
    participant C as Controller
    participant A as Application Service
    participant D as Domain Model
    participant R as Repository Adapter
    participant DB as Database

    User->>UI: Click Place Order
    UI->>C: POST /api/orders
    C->>C: Validate input and build command
    C->>A: handle(command)
    A->>R: Look up customer and products via repository port
    R->>DB: Query data
    DB-->>R: Records
    R-->>A: Objects needed for business logic
    A->>D: Create order and apply rules
    D-->>A: Valid order
    A->>R: Save order via repository port
    R->>DB: INSERT / UPDATE
    DB-->>R: Save result
    R-->>A: Complete
    A-->>C: Use case result
    C-->>UI: HTTP 201 Created
    UI-->>User: Display order confirmation
```

The diagram shows the runtime call order. The repository port is an interface used by the layer needing persistence; when the application runs, Spring injects an adapter that implements that interface. Therefore, calls from the application layer can reach the adapter and database even though the application layer's source code only knows the interface.

## Responsibilities in Each Part

### 1. UI and Presentation Layer

The UI (web, mobile, or another client) collects user actions and sends requests to the server. In a Spring MVC application, the controller is the entry point of the presentation layer. The controller receives the HTTP request, reads authentication details already processed by Spring Security, converts request data into an appropriate input type, and invokes the corresponding use case.

The controller should focus on protocol and data representation: routes, HTTP methods, status codes, request DTOs, and response DTOs. It should not calculate order prices itself, decide whether a customer may buy a product, or write directly to multiple database tables. If those rules live inside the controller, the same business logic becomes hard to reuse from background jobs or other interfaces, and the controller becomes difficult to test independently.

Simplified example:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @AuthenticationPrincipal AppPrincipal principal,
            @Valid @RequestBody CreateOrderRequest request) {

        var command = new PlaceOrderCommand(
                principal.customerId(), request.lines());
        var result = placeOrder.handle(command);

        return ResponseEntity
                .status(HttpStatus.CREATED)
                .body(OrderResponse.from(result));
    }
}
```

`CreateOrderRequest` and `OrderResponse` are data types serving HTTP communication. `PlaceOrderCommand` and `PlaceOrderUseCase` represent the business invocation at the application level. Notice the example obtains the customer ID from the authenticated principal rather than trusting an arbitrary `customerId` sent by the client. In a real system, access rights to the customer and related resources must still be checked at a place consistent with security policy.

`@Valid` can validate input structure such as a non-empty list of order lines or positive quantities. However, checks at the HTTP boundary do not replace business invariants: an order must not contain discontinued products, which still must be protected in business logic even when the use case is invoked from another source.

### 2. Application Layer Orchestrates the Use Case

The application layer expresses what the system needs to do to complete a use case. For `PlaceOrderService`, the work might consist of:

1. Retrieving customer and product information through data access ports.
2. Checking use-case-level conditions, such as whether the customer is allowed to place an order.
3. Calling the domain model to create the order and apply relevant rules.
4. Requesting persistence of the result.
5. Returning a result sufficient for the presentation layer to build a response.

This layer orchestrates the steps, but it should not become the place holding all calculation rules and order invariants. It is commonly where transaction boundaries are set for a write operation. For example:

```java
@Service
class PlaceOrderService implements PlaceOrderUseCase {
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final OrderRepository orders;

    PlaceOrderService(
            CustomerRepository customers,
            ProductRepository products,
            OrderRepository orders) {
        this.customers = customers;
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public OrderResult handle(PlaceOrderCommand command) {
        var customer = customers.findActiveById(command.customerId())
                .orElseThrow(CustomerNotFoundException::new);

        var items = command.lines().stream()
                .map(line -> {
                    var product = products.findSellableById(line.productId())
                            .orElseThrow(ProductNotAvailableException::new);
                    return OrderItem.of(product.id(), product.price(), line.quantity());
                })
                .toList();

        var order = Order.place(customer.id(), items);
        orders.save(order);
        return OrderResult.from(order);
    }
}
```

This is illustrative code, omitting imports and implementation details. `@Transactional` requires database operations within the transaction scope to either all succeed or all roll back upon eligible errors. A database transaction does not automatically make a call to an external service (such as a payment gateway) an atomic part of the database transaction; multi-system workflows may require mechanisms like outbox, retry, or saga depending on requirements.

### 3. Business Model Protects Rules

The business model (domain model) represents core concepts and rules of the problem domain. In the ordering example, `Order` can guarantee that an order has at least one order line; `OrderItem` can guarantee positive quantities; a pricing policy can decide how prices are calculated under product rules.

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderItem> items;

    private Order(OrderId id, CustomerId customerId, List<OrderItem> items) {
        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("Order must have at least one line");
        }
        this.id = id;
        this.customerId = customerId;
        this.items = List.copyOf(items);
    }

    public static Order place(CustomerId customerId, List<OrderItem> items) {
        return new Order(OrderId.newId(), customerId, items);
    }
}
```

This example shows an invariant enforced directly in the model. The application cannot create an empty `Order` simply because a controller or background job forgot to validate the list. In small applications, simple rules may live in a service; when rules and states grow complex, a dedicated domain model usually makes them clearer and easier to test. You do not need to apply full Domain-Driven Design to every project in order to organize responsibilities sensibly.

The domain model should not depend on `HttpServletRequest`, controllers, `JpaRepository`, or database table details. As a result, business rules can be tested in plain Java without starting Spring.

### 4. Data Access Layer Translates Requests into Storage Operations

The application layer needs the ability to find and save orders, without needing to know whether data is stored via JPA, JDBC, a remote service, or another mechanism. It calls through an interface, often called a repository port or persistence port:

```java
public interface OrderRepository {
    void save(Order order);
}
```

An adapter in the infrastructure layer can implement that interface using Spring Data JPA:

```java
@Repository
class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository dataRepository;

    JpaOrderRepository(SpringDataOrderRepository dataRepository) {
        this.dataRepository = dataRepository;
    }

    @Override
    public void save(Order order) {
        dataRepository.save(OrderJpaEntity.from(order));
    }
}
```

`SpringDataOrderRepository` is a Spring Data repository working with `OrderJpaEntity`; the adapter is responsible for translating between the domain model and the storage representation. In simple projects, the JPA entity and the domain model are sometimes shared to reduce mapping code. That can be acceptable if boundaries remain clear and persistence annotations do not tie the model excessively to infrastructure. When business logic is complex or there are multiple storage mechanisms, separating the two models usually provides better independence.

The repository interface should live on the side that needs the capability (typically application or domain, depending on design). The adapter belongs to infrastructure and depends on the interface to implement it. This is one way of applying the Dependency Inversion Principle: business code does not need to depend directly on database libraries.

## Call Flow and Source-Code Dependency Direction

Runtime call flow and compile-time dependency direction are two different concepts. When processing a request, calls move from the controller to the application service, then through the repository port to the adapter and database. In source code, however, the application layer only depends on the repository interface; the adapter depends on that interface to implement it.

```mermaid
flowchart LR
    P[Presentation<br/>Controller / HTTP] --> A[Application<br/>Use case]
    A --> D[Domain<br/>Business rules]
    A --> Port[Repository port]
    Infra[Infrastructure<br/>JPA / JDBC adapter] -. implements .-> Port
    Infra --> DB[(Database)]
```

The diagram above shows source-code relationships at a high level. It does not mean domain must own every repository interface; the placement of a port depends on which part owns that need. What matters is that the business layer is not forced to know storage implementation details.

In closed layering, a layer usually calls only the layer immediately below it. For example, the controller calls the application service; application orchestrates domain and necessary ports. This keeps flows easy to trace and limits the presentation layer from arbitrarily reaching deep into data access. In open layering, a layer may be allowed to call past an intermediate layer when there is a clear reason, such as a simple read query going to a dedicated query service. If skipping layers is allowed arbitrarily, business rules and data access gradually scatter, making the architecture hard to understand. Choose an appropriate policy and apply it consistently.

## Logical Layers Are Not Synonymous with Deployment Tiers

Presentation, application, domain, and data access are **logical layers**: they describe responsibilities and boundaries in design. They do not have to be four separate servers or four separate processes. A monolithic Spring Boot application can package controllers, services, domain models, and JPA adapters inside the same JAR file, run on a single application server, and connect to a single database server.

Conversely, a **deployment tier** describes where software actually runs and operational communication boundaries. For example, the browser is a client tier, Spring Boot is a server tier, and PostgreSQL is a storage tier. One server tier can contain multiple logical layers. Splitting logical layers into separate deployable services increases network, operational, and data consistency complexity; it should only be done when there is a need for independent scaling, deployment, ownership, or reliability.

## Handling Results, Errors, and Transactions

When persistence succeeds, the adapter returns the result to the application service. The service builds an `OrderResult`; the controller converts that result into an `OrderResponse` and selects an appropriate HTTP status code, such as `201 Created` when a resource is successfully created. The UI receives the response and displays the order ID.

When errors occur, each layer should report errors using concepts appropriate to its responsibility. Domain can reject an invalid state; application can report that a customer or product was not found; data access can encounter connection or constraint errors. A mechanism such as `@ControllerAdvice` in the presentation layer can map known errors to stable HTTP status codes and response bodies. Internal stack traces or SQL details should not be returned to the client.

Transaction boundaries are typically placed around write use cases so that reading required state, making changes, and persisting results are coordinated consistently. Concurrency scenarios must be considered carefully—for example, two requests simultaneously purchasing the last item in stock. Checking stock once before writing does not by itself guarantee another request will not slip in between; the system may need locking, conditional updates, optimistic locking, or reservation mechanisms depending on business rules.

## Testing at Each Boundary

The end-to-end flow can be tested at multiple levels, each answering a different question:

| Test Level | What Is Tested | Example |
|---|---|---|
| Domain unit test | Business rules and invariants | Empty orders are rejected; line quantities must be positive |
| Application unit test | Orchestration sequence and use-case decisions | When a product is not sellable, the use case does not save the order |
| Web/controller test | HTTP contract and request/response conversion | Valid request returns `201`; invalid data returns `400` |
| Adapter integration test | Mapping and queries with real storage technology | JPA saves and accurately reads back order data |
| End-to-end test | Components collaborating through a real flow | Sends an HTTP request and verifies data is persisted and response is correct |

You can use JUnit for unit tests, Spring MVC Test or MockMvc for controllers, and Testcontainers to test adapters against a database compatible with the production environment. Not every test needs to start the entire application: tests at the right boundary typically run faster and pinpoint root causes more clearly. Some end-to-end tests remain useful for verifying overall configuration and integration.

## When Should the Flow Be Adjusted?

Not every request needs to go through every component. A simple read endpoint can use a query service or projection to return data efficiently, provided access permissions and relevant rules are still properly enforced. A complex update operation may need a behavior-rich domain model. A background job can invoke the same application use case without going through an HTTP controller.

Layered architecture creates boundaries so changing one part affects others less, but every boundary also carries a cost: extra interfaces, mapping classes, dependency injection configuration, and navigation hops. If a service merely forwards calls verbatim without protecting a responsibility or providing a useful substitution point, it may be making the architecture verbose. Conversely, if a controller contains SQL, domain depends on Spring Data, or multiple places duplicate the same rule, responsibilities are being mixed.

When designing a new feature, trace these questions: who receives communication, who orchestrates the use case, which rules must always hold, and who is responsible for saving or retrieving data? Place code in the part answering each question, keep dependency direction intentional, and test at the boundaries. That is the foundation for organizing software with layered architecture while remaining able to adjust the number of layers and degree of separation to real needs.
