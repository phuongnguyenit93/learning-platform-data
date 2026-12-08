# Running Example: Order Management System

In the **Layered Architecture Overview** chapter, we use an online store as a running example to learn how to organize software with layered architecture in the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module. The goal is to clarify what each part of the application is responsible for, how a request moves through those parts, and why boundaries between them make the system easier to change, test, and maintain.

## 1. Context and Requirements

A customer selects products, enters quantities, and submits an order-creation request. The system needs to:

- Validate input data and permissions to perform the operation.
- Look up products, confirm they are still sellable, and retrieve applicable prices.
- Ensure quantities are valid, calculate the total amount, and create the order.
- Persist the order so it can be retrieved later.
- Return the order ID and required details to the UI.

An HTTP request can touch multiple distinct concerns: web protocol, business orchestration, order rules, and storage. If everything is placed inside one controller or one large class, minor changes to the database or UI can impact order processing. Layered architecture groups related responsibilities within boundaries that serve a clear purpose.

## 2. Dividing Responsibilities into Logical Layers

For this example, we use four responsibility groups for clarity. This is a suitable split for the problem, not a rule that every application must have exactly four layers or use identical layer names.

| Logical Layer | Main Responsibility | Example in the Order System |
|---|---|---|
| Presentation | Receives and returns data via a UI or protocol | REST controller, request/response DTOs |
| Application | Orchestrates a use case and defines transaction boundaries | Order placement use case, calling ports to fetch products and save the order |
| Domain | Models concepts and protects business rules | Order, OrderLine, quantity and total calculation rules |
| Data access / Infrastructure | Connects to databases and external systems, transforms stored data | Spring Data JPA adapter, table-mapped entity, repository implementation |

### Presentation: Communicating with the Outside

The presentation layer understands HTTP, URLs, JSON, status codes, and exchange data structures. The controller receives requests, checks boundary conditions such as required fields or formats, converts data into a command for the use case, and converts the result into a response.

For example, `POST /orders` accepts `CreateOrderRequest` and returns `OrderResponse`. The controller should not compute totals itself, decide whether an order is valid under business rules, or call `EntityManager` directly. If the interface switches from REST to a command-line interface, the order-creation rules can still be reused.

### Application: Orchestrating the Use Case

The application layer describes how the system fulfills a specific goal such as `PlaceOrder`. It coordinates the steps: fetching product details, asking the domain to create the order, saving the order, and returning the result. This layer decides the order in which components are called and is typically where transaction boundaries are placed for write operations.

The application service does not need to contain every calculation rule. It can ask the domain to enforce rules and then coordinate the outcome. Operations such as sending emails, reserving inventory, or publishing events are also commonly orchestrated here through interfaces needed by the application.

### Domain: Protecting Business Rules

The domain layer holds concepts and rules meaningful to sales operations. For example:

- An order must have at least one order line.
- The quantity of an order line must be greater than 0.
- The subtotal of an order line is computed from the applicable unit price multiplied by quantity.
- The order total is the sum of the line subtotals.

These rules must hold whether an order is created from a REST API, a background job, or another interface. Therefore, the domain model should not depend on `HttpServletRequest`, controllers, Spring Data JPA, or table structure.

Plain Java classes can be used to represent the domain. A simple CRUD application does not necessarily require full Domain-Driven Design (DDD), complex aggregates, or numerous tactical patterns. What matters is that rules with business meaning live in the proper place and can be tested independently.

### Data Access / Infrastructure: Persistence and Integration

This layer knows how to work with concrete technologies: SQL, JPA, schemas, queries, record mapping, or external service APIs. For example, `JpaOrderRepository` converts an `Order` into a persistence entity, invokes a Spring Data repository, and converts the result back into the model used by the application layer.

A JSON request or JPA entity should not become a single model shared across all layers. DTOs serve communication, domain models serve rules, and persistence entities serve data layout. All three models may share some similar fields, yet their purposes and lifecycles differ.

