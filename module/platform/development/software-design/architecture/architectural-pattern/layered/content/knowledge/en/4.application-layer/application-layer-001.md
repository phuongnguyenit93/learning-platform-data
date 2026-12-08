# Designing Application Services Around Use Cases and User Goals

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module — **Learning Software Organization with Layered Architecture**, in the **Application Layer** chapter. The focus is on designing an application service around a use case and the outcome the user needs to achieve. An application service orchestrates the steps to complete that work, connecting presentation with the domain and ports for accessing data or external systems.

## 1. Starting from the User Goal

A use case describes a meaningful goal for a user or another system. It clearly states the initiating actor, input conditions, desired outcome, and important failure scenarios. For example:

- A customer **places an order** consisting of products and quantities.
- A staff member **cancels an order** while the order is still in a cancellable state.
- A user **views transaction history** within a date range.

Each goal may traverse multiple domain objects, repositories, or external services. An application service organizes those steps into a meaningful processing flow. Therefore, design should start with the question "what does the user want to accomplish?" rather than starting solely from a list of database tables or entity names.

For example, "place an order" may include checking the customer, fetching product information and prices, creating the order, saving the result, and returning the order ID. This is an application action. It differs from a generic CRUD operation like **saveOrder**, which only describes the technical act of persisting an object.

A use case can often be described with the following structure:

| Component | Question to Answer | Order Placement Example |
|---|---|---|
| Actor | Who requests the execution? | Logged-in customer |
| Goal | What outcome is desired? | Create a valid order |
| Input | What information is needed? | Customer, products, quantities |
| Rules | What conditions must hold? | Customer is allowed to order; quantities are positive |
| Outcome | What does the application return? | Order ID and total amount |
| Failure | What could prevent the operation? | Product not found, customer suspended |

Not every feature needs a lengthy use case document. For small features, a brief description of the goal, inputs, outcome, and key rules is enough to guide the design.

## 2. Where Does the Application Service Sit in Layered Architecture?

In a common layering scheme, presentation receives requests and presents results; application orchestrates use cases; domain models business concepts and rules; and data access or infrastructure connects to databases and external services. The number of layers and placement of interfaces may vary by project scale, framework, and architectural rules.

An application service is responsible for:

1. Receiving use case input data through a stable contract.
2. Coordinating retrieval of necessary data from repositories or service ports.
3. Calling behaviors on entities, aggregates, or domain services to apply business rules.
4. Orchestrating subsequent steps based on the result of the previous step.
5. Defining transaction boundaries and coordinating side effects that depend on infrastructure.
6. Returning a result suited to the use case, without making presentation stitch together multiple operations itself.

An application service **is not where all business rules live**. It decides the order and scope of coordination. Invariants such as "each order line must have a positive quantity" or "a delivered order cannot be cancelled" should be protected by the domain model, where sufficient context exists to maintain valid state. Request format validation such as required fields, pattern-matching strings, or valid JSON usually belongs in presentation or at the application input boundary.

The application service also should not know HTTP details, SQL queries, table names, or how an ORM maps entities. Those details belong to presentation and infrastructure. A service can depend on interfaces or ports expressing the use case's needs, while concrete adapters are configured at the composition root.

### Distinguishing Responsibilities Between Layers

| Component | Primary Responsibility | Example |
|---|---|---|
| Presentation | Translates input protocol into application requests; formats responses | Controller reads JSON and returns HTTP 201 |
| Application | Orchestrates a use case, transaction boundaries, and outcomes | Service places order, saves order, and returns order ID |
| Domain | Protects invariants and executes business behavior | **Order.place(...)**, **order.cancel()** |
| Infrastructure / Data access | Executes data access and technical integrations | JPA adapter, HTTP client, message broker |

A small project may merge packages or classes to reduce organizational overhead. Even so, responsibilities still need to be distinguishable: who receives the protocol, who orchestrates the work, who owns business rules, and who executes technical operations.

## 3. Designing an Application Service Around a Use Case

Consider the place-order use case. The user sends a list of products and quantities. The application needs to confirm that the customer exists and is allowed to place orders, retrieve the current price of each product, create the order according to domain rules, save the order, and return the order ID.

