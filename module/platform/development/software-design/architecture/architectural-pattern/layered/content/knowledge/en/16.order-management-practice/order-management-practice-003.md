# Order Management Practice

## Implementing the Order Creation Flow from API Through Business Logic to Storage

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — **Learning to organize software using a layered architecture** — the order creation flow is a practical example showing how layers collaborate while preserving separate responsibilities. The API receives requests and validates protocol data; the application layer orchestrates the use case; the domain model protects business rules; and the data access layer translates the model into storage structures.

This lesson follows a `POST /api/orders` request from the moment the client sends a list of products until the order is committed to the database and the API returns `201 Created`. Examples use Java and Spring Boot, Spring Data JPA, and a relational database. Types and package names are illustrative; what matters are the boundaries and processing order.

## 1. Define behavior and input data

A minimal order creation request contains a list of products and quantities. The client must not decide the final price or order status itself. Prices must come from the system's trusted data source, while the initial status is determined by business rules.

Example JSON:

```json
{
  "items": [
    { "productId": "7a13c5c0-8f62-4c3c-9b36-1dfe82fca101", "quantity": 2 },
    { "productId": "d8c6c52a-7d84-4b5d-9e1c-0d85f9f19f02", "quantity": 1 }
  ]
}
```

Customer identity should be taken from the authenticated principal rather than trusting an arbitrary `customerId` in the body. The request only contains data the client is allowed to propose; the server is responsible for determining prices, product names, order identifier, and status.

Before writing code, define the basic conditions:

- The request must have at least one order line.
- Each line must have a valid `productId` and a `quantity` greater than 0.
- Products must exist and currently be permitted for sale.
- Prices and descriptive details are fetched from server-side data sources.
- The order stores a snapshot of essential details at placement time, such as product name and unit price.
- Total amount and status are produced by domain rules, not accepted directly from the client.

## 2. View the whole flow before diving into each layer

```text
Client
  |
  | POST /api/orders + JSON
  v
OrderController (Presentation)
  |  deserialize, validate request, get customer from principal
  |  Request DTO -> Command
  v
PlaceOrderService (Application)
  |  load product info via port
  |  orchestrate use case and transaction
  v
Order / OrderLine / Money (Domain)
  |  check invariants, create PLACED status
  v
OrderRepository (port)
  |
  v
JpaOrderRepositoryAdapter (Data Access)
  |  Domain -> JPA Entity
  v
Spring Data JPA -> Database
  |
  | transaction proxy commits after handle() returns
  v
Controller receives OrderId after commit
  |
  v
OrderController -> 201 Created + Location
```

The diagram shows the primary call flow. In source code, the application service depends on repository/port contracts; the JPA adapter implements those contracts. Therefore, application does not need to know tables, SQL queries, or concrete JPA classes.

## 3. Presentation layer: receive requests and convert to commands

### Request DTO and validation at the API boundary

Request DTOs reflect the HTTP contract. Bean Validation checks basic structure and input data before calling the use case:

```java
public record CreateOrderRequest(
    @NotEmpty List<@Valid CreateOrderItemRequest> items
) {}

public record CreateOrderItemRequest(
    @NotNull UUID productId,
    @Positive int quantity
) {}
```

`@NotEmpty` ensures the list has elements; `@Valid` triggers validation on each line; `@Positive` requires quantity greater than 0. This is data validation at the HTTP boundary. Domain still needs to protect its invariants because it can be invoked by jobs, message consumers, or another use case bypassing this controller.

### Controller handles communication only

The controller translates requests into commands and returns HTTP responses. It does not query JPA, calculate prices, or mutate order status itself.

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final PlaceOrderService placeOrder;

    OrderController(PlaceOrderService placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal AuthenticatedCustomer principal) {

        var items = request.items().stream()
            .map(item -> new PlaceOrderItem(
                new ProductId(item.productId()), item.quantity()))
            .toList();

        var command = new PlaceOrderCommand(principal.customerId(), items);
        OrderId orderId = placeOrder.handle(command);

        URI location = URI.create("/api/orders/" + orderId.value());
        return ResponseEntity.created(location)
            .body(new CreateOrderResponse(orderId.value()));
    }
}

