# Application Design

## Design APIs to Return Reactive Types Instead of Subscribing Internally

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. An important design decision is having APIs return reactive types that describe the work to be done, and delegating subscription rights to the component that owns the consumption lifecycle.

When a service method calls `subscribe()` internally and returns `void`, the caller loses visibility into the overall work. It cannot chain subsequent steps, handle errors within the same pipeline, set timeouts, control demand, or cancel the task when it is no longer needed. Conversely, if the service returns `Mono<T>` or `Flux<T>`, the caller can compose multiple operations into a single chain and choose the right point to start execution.

This design establishes a clear ownership rule: **the component producing the Publisher describes the work; the consuming component is responsible for subscribing and managing the lifecycle**. In a Spring WebFlux application, the framework is typically the consumer at the HTTP boundary. In a background job or standalone process, a scheduler or worker may own the subscription. The service in between acts as the composer of business logic and returns the `Publisher` to the caller.

### Learning Objectives

After this lesson, you will be able to:

- Choose `Mono<T>`, `Flux<T>`, or `Mono<Void>` as return types based on the result contract.
- Design repositories, services, and controllers that return a `Publisher` instead of calling `subscribe()` themselves.
- Compose asynchronous steps using `map`, `flatMap`, `zip`, and `then`.
- Keep errors, timeouts, retries, and cancellation inside the same pipeline.
- Understand why nested subscriptions strip away the caller's orchestration control.
- Use `defer`, `fromCallable`, and schedulers to defer or isolate blocking work.
- Identify valid boundaries for subscribing in an application.
- Preserve transaction context, Reactor Context, and resource lifecycles across a chain.
- Test reactive APIs using `StepVerifier`.

## 1. A Publisher is a contract describing work

Reactive Streams defines `Publisher<T>` as a source emitting elements of type `T` to a `Subscriber`. In Project Reactor, two commonly used types are:

- `Mono<T>`: emits at most one element, or completes empty, or emits an error.
- `Flux<T>`: emits zero to many elements, then completes or emits an error.

When a method returns a `Publisher`, it informs the caller of the data type and how to continue processing. The `Publisher` also carries the reactive lifecycle: subscription, demand, data signals, errors, completion, and cancellation.

Example repository:

~~~java
interface CustomerRepository {
    Mono<Customer> findById(String customerId);

    Flux<Customer> findActiveCustomers();

    Mono<Customer> save(Customer customer);
}
~~~

These methods do not subscribe on their own. The caller can compose them with business steps:

~~~java
Mono<CustomerView> view =
    customerRepository.findById(customerId)
        .map(customer ->
            new CustomerView(customer.id(), customer.name())
        );
~~~

The expression above creates a new `Publisher`. With typical cold sources, the query starts upon subscription. The caller can add timeouts, logging, recovery, or combine additional data before the framework consumes it.

### Choose the return type according to business meaning

| Return Type | Contract | Example |
|---|---|---|
| `Mono<Customer>` | At most one `Customer` | Find by ID |
| `Mono<Receipt>` | One business result | Payment confirmation |
| `Mono<Void>` | Only care about completion or error | Clear cache, save audit |
| `Flux<Order>` | A sequence of `Order`s | Find multiple orders |
| `Flux<ServerSentEvent<T>>` | Continuous event stream | SSE stream |
| `Publisher<T>` | Generic Reactive Streams contract | Reactor-neutral library API |

Prefer `Mono` and `Flux` in Reactor-based application code because they provide concrete operators and semantics. Use `Publisher<T>` when exposing a generic Reactive Streams contract or integrating with other libraries.

Do not use `void` for a service method performing asynchronous work if the caller needs to know when the work finishes or fails. Return `Mono<Void>` instead.

## 2. Why shouldn't a service subscribe on its own?

Consider a service that subscribes internally:

~~~java
// Avoid: service starts work itself and does not return a Publisher.
void sendReceipt(String orderId) {
    orderRepository.findById(orderId)
        .flatMap(order -> mailClient.sendReceipt(order))
        .subscribe();
}
~~~

This looks concise, but creates several problems:

