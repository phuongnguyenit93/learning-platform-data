# Representing Use Cases with Clearly Bounded Processing Pipelines

In the REACTIVE_PROGRAMMING module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. When designing a reactive application, a key challenge is translating business requirements into a processing pipeline that is readable, testable, and operable. That pipeline needs clear boundaries between receiving requests, validating inputs, orchestrating business logic, domain rules, data access, side effects, and building responses.

A use case should not become a block of nested callbacks or a long operator chain with unclear responsibilities. Each segment needs its own purpose, input/output data types, and error policy. Reactor provides `Mono` and `Flux` to describe data flows; application architecture determines which segment is allowed to access the database, which segment holds domain rules, and which segment is responsible for HTTP communication.

This lesson uses an order registration use case as an example. The request is authenticated and validated, customer and product data are read independently, domain rules create the order, and then the order change and outbox event are saved within the same database transaction. Another worker can relay the outbox event to the inventory or notification system. This organization helps separate local transactions from external side effects.

## 1. Start from the use case and business outcome

Before writing a pipeline, describe the use case in business language. For example:

> When a customer registers an order, the system confirms that the customer and product are sellable, calculates the total amount from server-managed pricing, creates an order in a pending state, saves the order together with an `OrderRegistered` event, and returns the order ID to the client.

This description identifies the conditions and outcomes:

- Inputs: customer ID, SKU, and quantity.
- Data to read: an active customer and a sellable product.
- Domain rules: quantity must be positive, price comes from the catalog, and the total amount is calculated on the server.
- Local state changes: save the order and outbox event in a single transaction.
- Outcome: order ID and initial status.
- Follow-up processing: a worker reads the outbox and publishes the event to related systems.

A use case has a clear starting point and a clear outcome. It does not need to know HTTP status codes, JSON serialization, database table names, or how to send messages over a broker. Those details belong to adapters at the outer boundaries.

## 2. Divide the pipeline into boundaries with clear responsibilities

A design can be divided into five regions:

| Boundary | Responsibility | Common Components |
|---|---|---|
| Inbound adapter | Handle protocol, parse requests, perform basic validation, and invoke the use case | WebFlux controller, router, message listener |
| Application/use case | Orchestrate business steps and determine execution order | RegisterOrderHandler |
| Domain | Protect invariants and perform pure business calculations | Order, Money, domain policy |
| Outbound ports | Declare requirements toward external systems | CustomerQuery, ProductQuery, OrderStore, Outbox |
| Outbound adapters | Implement ports using concrete technology | R2DBC repository, WebClient, broker client |

~~~mermaid
flowchart TD
    A[HTTP request] --> B[WebFlux Controller]
    B --> C[RegisterOrder use case]
    C --> D[Customer and Product ports]
    D --> E[Domain decision]
    E --> F[OrderStore and Outbox ports]
    F --> G[R2DBC adapters in one transaction]
    G --> H[Order result]
    H --> I[HTTP response]
    G --> J[Outbox relay]
    J --> K[Inventory / Notification services]
~~~

The inbound adapter translates the protocol into a command. The use case orchestrates the flow. The domain decides valid states. Outbound ports describe what the use case needs; adapters implement them using a specific database or client. When a dependency changes from HTTP to a message broker or from one database to R2DBC, the use case does not need to know implementation details as long as the port keeps the same contract.

## 3. Define data types at the use case boundary

Use a command to describe the caller's intent instead of passing HTTP DTOs or database entities throughout the entire pipeline:

~~~java
record RegisterOrderCommand(
    String customerId,
    String sku,
    int quantity
) {}

record RegisterOrderResult(
    UUID orderId,
    String status,
    BigDecimal total
) {}

record Customer(String id, boolean active) {}

record Product(String sku, BigDecimal unitPrice, boolean sellable) {}
~~~

The command represents the data needed to execute the use case. The result represents what the caller is allowed to know. HTTP DTOs may have different fields to satisfy the API; persistence entities may have technical fields such as version or audit columns. Keeping these types separate prevents schema or API changes from leaking into domain rules.

Ports are interfaces that belong to the application's needs:

~~~java
interface CustomerQuery {
    Mono<Customer> findById(String customerId);
}

interface ProductQuery {
    Mono<Product> findBySku(String sku);
}

