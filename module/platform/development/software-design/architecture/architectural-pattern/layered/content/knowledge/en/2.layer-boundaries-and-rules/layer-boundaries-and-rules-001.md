# Identifying Responsibilities and Criteria for Placing Functionality in the Right Layer

In a layered architecture, a piece of functionality is placed in the appropriate layer based on **the responsibility it takes on**, **the kind of knowledge it needs to know**, and **the components it is allowed to depend on**. The goal is for each part of the system to have a relatively clear reason to change: changing the communication protocol does not disrupt business rules, changing how data is stored does not force the interface to change, and core rules can still be tested independently.

A layer is a logical boundary in source code. It does not necessarily correspond to a separate process, server, or container. A Spring Boot application can contain multiple logical layers within the same process and connect to a database in another process. The number of layers is not fixed either: a small application might use three layers; a system that needs clearer boundaries might separate use case orchestration from the domain model and separate data access into dedicated adapters.

## 1. Identifying the Responsibility of Each Layer

A common division is presentation, application, domain/business, and data access/infrastructure. These are groups of responsibilities for thinking and designing; it is not a rule that every project must have exactly four directories or four modules.

| Layer | Key Question | Appropriate Responsibilities | Examples |
|---|---|---|---|
| Presentation | How does the system receive requests and return results? | Protocol handling, receiving input data, structural and format validation, request/response conversion, mapping errors to response codes. | REST controller, web page, CLI, message listener at the system boundary. |
| Application | Which use case does the system execute and how does it coordinate the steps? | Orchestrating a workflow, calling the required business objects and ports, defining transaction boundaries, coordinating steps, and returning the use case result. | Place order, cancel order, register account, generate report. |
| Domain/Business | Which rules and states must hold regardless of the user or storage technology? | Representing business concepts, invariants, calculations, policies, and state transitions. | An order cannot be confirmed without line items; discount amounts follow sales policy. |
| Data Access/Infrastructure | How does the system communicate with databases or external services? | Executing queries, mapping stored data, calling external APIs, sending messages, reading/writing files, and implementing technical ports. | Spring Data repository, JPA adapter, HTTP client, message publisher. |

The **presentation layer** knows about HTTP, JSON, forms, or the corresponding protocol. It can check whether a field is missing, whether a string matches a format, or whether a quantity is positive according to the request contract. It should not decide on its own whether an order is eligible to be confirmed or calculate discount policies itself.

The **application layer** describes the actions the system provides. A use case typically loads the necessary data, invokes business behaviors, coordinates storage or service ports, and then saves the result. This layer may decide the order of steps and transaction boundaries, but it should not become a dumping ground for all business rules just because it is named Service.

The **domain/business layer** holds the rules that must remain true whether a request comes from a REST API, a background job, or another interface. Rules should be placed close to the data and business concepts they protect. For example, the condition for transitioning an order from draft to confirmed belongs to the order's behavior or a business policy, rather than sitting inside a controller.

The **data access/infrastructure layer** knows how to work with specific technologies. It translates between the model used by the application/domain and storage structures, handles SQL/ORM details, or communicates with external systems. A rule such as "do not allow confirming an empty order" should not be hidden inside a query or an ORM callback.

Some systems merge application and domain into a single business layer; others separate them because orchestration flows and business rules change at different cadences. Similarly, data access may simply be part of the infrastructure layer. Split them when the difference in responsibility brings clear benefits, rather than adding extra layers just to have a neat directory structure.

## 2. Criteria for Deciding Which Layer a Function Belongs To

When it is unclear where to place a function, class, or rule, ask the following questions in order.

1. **Is the functionality handling a protocol or interaction contract?** If it reads HTTP headers, decodes JSON, converts a request into a command, formats a response, or maps errors to HTTP statuses, it belongs at the presentation boundary. For a different protocol, the boundary might be a CLI, consumer, or corresponding adapter.
2. **Is the functionality orchestrating a user/system goal?** If it defines a use case, calls multiple components in sequence, opens a transaction, or coordinates saving results, it usually belongs in the application layer.
3. **Is the functionality protecting a business truth?** If the rule must hold whether invoked from an API, a batch job, or tests, place it in the domain model or an appropriate domain service/policy.
4. **Is the functionality translating or communicating with external technology?** If it knows about SQL tables, ORM entities, service URLs, message formats, or file paths, it belongs in the data access/infrastructure layer.
5. **For what reason does the functionality change?** If it changes when the API changes version, that is a sign of presentation. If it changes when the business workflow changes, that is a sign of application. If it changes when business policy changes, that is a sign of domain. If it changes when switching from PostgreSQL to another DBMS, that is a sign of infrastructure.