1. The caller cannot tell when sending the receipt completes.
2. Errors are not propagated back to the caller's pipeline; a `subscribe` overload without an error consumer can leave errors unhandled.
3. The caller cannot apply timeouts or retries around the whole workflow.
4. The caller cannot cancel the task through a subscription it owns.
5. The service may continue running after the HTTP request has been cancelled.
6. Tests struggle to verify behavior with `StepVerifier` because the method does not return a `Publisher`.
7. The caller's transaction or Reactor Context does not automatically propagate to the new subscription.

Design returning a `Publisher`:

~~~java
Mono<Void> sendReceipt(String orderId) {
    return orderRepository.findById(orderId)
        .switchIfEmpty(Mono.error(new OrderNotFoundException(orderId)))
        .flatMap(mailClient::sendReceipt)
        .then();
}
~~~

The caller receives a `Mono<Void>` representing the entire unit of work. It can attach further steps, handle errors, and decide when to subscribe.

~~~java
Mono<Void> workflow =
    orderService.sendReceipt(orderId)
        .timeout(Duration.ofSeconds(3))
        .doOnError(error ->
            log.warn("Could not send receipt for order {}", orderId, error)
        );
~~~

No intermediate subscription is created. One final subscription orchestrates the entire chain.

### Nested subscriptions break composition

When a method calls `subscribe()` internally, it creates an independent subscription. The outer pipeline does not automatically wait for that subscription and does not own its errors or cancellation.

~~~java
// Avoid: child Publisher is detached from the outer pipeline.
Mono<OrderView> loadView(String id) {
    return orderRepository.findById(id)
        .doOnNext(order ->
            auditService.recordViewed(order).subscribe()
        )
        .map(this::toView);
}
~~~

If recording the audit is part of the workflow, compose the child `Publisher` using `flatMap` or `then`:

~~~java
Mono<OrderView> loadView(String id) {
    return orderRepository.findById(id)
        .flatMap(order ->
            auditService.recordViewed(order)
                .thenReturn(toView(order))
        );
}
~~~

Now the result is emitted only after the audit completes. If the audit errors, the error propagates down the same pipeline; if the caller cancels, cancellation can propagate to the audit operation.

If the audit must execute independently even if the caller leaves, persist a durable job or outbox event and let a worker own that work. A `subscribe()` call is no substitute for a durable work queue with lifecycle management and recovery.

## 3. Let WebFlux controllers return a Publisher to the framework

In Spring WebFlux, controllers can directly return `Mono` or `Flux`. The framework subscribes to the `Publisher` and translates signals into an HTTP response.

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    Mono<OrderView> find(@PathVariable String id) {
        return orderService.findView(id);
    }

    @GetMapping(produces = MediaType.APPLICATION_NDJSON_VALUE)
    Flux<OrderView> findAll() {
        return orderService.findAllViews();
    }
}
~~~

The controller does not need to call `subscribe()`. It returns the reactive contract so WebFlux can manage subscription, demand, response writing, and cancellation.

If the client disconnects or cancels the request, the framework can cancel the response subscription. Cancellation propagates through the pipeline and into child `Publisher`s according to each adapter's capabilities. A reactive query can be cancelled or stop consuming; a blocking library may not stop the underlying operation immediately.

### Do not block for results in controllers

~~~java
// Avoid in WebFlux.
@GetMapping("/{id}")
OrderView find(@PathVariable String id) {
    return orderService.findView(id).block();
}
~~~

`block()` blocks the current thread waiting for the result. In WebFlux, that thread may be an event loop thread serving many connections. Blocking an event loop degrades responsiveness across many other requests.

Return a `Publisher` so the framework can continue processing asynchronously:

~~~java
@GetMapping("/{id}")
Mono<OrderView> find(@PathVariable String id) {
    return orderService.findView(id);
}
~~~

## 4. Compose dependent steps with flatMap

If the next step needs the value from the previous step and returns a `Publisher`, use `flatMap`.

~~~java
Mono<OrderDetail> findDetail(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            customerRepository.findById(order.customerId())
                .map(customer ->
                    new OrderDetail(order, customer)
                )
        );
}
~~~

`findById` returns `Mono<Order>`. Once the order arrives, `flatMap` invokes the customer-lookup `Publisher` and combines the result. Using `map` instead of `flatMap` would produce `Mono<Mono<OrderDetail>>`, a nested `Publisher`.

For multiple records, `flatMap` can run child `Publisher`s concurrently:

~~~java
Flux<OrderView> views =
    orderRepository.findRecent()
        .flatMap(
            order -> customerRepository.findById(order.customerId())
                .map(customer -> new OrderView(order, customer)),
            12
        );
