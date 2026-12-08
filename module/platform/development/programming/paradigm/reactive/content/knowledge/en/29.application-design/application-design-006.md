# Separating Side Effects, Resources, and Execution Orchestration

A reactive application quickly becomes difficult to maintain when a single method computes business rules, queries a database, makes HTTP calls, opens resources, picks schedulers, and calls `subscribe` itself to kick off work. These responsibilities have different lifecycles and testing approaches. When mixed together, it becomes hard to pinpoint where errors occur, cancel work on time, and ensure side effects run only upon subscription.

Good design separates three concerns: **side effects** belong to adapters and I/O boundaries; **resources** have explicit owners and lifecycles; **execution orchestration** composes publishers according to the ordering, concurrency, and error policies required by the use case. Pure business rules should be easy to test and independent of threads, databases, or frameworks.

This lesson belongs to the **Application Design** chapter of the `REACTIVE_PROGRAMMING` module, where learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while working with `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem.

## 1. Three concerns that must be separated

Consider an order placement use case. It needs to validate inputs, calculate the total amount, check inventory, save the order, and emit an `OrderCreated` event.

Three groups of responsibilities emerge:

| Concern | Question to Answer | Examples |
|---|---|---|
| Side effects | Where are external systems mutated or supplying data? | Database queries, HTTP calls, publishing messages, writing files. |
| Resources | Who owns and releases what gets opened? | Connections, transactions, cursors, response bodies, listeners. |
| Execution orchestration | In what order do steps run, how concurrent are they, and how are errors handled? | `flatMap`, `concatMap`, `zip`, `when`, schedulers, retries. |

A design can be visualized as follows:

```text
        HTTP Controller / Message Handler
                     |
                     v
              Application Use Case
          orchestrates publishers/ports
              /       |        \
             v        v         v
       Pure domain  Repository  Event Publisher
       rules        port        port
                         |          |
                         v          v
                    R2DBC adapter  Broker adapter
                         |
                         v
                 Connection / Transaction
                  with owner & lifecycle
```

The controller receives the request and forwards it to the use case. The use case orchestrates the ports without needing to know driver, HTTP client, or broker details. Domain rules compute results from input data. Adapters perform I/O and manage the corresponding resources.

## 2. Keep business rules pure and easy to test

A pure rule (*pure function*) takes inputs and returns outputs without mutating external state. The same inputs yield the same outputs. It does not read the system clock, generate random IDs, write to a database, or make network calls.

Example calculating an order total:

```java
record OrderLine(String sku, int quantity, BigDecimal unitPrice) {}

record OrderDraft(List<OrderLine> lines) {}

record OrderTotal(BigDecimal amount, int lineCount) {}

final class OrderPricing {
    OrderTotal calculate(OrderDraft draft) {
        BigDecimal amount = draft.lines().stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        return new OrderTotal(amount, draft.lines().size());
    }
}
```

`OrderPricing` knows nothing about `Mono`, `Flux`, schedulers, or databases. It can be tested with ordinary unit tests without starting Reactor or an I/O environment.

When a value must come from outside, pass it into the rule as an input or generate it at the application layer. For example, if order creation time is business data, the use case can accept a `Clock`, capture the time once, and pass the `Instant` into domain logic. During replay or testing, time can be controlled.

```java
final class CreateOrderUseCase {
    private final Clock clock;

    CreateOrderUseCase(Clock clock) {
        this.clock = clock;
    }