An input contract can use a command:

~~~java
public record PlaceOrderCommand(
        String customerId,
        List<OrderLineInput> lines
) {}

public record OrderLineInput(
        String productId,
        int quantity
) {}
~~~

The command holds the data needed for the use case. It is not a JPA entity and should not carry HTTP details like **HttpServletRequest**. This object can be constructed from a request DTO in presentation.

The application service depends on the contracts the use case needs:

~~~java
public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}

public record PlaceOrderResult(
        String orderId,
        BigDecimal total
) {}

public interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
}

public interface ProductCatalog {
    ProductSnapshot getRequired(ProductId id);
}

public interface OrderRepository {
    void save(Order order);
}
~~~

Example service:

~~~java
@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final CustomerRepository customers;
    private final ProductCatalog products;
    private final OrderRepository orders;

    public PlaceOrderService(
            CustomerRepository customers,
            ProductCatalog products,
            OrderRepository orders) {
        this.customers = customers;
        this.products = products;
        this.orders = orders;
    }

    @Override
    @Transactional
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        CustomerId customerId = new CustomerId(command.customerId());
        Customer customer = customers.findById(customerId)
                .orElseThrow(() -> new CustomerNotFoundException(customerId));

        customer.ensureCanPlaceOrder();

        List<PricedOrderLine> lines = command.lines().stream()
                .map(input -> {
                    ProductId productId = new ProductId(input.productId());
                    ProductSnapshot product = products.getRequired(productId);
                    return new PricedOrderLine(
                            product.id(),
                            product.name(),
                            product.price(),
                            input.quantity());
                })
                .toList();

        Order order = Order.place(customer.id(), lines);
        orders.save(order);

        return new PlaceOrderResult(
                order.id().value(),
                order.total().amount());
    }
}
~~~

This is an illustrative example; **Customer**, **Order**, **ProductSnapshot**, value objects, and exceptions are assumed to be defined in their respective packages. Repository and catalog interfaces can be placed in application or domain depending on the dependency rules the project chooses. What matters is that the application service uses contracts expressing the needs of the use case, without directly depending on a specific JPA adapter or HTTP client.

The service snippet above orchestrates fetching the customer, checking order eligibility, fetching product details, asking the domain to create the order, and saving the result. It does not compute the total amount by arbitrarily manipulating data, nor does it set the order status directly with a string. Those behaviors and invariants belong to **Order** and related domain types.

For example, the domain can protect the conditions of an order:

~~~java
public static Order place(
        CustomerId customerId,
        List<PricedOrderLine> lines) {
    if (lines == null || lines.isEmpty()) {
        throw new EmptyOrderException();
    }

    for (PricedOrderLine line : lines) {
        if (line.quantity() <= 0) {
            throw new InvalidOrderQuantityException();
        }
    }

    return new Order(
            OrderId.newId(),
            customerId,
            List.copyOf(lines),
            OrderStatus.NEW);
}
~~~

Thus, if another use case also creates an order, it still has to go through the domain behavior to preserve the same invariants. The valid-quantity rule should not be duplicated across multiple application services.

## 4. Processing Flow from Request to Result

The controller only converts protocol data and calls the use case:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> place(
            @Valid @RequestBody PlaceOrderRequest request) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                request.customerId(),
                request.lines().stream()
                        .map(line -> new OrderLineInput(
                                line.productId(), line.quantity()))
                        .toList());

        PlaceOrderResult result = placeOrder.handle(command);
        URI location = URI.create("/orders/" + result.orderId());
        return ResponseEntity.created(location)
                .body(new OrderResponse(result.orderId(), result.total()));
    }
}
~~~

High-level processing flow:

~~~mermaid
sequenceDiagram
    actor User as User
    participant P as OrderController
    participant A as PlaceOrderService
    participant C as CustomerRepository
    participant PC as ProductCatalog
    participant D as Order domain
    participant R as OrderRepository

    User->>P: POST /orders
    P->>A: handle(command)
    A->>C: findById(customerId)
    C-->>A: Customer
    A->>A: ensureCanPlaceOrder()
    loop Each order line
        A->>PC: getRequired(productId)
        PC-->>A: ProductSnapshot
    end
    A->>D: Order.place(customerId, lines)
    D-->>A: Order
    A->>R: save(order)
    R-->>A: Done
    A-->>P: PlaceOrderResult
    P-->>User: HTTP 201 + OrderResponse