public record CreateOrderResponse(UUID orderId) {}
```

`AuthenticatedCustomer` is an application principal type provided by Spring Security after authentication; exact names and configuration vary by project. If the API uses another authentication mechanism, the controller still needs to retrieve user identity from a trusted context. Do not let clients send `customerId` and assume it represents an authenticated identity.

The controller returns `201 Created` after the application service call completes. `Location` points to the newly created order resource. If transaction commit fails, the call through the Spring transaction proxy throws an error back to the controller and no success response is sent.

## 4. Application layer: orchestrate the order creation use case

The application layer receives a command meaningful to the use case. The command does not depend on JSON, HTTP status, or JPA entities:

```java
public record PlaceOrderCommand(
    CustomerId customerId,
    List<PlaceOrderItem> items
) {}

public record PlaceOrderItem(ProductId productId, int quantity) {}
```

The application service is responsible for orchestration:

1. Determine the set of products needed.
2. Fetch details of products currently permitted for sale via a port.
3. Build order lines with server-side name and unit price snapshots.
4. Invoke the domain model to create the order and verify invariants.
5. Ask the repository to save the order.
6. Return the order identifier.

Contracts required by application can be declared as follows:

```java
public interface ProductCatalogPort {
    Map<ProductId, ProductSnapshot> findActiveProducts(Set<ProductId> ids);
}

public record ProductSnapshot(
    ProductId id,
    String name,
    Money unitPrice
) {}

public interface OrderRepository {
    void save(Order order);
}
```

Example application service:

```java
@Service
class PlaceOrderService {
    private final ProductCatalogPort catalog;
    private final OrderRepository orders;
    private final Clock clock;

    PlaceOrderService(
            ProductCatalogPort catalog,
            OrderRepository orders,
            Clock clock) {
        this.catalog = catalog;
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public OrderId handle(PlaceOrderCommand command) {
        if (command.items().isEmpty()) {
            throw new EmptyOrderException();
        }

        Set<ProductId> productIds = command.items().stream()
            .map(PlaceOrderItem::productId)
            .collect(Collectors.toSet());

        Map<ProductId, ProductSnapshot> products =
            catalog.findActiveProducts(productIds);

        List<OrderLine> lines = command.items().stream()
            .map(item -> {
                ProductSnapshot product = products.get(item.productId());
                if (product == null) {
                    throw new ProductNotAvailableException(item.productId());
                }
                return new OrderLine(
                    product.id(), product.name(),
                    product.unitPrice(), item.quantity());
            })
            .toList();

        Order order = Order.place(command.customerId(), lines, clock.instant());
        orders.save(order);
        return order.id();
    }
}
```

This is a structural example; identifier types, exceptions, and adapters must be defined in a real application. `ProductCatalogPort` in the example is assumed to access internal data or a data source participating in the same transaction boundary. If fetching prices calls a remote service, avoid holding a database transaction open while waiting on the network; define a quote contract and price-lock timing separately.

The application service orchestrates, but it does not set prices from the request and does not mutate internal fields of `Order` itself. It asks the domain to create a valid order and asks the repository to persist it.

## 5. Domain layer: protect order invariants

The domain model represents business concepts and enforces conditions that must always hold, regardless of whether the call comes from HTTP, a background job, or a message consumer.

Example of an order line storing a snapshot of details at placement time:

```java
public record OrderLine(
    ProductId productId,
    String productName,
    Money unitPrice,
    int quantity
) {
    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(productName);
        Objects.requireNonNull(unitPrice);
        if (quantity <= 0) {
            throw new InvalidOrderQuantityException(quantity);
        }
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}
```

The order validates the order line list and initializes the starting status:

```java
public class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private final Instant placedAt;
    private OrderStatus status;

    private Order(
            OrderId id,
            CustomerId customerId,
            List<OrderLine> lines,
            Instant placedAt) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.placedAt = placedAt;
        this.status = OrderStatus.PLACED;
    }

    public static Order place(
            CustomerId customerId,
            List<OrderLine> lines,
            Instant placedAt) {
        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }
        return new Order(
            OrderId.newId(), customerId, lines, placedAt);
    }

    public OrderId id() { return id; }
}
```

Getters and total calculation details are omitted from the snippet. In a full domain, total amount can be calculated from each line's `subtotal()` using `Money` to keep rounding rules and currency units consistent. If an order may only use one currency, the domain must verify all lines share the same currency before summing.

Points to maintain:

- Unit prices come from the server-side catalog, never from prices sent by the client.
- `OrderLine` holds a snapshot of name and price so existing orders do not change when the catalog updates products.
- Quantities must be positive and an order must have at least one line.
- Initial status is created by the domain, such as `PLACED` or `PENDING_PAYMENT` depending on policy.
- Order identifiers are generated server-side.

Not all checks belong in the domain. Checking whether JSON parses as a UUID belongs in presentation; checking whether a product exists or is sellable may require an application port; invariants of the order and order lines belong in the domain.

## 6. Data access layer: persist aggregates via a repository adapter

Application only knows the `OrderRepository` contract. The data adapter converts `Order` into a persistence entity and uses Spring Data JPA to save it:

```java
@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository repository;

    JpaOrderRepositoryAdapter(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public void save(Order order) {
        repository.save(OrderEntity.fromDomain(order));
    }
}