    OrderCreatedEvent createEvent(Order order) {
        return new OrderCreatedEvent(order.id(), clock.instant());
    }
}
```

Here `Clock` is an injected dependency. The domain event retains the generated timestamp; later reducers or replay logic do not call `Instant.now()` again and alter historical outcomes.

## 3. Represent side effects with deferred Publishers

A publisher describes work that executes when a subscriber subscribes. To preserve that property, side effects must be created at subscription time rather than immediately when constructing the expression.

### `Mono.just` vs `Mono.fromCallable`

Avoid:

```java
Mono<Customer> unsafe = Mono.just(
    jdbcCustomerDao.findById(customerId)
);
```

`findById` runs immediately when the expression is evaluated. If this is synchronous JDBC, the current thread is blocked before the `Mono` is even created.

Prefer:

```java
Mono<Customer> legacyLookup = Mono.fromCallable(
    () -> jdbcCustomerDao.findById(customerId)
).subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` defers the call until subscription time. `subscribeOn(boundedElastic())` places the blocking task onto an appropriate scheduler. If a reactive driver is available, prefer that API so no worker thread is held while waiting on I/O.

### `Mono.defer` for publishers that must be created per subscription

`defer` is useful when the source publisher itself must be recreated for each subscription:

```java
Mono<PaymentResult> charge(PaymentCommand command) {
    return Mono.defer(() -> paymentClient.charge(command));
}
```

If `paymentClient.charge` builds a per-call request or stateful publisher, `defer` ensures it is created only on subscription. During retries, the supplier can re-run to create a new attempt. Command identifiers, such as idempotency keys, must stay stable across attempts and be created outside the supplier.

### Do not put business side effects inside `map`

`map` should transform values synchronously. Do not use it to call nested `subscribe()` or launch work not returned to the pipeline:

```java
// Avoid: child task sits outside the chain's lifecycle.
orders.map(order -> {
    notificationClient.send(order).subscribe();
    return order;
});
```

Chain the child publisher using `flatMap` or `then`:

```java
Flux<Order> notified = orders.concatMap(order ->
    notificationClient.send(order)
        .thenReturn(order)
);
```

Now notification errors and cancellation remain inside the pipeline. The use case can decide whether to wait for notification completion before continuing.

## 4. Place side effects behind a port boundary

The application layer should depend on interfaces describing business needs rather than depending directly on drivers or frameworks. This applies the ports and adapters (hexagonal architecture) pattern to reactive applications.

Example ports:

```java
interface CustomerRepository {
    Mono<Customer> findById(CustomerId id);
}

interface OrderRepository {
    Mono<Order> save(Order order);
}

interface OrderEventPublisher {
    Mono<Void> publish(OrderCreatedEvent event);
}

interface InventoryService {
    Mono<Reservation> reserve(ReserveInventory command);
}
```

Ports return publishers because work may be asynchronous. They do not expose `DatabaseClient`, `WebClient`, Kafka `ReceiverRecord`, or specific connections. Adapters implement the interfaces using the corresponding technology.

Example database adapter:

```java
@Repository
final class R2dbcOrderRepository implements OrderRepository {
    private final DatabaseClient database;

    R2dbcOrderRepository(DatabaseClient database) {
        this.database = database;
    }