~~~

The parameter `12` caps how many inner `Publisher`s are active concurrently. Results may be emitted in the order inner publishers complete rather than the source order. If order preservation is required, consider `flatMapSequential`; if sequential processing is required, use `concatMap`.

Do not raise concurrency arbitrarily. Callers should tune concurrency according to connection pool limits, dependent service quotas, and processing capacity.

## 5. Combine independent sources with zip

If two or more sources are independent and all results are needed, use `Mono.zip`:

~~~java
Mono<OrderDashboard> dashboard =
    Mono.zip(
        orderRepository.findById(orderId),
        paymentRepository.findLatestForOrder(orderId),
        inventoryRepository.findReservation(orderId)
    )
    .map(tuple ->
        new OrderDashboard(
            tuple.getT1(),
            tuple.getT2(),
            tuple.getT3()
        )
    );
~~~

The sources can be subscribed to and progress independently. `zip` emits a tuple when every source supplies a value. If one source completes empty, the zipped result may complete empty; if one source errors, the error propagates downstream and the remaining sources managed by the operator may be cancelled.

If one piece of data is optional, provide a default value before zipping:

~~~java
Mono<Promotion> promotion =
    promotionRepository.findForOrder(orderId)
        .defaultIfEmpty(Promotion.none());
~~~

Use `zip` when values are needed together. If you only need to wait for an operation to finish without needing its value, use `then`.

## 6. Represent valueless operations with Mono<Void>

Many service operations have no data value to return: deleting a record, sending a notification, writing an audit log, or acknowledging a command. `Mono<Void>` indicates that the caller only needs to know whether the operation succeeded or failed.

~~~java
interface NotificationService {
    Mono<Void> sendOrderCreated(String orderId);
}

interface OrderRepository {
    Mono<Void> deleteById(String orderId);
}
~~~

Compose two sequential operations:

~~~java
Mono<Void> cancelOrder(String orderId) {
    return orderRepository.markCancelled(orderId)
        .then(notificationService.sendOrderCreated(orderId));
}
~~~

`then` waits for the preceding `Publisher` to complete, discards its value, and then subscribes to the next `Publisher`. If the first step errors, the second step is not executed.

If a fixed result needs to be returned after an operation finishes, use `thenReturn`:

~~~java
Mono<CommandResult> deleteOrder(String orderId) {
    return orderRepository.deleteById(orderId)
        .thenReturn(new CommandResult(orderId, "DELETED"));
}
~~~

Do not turn `Mono<Void>` into `Mono<Boolean>` just to emit a dummy element if the caller does not need that value. The return type should reflect the contract accurately.

## 7. Keep errors inside the same pipeline

An API returning a `Publisher` lets the caller choose error policies at the layer with sufficient context.

A service can translate infrastructure errors into domain errors:

~~~java
Mono<Order> findRequired(String orderId) {
    return orderRepository.findById(orderId)
        .switchIfEmpty(Mono.error(
            new OrderNotFoundException(orderId)
        ))
        .onErrorMap(
            DataAccessException.class,
            OrderStoreUnavailableException::new
        );
}
~~~

The caller can add a fallback if business rules permit:

~~~java
Mono<OrderView> view =
    orderService.findRequired(orderId)
        .flatMap(order -> viewAssembler.assemble(order))
        .onErrorResume(
            OrderStoreUnavailableException.class,
            error -> cachedViews.find(orderId)
        );
~~~

If the service subscribes internally, the caller cannot compose recovery into the same workflow. Returning a `Publisher` preserves the error channel so each layer can handle errors according to its policy.

Do not catch all errors and return `Mono.empty()` in a service just to avoid reporting errors. That can confuse callers between "no data exists" and "data could not be accessed". Use explicit result types or domain exceptions.

## 8. Create Publishers lazily when needed

Returning a reactive type does not mean every expression inside it is automatically lazy. For example:

~~~java
Mono<Customer> wrong =
    Mono.just(legacyDao.loadCustomer(customerId));
~~~

Java evaluates `legacyDao.loadCustomer(customerId)` before calling `Mono.just`. If the DAO is blocking, the call already blocked the thread at pipeline assembly time.

Use `fromCallable` to defer the call:

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> legacyDao.loadCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

