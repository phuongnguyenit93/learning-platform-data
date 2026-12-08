# Problems When Mixing UI, Business Rules, and Data Access

In layered architecture, an important principle is placing each type of responsibility in the appropriate place. Presentation receives and displays information; business logic decides what the system is allowed to do; data access reads and writes persistent state. When all three responsibilities sit in the same function or class, the program may work well initially, but it becomes difficult to change, test, and extend.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, focusing on how to organize software using layered architecture. We will use an ordering API in Java/Spring to identify the problems and see how to separate responsibilities to a balanced degree.

## Three Types of Responsibilities to Distinguish

| Responsibility | Main Job | Example in an Ordering Application |
|---|---|---|
| Presentation | Receives requests, transforms input data, invokes the use case, and builds responses appropriate for HTTP or the UI | Reads JSON into `CreateOrderRequest`, returns HTTP status and `OrderResponse` |
| Business/Domain | Enforces policies and protects domain rules and invariants | Calculates discounts, checks whether an order can be confirmed |
| Data Access | Queries, persists, and transforms data between the application model and the database | Looks up customers, saves orders using JPA or JDBC |

In larger applications, there is often an additional responsibility: application orchestration. This component executes a use case by calling business objects and data access ports in the proper sequence, and typically defines transaction boundaries. It should not become a dumping ground for all business rules. How many classes or packages to split into depends on scale and need; there is no mandatory number of layers for every system.

### Distinguishing Input Validation from Business Rules

Two kinds of validation are frequently mixed together:

- **Request shape validation** belongs at the presentation boundary: was the `customerId` field provided, is `quantity` a positive number in the format accepted by the API, does a string exceed length limits? In Spring, these checks can use Bean Validation such as `@NotNull`, `@NotBlank`, or `@Positive`.
- **Problem-domain rules** belong to business logic: is the customer eligible for a promotion, can an order in its current state be canceled, can the requested quantity be fulfilled under inventory policy? These rules must be enforced on the server side and must not depend on whether the request came from a REST API, a web UI, or a background job.

`@Valid` helps verify data structure at the request boundary; it does not replace invariants that must be protected in the business model.

## When Everything Is Placed in the Controller

The simplified example below shows a controller that handles HTTP, decides discounts, and writes to the database all at once:

```java
@RestController
class OrderController {
    private final JdbcTemplate jdbc;

    OrderController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @PostMapping("/orders")
    String create(@RequestBody OrderRequest request) {
        if (request.items().isEmpty()) {
            throw new IllegalArgumentException("Order must contain items");
        }

        BigDecimal total = calculateSubtotal(request.items());
        if ("VIP".equals(request.customerType())) {
            total = total.multiply(new BigDecimal("0.90"));
        }

        jdbc.update(
            "insert into orders(customer_id, total) values (?, ?)",
            request.customerId(), total
        );
        return "Order created";
    }
}
```

This is an illustrative example, not a structure to use in a real application. The `create` method takes on too many jobs: understanding the HTTP protocol, validating data, applying VIP customer policy, calculating totals, executing SQL, and deciding response content. These responsibilities change for different reasons yet are tightly coupled in one place.

## Consequences of Mixing Responsibilities

**A small change can trigger unrelated changes.** If the API switches from JSON to another interface, the pricing logic still needs to remain intact, yet it lives inside the controller. If the table structure changes, the request-handling code also has to be modified because it knows the SQL directly.

**Rules easily become duplicated and inconsistent.** Later, the system adds an order-creation flow from a data import job or from another service. If the VIP rule only lives in the REST controller, the new flow might forget to apply the discount or reimplement a different version of it. As a result, the same business rule produces different outcomes depending on the entry point.

**Testing becomes heavy.** Testing the discount formula may require spinning up the controller, Spring configuration, and a database. Even a simple calculation bug is hard to isolate from connection or SQL mapping errors.

**Technical details leak into the problem model.** When business objects depend directly on `HttpServletRequest`, `JdbcTemplate`, or an ORM library's entity types, reusing and testing them outside a web or database environment becomes much harder.

**Control flow is hard to observe.** Transaction management, error handling, authorization, and logging can end up scattered across functions that both execute business logic and access data. When a bug occurs, readers struggle to identify which responsibility needs fixing.

## Separating Responsibilities in a Spring Flow

The order creation flow can be reorganized as follows:

```mermaid
flowchart LR
    A[HTTP request] --> B[OrderController]
    B --> C[CreateOrderService]
    C --> D[Business rules]
    C --> E[OrderRepository]
    E --> F[JpaOrderRepository]
    F --> G[(Database)]
    G --> F
    F --> C
    D --> C
    C --> B
    B --> H[HTTP response]
```

The controller converts protocol data into an application command and converts the result into a response. The application service orchestrates the use case. The business model makes domain decisions. The repository provides save and query operations; the JPA or JDBC implementation handles the database's technical details.

Example of the controller after separation:

```java
@RestController
class OrderController {
    private final CreateOrderService createOrder;

    OrderController(CreateOrderService createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping("/orders")
    OrderResponse create(@Valid @RequestBody CreateOrderRequest request) {
        List<CreateOrderItem> items = request.items().stream()
            .map(item -> new CreateOrderItem(item.productId(), item.quantity()))
            .toList();
        CreateOrderCommand command = new CreateOrderCommand(
            request.customerId(), items
        );
        OrderResult result = createOrder.handle(command);
        return OrderResponse.from(result);
    }
}
```

The controller does not need to know SQL queries or how discounts are calculated. It only translates between the HTTP contract and application commands/results.

The orchestration layer can define transaction boundaries and coordinate components:

```java
@Service
class CreateOrderService {
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final OrderRepository orders;
    private final PricingPolicy pricingPolicy;

    CreateOrderService(
            CustomerRepository customers,
            ProductRepository products,
            OrderRepository orders,
            PricingPolicy pricingPolicy) {
        this.customers = customers;
        this.products = products;
        this.orders = orders;
        this.pricingPolicy = pricingPolicy;
    }

    @Transactional
    OrderResult handle(CreateOrderCommand command) {
        Customer customer = customers.getById(command.customerId());
        List<OrderLine> lines = command.items().stream()
            .map(item -> {
                Product product = products.getById(item.productId());
                return OrderLine.from(product, item.quantity());
            })
            .toList();
        Order order = Order.create(customer, lines, pricingPolicy);
        orders.save(order);
        return OrderResult.from(order);
    }
}
```

In this example, `Order.create` and `PricingPolicy` represent the business logic; they decide whether the order is valid and what price is due. `CreateOrderService` coordinates fetching the customer, creating the order, and saving it. `@Transactional` illustrates a transaction boundary commonly placed on a use case when multiple data operations must succeed or fail together. Exact transaction placement still depends on the application model.

`OrderRepository` can be an interface used by the application service. An adapter like `JpaOrderRepository` implements that interface using Spring Data JPA; another adapter could use JDBC. Thus, business logic does not have to call `JdbcTemplate` directly or depend on table details. The package location of the repository interface depends on how the project is organized, but dependency direction should prevent domain rules from being dictated by the framework or database.

## Testing According to Responsibility

Separating responsibilities creates clear testing points:

| Part to Test | Appropriate Test Type | What to Verify |
|---|---|---|
| Controller | Web test or `@WebMvcTest` | JSON is mapped properly, validation returns appropriate errors, response has the right structure and HTTP status code |
| Business rules | Pure Java unit test | Discount policies, state transition conditions, and invariants work properly across edge cases |
| Application service | Unit test with fake repository or use-case integration test | Steps are orchestrated properly, data is saved when valid, and transactions cover the right operations |
| Repository implementation | Integration test with a test database | Queries, entity mapping, and save operations actually work |

You do not need to spin up a real database for every test. For example, discount formulas should be tested directly on the policy class; repository tests are what need to verify database behavior. Conversely, using only mocks cannot prove that a JPA query or column mapping is correct.

## How Much Separation Is Reasonable?

Separating responsibilities keeps changes localized, reduces rule duplication, and aligns tests with their purpose. However, each class, interface, or adapter also adds code and indirection to understand. For a very small CRUD application, a simple service may be enough; there is no need to create empty layers just to match a diagram.

Separate when there is a meaningful responsibility boundary: a rule may be used across multiple flows, storage details are likely to change, or a part needs independent testing. Keep business rules where they can be enforced for all callers; let presentation handle protocols; let the data layer handle persistence. Components can be grouped by feature such as `orders` instead of creating one giant package per class type across the entire system.

Finally, layering is a way of organizing **logic and responsibilities**. A Spring Boot application can perfectly well run controller, application service, domain, and repository adapter inside the same process. Splitting into multiple servers or deployable services is a different architectural decision and does not automatically arise from separating these responsibilities.