    @Override
    public Mono<Order> save(Order order) {
        return database.sql("""
                INSERT INTO orders (id, customer_id, total)
                VALUES (:id, :customerId, :total)
                RETURNING id, customer_id, total
                """)
            .bind("id", order.id().value())
            .bind("customerId", order.customerId().value())
            .bind("total", order.total())
            .map((row, metadata) -> new Order(
                new OrderId(row.get("id", UUID.class)),
                new CustomerId(row.get("customer_id", UUID.class)),
                row.get("total", BigDecimal.class)
            ))
            .one();
    }
}
```

The example uses PostgreSQL's `RETURNING` syntax for illustration. SQL and column mappings must be adjusted for the actual database and driver. The architectural point is that the adapter encapsulates SQL details while the use case only knows `OrderRepository`.

### Benefits of ports

- Use case unit tests can replace adapters with fake publishers.
- Switching drivers or brokers does not force the domain to change.
- Retry, timeout, and concurrency policies can be placed at the proper boundary.
- Resources are managed inside the adapter or a transaction scope with a clear owner.
- The application layer expresses business sequencing rather than I/O protocol details.

Do not create an interface for every tiny helper just to increase abstraction count. Create ports at meaningful boundaries: where business logic needs an external capability and where implementations may vary independently.

## 5. Separate orchestration from execution mechanics

The use case decides which business steps must complete and how they relate. Reactor operators express how publishers are combined.

Common choices:

| Operator | Semantics | When to use |
|---|---|---|
| `map` | Transform a value synchronously. | Pure computations, DTO mapping. |
| `flatMap` | Chain an asynchronous child publisher. | Next step depends on the result of the previous step. |
| `concatMap` | Chain child publishers sequentially, preserving order. | Writing or processing elements in order. |
| `flatMapSequential` | Run child publishers concurrently but emit in source order. | Need both concurrency and output ordering. |
| `Mono.zip` | Combine values from multiple independent sources. | Need all results to compute the next step. |
| `Mono.when` | Wait for multiple publishers to complete. | Multiple independent side effects where data values are not needed. |
| `then` | Wait for the preceding publisher to finish, then run the next step. | Sequencing side effects. |

### Use `zip` for independent data

```java
Mono<OrderPreview> preview(OrderDraft draft) {
    Mono<Customer> customer = customerRepository.findById(draft.customerId());
    Mono<PriceQuote> quote = pricingService.quote(draft.lines());

    return Mono.zip(customer, quote)
        .map(tuple -> new OrderPreview(
            tuple.getT1(),
            tuple.getT2(),
            draft.lines()
        ));
}
```

The two sources do not depend on each other and can be subscribed to concurrently. `zip` emits the result once both sources supply values. If either source completes empty, `zip` lacks enough values to form a tuple and may complete empty; handle `Mono.empty()` explicitly if business rules need to distinguish that case.

### Use `when` for independent side effects

```java
Mono<Void> refreshReadModels(Customer customer) {
    return Mono.when(
        searchIndex.refresh(customer),
        recommendationCache.invalidate(customer.id()),
        auditLog.recordProfileRefresh(customer.id())
    );
}
```

`when` waits for publishers to finish without constructing a result tuple. If one publisher errors, `Mono.when` may terminate with that error and cancel the remaining publishers. If errors from all branches must be collected before failing, consider `whenDelayError` and an appropriate error-aggregation policy.

### Use `then` when the next step depends on prior completion

```java
Mono<Void> saveThenPublish(Order order, OrderCreatedEvent event) {
    return orderRepository.save(order)
        .then(eventPublisher.publish(event));
}
```

`then` ignores the preceding publisher's value and subscribes to the next publisher after the first completes normally. However, this snippet does not guarantee atomicity between database and broker. If publishing fails after the database commits, the order exists without the event being sent. The transaction/outbox section below addresses that boundary.

## 6. Extract orchestration into readable use cases

A use case should read like a business workflow. SQL, HTTP, and broker details stay behind ports. Example order creation:

```java
final class CreateOrderUseCase {
    private final CustomerRepository customers;
    private final InventoryService inventory;
    private final OrderRepository orders;
    private final OrderPricing pricing;
    private final Clock clock;

    CreateOrderUseCase(
            CustomerRepository customers,
            InventoryService inventory,
            OrderRepository orders,
            OrderPricing pricing,
            Clock clock) {
        this.customers = customers;
        this.inventory = inventory;
        this.orders = orders;
        this.pricing = pricing;
        this.clock = clock;
    }