interface SpringDataOrderRepository
        extends JpaRepository<OrderEntity, UUID> {
}
```

The persistence entity reflects the schema and ORM relationships:

```java
@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @OneToMany(cascade = CascadeType.ALL, orphanRemoval = true)
    @JoinColumn(name = "order_id")
    private List<OrderLineEntity> lines = new ArrayList<>();

    protected OrderEntity() { }

    static OrderEntity fromDomain(Order order) {
        // Map id, customerId, status, placedAt, and each order line.
        // Conversion details omitted.
        return new OrderEntity();
    }
}
```

The entity snippet illustrates how an ORM maps an order and its lines; mapping methods are omitted to focus on boundaries. In a real implementation, all fields, foreign keys, money precision/scale, and appropriate constraints must be mapped and configured. `@EmbeddedId`, `@Embeddable`, or other mappings can be used depending on schema.

The repository adapter is where JPA details are handled. Never return `OrderEntity`, `HibernateProxy`, or database driver types up to application/controllers. Separating the domain model from persistence entities lets you change the schema or ORM without forcing HTTP contracts to change.

## 7. Transactions: when is the order actually saved?

`@Transactional` is usually placed on the application service because it defines the data scope of the use case. In this example, reading internal products, creating the order, and saving the aggregate participate in the same database transaction if they share the same transaction manager and datasource.

Basic sequence:

1. Spring transaction proxy opens a transaction before invoking the body of `handle()`.
2. Application service reads required data, builds domain objects, and calls the repository.
3. JPA may place the entity in the persistence context; calling `save()` does not necessarily issue all SQL immediately on that line.
4. When `handle()` finishes normally, the transaction interceptor commits before returning control to the controller.
5. If flush/commit succeeds, the controller receives `OrderId` and builds the `201 Created` response.
6. If an error occurs before commit or during flush/commit, the transaction rolls back per configuration and the error propagates to the HTTP error-handling layer.

By Spring default, unchecked exceptions (`RuntimeException`) and `Error` trigger transaction rollback; checked exceptions do not automatically roll back unless configured with `rollbackFor` or an equivalent rule. If a business exception must trigger rollback, use a consistent exception type and configuration rather than assuming every exception behaves identically.

`@Transactional` works via proxies in common Spring setups. Internal calls within the same object (self-invocation) do not go through the proxy like calls from another bean, so annotations on internally called methods may not create transaction boundaries as expected. Place boundaries on public methods of beans invoked through a Spring proxy and check propagation when a transaction already exists.

A database transaction only protects operations participating in the same transaction manager/datasource. If the application service calls a Payment Service or Inventory Service over HTTP, the current JPA transaction cannot roll back changes already committed in that other service. When order creation requires reserving stock or charging payment in an external service, design a workflow with intermediate statuses, idempotency, outbox/saga, and compensating actions; do not treat a single annotation as a distributed transaction.

## 8. Error handling and API responses

Each layer can detect different kinds of errors. The API should translate internal errors into stable responses without exposing SQL, table names, or stack traces.

| Situation | Typical detection point | Possible API response |
| --- | --- | --- |
| Malformed JSON or missing fields | Deserialization/Bean Validation in presentation | `400 Bad Request` |
| Product does not exist or is not sellable | Application when calling catalog port | `404 Not Found` or `422 Unprocessable Content`, per API contract |
| Business rule disallows order creation | Domain/application | `409 Conflict` or `422`, depending on error semantics |
| Constraint error or storage failure | Adapter/database on flush or commit | `409` if a known business conflict; otherwise appropriate server error |
| Database or dependency temporarily unavailable | Infrastructure | `503 Service Unavailable` when appropriate, optionally with retry guidance |

`@RestControllerAdvice` can map defined exceptions to `ProblemDetail` or a consistent error response. Mapping should be based on categorized business/technical error types; do not turn every error into `400` or catch `Exception` and mask the root cause.

Condensed example:

```java
@RestControllerAdvice
class ApiExceptionHandler {
    @ExceptionHandler(ProductNotAvailableException.class)
    ResponseEntity<ProblemDetail> productUnavailable(
            ProductNotAvailableException exception) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_ENTITY);
        problem.setTitle("Product unavailable");
        problem.setDetail("One or more products cannot be ordered.");
        return ResponseEntity.unprocessableEntity().body(problem);
    }
}
```

Messages returned to clients should not contain sensitive internal details. Technical logs can record correlation IDs and root causes for operations teams to investigate.

## 9. Consistency points requiring explicit decisions

### Price at order creation time

Orders typically store a snapshot of prices at placement time. You must define the exact price-lock moment and how to handle concurrent price changes. If prices come from the same database, transactions and isolation govern the snapshot seen by queries; if you need to guarantee a previously quoted price remains valid, use a time-bound quote or price version. Never use client-sent prices as the source of truth.

### Duplicate requests on client retry

A client may resend `POST /api/orders` due to timeout or lost response even though the server already committed the order. If every submission creates a new order, the customer can end up with duplicate orders. For APIs needing protection against this scenario, use a client-generated idempotency key for a single placement intent; store the key with its result in the database under a unique constraint so two concurrent requests cannot create two orders. When receiving an already processed key again, return the prior result per the API contract.

### Invariants must be protected at the right place

The domain checks rules within an object; database constraints protect data against concurrency and bugs across multiple write paths. For example, foreign keys protect customer relationships, `NOT NULL` protects required fields, and unique constraints protect order codes or idempotency keys. Do not rely solely on a Java `if` statement to enforce a system-wide uniqueness condition when multiple transactions can write concurrently.

## 10. Test the entire order creation flow

Testing should cover each boundary as well as several integrated flows:

- **Controller tests:** valid requests produce `201` with `Location`; requests missing lines or with invalid quantities receive `400`; customer ID is taken from the authenticated principal.
- **Domain unit tests:** empty orders are rejected; non-positive quantities are rejected; total amount and line snapshots are accurate; initial status is correct.
- **Application service tests:** required products are loaded; unavailable products are rejected; prices are never taken from the client; repository is called to save the right aggregate.
- **Repository integration tests:** saving an order with its lines and reading it back preserves identifiers, status, timestamp, and snapshot prices.
- **Transaction integration tests:** an error in the flow rolls back database changes; errors at flush/commit do not return a success response.
- **Concurrency/idempotency tests:** two requests with the same idempotency key do not create two orders; constraints and conflict handling work properly.

Some integration tests should run against the same database type as deployment because constraint behavior, locking, precision, and transactions can differ in substitute databases. Domain unit tests do not need to start Spring or a database.

## 11. Order creation flow review checklist

Before putting the endpoint into use, verify:

1. Controller only handles HTTP, input validation, and mapping requests to commands.
2. Customer identity comes from the authenticated context; never trust client-claimed prices or customer IDs.
3. Application service orchestrates in the right order and depends on ports/contracts.
4. Domain model protects invariants for order lines, quantities, money, and status.
5. Prices and product information come from trusted sources, with snapshots stored per policy.
6. Repository adapter is responsible for mapping domain to persistence entities and saving aggregates.
7. Transactions encompass the exact database operations needing consistency; do not assume they span remote services.
8. Commit completes before the controller returns a success response.
9. Errors are mapped per the API contract and do not leak internal details.
10. Strategies exist for duplicate requests, concurrency errors, and testing against an appropriate database.

## Self-check

1. Why should a controller not accept unit prices sent by the client and save them directly to the order?
2. How do request DTOs and `PlaceOrderCommand` differ in purpose?
3. Which invariants should be protected by `Order` or `OrderLine`, and which checks belong in the presentation layer?
4. Why does `repository.save()` not necessarily mean data has been committed to the database?
5. When does `@Transactional` roll back by default in Spring, and what happens with checked exceptions?
6. If creating an order requires calling an inventory service over HTTP, why can a JPA transaction not guarantee both services roll back together?
7. How does an idempotency key help handle a client resending a request after a timeout?