~~~

The controller does not need to know which repository to call first, how prices are fetched, or how the aggregate is created. It knows the **PlaceOrderUseCase** contract and converts the result into HTTP format. Thanks to this, the same use case can be invoked from a REST API, a command-line interface, a message consumer, or another interface without duplicating the entire orchestration flow.

In a system where customers place orders themselves, the customer ID should be taken from the authenticated identity (principal or security context), rather than trusting an arbitrary field sent by the client. The **customerId** field in the command expresses the data the use case needs; the source of that data must match the actor's permissions. If business rules allow staff to create orders on behalf of customers, the permission to select a customer must be checked under the corresponding policy.

## 5. Placing Transaction Boundaries and Side Effects

An application service is usually the right place to define transaction boundaries because a use case may involve multiple reads and writes that must be treated as a single unit of work. With Spring, **@Transactional** on an application service method is a common way to express that boundary. The actual scope also depends on the transaction manager, propagation, isolation, and how adapters participate in the transaction.

In the order placement example, if reading the customer, creating the order, and saving the order use the same database, a transaction can ensure that related write operations commit or roll back together. However, you should not assume a database transaction can encompass an HTTP call to a payment gateway or another system. Distributed transactions across multiple systems carry risks of timeouts, retries, and uncertain outcomes.

The order placement code assumes that looking up **ProductCatalog** is a read operation with a response time suitable for an open transaction. If this port calls a remote service, the HTTP call does not automatically participate in the database transaction; you need to consider transaction hold time, timeouts, retries, and price consistency. You can separate the remote data fetch from the write transaction while saving the price snapshot used to create the order.

When a use case needs to coordinate with external systems, you can consider:

- Saving business state and an outbox record in the same transaction; another process sends events from the outbox.
- Using a saga or compensating process when multiple independent steps have completed and a later step fails.
- Designing operations to be idempotent so retries do not create duplicate orders or payments.
- Recording explicit intermediate states rather than assuming every step completes instantaneously.

Not every use case needs an outbox or a saga. Choose the mechanism based on data boundaries, consistency requirements, reliability of external systems, and acceptable complexity.

## 6. Distinguishing Validation, Authorization, and Business Rules

Different types of checks usually reside in different places:

| Check Type | Example | Appropriate Location |
|---|---|---|
| Input format | JSON missing field, malformed email, non-integer quantity | Presentation or input validation layer |
| Access permission | Is the caller allowed to act on this order? | Security/presentation and application policy depending on mechanism |
| Business condition | A delivered order cannot be cancelled; a suspended customer cannot order | Domain, optionally coordinated by application |
| Orchestration condition | Was the customer or product found to continue the use case? | Application service and invoked ports |

This division does not mean a rule is checked only once across the entire system. The input boundary can check early to return clear errors, while the domain must still protect invariants so no caller can produce invalid state. For instance, **@Min(1)** on a request DTO helps produce clear HTTP responses, yet **Order.place** still needs to guard positive quantities because the domain can be called from a message consumer or background job.

An application service can also coordinate permission checks based on the current identity or an authorization port. If permissions depend on business state — for example, only the order owner may cancel — the domain or a business policy needs to hold that condition where it can be applied consistently. Avoid letting the controller be the only place enforcing a rule that multiple flows might invoke.

## 7. Designing APIs Around Use Cases Instead of Generic CRUD

An application service is usually easier to understand when method names express the action or query the caller wants to perform:

- **PlaceOrder** — place an order.
- **CancelOrder** — cancel an order.
- **ConfirmPayment** — confirm payment.
- **GetOrderDetails** — view order details.

These names make the goal, inputs, and outcome of each operation explicit. It is not mandatory to create a separate class for every use case in every project. Small applications can group several related operations; larger systems can split separate handlers/services to make authorization, testing, and changes easier. The criterion is that operation boundaries must be clear, not the number of classes.

