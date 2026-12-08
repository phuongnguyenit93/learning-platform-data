# Extracting Business Logic from Fat Controllers Using Use Cases with Clear Contracts

> Chapter: **Existing System Refactoring**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software using layered architecture. When an application has grown over time, controllers often accumulate extra responsibilities: reading requests, validating data, querying repositories, deciding business rules, coordinating transactions, calling external services, and building responses. This lesson explains how to extract that business logic and orchestration into use cases with clear contracts, step by step and verifiably, without unintentionally changing API behavior.

The goal of refactoring is not to create as many classes as possible. The goal is for controllers to handle HTTP communication, Application to represent and orchestrate user goals, and Domain to hold business rules. Every boundary needs an understandable contract covering input data, outcomes, and possible errors.

## 1. Signs a controller is taking on too many responsibilities

Consider an order creation controller in a legacy system:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final ProductRepository products;
    private final CustomerRepository customers;
    private final OrderRepository orders;

    public OrderController(ProductRepository products,
                           CustomerRepository customers,
                           OrderRepository orders) {
        this.products = products;
        this.customers = customers;
        this.orders = orders;
    }

    @PostMapping
    public ResponseEntity<?> create(
            @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal CustomerPrincipal principal) {
        if (request.quantity() <= 0) {
            return ResponseEntity.badRequest().body("Invalid quantity");
        }

        Customer customer = customers.findById(principal.customerId())
            .orElseThrow();
        Product product = products.findById(request.productId())
            .orElseThrow();

        if (!product.isSellable()) {
            return ResponseEntity.unprocessableEntity()
                .body("Product is not sellable");
        }
        if (!customer.canPlaceOrder()) {
            return ResponseEntity.status(409).body("Customer is blocked");
        }

        BigDecimal total = product.getPrice()
            .multiply(BigDecimal.valueOf(request.quantity()));
        Order order = new Order(customer, product,
            request.quantity(), total);
        orders.save(order);

        return ResponseEntity.ok(new OrderResponse(
            order.getId(), order.getTotal(), order.getStatus().name()));
    }
}
```

This illustrates a bloated controller. Notable signs include:

- The controller needs to know multiple repositories and technical clients.
- Business conditions such as whether a product is sellable or whether a customer may place an order are written directly inside the HTTP method.
- Price calculation and order creation sit right next to response construction logic.
- It is hard to test the workflow without standing up MVC or mocking many dependencies.
- If another entry point is added, such as a message consumer or batch job, the logic risks being duplicated.
- Changing the response or URL could accidentally affect unrelated business code.

Not every controller with a few conditional lines needs refactoring. The issue arises when a controller has multiple reasons to change, contains reusable rules, or is difficult to test in isolation.

## 2. A use case as a boundary around a business goal

A **use case** describes a goal that a user or another system wants to achieve, such as creating an order, cancelling an order, registering an account, or issuing a refund. A use case defines the required data, coordination steps, outcomes, and cases where it cannot complete.

In layered architecture:

- **Presentation** handles HTTP communication, validates request structure, transforms data, and renders responses.
- **Application** provides use cases, loads required data, orchestrates behaviors, defines transaction boundaries, and returns results.
- **Domain** protects rules, valid states, and business invariants.
- **Infrastructure** implements database access, payments, messaging, or external system integrations.

A controller may invoke one or more use cases depending on the endpoint. A single use case can also be called from a REST controller, message consumer, or background task. Therefore, the use case contract should express the business goal rather than coupling to the HTTP protocol.

## 3. Defining the use case contract

Before moving code, write down what the use case needs and what it provides. For `CreateOrder`, a contract might consist of:

| Element | Content |
|---|---|
| Goal | Create an order for the current customer |
| Input | Customer ID, product ID, quantity, shipping address |
| Success outcome | Order ID, total amount, initial status |
| Rejection conditions | Customer/product not found, product discontinued, customer blocked, invalid quantity |
| Effects | Create the order; related operations run under the chosen transaction policy |

The contract must be clear enough that callers do not need to know internal implementation details. Do not put `HttpServletRequest`, `ResponseEntity`, `@RequestBody`, JPA entities, or SDK-specific responses into the Application API. Those types belong to Presentation or Infrastructure.

Example of HTTP-independent command and result:

```java
public record CreateOrderCommand(
    UUID customerId,
    UUID productId,
    int quantity,
    String shippingAddress
) {}

