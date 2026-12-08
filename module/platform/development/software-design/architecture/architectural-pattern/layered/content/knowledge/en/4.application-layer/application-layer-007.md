# Separating Read and Write Flows When Real Needs Arise

In the Application layer, the write flow modifies system state, while the read flow retrieves and presents existing information. When the two kinds of operations have different needs regarding business rules, data structures, performance, or scalability, they can be separated into distinct use cases and models. This organization is commonly called CQRS (Command Query Responsibility Segregation).

Separating reads and writes is a design choice, not a default requirement of every layered architecture. For a small CRUD application, a single service and a shared data model are usually clear enough. Only increase the degree of separation when there is a real problem that the current organization struggles to solve.

In the **Learning Software Organization with Layered Architecture** module, the application layer is responsible for orchestrating use cases. Separating read and write flows helps this layer make clear which actions mutate state and which only query data, while allowing each flow to adopt a fitting implementation.

## 1. How Do Read Flows and Write Flows Differ?

A **command** expresses a request to change state, such as creating an order, confirming payment, or cancelling an order. When handling a command, the application needs to enforce business rules, inspect current state, and persist changes consistently.

A **query** expresses a request to retrieve information, such as viewing order details, searching orders by status, or displaying revenue summaries. Queries must not modify business state. They can read from one or more data sources and format results to suit the needs of a screen or report.

| Aspect | Write Flow (Command) | Read Flow (Query) |
|---|---|---|
| Purpose | Change state | Return information |
| Examples | Place order, confirm, cancel | View details, search, analytics |
| Focus | Rules, invariants, transactions | Filtering, sorting, pagination, data shape |
| Typical output | Processing outcome, resource ID, completion status | DTO or read model serving the client |
| Primary risks | Writing invalid state, violating rules, lost updates | Missing data, slow queries, stale results |

An important rule is that queries are read-only. If an operation both returns data and modifies state, revisit its semantics and split the state change into a command if appropriate. For instance, "mark notification as read" is a command because it updates state; "list unread notifications" is a query.

## 2. CQRS Does Not Require Two Databases

CQRS can be applied at several levels:

- **Separation at the use case level:** separate command handlers and query handlers, while still sharing the same database and possibly sharing some models.
- **Separation of read and write models:** the write flow works with the domain model to protect rules; the read flow uses projections or read models tailored to screens, reports, or query needs.
- **Separation of data stores:** the write flow and read flow may use different storage engines, typically when load, structure, or scaling requirements truly demand it.

CQRS is not synonymous with microservices, event sourcing, or requiring two databases. You can start with two groups of use cases inside the same Spring Boot application against the same relational database. That already establishes clearer responsibility boundaries without paying the operational cost of a distributed system.

~~~mermaid
flowchart TB
    Client[Client / Presentation]
    subgraph Application[Application layer]
      C[Command handler]
      Q[Query handler]
    end
    subgraph Data[Data infrastructure]
      W[(Write model / database)]
      R[(Read model / projection)]
    end
    Client -->|Command| C
    Client -->|Query| Q
    C -->|Validate rules and write| W
    Q -->|Query and aggregate| R
~~~

The diagram illustrates the conceptual separation. In a simple deployment, the Write model and Read model can reside in the same database; they do not have to be two separate servers or data clusters.

## 3. When Should You Consider Separating?

Several practical signals indicate that separation can bring benefits:

- A screen needs aggregated data from multiple tables or domains, while the write flow needs a behavior-rich model to protect rules.
- Read queries involve complex filtering, sorting, pagination, or aggregations, making the write service hard to read and maintain.
- Read load is much higher than write load and both sides need to be optimized or scaled differently.
- Multiple clients require different data shapes, yet the business model should not depend on individual screens.
- Reports or search require a specialized data structure unsuitable for representation by write entities.

For example, a sales system may need an order overview screen displaying order ID, customer name, line count, total amount, and status. This data can be aggregated via a projection query. Meanwhile, the order placement flow must check whether products are sellable, quantities are valid, price at order time, and related rules. The two needs have different shapes and goals.

Do not split simply because the project has many tables, because a service has both read and write methods, or because CQRS is a popular architectural pattern. If queries are simple and the same model serves both sides well, adding separate handlers, DTOs, and adapters may just increase boilerplate.

## 4. Java/Spring Example: Separating Read and Write Use Cases, Sharing One Database

Suppose an application manages orders. The write flow places an order, enforcing business rules and saving an Order. The read flow retrieves an order summary in the format required by the screen.

### Write Flow: Command Handling Business Rules

The command describes the caller's intent:

~~~java
public record PlaceOrderCommand(
        UUID customerId,
        UUID productId,
        int quantity
) {}
~~~

The write use case orchestrates business logic through the domain model and repositories:

~~~java
public interface PlaceOrderUseCase {
    UUID handle(PlaceOrderCommand command);
}