    Mono<Order> execute(CreateOrderCommand command) {
        return customers.findById(command.customerId())
            .switchIfEmpty(Mono.error(
                new CustomerNotFoundException(command.customerId())
            ))
            .flatMap(customer -> {
                if (!customer.active()) {
                    return Mono.error(
                        new CustomerInactiveException(customer.id())
                    );
                }

                OrderTotal total = pricing.calculate(command.draft());
                ReserveInventory reservation =
                    ReserveInventory.from(command, total);

                return inventory.reserve(reservation)
                    .flatMap(ignored -> {
                        Order order = Order.create(
                            command,
                            total,
                            clock.instant()
                        );
                        return orders.save(order);
                    });
            });
    }
}
```

This is a skeleton illustrating orchestration and can be extended to publish events via an outbox. The use case does not call `subscribe()` and does not open connections itself. It returns `Mono<Order>` so the caller decides where to subscribe, typically the framework at the HTTP boundary or a message handler.

In the example, reservation happens before saving the order. If saving fails after inventory has been reserved, a release/compensation action or a properly designed transaction/saga is required. Never assume two ports backed by different systems automatically share a transaction just because they are chained with `flatMap`.

## 7. Distinguish orchestration from resource ownership

A use case can orchestrate publishers without directly owning connections or cursors. Resources should be opened where closing them is known and tied to the publisher lifecycle.

Key rules:

- Repositories/adapters own connections for the duration of a query when the framework manages per-operation lifecycles.
- Transaction boundaries own connections/transactions for the scope of a reactive transaction.
- Streaming adapters own cursors or response bodies until the stream completes or is cancelled.
- Components own long-lived subscriptions and must dispose of them on component shutdown.
- Custom schedulers created by a component must be disposed of when that component shuts down.

Do not pass a raw connection across multiple layers leaving every caller to decide when to close it. That makes ownership ambiguous and invites use-after-close or connection leaks.

### Synchronous resource management with `using`

For resources with synchronous cleanup, Reactor provides `using`:

```java
Flux<String> readLines(Path path) {
    return Flux.using(
        () -> Files.lines(path),
        Flux::fromStream,
        Stream::close
    ).subscribeOn(Schedulers.boundedElastic());
}
```

The resource supplier is invoked only on subscription. The stream is closed when the publisher completes, errors, or is cancelled. If opening/reading the file is blocking, run the source on an appropriate scheduler or use an asynchronous file API; `using` manages lifecycles rather than turning synchronous I/O into non-blocking I/O.

### Asynchronous resource cleanup with `usingWhen`

If both creating and closing a resource are asynchronous, use `usingWhen`:

```java
Mono<Report> loadReport(ConnectionFactory factory, long reportId) {
    return Mono.usingWhen(
        Mono.from(factory.create()),
        connection -> queryReport(connection, reportId),
        connection -> Mono.from(connection.close()),
        (connection, error) -> Mono.from(connection.close()),
        connection -> Mono.from(connection.close())
    );
}
```

`usingWhen` binds cleanup publishers to three outcomes: complete, error, and cancel. The example closes the connection with the same call in all three branches; in real applications, error cleanup may need to roll back before closing, and cancel cleanup must follow the driver's exact contract.

With Spring `DatabaseClient` or Spring Data R2DBC, the framework normally manages query connections. Use `usingWhen` directly only when an adapter genuinely owns a low-level resource and must manage its lifecycle manually.

## 8. A transaction is a clearly bounded resource scope

Reactive transactions must be bound to the same `ConnectionFactory` and context used by the database operations. Spring provides `R2dbcTransactionManager` and `TransactionalOperator` to coordinate transactions within a publisher chain.

```java
Mono<Order> persistOrder(Order order) {
    Mono<Order> work = orders.save(order)
        .flatMap(saved -> orderLines.saveAll(order.lines())
            .thenReturn(saved));

    return transactionalOperator.transactional(work);
}
```

When the publisher completes normally, the transaction manager commits. When the publisher emits an error, the transaction is rolled back according to the manager's rules. Repositories must participate in the same transaction context; an operation opening its own connection outside that context will not be part of the transaction.

Do not call `block()` or nested `subscribe()` inside a transaction. Those create separate subscriptions and may fall outside the current chain's transaction context.

Transactions should be short. Do not hold a database transaction open during slow HTTP calls, user waits, or long retries. If a workflow spans multiple systems, consider outbox, inbox, or saga patterns instead of holding a connection and locks across the entire workflow.

## 9. Coordinate schedulers at execution boundaries

A scheduler answers which thread pool runs the work. It does not alter business meaning and does not automatically solve concurrency in dependencies.

| Scheduler | Suitable Work | What to Avoid |
|---|---|---|
| `Schedulers.parallel()` | Short, non-blocking CPU-bound computations. | JDBC, synchronous file I/O, `block()`, or lock waiting. |
| `Schedulers.boundedElastic()` | Adapters for blocking/legacy I/O APIs. | Spawning unbounded blocking tasks or using it by default for every step. |
| `Schedulers.single()` | Tasks needing a single sequential worker within that scheduler. | Long blocking workloads or unrelated concurrent streams. |
| `Schedulers.immediate()` | Execute immediately on the current thread. | Thinking it switches threads or protects against blocking. |

Example separating blocking I/O and CPU transforms:

```java
Mono<Score> calculateScore(long customerId) {
    return Mono.fromCallable(() -> legacyCustomerDao.load(customerId))
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::computeScore);
}
```

The DAO call is deferred and executed on `boundedElastic`. After `publishOn`, the CPU-bound computation runs on `parallel`. If the DAO already has an R2DBC or reactive HTTP API, remove the blocking adapter and avoid switching to `boundedElastic`.

### `subscribeOn` and `publishOn` have distinct roles

- `subscribeOn` affects subscription to the upstream source; typically used to place blocking sources on `boundedElastic`.
- `publishOn` switches downstream signal processing after that operator to the specified scheduler.

Placing `publishOn` after an already-executed blocking call cannot retroactively move that call. Place `subscribeOn` directly at the blocking source adapter.

Do not create a new scheduler per request. Schedulers are shared or component-managed resources; creating too many increases thread counts and management overhead. Use default schedulers where appropriate, or create bounded, lifecycle-managed custom schedulers for specialized workloads.

## 10. Context propagates data along the subscription

Reactive pipelines can hop across threads, so you should not rely on `ThreadLocal` to pass data through operators as if every step ran on the same thread. Reactor Context provides metadata attached to the subscription, such as correlation IDs, tenants, or observability metadata.

```java
Mono<Order> traced = orderUseCase.execute(command)
    .contextWrite(context -> context.put("correlationId", correlationId));