A **GenericCrudService<T>** can be useful for genuinely simple data operations, but it is usually insufficient to express use cases like cancelling an order, issuing a refund, or confirming delivery. Those operations have their own preconditions, state transitions, and side effects. Pushing them into **save(entity)** forces callers to know too much about business sequencing.

For read-only queries, an application service can coordinate repositories or query ports and return a suitable read model. There is no need to load the entire aggregate if the use case only needs a few fields for display. In some systems, the read path and write path may be organized differently (e.g., CQRS); this is a design choice based on need, not a mandatory requirement of layered architecture.

## 8. Testing Application Services

Because an application service orchestrates contracts, it can be tested with unit tests using fakes or mocks for the ports. Several important scenarios for the place-order use case:

1. Valid customer and existing products: the domain is asked to create the order, the repository receives the order to save, and the result contains the expected order ID.
2. Customer not found: the service returns the appropriate error and does not call save on the order repository.
3. Customer ineligible to place orders: the operation stops before creating the order.
4. A product is not found: the use case fails per the chosen contract and does not save an incomplete order.
5. Domain rejects data violating invariants: the error is propagated or translated according to the application's error policy.

A Mockito test example can verify key interactions:

~~~java
@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock CustomerRepository customers;
    @Mock ProductCatalog products;
    @Mock OrderRepository orders;

    @InjectMocks PlaceOrderService service;

    @Test
    void savesOrderForEligibleCustomer() {
        Customer customer = Customer.active(new CustomerId("C-10"));
        when(customers.findById(new CustomerId("C-10")))
                .thenReturn(Optional.of(customer));
        when(products.getRequired(new ProductId("P-20")))
                .thenReturn(new ProductSnapshot(
                        new ProductId("P-20"), "Keyboard", Money.of("50.00")));

        PlaceOrderResult result = service.handle(
                new PlaceOrderCommand(
                        "C-10",
                        List.of(new OrderLineInput("P-20", 2))));

        assertNotNull(result.orderId());
        verify(orders).save(any(Order.class));
    }
}
~~~

This is illustrative code; constructors and factories of domain types must be adapted to the actual model. Unit tests verify orchestration and outcomes at the application boundary. Integration tests are also needed for persistence adapters, transaction configuration, and external integrations; mocks do not prove that SQL queries, mappings, or transactions actually work.

## 9. Signs of Poor Design

- **Controller contains the entire workflow:** the controller queries multiple repositories, checks state itself, mutates entities, and saves them. Multiple interfaces then easily duplicate business flows.
- **Application service becomes a "god service":** a single class handles too many unrelated use cases, mixing domain rules with technical details. It can be split by goal or capability group.
- **Service only forwards pointlessly:** an application class just calls a method of the same name on another class without creating a useful boundary or orchestration. Consider whether that abstraction is truly needed.
- **Using CRUD to replace every action:** callers must perform multiple operations in the right order themselves, easily missing rules or saving partial state.
- **Application depends directly on framework or adapters:** the service uses **HttpServletRequest**, **EntityManager**, or specific JPA classes, making the use case hard to reuse and test independently.
- **Putting business rules into DTOs or mappers:** mappers should convert data; order invariants must be protected by the domain.

## 10. Design Checklist

Before finalizing an application service, check yourself against these questions:

- Do the name and contract express a specific goal or query?
- Do inputs contain just the required data without HTTP protocol or ORM dependencies?
- Is the orchestration sequence clear, and does it handle important failure cases?
- Are business rules and invariants delegated to the domain to protect?
- Does the service depend on needed abstractions rather than infrastructure implementations?
- Do transaction boundaries cover the exact data operations that must be consistent?
- Do side effects to external systems have appropriate retry, idempotency, or compensation policies?
- Can the use case be tested without starting the entire application?

An application service is well designed when it clearly expresses a user goal, orchestrates sufficient steps to achieve that goal, and keeps each layer doing its proper job. Use use cases to shape the application layer API, let the domain protect business rules, and let infrastructure handle technical details. The concrete organization may vary by system; clarity of goals, responsibilities, and boundaries is what matters.