interface OrderStore {
    Mono<Void> save(Order order);
}

interface OutboxStore {
    Mono<Void> append(OrderRegistered event);
}
~~~

Ports return a `Publisher` so the use case can compose them into the pipeline. Ports should not call `subscribe` or `block` on their own. Adapters are responsible for delegating calls to R2DBC, `WebClient`, or a broker client and returning a cold, contract-compliant `Publisher` that the use case can consume.

## 4. Keep domain rules pure and easy to test

Domain rules do not need to know about Reactor if the calculation itself is synchronous and pure. For example:

~~~java
enum OrderStatus {
    PENDING_FULFILLMENT
}

record Order(
    UUID id,
    String customerId,
    String sku,
    int quantity,
    BigDecimal unitPrice,
    BigDecimal total,
    OrderStatus status,
    Instant createdAt
) {
    static Order register(
            Customer customer,
            Product product,
            int quantity,
            UUID id,
            Instant now) {

        if (!customer.active()) {
            throw new CustomerNotActiveException(customer.id());
        }
        if (!product.sellable()) {
            throw new ProductUnavailableException(product.sku());
        }
        if (quantity <= 0) {
            throw new InvalidOrderQuantityException(quantity);
        }

        BigDecimal total = product.unitPrice()
            .multiply(BigDecimal.valueOf(quantity));

        return new Order(
            id,
            customer.id(),
            product.sku(),
            quantity,
            product.unitPrice(),
            total,
            OrderStatus.PENDING_FULFILLMENT,
            now
        );
    }
}
~~~

The `register` method receives data already fetched from the ports and creates a valid `Order`. The product price comes from the catalog, not from the client request. The function does not write to the database, send messages, or read the system clock directly. The ID and timestamp are passed in so tests can control them.

In a real application, a `Money` type can be used instead of raw `BigDecimal`, applying explicit rounding and currency rules. The example above focuses on the boundary between input data and domain decisions.

## 5. Orchestrate the use case with Mono

The use case can be implemented as an application service. The two queries for customer and product are independent, so they can be combined using `Mono.zip`. Once all required data is available, the domain creates the `Order`. Finally, the transaction wraps only the local changes that must commit together:

~~~java
@Service
class RegisterOrderHandler {
    private final CustomerQuery customerQuery;
    private final ProductQuery productQuery;
    private final OrderStore orderStore;
    private final OutboxStore outboxStore;
    private final TransactionalOperator transaction;
    private final Clock clock;
    private final Supplier<UUID> idGenerator;

    RegisterOrderHandler(
            CustomerQuery customerQuery,
            ProductQuery productQuery,
            OrderStore orderStore,
            OutboxStore outboxStore,
            TransactionalOperator transaction,
            Clock clock,
            Supplier<UUID> idGenerator) {
        this.customerQuery = customerQuery;
        this.productQuery = productQuery;
        this.orderStore = orderStore;
        this.outboxStore = outboxStore;
        this.transaction = transaction;
        this.clock = clock;
        this.idGenerator = idGenerator;
    }

    Mono<RegisterOrderResult> handle(RegisterOrderCommand command) {
        return Mono.defer(() -> {
            if (command.quantity() <= 0) {
                return Mono.error(
                    new InvalidOrderQuantityException(command.quantity())
                );
            }

            Mono<Customer> customer = customerQuery
                .findById(command.customerId())
                .switchIfEmpty(Mono.error(
                    new CustomerNotFoundException(command.customerId())
                ));

            Mono<Product> product = productQuery
                .findBySku(command.sku())
                .switchIfEmpty(Mono.error(
                    new ProductNotFoundException(command.sku())
                ));

            return Mono.zip(customer, product)
                .map(tuple -> Order.register(
                    tuple.getT1(),
                    tuple.getT2(),
                    command.quantity(),
                    idGenerator.get(),
                    clock.instant()
                ))
                .flatMap(order -> transaction.transactional(
                    orderStore.save(order)
                        .then(outboxStore.append(
                            OrderRegistered.from(order)
                        ))
                        .thenReturn(order)
                ))
                .map(RegisterOrderResult::from);
        });
    }
}
~~~

Boundaries in the code snippet:

1. `Mono.defer` postpones validation and child `Publisher` creation until subscription time.
2. Quantity validation runs before calling ports, so invalid input does not trigger unnecessary queries.
3. `Mono.zip` combines two independent queries. If one query errors or completes empty after being mapped to a domain error, the pipeline does not create an `Order`.
4. `Order.register` performs the synchronous, pure domain decision.
5. `TransactionalOperator` wraps saving the `Order` and the outbox event. Both operations must use the same reactive transaction manager and the same database resource.
6. The result is converted into `RegisterOrderResult` only after the transactional `Publisher` completes successfully.

This is an illustrative example showing the types and exceptions that need to be defined in an application. What matters is that the dependency flow is explicit and the transaction does not span network calls outside the local database.

## 6. Choose operators based on dependency relationships

Operators should reflect the relationships between business steps:

| Operator | When to use | Example |
|---|---|---|
| `map` | Synchronous, pure transformation from one value to another | Command to domain value |
| `flatMap` | Next step depends on the previous asynchronous result | Find `Order` then load details |
| `zip` | Multiple independent sources whose results are all needed for the next step | Read `Customer` and `Product` |
| `concatMap` | Process elements sequentially, preserving order | Write records in order |
| `flatMap` with concurrency | Process multiple independent branches concurrently with a bound | Call an API for multiple SKUs |
| `switchIfEmpty` | Source completes empty and needs an alternative branch | Cache miss to repository |
| `onErrorMap` | Translate a technical error into a meaningful error at a boundary | R2DBC exception to `PersistenceFailure` |

Do not use `flatMap` for every step out of habit. If the next step needs the result of the previous step, `flatMap` makes that dependency explicit. If two queries are independent, `zip` expresses their independence. If writing sequentially, `concatMap` is easier to reason about than concurrent `flatMap`.

For a `Flux` with many elements, set a bounded concurrency when using `flatMap`. Do not let one request trigger thousands of concurrent calls to a database or external service just because the upstream emits quickly.

## 7. Place transactions at the right boundary

A database transaction should wrap only the database operations that need atomicity. Do not open a transaction and wait for a long HTTP call if that side effect is not managed by the same transaction manager.

In the example, the `Order` and Outbox event are written in the same transaction:

~~~java
transaction.transactional(
    orderStore.save(order)
        .then(outboxStore.append(OrderRegistered.from(order)))
);
~~~

If saving the `Order` succeeds but writing the Outbox fails, the transaction rolls back both. If the commit succeeds, a worker can read the outbox and publish the event afterward.

Sending a message directly inside a database transaction does not make the message broker and the database a single atomic transaction. If the broker has already received the message while the database transaction rolls back, the two systems can drift out of sync. The outbox pattern reduces this risk by persisting the intent to publish an event alongside the business state change; the relay can deliver at least once, and consumers need idempotency to handle duplicates.

Do not wrap an entire request in a transaction if slow network queries or computations precede it and do not need to hold a connection. Identify precisely which data changes must commit together.

## 8. External side effects and multi-step workflows

Real-world use cases may need to reserve inventory, process payments, or send notifications. These operations live outside the local database transaction. Three common approaches are:

- Write an outbox event and let a worker process it asynchronously after commit.
- Use a saga or process manager when multiple services must coordinate and compensation steps exist.
- Call an external service before commit only when the contract and rollback/compensation capabilities are explicitly designed.

For order registration, the system can save the `Order` in `PENDING_FULFILLMENT` status together with an `OrderRegistered` event. A worker reads the outbox and sends a reservation request. When a result arrives, another use case updates the order status. If the event is redelivered, the consumer recognizes the event ID to avoid executing duplicate side effects.

Do not call payment or inventory inside an R2DBC transaction and assume a database rollback will undo operations on external services. If business guarantees must span multiple systems, model intermediate states, timeouts, retries, idempotency, and compensation explicitly.

## 9. Bring errors to the right boundary

Errors should be classified according to where they can be handled:

| Error Type | Example | Appropriate Handling |
|---|---|---|
| Validation | Negative quantity, blank SKU | Return input error before side effects |
| Domain | Inactive customer, non-sellable product | Return business error with a clear code |
| Not found | Customer or product does not exist | Map to 404 result or domain error |
| Transient infrastructure | Timeout, connection reset | Bounded retry if the operation is safe |
| Persistence | Constraint violation, database unavailable | Map to storage error and let transaction roll back |
| Unexpected | Programming bug or broken invariant | Log, return 5xx error, and investigate |