```

Read context with `deferContextual`:

```java
Mono<Order> withAudit(Order order) {
    return Mono.deferContextual(contextView -> {
        String correlationId = contextView.get("correlationId");
        return auditPort.record(order.id(), correlationId)
            .thenReturn(order);
    });
}
```

Context travels with the subscription and can be read at appropriate downstream steps. Do not use Context to hold large mutable objects or replace business parameters that ought to be declared explicitly. Data required to compute results should still be passed via data types/commands.

Tracing and reactive transaction frameworks can integrate with Reactor Context. Avoid copying `ThreadLocal` manually in callbacks if a library already provides official integration.

## 11. Separate error policies from technical adapters

Adapters should translate technical errors into errors meaningful to the application layer without erasing root causes. The use case decides whether an error leads to retry, fallback, compensation, or failure returned to the caller.

Example:

```java
Mono<Inventory> findInventory(String sku) {
    return inventoryClient.fetch(sku)
        .onErrorMap(TimeoutException.class,
            error -> new InventoryUnavailableException(sku, error));
}
```

The use case can choose to retry transient failures:

```java
Mono<Inventory> loadInventory(String sku) {
    return findInventory(sku)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
            .maxBackoff(Duration.ofSeconds(1))
            .filter(this::isTransient));
}
```

Do not retry every error in every adapter and use case. Nested retries multiply call counts, exceed deadlines, and trigger retry storms. Pick one layer to own retries for a dependency, cap attempts, and apply idempotency to operations with side effects.

### Distinguish fallbacks from hiding errors

`onErrorResume` is appropriate when a business-acceptable alternative exists, such as serving cached data labeled as stale. Returning `Mono.empty()` on any error can mislead callers into thinking data does not exist. Keep not found, unavailable, and invalid input distinct.

## 12. Orchestrate ordered side effects and compensation

A multi-step use case may require a clear sequence. For example, placing an order: reserve inventory, save the order, then publish an event. If a later step fails, the system must know which side effects have already occurred.

```java
Mono<Order> placeOrder(CreateOrderCommand command) {
    return inventory.reserve(command.reservation())
        .flatMap(reservation ->
            orders.save(command.toOrder(reservation))
                .flatMap(order -> events.publish(
                        OrderCreatedEvent.from(order)
                    )
                    .thenReturn(order)
                    .onErrorResume(error ->
                        inventory.release(reservation)
                            .then(Mono.error(error))
                    )
                )
        );
}
```

This example illustrates compensation when publishing the event fails after reservation and order persistence already succeeded. However, releasing inventory does not delete the saved order; a real workflow must define the order state and data recovery steps. If the event is written to an outbox in the same transaction as the order, the application avoids depending on immediate broker publishing during the request.

### Outbox decouples database commit from message delivery

When database changes and the intent to publish an event must be persisted together, write both the entity and the outbox record in one transaction:

```text
BEGIN DATABASE TRANSACTION
    INSERT order
    INSERT outbox_event
COMMIT

Background publisher:
    read pending outbox rows
    publish to broker
    mark row as published
```

If the service crashes after commit but before publishing, the outbox row remains for a worker to send later. If publishing succeeds but marking the outbox row fails, the message may be sent again; consumers still require idempotency. An outbox does not magically create exactly-once semantics across database and broker, but it durably persists the intent to publish alongside the business data transaction.

The outbox worker is a component with its own lifecycle: it owns the poll/tail subscription, bounds in-flight records, commits delivery status, and disposes on shutdown. Thus, broker side effects, database resources, and execution orchestration still have clear owners.

## 13. Subscription cancellation and application lifecycles

A publisher describes work; subscription starts work. When a subscriber cancels, cancellation propagates upstream. Adapters should respond by stopping reads, detaching listeners, or releasing resources if the underlying API supports it.

For long-lived event sources, a service can hold a `Disposable`:

```java
final class OrderEventListener {
    private final Disposable.Composite subscriptions =
        Disposables.composite();