@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductRepository products;
    private final OrderRepository orders;

    public PlaceOrderService(
            ProductRepository products,
            OrderRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Override
    @Transactional
    public UUID handle(PlaceOrderCommand command) {
        if (command.quantity() <= 0) {
            throw new InvalidOrderQuantityException();
        }

        Product product = products.findById(command.productId())
                .orElseThrow(ProductNotFoundException::new);

        Order order = Order.place(
                command.customerId(),
                product,
                command.quantity()
        );

        orders.save(order);
        return order.getId();
    }
}
~~~

This is an illustrative example; Order.place is responsible for applying the appropriate domain rules, while the repository persists the aggregate per the application's design. A transaction wraps the write operation so related changes commit or roll back together. The command handler does not need to know JSON, HTTP statuses, or web page layouts.

### Read Flow: Query Returning a Read Model

A screen may need a leaner structure than a domain entity:

~~~java
public record OrderSummary(
        UUID orderId,
        String customerName,
        BigDecimal total,
        String status,
        Instant createdAt
) {}

public interface GetOrderSummaryUseCase {
    Optional<OrderSummary> findById(UUID orderId);
}
~~~

The query handler uses a dedicated read repository:

~~~java
public interface OrderReadRepository {
    Optional<OrderSummary> findSummaryById(UUID orderId);
}