`fromCallable` invokes the callable upon subscription; `subscribeOn` moves the source work onto a scheduler suitable for blocking I/O. If using a non-blocking reactive API, do not offload it to bounded elastic just because it communicates over a network or database.

Use `defer` when you need to create a fresh `Publisher` per subscription:

~~~java
Mono<Config> config =
    Mono.defer(() -> configService.loadCurrent());
~~~

This is useful when `Publisher` creation depends on state at subscription time or each `Subscriber` needs its own source.

## 9. Validation and synchronous errors

A Java method can validate arguments immediately when called. However, if you want all errors of the operation represented within the `Publisher`, defer validation and return `Mono.error`:

~~~java
Mono<Order> submit(OrderCommand command) {
    return Mono.defer(() -> {
        if (command.quantity() <= 0) {
            return Mono.error(
                new InvalidOrderCommandException("quantity must be positive")
            );
        }

        return orderRepository.create(command);
    });
}
~~~

Validation happens at subscription time, and the exception is emitted as a `Publisher` error signal. This makes it easy for callers to test and compose errors alongside other steps.

There are cases where assembly-time validation makes sense, such as null arguments violating a programming contract that should fail fast at method call time. Choose a consistent policy and document it in the API. The key point is never to catch an exception and call `subscribe()` internally to "handle" it.

## 10. Cancellation and request lifecycles

When a service returns a `Publisher`, the final caller can cancel the subscription. In WebFlux, the framework binds the subscription to the HTTP response lifecycle. If the client disconnects, cancellation can propagate from the response writer to child `Publisher`s.

~~~java
Mono<OrderView> response =
    orderRepository.findById(orderId)
        .flatMap(order ->
            inventoryClient.find(order.id())
                .map(stock -> new OrderView(order, stock))
        )
        .doOnCancel(() ->
            log.debug("Order view subscription cancelled")
        );
~~~

If the controller returns `response` to WebFlux, the framework owns the subscription. If the client cancels, `doOnCancel` can observe the event and Reactor requests upstream to stop.

Cancellation is a request to stop work, not a rollback. An HTTP request already sent to another service may have already been processed. A database statement already committed will not automatically undo just because the caller cancelled. For operations with side effects, idempotency keys, workflow states, and reconciliation are needed.

### Tasks that must continue after the client leaves

If business requirements dictate that work continue even if the HTTP client disconnects, do not attach that work to the response subscription. Save a job or outbox event inside a transaction and hand it off to a background worker:

~~~java
Mono<JobAccepted> requestExport(ExportCommand command) {
    return exportJobRepository.create(command)
        .flatMap(job ->
            outboxRepository.append(ExportRequested.from(job))
                .thenReturn(new JobAccepted(job.id()))
        );
}
~~~

The background worker subscribes or consumes messages at its own ownership boundary. The client only receives the job ID and can query status later. The work is managed via persistence, retries, and its own lifecycle.

## 11. Transactions and Reactor Context

In reactive transactions, the transaction context is typically bound to the subscription and passed via Reactor Context. If a service calls `subscribe()` itself, it creates a new subscription detached from the caller's context. Consequently, repository statements may no longer participate in the transaction opened by the caller.

Example keeping operations within the same pipeline:

~~~java
Mono<Void> updateOrder(Order order) {
    return transactionalOperator.transactional(
        orderRepository.save(order)
            .then(auditRepository.recordOrderUpdated(order.id()))
    );
}
~~~

Both operations are composed inside the `Publisher` managed by `TransactionalOperator`. This guarantees transactionality only if the repositories participate in the same transaction manager and transactional resource as configured.

Reactor Context can also carry correlation IDs, security contexts, or metadata along the subscription. Nested subscriptions do not automatically inherit the outer chain's context. Returning a `Publisher` and composing with operators ensures the context flows along the same execution path.

Do not rely on `ThreadLocal` as the sole mechanism for passing data across schedulers in reactive applications. Use Reactor Context or framework-supported context propagation integrations.

## 12. When is direct subscription appropriate?

The rule "services do not subscribe themselves" does not mean an application never calls `subscribe()`. Every `Publisher` needs a `Subscriber` to execute. The issue is choosing the right place to own the lifecycle.

Valid boundaries typically include:

- A web framework like Spring WebFlux consuming the `Publisher` returned by a controller.
- A message listener adapter consuming a `Publisher` per message and managing ack/nack.
- A background worker managing persistent jobs with retries.
- An application scheduler triggering periodic tasks.
- The entry point of a command-line application or batch job.

Example of a background task owned by a worker component:

~~~java
@Component
class DailyReportWorker {
    private final ReportService reportService;

    DailyReportWorker(ReportService reportService) {
        this.reportService = reportService;
    }

    Disposable startJob(String reportDate) {
        return reportService.generate(reportDate)
            .doOnError(error ->
                log.error("Daily report generation failed", error)
            )
            .subscribe();
    }
}
~~~

This example is only appropriate when the worker genuinely owns the job lifecycle and has policies to hold the handle, observe errors, cancel on shutdown, and ensure the work can recover. In production applications, critical tasks should usually be durably recorded before a worker processes them; do not rely on an in-memory subscription as a reliable queue.

If using a `subscribe()` overload without an error consumer, ensure errors are explicitly handled elsewhere. Better yet, use an overload with an error callback or a centralized worker management mechanism. Never call `subscribe()` from a service simply to "make it run".

### Managing Disposables

`subscribe` overloads return a `Disposable`. The owning component can retain the handle to cancel the work:

~~~java
Disposable task = reportService.generate(reportDate)
    .subscribe(
        report -> log.info("Generated report {}", report.id()),
        error -> log.error("Report failed", error)
    );

// When the worker lifecycle ends:
task.dispose();
~~~

Only dispose when business policy allows cancellation. If a job must survive restarts or finish after a request ends, use a durable job queue instead of holding a `Disposable` in memory.

## 13. Do not turn side effects into hidden work

Operators like `doOnNext`, `doOnSuccess`, `doOnError`, and `doFinally` are meant for observation: logging, metrics, or recording lifecycle events. They are not meant for spawning a child `Publisher` without composing it into the chain.

Avoid:

~~~java
Mono<Order> order =
    orderRepository.findById(orderId)
        .doOnNext(value ->
            notificationService.send(value).subscribe()
        );
~~~

If the notification is part of the workflow, use:

~~~java
Mono<Order> order =
    orderRepository.findById(orderId)
        .flatMap(value ->
            notificationService.send(value)
                .thenReturn(value)
        );
~~~

If the notification is an independent event to be published after the order commits, write an outbox record in the same transaction and let a publisher worker emit the message. That clarifies when the event is accepted and enables retries on failure.

## 14. Reactive APIs let callers control backpressure

With `Flux`, the final `Subscriber` can control demand. If a service subscribes and consumes the source immediately on its own, the caller loses the chance to decide the consumption rate.

Example API returning a `Flux`:

~~~java
Flux<OrderEvent> streamOrderEvents(String orderId) {
    return eventRepository.findEvents(orderId)
        .filter(OrderEvent::isVisible);
}
~~~

The caller can limit the number of elements:

~~~java
Flux<OrderEvent> firstEvents =
    orderService.streamOrderEvents(orderId)
        .take(100);
~~~

Or process each element with bounded concurrency:

~~~java
Flux<ProcessedEvent> processed =
    orderService.streamOrderEvents(orderId)
        .flatMap(this::processEvent, 8);
~~~

When the caller cancels, cancellation can propagate back to the service and source. When the caller limits demand, operators can adjust upstream requests according to their prefetch and buffering policies.

If a service subscribes internally, it chooses its own consumption strategy and may request unboundedly, preventing the calling layer from applying backpressure according to its needs.

## 15. Testing APIs that return a Publisher

Because services return a `Publisher`, tests can verify signals without calling `block()` or creating hidden subscriptions.

~~~java
@Test
void findViewReturnsMappedCustomer() {
    Customer customer = new Customer("c-7", "Linh");

    when(customerRepository.findById("c-7"))
        .thenReturn(Mono.just(customer));

    StepVerifier.create(customerService.findView("c-7"))
        .expectNext(new CustomerView("c-7", "Linh"))
        .verifyComplete();

    verify(customerRepository).findById("c-7");
}
~~~

Testing errors:

~~~java
@Test
void missingCustomerIsReturnedAsReactiveError() {
    when(customerRepository.findById("missing"))
        .thenReturn(Mono.empty());

    StepVerifier.create(customerService.findRequired("missing"))
        .expectError(CustomerNotFoundException.class)
        .verify();
}
~~~