## 3. Flow from Request to Database

Suppose a customer submits a request to place an order. The conceptual processing flow is:

```mermaid
flowchart TD
    C["Client"] --> P["Presentation<br/>OrderController"]
    P --> A["Application<br/>PlaceOrderService"]
    A --> D["Domain<br/>Order and OrderLine"]
    A --> R["OrderRepository<br/>port / interface"]
    I["JpaOrderRepository<br/>adapter"] -. "implements" .-> R
    I --> DB[("Order database")]
```

Solid arrows show runtime call flow. The dashed line shows the persistence adapter implementing the repository interface. When application calls `OrderRepository.save(order)`, the runtime instance configured in the application is `JpaOrderRepository`, and this adapter interacts with the database.

The request can be traced step by step:

1. **Client sends request.** For example, the request contains the customer ID and a list of products with quantities.
2. **Controller receives it.** The controller validates request structure, converts it into `PlaceOrderCommand`, and invokes the use case.
3. **Application service orchestrates.** The service fetches product info via a port like `ProductCatalog`, constructs order lines, and asks the domain to place the order.
4. **Domain checks rules.** `Order.place(...)` rejects empty orders or lines with invalid quantities, then computes the total.
5. **Repository persists the order.** Application invokes the `OrderRepository` interface; the JPA adapter converts the model into storage data and writes it to the database.
6. **Result returns.** Application creates the use-case result; the controller transforms the result into a response, such as HTTP 201 Created with the order ID.

The return path flows back toward the client, while each layer preserves its responsibility. The controller does not need to know which SQL ran; the domain does not need to know the response uses JSON; the persistence adapter does not decide whether an order satisfies sales policy.

## 4. Implementation Example in Java and Spring

The snippets below illustrate boundaries between layers. Package names can vary by project convention; what matters is dependency direction and responsibilities.

### DTOs and Controller in Presentation

```java
public record CreateOrderRequest(
    UUID customerId,
    List<CreateOrderItemRequest> items
) {}

public record CreateOrderItemRequest(
    UUID productId,
    int quantity
) {}

public record OrderResponse(
    UUID orderId,
    BigDecimal total
) {}
```

```java
@RestController
@RequestMapping("/orders")
@RequiredArgsConstructor
class OrderController {
    private final PlaceOrderService placeOrderService;

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        var command = new PlaceOrderCommand(
            request.customerId(),
            request.items().stream()
                .map(item -> new PlaceOrderItem(
                    item.productId(), item.quantity()))
                .toList()
        );

        var result = placeOrderService.handle(command);
        var response = new OrderResponse(result.orderId(), result.total());

        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

The controller converts communication data into an application command. Bean Validation can be used to check formal input constraints such as non-empty fields. However, core rules such as requiring an order to have order lines still need to be enforced in the domain, since the use case can be called from places that do not go through this controller.

### Use Case in Application

```java
public interface ProductCatalog {
    ProductSnapshot getSellableProduct(UUID productId);
}

public interface OrderRepository {
    Order save(Order order);
}
```

```java
@Service
@RequiredArgsConstructor
class PlaceOrderService {
    private final ProductCatalog productCatalog;
    private final OrderRepository orderRepository;

    @Transactional
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        var lines = command.items().stream()
            .map(item -> {
                var product =
                    productCatalog.getSellableProduct(item.productId());

                return new OrderLine(
                    product.id(),
                    item.quantity(),
                    product.price()
                );
            })
            .toList();

        var order = Order.place(command.customerId(), lines);
        var savedOrder = orderRepository.save(order);

        return new PlaceOrderResult(
            savedOrder.id(),
            savedOrder.total()
        );
    }
}
```

Here, `ProductCatalog` and `OrderRepository` are interfaces needed by the use case. They describe the application's needs without forcing application logic to know whether REST client, JDBC, or JPA is used. `@Transactional` is a common way in Spring to set transaction boundaries for write operations; a project can configure this boundary through another mechanism if it wants to keep use-case code less dependent on the framework.

### Rules in Domain

```java
public record OrderLine(
    UUID productId,
    int quantity,
    BigDecimal unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than 0");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Unit price must not be negative");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