Do not place a broad `onErrorResume` in the middle of a use case to turn every error into a default result. That can swallow rollback signals or hide business errors. Translate technical errors into application errors at the adapter or use case boundary; map application errors to HTTP statuses in the inbound adapter.

For example, if a repository emits a technical error, the adapter can use `onErrorMap` to produce a `PersistenceFailure`. Controller advice maps `CustomerNotFound` to 404, `InvalidOrderQuantity` to 400, and unexpected errors to 500. Do not expose R2DBC exception details to the controller.

## 10. Keep inbound adapters limited to protocol translation

A WebFlux controller receives a request, converts the DTO into a command, and calls the use case. It should not query repositories directly or implement domain rules:

~~~java
@RestController
@RequestMapping("/api/orders")
class RegisterOrderController {
    private final RegisterOrderHandler handler;

    RegisterOrderController(RegisterOrderHandler handler) {
        this.handler = handler;
    }

    @PostMapping
    Mono<ResponseEntity<RegisterOrderResponse>> register(
            @Valid @RequestBody Mono<RegisterOrderRequest> request) {

        return request
            .map(RegisterOrderRequest::toCommand)
            .flatMap(handler::handle)
            .map(RegisterOrderResponse::from)
            .map(response -> ResponseEntity.accepted().body(response));
    }
}
~~~

The controller does not call `subscribe` or `block`. WebFlux manages the subscription and converts the result into an HTTP response. DTO validation can verify request structure; the use case and domain must still guard business invariants because they may be invoked from message listeners or other adapters, not just HTTP.

The HTTP status depends on the API contract. The example above returns `202 Accepted` because the new order is pending asynchronous fulfillment. If the use case creates a resource synchronously and the resource has a URI, `201 Created` may be more appropriate.

## 11. Context and metadata across the use case

Information such as trace ID, tenant ID, locale, or deadline can be passed via Reactor Context when it applies to the entire subscription. Business data such as SKU, quantity, and order ID should still live in the command or payload.

~~~java
Mono<RegisterOrderResult> handle(RegisterOrderCommand command) {
    return Mono.deferContextual(context -> {
        String traceId = context.getOrDefault("traceId", "no-trace");
        log.debug("Register order trace={}", traceId);
        return handleCommand(command);
    });
}
~~~

This illustrates how to read metadata. If tenant affects queries or authorization, the use case must pass tenant explicitly to ports/queries or perform explicit permission checks; merely being present in the Context does not guarantee safety. Do not store secrets in Context and log the entire context.

When the pipeline switches schedulers using `publishOn` or `subscribeOn`, Reactor Context travels along with the subscription. `ThreadLocal` does not have the same guarantee because it is tied to a thread; legacy libraries need dedicated context propagation mechanisms if they cannot read Reactor Context directly.

## 12. Cancellation and deadlines as part of the use case contract

In WebFlux, a client may disconnect before the use case finishes. Cancellation propagates upstream through the subscription, and Publishers can stop work if the underlying API supports it. However, cancellation is not a universal rollback: an in-flight blocking call or an already committed side effect may continue.

A use case can apply timeouts to dependencies and an overall deadline. Timeouts should be computed within the same request budget rather than resetting the full duration at each hop. For write operations, use an idempotency key if the caller might retry after failing to receive a response.

Do not initiate an irreversible side effect just because the controller still holds an active subscription. Define the commit point, the event emission point, and the business state when the caller cancels or times out.

## 13. Test according to each boundary

A design with clear boundaries allows testing each layer independently:

1. Domain tests verify `Order.register` with valid and invalid data.
2. Use case unit tests use fakes/mocks for ports to verify orchestration order and results.
3. Transaction integration tests use an R2DBC database to confirm `Order` and Outbox commit or roll back together.
4. Adapter tests verify mapping between HTTP/SQL/messages and application types.
5. `WebTestClient` tests verify status codes, bodies, validation, and error mapping.
6. `StepVerifier` tests verify signals, empty/error cases, demand, and cancellation.

Example use case test using `StepVerifier`:

~~~java
@Test
void registersOrderAndWritesOutbox() {
    when(customerQuery.findById("customer-1"))
        .thenReturn(Mono.just(activeCustomer));
    when(productQuery.findBySku("sku-1"))
        .thenReturn(Mono.just(product));
    when(orderStore.save(any(Order.class)))
        .thenReturn(Mono.empty());
    when(outboxStore.append(any(OrderRegistered.class)))
        .thenReturn(Mono.empty());

    StepVerifier.create(handler.handle(
            new RegisterOrderCommand("customer-1", "sku-1", 2)
        ))
        .assertNext(result -> {
            assertNotNull(result.orderId());
            assertEquals("PENDING_FULFILLMENT", result.status());
            assertEquals(
                product.unitPrice().multiply(BigDecimal.valueOf(2)),
                result.total()
            );
        })
        .verifyComplete();

    verify(orderStore).save(any(Order.class));
    verify(outboxStore).append(any(OrderRegistered.class));
}
~~~

This example assumes the test fixture already provides the handler, transaction operator, clock, ID generator, and required mocks. Unit tests can use a suitable transaction operator or swap in a test configuration; real rollback behavior must be verified with database integration tests rather than inferred solely from mocks.

A validation test should verify that ports are never called:

~~~java
StepVerifier.create(handler.handle(
        new RegisterOrderCommand("customer-1", "sku-1", 0)
    ))
    .expectError(InvalidOrderQuantityException.class)
    .verify();

verifyNoInteractions(customerQuery, productQuery, orderStore, outboxStore);
~~~

This test confirms that invalid input is rejected before causing I/O or side effects. Additional tests should cover missing customers, non-sellable products, port failures, outbox write failures, and transaction rollbacks.

## 14. Signs of a hard-to-maintain reactive use case

| Sign | Problem | Direction to Improve |
|---|---|---|
| Controller accesses multiple repositories directly | HTTP adapter bears both orchestration and domain logic | Move orchestration into an application use case |
| One method contains all nested `map`/`flatMap` calls | Unclear which step owns which responsibility | Extract functions aligned with business meaning and ports |
| Calling `subscribe` inside a service | Detaches pipeline from caller, hard to manage errors/cancellation | Return a `Publisher` to the caller |
| Calling `block` to obtain a result | Blocks thread and breaks composition | Compose Publishers using `flatMap`/`zip` |
| Domain depends on `WebClient` or R2DBC | Business rules coupled to technology | Use pure domain types and outbound ports |
| Transaction wraps a long HTTP call | Holds connections/locks and cannot roll back external side effects | Keep local transactions short; use outbox/saga |
| `onErrorResume` turns all errors into empty | Hides errors and can cause unintended transaction commits | Classify errors and recover at the proper boundary |
| Unbounded `flatMap` over a large source | Generates too many concurrent requests | Bound concurrency and apply backpressure |
| Using DTOs or database entities across all layers | Schema/API changes ripple everywhere | Use commands, results, and domain models |

## 15. Workflow for designing a use case as a pipeline

When turning a business requirement into a reactive pipeline, follow this order:

1. **Write down inputs and outcomes clearly:** define the command, data to read, and returned state.
2. **Identify domain invariants:** place rules in pure domain models or domain services.
3. **List the ports:** declare only the capabilities the use case needs from external systems.
4. **Map dependency relationships:** use `zip` for independent queries, `flatMap` for dependent steps, and `concatMap` for sequential processing.
5. **Set transaction boundaries:** wrap only the local changes that must be atomic.
6. **Separate distributed side effects:** use outbox, idempotency, or sagas when multiple systems are involved.
7. **Define errors and cancellation:** decide which errors are recoverable, which must trigger rollback, and which timeouts apply.
8. **Keep adapters thin:** translate protocols, invoke the use case, and map the result.
9. **Test each layer:** domain, use case, transaction, adapter, and HTTP.
10. **Observe the pipeline:** place metrics/tracing at meaningful boundaries, and bound concurrency and queues according to capacity.

A well-designed reactive use case clearly expresses input preconditions, dependency ordering, domain rules, persistence boundaries, and outcomes. `Mono`/`Flux` help compose asynchronous operations; application architecture defines the responsibility of each segment. When adapters only handle protocols, the domain enforces invariants, the application service orchestrates, and transactions/outbox are placed at the right boundaries, the pipeline becomes easy to read, test, and evolve without entangling side effects across systems.