A class does not always contain only one line of one kind. A use case can span multiple layers; what needs to be separated are parts with different responsibilities. For example, validating quantity on a request to return an input error early is reasonable, yet the domain must still protect the valid-quantity invariant because another caller might invoke the domain without going through the REST controller.

### Some Easily Confused Cases

| Functionality | Typically Appropriate Placement | Reason |
|---|---|---|
| Checking that JSON has required fields and a valid date format | Presentation | This is part of the request contract. |
| Checking that an order must have at least one line item | Domain/Business | This is an order invariant, independent of protocol. |
| Loading products, calling order creation behavior, and saving the order in one use case | Application | This is step orchestration. |
| Calculating the discount rate based on customer policy | Domain/Business | This is a business decision. |
| Opening a transaction for the place-order use case | Application | A transaction wraps a unit of work. |
| Writing queries or mapping records to objects | Data Access/Infrastructure | This is a storage detail. |
| Translating a business exception into HTTP 409 | Presentation | HTTP status codes are how errors are represented at the boundary. |
| Validating tokens and integrating login mechanisms | Security boundary/Infrastructure | This is a technical mechanism; authorization to perform an action still needs to be checked in business context in the use case or a domain policy. |

A useful rule of thumb is to distinguish **input validation** from **business validation**. For instance, a `@Positive` annotation on a request can reject negative quantities before entering the use case. However, the order-line object still needs to enforce the positive-quantity condition if that condition is an invariant. Validation in the two places serves different purposes: one protects the communication contract, while the other protects business state.

## 3. Example Order Placement Flow in Java and Spring

Suppose the application provides an API to create an order. The user sends a customer ID and product line items. The processing flow can be divided as follows:

1. The controller receives the HTTP request, validates the request structure, and converts it into an application command.
2. The application service loads the required product data, coordinates order creation, and saves the result within a transaction.
3. The domain model enforces invariants and constructs a valid order state.
4. The persistence adapter converts the domain object into a data representation suitable for JPA/the database.

The controller only coordinates HTTP communication:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderId id = placeOrder.handle(
            new PlaceOrderCommand(request.customerId(), request.lines()));

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new OrderResponse(id.value()));
    }
}
~~~

The controller does not query the product table itself, calculate totals, or decide order status. Those belong to other responsibilities. Types such as `CreateOrderRequest`, `PlaceOrderCommand`, and `OrderResponse` are examples of boundary data models; a project can organize them according to its own conventions.

The application service coordinates the steps:

~~~java
@Service
class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductRepository products;
    private final OrderRepository orders;

    PlaceOrderService(ProductRepository products, OrderRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Override
    @Transactional
    public OrderId handle(PlaceOrderCommand command) {
        List<OrderLine> lines = command.lines().stream()
            .map(line -> {
                Product product = products.findById(line.productId())
                    .orElseThrow(ProductNotFoundException::new);

                return OrderLine.of(
                    product.id(), line.quantity(), product.price());
            })
            .toList();

        Order order = Order.place(command.customerId(), lines);
        orders.save(order);
        return order.id();
    }
}
~~~

This snippet illustrates a simple use case: fetching product data, building order lines, asking the domain to place the order, and saving the order. In a real system, capturing the price at order time, checking inventory, reserving stock, or processing payment may require dedicated policies and coordination steps. Place each rule where that knowledge is owned, while keeping coordination order in the application layer.

The domain model protects its own invariants:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;

    private Order(OrderId id, CustomerId customerId, List<OrderLine> lines) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
    }

    public static Order place(CustomerId customerId, List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }
        if (lines.stream().anyMatch(line -> line.quantity() <= 0)) {
            throw new InvalidOrderQuantityException();
        }
        return new Order(OrderId.newId(), customerId, lines);
    }

    public OrderId id() {
        return id;
    }
}
~~~

In this example, the domain does not need to know whether the request came from HTTP or whether data is stored with JPA. It receives business concepts and ensures the order is created according to defined conditions. In a real application, validation may be encapsulated in constructors, value objects, or behavioral methods; the example above merely illustrates where the rule lives.