```java
public final class Order {
    private final UUID id;
    private final UUID customerId;
    private final List<OrderLine> lines;
    private final BigDecimal total;

    private Order(
            UUID id,
            UUID customerId,
            List<OrderLine> lines,
            BigDecimal total) {
        this.id = id;
        this.customerId = customerId;
        this.lines = lines;
        this.total = total;
    }

    public static Order place(
            UUID customerId,
            List<OrderLine> lines) {
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(lines);

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                "Order must have at least one line");
        }

        var immutableLines = List.copyOf(lines);
        var total = immutableLines.stream()
            .map(OrderLine::subtotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        return new Order(
            UUID.randomUUID(),
            customerId,
            immutableLines,
            total
        );
    }

    public UUID id() { return id; }
    public BigDecimal total() { return total; }
}
```

This example places quantity validation and total calculation inside the domain model. In a real system, currency usually needs a `Money` type carrying both amount and currency unit; rounding, discounts, taxes, and price-lock timing also need explicit modeling. The snippet omits those details to focus on where rules live.

### Persistence Adapter in Infrastructure

```java
@Repository
@RequiredArgsConstructor
class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpaRepository;

    @Override
    public Order save(Order order) {
        var entity = OrderJpaEntity.fromDomain(order);
        var saved = jpaRepository.save(entity);
        return saved.toDomain();
    }
}
```

`OrderJpaEntity` and `SpringDataOrderJpaRepository` belong to the persistence implementation. Mapping between the entity and the domain model may require extra code, but it helps keep schema or storage changes from leaking details into business logic.

In the example, the `OrderRepository` interface sits where application needs it, while `JpaOrderRepository` in infrastructure implements that interface. This is an application of Dependency Inversion to keep source-code dependencies pointing toward stable policies. A project may place repository interfaces in the application or domain package depending on its organization; be consistent and avoid letting domain depend directly on concrete JPA classes.

## 5. How Do Logical Layers Differ from Deployment Tiers?

A **logical layer** is a division of responsibilities in source code. A **deployment tier** is a separately deployed runtime unit or infrastructure component, such as a process, server, or service cluster.

A Spring Boot application can package controllers, application services, domain, and JPA adapters in the same JAR file, running in the same process. The database can run on a separate server. In that case, the application has multiple logical layers yet only one deployed application tier, plus a database tier.

Conversely, a system can deploy a web server and an application server separately. Each process can still contain multiple logical layers. Therefore, you cannot deduce server count from the number of layers in an architecture diagram. Splitting into multiple tiers is a deployment decision, typically tied to load scaling, security, availability, and operations; it brings network communication, deployment, and monitoring costs.

## 6. Closed Layering, Open Layering, and Dependency Direction

### Closed Layering

A layer may only call the layer immediately below it. For instance, presentation calls application; application uses domain and the ports it needs; lower implementation layers provide adapters for those ports. To access data, the controller goes through a use case instead of calling a persistence repository directly.

This organization forces requests through the designated orchestration point. As a result, policies, use-case-level authorization, transactions, and business steps are less likely to be bypassed. In exchange, a simple pass-through operation can introduce extra code in the intermediate layer.

### Open Layering

In open layering, a layer can access a lower layer without necessarily going through the immediately adjacent layer. For example, a project might allow a read-only reference-catalog endpoint to call a dedicated query adapter, bypassing an application service that only forwards data.

Such exceptions can reduce intermediate classes or fit simple read queries. However, if used arbitrarily, controllers may access data directly, bypassing rules, authorization, or transactions required by the application. Therefore, it must be clearly specified which layer is allowed to skip which layer, why, and how related policies remain protected. Open layering should not be treated as a license for any component to call any other component arbitrarily.

### Dependency Direction

**Runtime call flow** must be distinguished from **source-code dependencies**:

- When handling a request, calls usually travel from controller to application, and then application calls the domain model and required ports.
- Application code depends on the `OrderRepository` interface; the JPA adapter depends on that interface because it implements it. Application does not need to import `JpaOrderRepository`.
- Return data travels back up through calls and results, yet that does not mean the domain layer should depend on the presentation layer.

Practical rules to keep boundaries clear:

- Domain does not import controllers, HTTP DTOs, Spring MVC, or concrete JPA classes.
- Presentation does not query the database directly or execute order-creation rules itself.
- Application orchestrates use cases and depends on needed abstractions.
- Infrastructure is allowed to depend on frameworks and concrete technologies to implement those abstractions.
- Avoid circular dependencies between packages or modules; if two layers must know each other's internal details, the boundary may be poorly placed.

## 7. Testing by Layer

Layering makes it practical to pick test types aligned with responsibilities:

| Test Scope | What Should Be Tested | Common Tools or Approaches |
|---|---|---|
| Domain unit test | Empty orders rejected, invalid quantities rejected, total calculated accurately | JUnit, no Spring or database needed |
| Application test | Use case calls catalog, creates order, saves order, and handles errors in proper order | Fakes or mocks for ports |
| Persistence adapter test | Domain/entity mapping, querying, and persisting data accurately | `@DataJpaTest`, test database, or Testcontainers |
| Presentation test | Request/response, validation, HTTP status, and error mapping | Spring MVC Test, MockMvc |
| End-to-end test | An order-creation request actually flows through major components | Spring Boot integration test with test infrastructure |

If total-calculation rules are only tested by booting the entire application and database, error feedback will be slow and root causes hard to pinpoint. Domain rules should have independent unit tests. Conversely, unit tests cannot prove JPA mappings or queries work with a real database; adapters require appropriate integration tests.

## 8. Benefits, Limitations, and Common Organizational Mistakes

Layering helps readers trace a request, isolate changes, and test each group of responsibilities. When replacing REST with another interface, the use case can remain intact. When switching JPA to JDBC, the domain and application contracts can remain unchanged as long as the adapter satisfies the same interface.

This architecture also has costs. A small CRUD application may not need many interfaces, mappers, and forwarding classes for every operation. If layers are created merely to forward calls without forming meaningful boundaries, the codebase grows longer without becoming clearer. Conversely, if all logic piles into `OrderController` or a giant `OrderService`, layered package names do not separate responsibilities.

Some warning signs to revisit:

- Controllers containing price calculations, discount policies, or order state transitions.
- Domain importing Spring Data JPA or directly accepting request DTOs.
- JPA entities returned straight from the API, turning the storage schema into the communication contract.
- Application services merely forwarding every call without owning orchestration or use-case boundaries.
- Presentation calling repositories arbitrarily, allowing some paths to skip business validation.
- Too many interfaces and wrapper classes for simple operations with no need for substitution or separate testing.

Note also how transactions behave. `@Transactional` typically manages a single database's transaction within the scope appropriate to the transaction manager. If a use case both writes an order to the database and calls a remote inventory service, the database transaction does not automatically undo effects that already happened in the other service. For distributed integration, design appropriate reservation, idempotency, retry, outbox, or compensating workflows rather than assuming one ACID transaction spans every system.

## 9. How to Self-Check Your Design

When adding a feature like order cancellation, ask in turn:

1. Which layer do client inputs and outputs belong to?
2. Who orchestrates cancellation steps and defines transaction boundaries?
3. Which rules decide whether an order can be canceled in its current state?
4. Which component knows how to update data in the database?
5. Is any layer bypassed? If so, is that exception intentional and protected?
6. Can cancellation rules be tested without starting Spring and a database?
7. Is the number of logical layers being confused with the number of deployment processes or servers?

If the answers clearly pinpoint where responsibilities live, the request path can be traced, and business rules are not locked into HTTP or storage technology, the design has achieved the core goal of layered architecture for this problem.