    void start(Flux<OrderEvent> events) {
        subscriptions.add(
            events.concatMap(this::handle)
                .subscribe(
                    ignored -> {},
                    this::onFatalError
                )
        );
    }

    void stop() {
        subscriptions.dispose();
    }
}
```

This is how subscriptions are managed in Reactor Core: `Disposables.composite()` creates a `Disposable.Composite`, and `subscribe()` returns a `Disposable` to add to the group. In RxJava, the corresponding container is typically `CompositeDisposable`. The service owns the long-lived subscription and must dispose of it during shutdown. Do not create a new subscription per request if the work is actually a service-wide listener.

In Spring, startup/shutdown can be tied to bean lifecycles or appropriate shutdown hooks. Explicitly define which service owns the subscription, how terminal errors are handled, and how recovery/restart works after errors.

Cancellation is not rollback. An HTTP request that already reached a server or a committed database statement is not automatically reversed when a client cancels. Side effects require compensation or idempotency per business rules.

## 14. Test each layer independently

Separating responsibilities makes testing much clearer:

| Layer | Testing Focus | Appropriate Tools |
|---|---|---|
| Pure domain rules | Values, invariants, boundary conditions. | Plain JUnit. |
| Application use case | Port call ordering, error branches, empty, cancellation. | Fake/mock ports, `StepVerifier`. |
| Database adapter | SQL, mapping, transactions, resource cleanup. | R2DBC test database, Testcontainers, `StepVerifier`. |
| HTTP/broker adapter | Serialization, timeouts, retries, acknowledgements. | Mock server or test broker, integration tests. |
| Scheduler boundary | Blocking does not run on non-blocking threads. | BlockHound, thread/scheduler tests. |
| Service lifecycle | Subscriptions are cancelled and resources released. | Lifecycle tests, `Disposable`, probe/fake resources. |

### Testing use cases with fake publishers

```java
@Test
void savesOrderAfterInventoryReservation() {
    List<String> calls = new ArrayList<>();

    InventoryService inventory = command -> {
        calls.add("reserve");
        return Mono.just(new Reservation("reservation-1"));
    };

    OrderRepository orders = order -> {
        calls.add("save");
        return Mono.just(order);
    };

    CreateOrderUseCase useCase = new CreateOrderUseCase(
        customerRepository,
        inventory,
        orders,
        pricing,
        clock
    );

    StepVerifier.create(useCase.execute(command))
        .expectNextMatches(order -> order.id() != null)
        .verifyComplete();

    assertEquals(List.of("reserve", "save"), calls);
}
```

This skeleton illustrates how to verify ordering; the remaining dependencies are supplied via corresponding fakes. There is no need to spin up a real database just to verify use case orchestration.

### Testing that errors do not trigger subsequent steps

```java
AtomicBoolean saved = new AtomicBoolean();

InventoryService failingInventory = command ->
    Mono.error(new InventoryUnavailableException(command.sku()));

OrderRepository trackingOrders = order ->
    Mono.fromRunnable(() -> saved.set(true)).thenReturn(order);

CreateOrderUseCase failingUseCase = new CreateOrderUseCase(
    customerRepository,
    failingInventory,
    trackingOrders,
    pricing,
    clock
);

StepVerifier.create(failingUseCase.execute(command))
    .expectError(InventoryUnavailableException.class)
    .verify();