The persistence adapter implements the port used by the application:

~~~java
@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository springData;

    JpaOrderRepositoryAdapter(SpringDataOrderJpaRepository springData) {
        this.springData = springData;
    }

    @Override
    public void save(Order order) {
        springData.save(OrderEntity.fromDomain(order));
    }
}
~~~

`OrderRepository` is the contract that the use case needs. `JpaOrderRepositoryAdapter` knows how to use Spring Data and convert to `OrderEntity`. Depending on the design, the repository contract may reside in the application or domain package: place it where the business need for the save/retrieval operation is owned. The key point is that application/domain logic depends on the required contract, while Spring Data/JPA details live inside the adapter implementing that contract.

The runtime call flow typically goes from controller to application service, through the repository port, to the adapter and database. The source-code dependency direction can be more nuanced: the adapter implements an interface defined by application/domain, so application does not need to import the JPA implementation class. Distinguishing runtime call flow from compile-time dependency direction helps avoid the false conclusion that all arrows in a diagram must point the same way.

## 4. Boundary and Dependency Direction Rules

A layer should only know the contracts necessary to fulfill its responsibility. When a class in an upper layer calls details of the bottommost layer directly, it often creates tight coupling and causes changes in the lower layer to ripple across many places.

In **closed layering**, a layer is only allowed to use the next layer according to convention. For example, presentation calls application; application calls domain and the required ports; infrastructure adapters implement those ports. This rule forces processing flows through a place where shared checks, policies, and coordination can be applied.

In **open layering**, a layer is permitted to use a lower layer directly without going through an intermediate layer. This is sometimes useful for a read-only query or a special path that needs fewer hops. However, if any place can bypass the application layer, access control, transaction, and coordination rules can become scattered. Therefore, exceptions should have a concrete reason, be documented, and be guarded by tests.

Some practical guidelines:

- Do not let a controller call a repository directly just because the current operation looks simple, if doing so bypasses access control, transactions, or shared use case rules.
- Do not let the domain import `HttpServletRequest`, `ResponseEntity`, `JpaRepository`, or data types specific to an external service.
- Do not let a repository decide policies such as "gold-tier customers get a 10% discount". Repositories retrieve data; policies belong in the domain.
- Place transaction boundaries where they encompass the application unit of work. Do not open a separate transaction for every small statement if the use case requires end-to-end consistency.
- If a feature needs to know protocol, business rules, and SQL all at once, split it into parts with clear contracts instead of moving it wholesale into a single layer.

These guidelines do not require every project to adopt full Domain-Driven Design or a specific package layout. For a small CRUD application, a simpler structure may be appropriate. As business rules grow, multiple entry points are added, or technologies need to be replaced, clearer boundary separation becomes much more valuable.

## 5. Checking Whether Functionality Is Placed in the Right Layer

Testing can also reflect architectural boundaries:

- **Domain tests:** verify invariants, calculations, and state transitions without starting Spring or a database.
- **Application tests:** use fake or stub repositories to verify that a use case invokes the right steps, handles results, and coordinates ports as expected.
- **Presentation tests:** verify that an endpoint receives requests, invokes the right use case, and maps results/errors into appropriate responses.
- **Infrastructure integration tests:** verify adapters against a real database, ORM, message broker, or external service.

If testing a business rule requires spinning up an HTTP server and a database, that may be a sign the rule is placed too far from the domain or tightly coupled to infrastructure. Conversely, if a controller test has to mock many business steps, the controller may be taking on too much responsibility.

Before finalizing the placement of a piece of functionality, check yourself:

- Is the functionality serving a protocol, orchestrating a use case, protecting a business rule, or integrating technology?
- Which concepts and details does it need to know? Is it depending on details of another layer?
- If the interface, business policy, or storage technology changes, which part actually needs to change?
- Is the rule still protected if the use case is invoked from another entry point?
- Can that responsibility be tested at a smaller scope without bootstrapping the entire application?

A good layered design helps readers immediately know where to look when a requirement changes. Controllers handle communication, application orchestrates work, domain protects rules, and infrastructure handles technical details. When boundaries are drawn by responsibility and dependency directions are controlled, each layer can change with less impact outside its scope.