@Service
public class GetOrderSummaryService
        implements GetOrderSummaryUseCase {
    private final OrderReadRepository readRepository;

    public GetOrderSummaryService(OrderReadRepository readRepository) {
        this.readRepository = readRepository;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<OrderSummary> findById(UUID orderId) {
        return readRepository.findSummaryById(orderId);
    }
}
~~~

The read adapter can use a Spring Data JPA projection, JPQL, JDBC, or an appropriate query tool. For example, with Spring Data JPA, a projection fetches only the fields needed for the screen:

~~~java
public interface OrderSummaryProjection {
    UUID getOrderId();
    String getCustomerName();
    BigDecimal getTotal();
    String getStatus();
    Instant getCreatedAt();
}

public interface SpringDataOrderReadRepository
        extends Repository<OrderJpaEntity, UUID> {

    @Query("""
        select o.id as orderId,
               c.name as customerName,
               o.total as total,
               o.status as status,
               o.createdAt as createdAt
          from OrderJpaEntity o
          join o.customer c
         where o.id = :orderId
        """)
    Optional<OrderSummaryProjection> findSummary(
            @Param("orderId") UUID orderId);
}
~~~

An Infrastructure adapter can convert the projection into OrderSummary per the contract Application requires. Here, the read flow does not need to load the entire aggregate and iterate over every order line just to produce a summary screen. The query fetches only the necessary data and keeps JPA details from leaking outside the adapter.

The classes in the example are illustrative contracts and components; a real project needs to define entities, relationships, and mappings according to its own schema. The @Transactional(readOnly = true) annotation expresses read-only transaction intent and may help the framework or database optimize in some configurations; it does not replace ensuring the query performs no writes.

### Presentation Calls Two Separate Use Cases

The controller can call the write use case to place an order and the read use case to fetch details:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;
    private final GetOrderSummaryUseCase getOrderSummary;

    public OrderController(
            PlaceOrderUseCase placeOrder,
            GetOrderSummaryUseCase getOrderSummary) {
        this.placeOrder = placeOrder;
        this.getOrderSummary = getOrderSummary;
    }

    @PostMapping
    public ResponseEntity<Void> create(
            @Valid @RequestBody PlaceOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {
        UUID orderId = placeOrder.handle(new PlaceOrderCommand(
                principal.customerId(),
                request.productId(),
                request.quantity()
        ));

        return ResponseEntity
                .created(URI.create("/api/orders/" + orderId))
                .build();
    }

    @GetMapping("/{orderId}")
    public ResponseEntity<OrderSummaryResponse> get(
            @PathVariable UUID orderId) {
        return getOrderSummary.findById(orderId)
                .map(summary -> ResponseEntity.ok(
                        OrderSummaryResponse.from(summary)))
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

Presentation simply converts requests into commands or queries, invokes the use case, and maps the result. Application still orchestrates the work; Domain protects rules; Infrastructure provides concrete reads and writes. This is a separation that can be implemented directly inside a monolithic layered application.

## 5. Specialized Read Models and Data Consistency

When a query needs a different structure from the write model, a read model can be created. For instance, an overview dashboard needs daily totals and order counts by status. Rather than forcing domain aggregates to serve aggregations directly, the query adapter can run aggregate SQL or read from a projection table.

There are two common ways to update a read model:

| Update Approach | Characteristics | Trade-offs |
|---|---|---|
| Direct read or projection query on the same database | Data reflects the committed state of the database at query time | Complex queries can impact database load; indexes and queries must be designed carefully |
| Asynchronous read model updates from events | Allows optimizing a separate read store and isolating read load from the write store | Read model has lag; requires handling duplicate, out-of-order, and failed events and rebuilding projections |

If both the write operation and the projection update happen in the same database and same transaction, strong consistency can be maintained for subsequent reads once the transaction commits. However, if the projection is updated asynchronously via a message broker or another database, clients may not immediately see changes after a command succeeds. This is **eventual consistency**.

For example, a user successfully places an order and immediately opens the order list page. If the page reads from an asynchronous projection, the new order might not appear briefly. The UI and API need appropriate behavior: returning the order ID immediately after writing, allowing processing status queries, or indicating that the list is updating. Never assume two data stores synchronize instantaneously.

When using events to update a read model, redelivery must be accounted for. A consumer may receive the same event multiple times, so projection updates should be idempotent (safe to repeat without corrupting results). If the application must guarantee events are not lost between database commit and message publishing, Transactional Outbox can be considered: write business changes and an event record in the same transaction, then let a separate process forward events to the broker. That is a solution for event distribution, not a mandatory component of every CQRS implementation.

## 6. Principles to Uphold When Separating the Two Flows

**Commands must protect business rules.** Do not allow the write flow to bypass the Domain simply because a query model already has data available. For example, inventory quantities displayed on screen may be stale; when placing an order, the system must still check and update inventory using safe mechanisms in the write flow.

**Queries must not produce business side effects.** A query may write access logs or update operational metrics, but it should not change order status unless the operation is explicitly defined as a separate command.

**Read models are not the source of truth for every write decision.** Projections may omit fields or lag behind updates. Critical business decisions must rely on the authoritative data source and transactions of the write flow.

**Read contracts should serve real needs.** One screen may need OrderSummary, while a report needs DailySalesReport. Do not force every query to return the same entity or create one giant DTO for all clients.

**Keep layer boundaries clear.** Application defines use cases and the contracts it needs. Infrastructure implements read/write repositories or adapters. Presentation does not access the database directly and does not stitch data from multiple repositories itself to replace a query use case.

**Do not distribute the system prematurely.** Interfaces, handlers, and projections can be separated within the same module first. Consider a separate read database, broker, or independent service only when load metrics, availability requirements, or ownership needs show clear benefits.

## 7. Testing Write and Read Flows Separately

Because the two flows have different goals, testing strategies should differ as well.

- **Command/application unit tests:** verify the handler calls the right repositories, applies needed business steps, returns appropriate outcomes, and handles invalid data or missing resources.
- **Domain unit tests:** verify invariants, state transitions, and core aggregate rules without a database.
- **Query tests:** verify filters, sorting, pagination, aggregations, and read model shape.
- **Repository integration tests:** run adapters against a compatible database to catch SQL/JPQL errors, mappings, indexes, or transaction behavior.
- **Projection/consumer tests:** when updating asynchronously, verify events are applied accurately, duplicates are handled safely, and projections can recover or be rebuilt.

For example, a command test must prove placing an order with an invalid quantity does not save an order. A query test must prove findSummaryById returns the exact fields advertised by the API. An end-to-end test can verify the whole path, but it does not replace focused tests for rules and queries.

## 8. Common Costs and Design Mistakes

Separating reads and writes introduces more contracts, handlers, DTOs, repositories, and sometimes synchronization mechanisms. If databases are separated as well, the team must also operate backups, monitoring, schema migrations, data recovery, and synchronization lag handling for the read store.

Some common mistakes:

- Creating separate command handlers and query handlers where both merely forward through multiple layers without adding responsibility.
- Using a stale read model to make write decisions, leading to invariant violations under concurrent modifications.
- Assuming a transaction on the write database automatically covers a message broker or a separate read database.
- Failing to handle duplicate, out-of-order, or failing events when consumers update projections.
- Creating a new read model for every screen even when direct queries are already fast and simple enough.
- Putting business logic into queries because the query already has the required data on hand.

When these issues appear, revisit the level of separation. Good CQRS must clarify responsibilities or solve an observable need; if it only increases class count and operational surface area, its benefit has not been proven.

## 9. How to Choose the Right Degree of Separation

You can use these steps to decide:

1. Start by distinguishing state-changing methods from query methods in the Application service.
2. When the two flows have different rates or reasons for change, separate command use cases and query use cases into distinct contracts.
3. If the write model does not fit display or reporting needs, create dedicated projections/read models, initially still within the same database.
4. Separate data stores or introduce asynchronous updates only when there is a clear reason in load, data structure, scalability, or operational requirements.
5. Measure read latency, query execution time, database load, and error rates to validate benefits after making changes.

There is no rule that every layered application must use CQRS. A small application can share a model and database with clear read/write methods in Application. A larger system may need specialized read models or independent read stores. The degree of separation should match actual complexity.

Separating read and write flows makes sense when each flow needs a different organization to serve its goal well: the write flow protects rules and state consistency, while the read flow returns data efficiently per query needs. The application layer is where both kinds of use cases are expressed; the Domain and Infrastructure layers continue handling business rules and technical details respectively.