public record CreateOrderResult(
    UUID orderId,
    BigDecimal total,
    String status
) {}
```

The command is the data the use case needs to fulfill its goal. The result is the data the caller needs after the use case finishes. They do not need to mirror every field of request/response DTOs. Include only fields meaningful to the use case.

A good contract also describes potential failures. You can use typed application/domain exceptions or a result type that distinguishes success from failure. What matters is that callers know which cases to handle, while Application does not depend on servlet, Jackson, or JDBC driver exceptions.

## 4. Creating an Application API for the use case

An interface publishes the boundary that Presentation needs to use:

```java
public interface CreateOrderUseCase {
    CreateOrderResult execute(CreateOrderCommand command);
}
```

This interface can live in an Application API package. Naming the method `execute` is a common convention; a project can also pick a more specific name such as `createOrder`. Names should clarify intent and avoid creating an unclear generic API.

The implementation performs orchestration:

```java
@Service
public class CreateOrderService implements CreateOrderUseCase {
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final OrderRepository orders;

    public CreateOrderService(CustomerRepository customers,
                              ProductRepository products,
                              OrderRepository orders) {
        this.customers = customers;
        this.products = products;
        this.orders = orders;
    }

    @Override
    @Transactional
    public CreateOrderResult execute(CreateOrderCommand command) {
        Customer customer = customers.findById(command.customerId())
            .orElseThrow(CustomerNotFoundException::new);
        Product product = products.findById(command.productId())
            .orElseThrow(ProductNotFoundException::new);

        Order order = Order.create(
            customer,
            product,
            command.quantity(),
            command.shippingAddress());

        orders.save(order);

        return new CreateOrderResult(
            order.getId(), order.getTotal(), order.getStatus().name());
    }
}
```

This example focuses on loading data, invoking Domain behavior, saving the outcome, and returning the result. The repositories here are contracts used by Application; persistence adapters implement them using JPA or another technology. If entities are managed inside a persistence context, dirty checking may synchronize changes on flush; the `save` call is kept in the example to make the use case's persistence requirement explicit.

## 5. Moving business decisions to Domain

Application services should coordinate the sequence, not become a dumping ground for every conditional check. Rules governing order state and behavior should be protected by the Domain model:

```java
public class Order {
    private final UUID id;
    private final UUID customerId;
    private final UUID productId;
    private final int quantity;
    private final String shippingAddress;
    private final BigDecimal total;
    private OrderStatus status;

    private Order(Customer customer, Product product,
                  int quantity, String shippingAddress) {
        this.id = UUID.randomUUID();
        this.customerId = customer.getId();
        this.productId = product.getId();
        this.quantity = quantity;
        this.shippingAddress = shippingAddress;
        this.total = product.getPrice()
            .multiply(BigDecimal.valueOf(quantity));
        this.status = OrderStatus.PENDING;
    }

    public static Order create(Customer customer, Product product,
                               int quantity, String shippingAddress) {
        if (quantity <= 0) {
            throw new InvalidOrderQuantityException();
        }
        if (!product.isSellable()) {
            throw new ProductNotSellableException(product.getId());
        }
        if (!customer.canPlaceOrder()) {
            throw new CustomerCannotOrderException(customer.getId());
        }
        return new Order(customer, product, quantity, shippingAddress);
    }

    public UUID getId() { return id; }
    public BigDecimal getTotal() { return total; }
    public OrderStatus getStatus() { return status; }
}
```

This snippet is illustrative and omits details such as a `ShippingAddress` value object, persistence constructors, and getters. Rules are placed where order invariants can be enforced. If a policy spans multiple aggregates or does not naturally belong to a single entity, an appropriate domain service or policy can be used.

You do not need to move every validation into Domain. Checking whether JSON is well-formed, whether fields are missing, or whether strings exceed request limits is Presentation's responsibility. Application can check orchestration conditions such as whether required data exists. Domain is responsible for business decisions and valid states.

## 6. Keeping the controller focused on HTTP

Once the use case exists, the controller only converts between the HTTP contract and the Application contract:

```java
public record CreateOrderRequest(
    @NotNull UUID productId,
    @NotNull @Positive Integer quantity,
    @NotBlank @Size(max = 300) String shippingAddress
) {}

public record OrderResponse(UUID id, BigDecimal total, String status) {}
```

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderUseCase createOrder;

    public OrderController(CreateOrderUseCase createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal CustomerPrincipal principal) {
        var command = new CreateOrderCommand(
            principal.customerId(),
            request.productId(),
            request.quantity(),
            request.shippingAddress());

        var result = createOrder.execute(command);
        var response = new OrderResponse(
            result.orderId(), result.total(), result.status());

        return ResponseEntity.ok(response);
    }
}
```

`CreateOrderRequest` and `OrderResponse` belong to Presentation; `CreateOrderCommand` and `CreateOrderResult` belong to the Application contract. Customer identity is obtained from the authenticated principal rather than blindly trusting a `customerId` supplied by the client. Depending on the application, authorization checks may reside in the security layer, an Application policy, or both for different purposes.