Testing laziness:

~~~java
@Test
void sourceIsInvokedOnlyAfterSubscription() {
    AtomicInteger calls = new AtomicInteger();

    Mono<Integer> result =
        Mono.fromCallable(calls::incrementAndGet);

    assertThat(calls.get()).isZero();

    StepVerifier.create(result)
        .expectNext(1)
        .verifyComplete();

    assertThat(calls.get()).isEqualTo(1);
}
~~~

Testing cancellation:

~~~java
@Test
void cancellationIsPropagatedToSource() {
    AtomicBoolean cancelled = new AtomicBoolean();

    StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .doOnCancel(() -> cancelled.set(true))
    )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify();

    assertThat(cancelled).isTrue();
}
~~~

These tests verify that the API returns a `Publisher`, emits data/errors per contract, and allows callers to control the subscription. For transaction or Reactor Context tests, test with the corresponding transaction/context configuration; testing output values alone is not enough to prove a subscription was not detached.

## 16. Common misconceptions

- **Returning a Mono means the work runs automatically:** a `Publisher` describes work; subscription triggers the source according to its semantics.
- **Services must subscribe to ensure work runs:** the caller or framework owns the subscription at the consumption boundary.
- **Calling `subscribe` inside `doOnNext` still belongs to the outer pipeline:** it creates an independent subscription that does not share errors, demand, or cancellation.
- **`block` is how to get results to connect layers:** `block` blocks threads; compose `Publisher`s using operators.
- **`Mono.just(methodCall())` defers `methodCall`:** Java evaluates arguments before calling `just`; use `fromCallable` or `defer`.
- **`Mono<Void>` has no value so it isn't useful:** it represents completion or error of an asynchronous operation.
- **`doOnError` replaces `onErrorResume`:** `doOnError` only observes; `onErrorResume` switches to a fallback `Publisher` on error.
- **`flatMap` and `map` are the same:** `flatMap` flattens child `Publisher`s; `map` transforms a value synchronously.
- **Cancellation rolls back all sent operations:** cancellation requests stopping; committed side effects require idempotency and reconciliation.
- **A worker calling `subscribe` is enough for durable jobs:** an in-memory subscription does not replace a job store, outbox, or message broker.
- **Transaction context propagates automatically across nested `subscribe`:** a new subscription detaches from the caller's context; keep operations in the same pipeline.
- **All `Flux` sources are cold:** hot/shared `Publisher`s can emit independently of individual `Subscriber`s; APIs must document connection and replay semantics when important.

## 17. Practice Exercise

An order creation endpoint needs to perform these steps: check the customer, save the order, reserve inventory, and emit an `OrderCreated` event. If the client disconnects, the system must still ensure the accepted workflow can complete or recover.

Design the API:

1. Which reactive types should the repository and service return?
2. Should the WebFlux controller return a `Publisher` or subscribe itself?
3. Which operator can combine customer validation and pricing policy lookup if they are independent?
4. Which transaction should wrap saving the order and the outbox?
5. Is reserving inventory a synchronous step in the transaction or an asynchronous workflow? Explain the boundary.
6. If the client disconnects after the command has committed, which tasks must continue and who owns the subscription?
7. How can messages be retried without creating duplicate orders or reservations?
8. Write `StepVerifier` tests for success, validation error, empty repository, and cancellation.

**Hint:** the service returns `Mono<OrderAccepted>` or `Mono<Void>` per the contract; the controller returns the `Publisher` so WebFlux manages the subscription. Write the order and outbox in the same transaction if using the same database. An outbox worker owns the subscription/consumer for workflows continuing after the request, using event IDs, idempotency, and durable state. Use `zip` for independent data, `flatMap` for dependent steps, and `then` when only waiting for completion.

## Conclusion

Reactive APIs should return `Mono` or `Flux` so callers can compose work, handle errors, set timeouts, control demand, and cancel subscriptions. Services describe workflows with `Publisher`s; WebFlux controllers or workers at consumption boundaries own the subscriptions. Avoid subscribing or blocking between layers because doing so detaches errors, cancellation, Reactor Context, and transactions from the caller's pipeline. For tasks that must continue after an HTTP request ends, persist a durable job or outbox record and hand it off to a worker with its own lifecycle. Clear ownership design makes Java reactive components composable, testable, and predictable in production.