assertFalse(saved.get());
```

This test verifies that an error from reservation halts the chain and never invokes the save step. For every error branch, verify which side effects happened and which compensations must run.

### Testing schedulers and cancellation

Pass schedulers into constructors or adapters when tests need control over them. Use `StepVerifier.withVirtualTime` for timers and backoffs; use BlockHound to detect blocking on non-blocking threads; use fake resources with a `closed` flag to verify cleanup on complete, error, and cancel.

Do not use `Thread.sleep()` to synchronize tests. Use `StepVerifier`, `TestPublisher`, `Sinks.One`, latches only at test boundaries when truly necessary, or virtual schedulers.

## 15. Signs of mixed responsibilities in design

- Controllers call JDBC, HTTP clients, and brokers directly and manage ordering themselves.
- Domain objects import `Mono`, `Flux`, `DatabaseClient`, or framework annotations even though they have no need to know about I/O.
- Repositories call `subscribe()` themselves instead of returning a publisher to the caller.
- One service simultaneously creates schedulers, opens connections, retries all errors, and records business metrics.
- `doOnNext` contains data writes or service calls that are not composed into the publisher.
- A connection or cursor is passed across multiple layers without a clear owner responsible for closing it.
- Transactions stay open during network API calls or long timers.
- Every step switches schedulers even when the source is already non-blocking.
- Use case tests require a real broker/database just to verify operator ordering.
- Cancelling a request leaves background subscriptions running because they were subscribed separately.

When you spot these signs, reassign owners for side effects and resources, move I/O into adapters, have the use case return a composed publisher, and attach lifecycles at the right boundaries.

## 16. Real-world scenario: designing an order placement use case

An order placement request needs to:

1. Find the customer and verify the customer is active.
2. Calculate the total using pure rules.
3. Reserve inventory via the inventory service.
4. Save the order and outbox event in a single R2DBC transaction.
5. Return the order to the controller.
6. Have a separate worker read the outbox and publish events to the broker.

Proposed architecture:

```text
HTTP request
    |
    v
CreateOrderUseCase
    |-- CustomerRepository.findById       (I/O port)
    |-- OrderPricing.calculate             (pure domain rule)
    |-- InventoryService.reserve           (remote side effect)
    |-- OrderPersistence.saveWithOutbox    (transaction boundary)
    |
    v
Mono<Order>

OutboxPublisher (separate lifecycle service)
    |-- read pending rows                  (database resource)
    |-- publish event                      (broker side effect)
    |-- mark published                     (database update)
    |-- retry / backoff / idempotency
```

The use case orchestrates dependent steps using `flatMap` and `then`. The R2DBC adapter manages transactions and connections. The inventory adapter owns timeouts, bounded retries, and idempotency keys. The outbox worker owns the long-lived subscription and disposes on service shutdown. Domain pricing can be tested independently.

If inventory reservation succeeds but the order persistence transaction fails, the use case must invoke release/compensation or a reconciliation process. If saving the order and outbox succeeds while the broker is down, the worker retries later; event consumers must be idempotent because publishing may repeat if the worker crashes between publishing and marking complete.

No single operator solves cross-system consistency problems. `flatMap` coordinates signals within a pipeline; transactions protect operations within a single resource scope; outbox/inbox and idempotency handle durable boundaries across systems.

## 17. Checklist for separating side effects, resources, and orchestration

- Keep business rules pure, independent of Reactor or drivers unless needed.
- Place I/O behind ports and adapters with clear contracts.
- Return `Mono`/`Flux` from services; let callers at application boundaries own subscriptions.
- Use `fromCallable`/`defer` to postpone side effects until subscription.
- Never call nested `subscribe()` inside `map`, `doOnNext`, or services.
- Choose `map`, `flatMap`, `concatMap`, `zip`, `when`, and `then` according to business relationships.
- Assign owners and cleanup for connections, cursors, response bodies, listeners, and schedulers.
- Use `using`/`usingWhen` when an adapter directly manages resources.
- Keep reactive transactions short and non-blocking; never assume a transaction covers external systems.
- Choose schedulers only at genuine blocking or CPU-bound boundaries.
- Pass metadata via Reactor Context when appropriate; do not rely on `ThreadLocal` across thread switches.
- Scope retries narrowly, classify errors, bound attempts, and protect side effects with idempotency.
- Use outbox/inbox or compensation for workflows spanning multiple systems.
- Test domain, use cases, adapters, schedulers, and lifecycles at their respective layers.
- Verify cancellation actually stops sources or releases resources where APIs support it.

When side effects stay in adapters, resources have clear owners and cleanup, and use cases simply orchestrate publishers according to business rules, reactive applications become much easier to read and test. This separation also clarifies where to place concurrency, schedulers, retries, transactions, and cancellation, helping pipelines maintain consistent behavior as load rises or a dependency fails.