The controller still owns HTTP responsibilities such as routes, methods, status codes, headers, request validation, and response mapping. A "thin controller" does not mean a controller with zero logic; it means the controller contains no business workflow and does not directly manipulate repositories or SDKs just to complete a use case.

The legacy example returned `200 OK` after creating an order, so the refactored example also keeps `200 OK`. If the system wants to switch to `201 Created` and add a `Location` header, that is a separate API contract change that must be evaluated and rolled out intentionally. Likewise, Domain exceptions must be mapped to the old status/error bodies using a Presentation handler so clients do not receive unexpected changes.

## 7. Preserving the API contract during refactoring

When splitting a controller running in production, internal structural changes should not automatically change how clients use the API. Before refactoring, record the existing behaviors:

- HTTP method, URL, and required path/query parameters and headers.
- Required/optional JSON fields, default values, and validation rules.
- Status code and response body on success.
- Status code, error code, and body on error.
- How authentication, authorization, and user identity are determined.
- Transaction boundaries, side effects, external service call ordering, and error behavior.

For example, if the old API returns `200 OK` after creating an order, do not unilaterally change it to `201 Created` in the same refactoring simply because it is a common REST convention. If you want to change the contract, treat it as a separate API change with a compatibility and client migration plan.

Similarly, do not accidentally change null handling, currency rounding, side-effect ordering, or exception types. A safe refactoring preserves observable behavior while changing code placement and structure.

## 8. Step-by-step refactoring strategy

You do not need to rewrite the entire module in one go. You can proceed in sequence:

### Step 1: Map the current method

List the responsibilities in the controller: HTTP binding, validation, authentication, queries, business decisions, data writes, external service calls, response mapping, and error handling. Identify which parts serve a specific user goal.

### Step 2: Create characterization tests

Before moving code, write tests describing existing behavior: valid requests, invalid requests, important error branches, response status/body, and expected side effects. These tests help detect unintended changes while structure is altered.

If the current controller is hard to test, start with integration tests via `MockMvc` or tests at whatever level is currently feasible. The goal is to record observable behavior before splitting—not to wait for a perfect test suite.

### Step 3: Extract a goal-oriented method

Find a group of operations serving a single goal, such as creating an order. Place them in a separate method named after the use case. This step can stay inside the original controller at first, helping isolate logic before touching multiple classes.

### Step 4: Move the method to an Application service

Create `CreateOrderService`, moving the orchestration and required dependencies into the new class. Use constructor injection. Have the controller call the service instead of accessing repositories directly. Preserve the exact operation order, conditions, and outcomes.

### Step 5: Define command/result and publish the contract

Separate HTTP request/response types from Application data types. Create a command and result containing only the data the use case needs. If this boundary is used by multiple adapters or needs interchangeable implementations, publish a clear use case interface.

### Step 6: Move business rules to Domain

Extract decisions about status, limits, pricing, or state transition conditions from the controller/Application service and place them in the appropriate entity, value object, domain service, or policy. Do this one rule at a time and add Domain tests.

### Step 7: Re-verify transactions and side effects

Place the transaction at the use case boundary if database operations must commit/rollback together. Check propagation, rollback rules, external service calls, and events. Moving a method from a controller to a service can change when Spring proxies apply `@Transactional`; verify this instead of merely moving the annotation across files.

### Step 8: Run tests and remove legacy code

Re-run characterization tests, controller tests, Application tests, and Domain tests. Once results match, remove repository or client dependencies no longer needed in the controller. Do not keep a duplicate copy of the old logic alongside the new service, as the two can drift apart over time.

## 9. Before-and-after extraction example

| Before refactoring | After refactoring |
|---|---|
| Controller calls multiple repositories | Controller calls `CreateOrderUseCase` |
| Controller checks whether product is sellable | `Order.create(...)` enforces this rule |
| Controller calculates total and constructs entity | Domain creates the order and determines total per policy |
| Controller decides persistence steps | Application coordinates repositories and transactions |
| Controller builds response from persistence entity | Controller maps `CreateOrderResult` to `OrderResponse` |
| Hard to invoke workflow from other sources | REST, message consumers, or jobs can call the same use case |

Post-refactoring flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[OrderController<br/>Presentation]
    B --> C[CreateOrderUseCase<br/>Application API]
    C --> D[CreateOrderService<br/>Orchestration]
    D --> E[Repositories / Ports]
    E --> F[Infrastructure adapters]
    F --> G[(Database)]
    D --> H[Order.create<br/>Domain rules]
    H --> D
    D --> I[CreateOrderResult]
    I --> B
    B --> J[HTTP response]
```

The diagram shows the primary responsibilities. Depending on implementation, Application may load data before calling Domain and then instruct the repository to save the result. Persistence adapters implement data access contracts; the controller cares only about the use case API.

## 10. Testing after extraction

After refactoring, each boundary can be tested for its own purpose:

| Test type | What is verified | Example |
|---|---|---|
| Presentation/Web test | Request binding, validation, HTTP status, headers, and response mapping | `MockMvc` verifies `POST /orders` returns the right response |
| Application unit test | Orchestration sequence, repository calls, result and error handling | Fake repositories return Product/Customer; check Order is saved |
| Domain unit test | Invariants and business rules | Do not create order when quantity is non-positive or product is discontinued |
| Persistence integration test | Mapping, queries, transactions, and constraints | Save and reload an order using a test database |
| Selective integration test | Layers collaborating across a critical flow | Create an order via HTTP and verify persisted data |

For example, Application tests can use fake repositories to verify the flow without a Spring context. Domain tests need no database mocks when rules reside in business objects. Presentation tests can mock the use case to verify the HTTP contract independently of internal logic.

Do not merely assert that the controller called the service. Verify that command data is accurate, results map properly, and important error branches preserve old behavior. A refactoring that only moves code into a new class without clarifying responsibilities or adding behavioral protection is hard to evaluate as safe.

## 11. Common pitfalls when moving logic

### Moving the request DTO into Application

Request DTOs reflect HTTP contracts and may carry protocol-specific annotations or types. Application should accept an independent command. If sharing a single class for convenience, weigh framework coupling and API changeability.

### Putting every conditional into the Application service

Application can hold orchestration conditions, but it should not become a second controller. State and behavioral rules must be protected in Domain so other callers do not have to duplicate them.

### Moving transactions without checking proxies

Spring typically applies `@Transactional` through proxies. Calling a transactional method from another method on the same instance (self-invocation) bypasses the proxy by default. When splitting classes, check that beans are invoked through proxies and that transactions begin/end at the right scope.

### Changing the order of side effects

If old code saved the order and then called payment, reversing the order can change state when payment fails. If emails or messages are sent inside a transaction, understand whether side effects occur before or after commit. Do not reorder calls merely to make code look neater.

### Creating one generic service for every operation

A single `OrderService` can accumulate dozens of unrelated methods and become a new bloated class. Organize by use case or related group of responsibilities—for example `CreateOrderService`, `CancelOrderService`, `RefundOrderService`. You do not need a separate class for every tiny method if splitting creates no meaningful boundary.

### Keeping logic in both the old controller and the new use case

If the controller keeps validating or updating data while the new service also does so, the two flows can diverge. After migrating and testing, delete old logic and unused dependencies.

## 12. When is a use case interface needed?

An interface like `CreateOrderUseCase` decouples callers from implementations and supports substitution or testing. However, not every Application service strictly requires an interface.

An interface is useful when:

- Multiple input adapters need to invoke the same use case.
- The Presentation module needs to depend on a stable Application contract.
- Implementations need to be swapped or configured per environment.
- You want clear dependency rules between modules that are easy to verify architecturally.

If the application is small, has only one caller, and an interface creates no boundary worth protecting, a service class with a clear public method can suffice. Whether or not an interface exists, command/result types, responsibilities, and error behavior still need clear definitions.

## 13. Checklist for refactoring a fat controller

Before finishing, check:

1. Has legacy API behavior been recorded with characterization tests?
2. Is each group of logic tied to a clear use case goal?
3. Is the Application contract independent of HTTP, JPA, and SDKs?
4. Does the controller handle only communication, input validation, and response mapping?
5. Are business rules protected in Domain rather than duplicated across callers?
6. Do transaction boundaries, rollbacks, and side-effect ordering preserve their intended semantics?
7. Are legacy errors mapped to compatible responses?
8. Do Presentation, Application, and Domain tests verify the right boundaries?
9. Have old dependencies and duplicate logic in the controller been removed?
10. Can the refactoring be split into small, easy-to-review, easy-to-rollback commits?

Choose a moderately scoped use case to begin with, preserve the external contract, move orchestration to Application, and bring appropriate rules into Domain. After each step, run characterization tests to confirm which behaviors have been preserved. Once one use case is clear and stable, continue applying the same approach to the remaining parts.

## Key takeaways

- A fat controller is usually a sign that multiple reasons to change are mixed in one place: HTTP, orchestration, business logic, and infrastructure.
- A use case represents a business goal with clear commands, results, and failure cases.
- Presentation translates between HTTP requests/responses and Application contracts; Application orchestrates; Domain enforces rules; Infrastructure handles technical details.
- Safe refactoring starts by recording legacy behavior, then extracting one use case at a time and re-testing the contract.
- Preserve status codes, payloads, validation, authorization, transactions, and side-effect ordering unless an API/business change is deliberately designed.
- Use case interfaces help protect boundaries; do not create interfaces or new classes mechanically.
