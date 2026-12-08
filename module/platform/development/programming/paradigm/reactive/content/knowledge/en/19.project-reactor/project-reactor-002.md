# Project Reactor

## Creating, Composing, and Returning Reactor Chains in Java Code

In the **REACTIVE_PROGRAMMING** module, we learn how to structure applications around asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. Project Reactor provides Publisher types and operators to describe a processing workflow directly in Java code. The core skill is creating the right source, composing synchronous and asynchronous steps into a chain, and returning that chain to the component responsible for consuming the data.

A Reactor chain is not a set of instructions that have already executed when we call a method. Most pipelines merely describe the steps to perform. When a Subscriber subscribes, the source begins emitting signals according to the Reactive Streams contract. Therefore, designing a service method to return `Mono<T>` or `Flux<T>` lets callers compose additional processing, error management, and cancellation within the same flow.

### Learning Objectives

After this lesson, you can:

- Choose `Mono` or `Flux` based on the element count of the result.
- Create sources using factory methods suited for available data, deferred computations, or asynchronous sources.
- Compose transformation steps using `map`, `filter`, `flatMap`, and `concatMap`.
- Combine independent sources using `zip`, `merge`, or `concat`.
- Express sequential dependencies between steps using `then` and `thenReturn`.
- Write Java methods that return a Publisher so calling layers can continue composing.
- Identify appropriate subscription boundaries and avoid nested subscriptions.
- Test the signals of a Reactor chain using `StepVerifier`.

## 1. A Reactor Chain Is a Publisher Composed from Multiple Steps

Project Reactor has two commonly used Publisher types:

- `Mono<T>` emits at most one element and then completes, completes empty, or emits an error.
- `Flux<T>` emits from zero to many elements, and then completes or emits an error.

Choose the type according to the result contract, not whether the operation is asynchronous. A database query returning one record is usually `Mono<Customer>`; a query returning multiple records is usually `Flux<Order>`. An HTTP call can still return `Mono` if the response has only a single value.

Example of a simple chain:

~~~java
Mono<String> greeting =
    Mono.just("reactor")
        .map(String::toUpperCase)
        .map(value -> "Hello, " + value);
~~~

Each operator creates a new Publisher. `map` transforms the value synchronously; it does not subscribe to the source itself. When a Subscriber is present, the value `"reactor"` passes through the two transformations and the final result is `"Hello, REACTOR"`.

A multi-element chain:

~~~java
Flux<Integer> evenNumbers =
    Flux.range(1, 10)
        .filter(number -> number % 2 == 0)
        .map(number -> number * 10);
~~~

The source emits numbers from 1 to 10. `filter` retains only even numbers, and `map` multiplies each number by 10. The result is a Flux emitting 20, 40, 60, 80, and 100.

~~~mermaid
flowchart LR
    A[Source] --> B[filter]
    B --> C[map]
    C --> D[Result Publisher]
    E[Subscriber] -. subscribe / request .-> D
~~~

Operators return a Publisher so we can chain them into a single expression. Chaining expresses relationships between steps and keeps data signals, errors, completion, demand, and cancellation within one unified flow.

## 2. Creating Sources with Factory Methods

Reactor provides multiple ways to create sources. Each factory expresses a different timing and mechanism for producing data.

### Available Values: just and justOrEmpty

Use `Mono.just(value)` when the value already exists:

~~~java
Customer customer = new Customer("c-101", "An");

Mono<Customer> source = Mono.just(customer);
~~~

The argument to `Mono.just` is evaluated by Java immediately when the method is called. If you write `Mono.just(loadCustomer())`, the `loadCustomer()` call happens during pipeline assembly. In addition, `Mono.just` does not accept `null`.

If the value may be null and you want to represent null as an empty Mono, use `Mono.justOrEmpty`:

~~~java
Mono<Customer> source = Mono.justOrEmpty(customerOrNull);
~~~

Do not use null as an element of `Mono` or `Flux`. Reactive Streams forbids emitting null.

### Computations to Defer: fromCallable and fromSupplier

Use `fromCallable` when you want to invoke a synchronous computation when the Publisher is subscribed to:

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> legacyDao.loadCustomer(customerId));
~~~

The Callable is only invoked when a subscription exists. If it returns null, Reactor represents the result as an empty Mono; if it throws an exception, the exception becomes an `onError` signal.

`fromSupplier` fits a synchronous computation returning a value:

~~~java
Mono<Instant> now =
    Mono.fromSupplier(Instant::now);
~~~

Each subscription to this cold source can invoke the supplier and receive the value generated at that time.

Deferring does not automatically turn a blocking call into a non-blocking one. If `legacyDao.loadCustomer` uses synchronous JDBC, combine it with `subscribeOn(Schedulers.boundedElastic())` to isolate the blocking thread.

### Creating a New Source per Subscription: defer

Use `defer` when you need to create a Publisher inside each subscription:

~~~java
Mono<Customer> customer =
    Mono.defer(() -> customerRepository.findById(customerId));
~~~

The supplier of `defer` is invoked when a subscription occurs. This is useful when choosing or creating the Publisher depends on state at subscription time, or when each Subscriber needs a fresh source.

Comparison:

| Factory | What Is Provided? | Evaluation Timing |
|---|---|---|
| `Mono.just(value)` | Already available value | Argument evaluated during assembly |
| `Mono.justOrEmpty(value)` | Nullable value | Argument evaluated during assembly |
| `Mono.fromCallable(callable)` | Computation that may throw | When the source executes upon subscription |
| `Mono.fromSupplier(supplier)` | Computation returning a value | When the source executes upon subscription |
| `Mono.defer(supplier)` | Another Publisher | Supplier creates the Publisher upon subscribe |

### Multi-Element Sources

Use `Flux.fromIterable` to emit elements of a collection:

~~~java
Flux<Order> orders =
    Flux.fromIterable(orderList);
~~~

Use `Flux.range` to generate a sequence of integers:

~~~java
Flux<Integer> pages =
    Flux.range(0, 4);
~~~

Use `Flux.empty()` when the source has no elements but completes normally; use `Flux.error(error)` when the source fails:

~~~java
Mono<Customer> missing =
    Mono.empty();

Mono<Customer> failed =
    Mono.error(new IllegalStateException("Customer lookup failed"));
~~~

These factories clearly represent three distinct outcomes: having a value, having no value, and an error. Do not use a null value or an empty string to stand in for all three states.

## 3. Transforming Elements with map and filter

`map` takes a value and returns a new value. Use it for synchronous, short transformations that do not need an inner Publisher:

~~~java
Mono<CustomerView> view =
    customerRepository.findById(customerId)
        .map(customer ->
            new CustomerView(customer.id(), customer.name())
        );
~~~

If the mapping function throws an exception, Reactor converts that exception into an error signal in the chain. There is no need to wrap exceptions in `try/catch` and then call `subscribe`.

`filter` retains elements that satisfy a predicate:

~~~java
Flux<Order> payableOrders =
    orderRepository.findAll()
        .filter(Order::isPaymentPending);
~~~

With `Mono`, if the value does not pass the predicate, the result becomes an empty Mono. You can add `switchIfEmpty` if the business logic needs to handle the absent case:

~~~java
Mono<Order> order =
    orderRepository.findById(orderId)
        .filter(Order::isPaymentPending)
        .switchIfEmpty(Mono.error(
            new OrderNotPayableException(orderId)
        ));
~~~

`switchIfEmpty` only runs the fallback Publisher when the source completes without emitting an element. It does not handle errors; errors must be handled with the corresponding error operators.

## 4. Composing Inner Publishers with flatMap

When an element needs to trigger an asynchronous operation returning a Publisher, use `flatMap`. This is the standard operator for composing I/O steps in Reactor.

~~~java
Mono<OrderView> orderView =
    orderRepository.findById(orderId)
        .flatMap(order ->
            customerRepository.findById(order.customerId())
                .map(customer -> new OrderView(order, customer))
        );
~~~

`customerRepository.findById` returns `Mono<Customer>`. `flatMap` subscribes to the inner Publisher and flattens its result into the outer chain. If you used `map` instead, the return type would be `Mono<Mono<OrderView>>`, i.e., nested Publishers.

With multiple elements, `flatMap` can process multiple inner Publishers concurrently:

~~~java
Flux<OrderView> views =
    orderRepository.findRecent()
        .flatMap(order ->
            customerRepository.findById(order.customerId())
                .map(customer -> new OrderView(order, customer)),
            16
        );
~~~

The parameter `16` bounds the number of concurrently active inner Publishers. Results may be emitted in the completion order of the inner Publishers, not necessarily the source order.

If output order must follow the source order while still running inner Publishers concurrently, use `flatMapSequential`. If the operations themselves must be executed one after another, use `concatMap`:

~~~java
Flux<OrderResult> sequential =
    orderRepository.findPending()
        .concatMap(order -> orderService.process(order));
~~~

| Operator | Inner Publisher Handling | Output Order |
|---|---|---|
| `flatMap` | Can run concurrently | May interleave by completion time |
| `flatMapSequential` | Runs concurrently | Preserves source order |
| `concatMap` | Subscribes one by one, waits for inner completion | Preserves source order |

Choose based on business requirements and the capacity of downstream services. Increasing concurrency does not always increase throughput; it can exhaust connection pools or create too many in-flight requests.

## 5. Expressing Sequential Dependency with then

Sometimes the next step only needs to start after the previous step completes, without needing the previous step's value. Use `then` to express that relationship:

~~~java
Mono<Receipt> receipt =
    inventoryService.reserve(order)
        .then(paymentService.authorize(order));
~~~

If `reserve` returns `Mono<Reservation>`, `then` discards the Reservation value and waits for that Publisher to complete before subscribing to the payment Publisher. The result of the chain is `Mono<Receipt>`.

If you need to keep the previous step's value, use `flatMap`:

~~~java
Mono<OrderReceipt> receipt =
    inventoryService.reserve(order)
        .flatMap(reservation ->
            paymentService.authorize(order)
                .map(payment ->
                    new OrderReceipt(order.id(), reservation.id(), payment.id())
                )
        );
~~~

`thenReturn(value)` waits for the source to complete and then emits a fixed value:

~~~java
Mono<Order> reservedOrder =
    inventoryService.reserve(order)
        .thenReturn(order);
~~~

These operators clearly express whether the previous step's result is used or only its completion is awaited. Do not use `doOnNext` to invoke an inner Publisher and discard it; compose the inner Publisher into the chain.

## 6. Combining Independent Sources

If two sources are independent and both results are needed, use `Mono.zip`:

~~~java
Mono<CustomerDashboard> dashboard =
    Mono.zip(
        customerRepository.findById(customerId),
        orderRepository.findRecentByCustomer(customerId).collectList()
    )
    .map(tuple ->
        new CustomerDashboard(tuple.getT1(), tuple.getT2())
    );
~~~

Both sources can be subscribed to and progress independently. Once both emit values, `zip` combines them into a tuple. If either source completes empty, `zip` can complete empty without invoking the mapper; if a default value is needed for an optional source, use `defaultIfEmpty` or `switchIfEmpty` before zipping.

When you only need to wait for multiple tasks to complete without needing values, use `Mono.when`:

~~~java
Mono<Void> sideEffects =
    Mono.when(
        auditRepository.record(order),
        notificationService.publishOrderCreated(order)
    );
~~~

`Mono.when` completes when all input Publishers complete. If one Publisher emits an error, the result also errors and remaining Publishers managed by the operator may be canceled according to operator behavior. If business logic requires collecting multiple errors instead of stopping immediately, consider the appropriate delay-error variant.

For multiple Flux streams, distinguish `merge` and `concat`:

~~~java
Flux<Event> merged =
    Flux.merge(primaryEvents, secondaryEvents);

Flux<Event> concatenated =
    Flux.concat(firstBatch, secondBatch);
~~~

`merge` allows sources to interleave signals as they arrive. `concat` subscribes to the next source only after the previous source completes, thereby preserving per-source order. Choose `merge` when streams are independent and can interleave; choose `concat` when you need to consume the preceding source completely before moving to the next.

## 7. Composing Pipelines in Java Methods

A service should describe a workflow and return a Publisher. The following example composes looking up an order, reserving inventory, and authorizing payment:

~~~java
@Service
class OrderService {
    private final OrderRepository orders;
    private final InventoryService inventory;
    private final PaymentService payments;

    OrderService(
        OrderRepository orders,
        InventoryService inventory,
        PaymentService payments
    ) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
    }

    Mono<OrderReceipt> process(String orderId) {
        return orders.findById(orderId)
            .switchIfEmpty(Mono.error(
                new OrderNotFoundException(orderId)
            ))
            .flatMap(order ->
                inventory.reserve(order)
                    .flatMap(reservation ->
                        payments.authorize(order, reservation)
                            .map(payment ->
                                new OrderReceipt(
                                    order.id(),
                                    reservation.id(),
                                    payment.id()
                                )
                            )
                    )
            )
            .doOnError(error ->
                log.warn("Order processing failed: {}", orderId, error)
            );
    }
}
~~~

The `process` method does not subscribe on its own. It returns `Mono<OrderReceipt>` describing the entire workflow. Callers can compose additional timeout, tracing, recovery, or result transformations. Errors from the repository, inventory, or payment travel along the same error channel unless handled at a specific step.

If input validation is needed before calling dependent services, you can place `filter`, `flatMap`, or a validation function returning a Mono directly in the chain. The goal is for business-related steps to be represented as a single resulting Publisher.

### Returning a Publisher from a Controller

In a Spring WebFlux application, a controller can return a Publisher directly:

~~~java
@RestController
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/orders/{id}/process")
    Mono<OrderReceipt> process(@PathVariable String id) {
        return orders.process(id);
    }
}
~~~

The framework manages the subscription and response lifecycle. The controller does not need to call `subscribe()` and manually assign the result to another variable. When the client cancels the request, the framework can cancel the corresponding subscription and cancellation propagates through the pipeline according to the participating components' contracts.

This organization keeps the web layer focused on HTTP, the service layer focused on business workflows, and repositories/clients responsible for communicating with data sources.

## 8. Returning a Flux from Multi-Element Methods

A method can return `Flux<T>` when the result is a sequence of elements:

~~~java
@Service
class CatalogService {
    private final ProductRepository products;

    CatalogService(ProductRepository products) {
        this.products = products;
    }

    Flux<ProductView> search(String keyword) {
        return products.search(keyword)
            .filter(Product::isVisible)
            .map(product ->
                new ProductView(product.id(), product.name(), product.price())
            );
    }
}
~~~

Callers can continue composing the pipeline:

~~~java
Flux<ProductView> discounted =
    catalogService.search("keyboard")
        .filter(view -> view.price().compareTo(limit) < 0)
        .take(20);
~~~

`take(20)` limits the number of elements emitted downstream. Once enough elements are received, cancellation can propagate upstream so the source stops any stoppable work.

If each product needs to be processed with an inner Publisher:

~~~java
Flux<ProductAvailability> availability =
    catalogService.search("keyboard")
        .flatMap(view ->
            inventoryService.findAvailability(view.id())
                .map(stock -> new ProductAvailability(view, stock)),
            8
        );
~~~

Concurrency is bounded to 8 in this example. If product order from search results must be preserved, use `flatMapSequential` or `concatMap` as needed.

## 9. Placing Error Handling in the Right Position

An error is a terminal signal of the chain unless recovered from. Use `onErrorMap` to normalize exceptions, `onErrorResume` to switch to a fallback Publisher, and `doOnError` to observe:

~~~java
Mono<Product> product =
    productRepository.findById(productId)
        .switchIfEmpty(Mono.error(new ProductNotFoundException(productId)))
        .doOnError(error -> metrics.recordLookupFailure())
        .onErrorMap(
            DataAccessException.class,
            error -> new CatalogUnavailableException(error)
        )
        .onErrorResume(
            CatalogUnavailableException.class,
            error -> productCache.findById(productId)
        );
~~~

Operator placement determines which error is observed and recovered. In the example above, `doOnError` sees the error before `DataAccessException` is mapped. If you want to observe the normalized error type, place the callback after `onErrorMap`.

With Flux, one error can terminate the entire stream. If each element is independent and one element's failure should not stop the remaining elements, place recovery inside the mapper:

~~~java
Flux<ImportResult> results =
    records.flatMap(record ->
        importService.importOne(record)
            .map(ImportResult::success)
            .onErrorResume(error ->
                Mono.just(ImportResult.failure(record.id(), error))
            ),
        12
    );
~~~

In real applications, `ImportResult.failure` should contain only an error code and safe details, not return a full stack trace to the caller. If sequential processing is needed, the same recovery pattern can be used inside `concatMap`.

Do not catch every error and return a default value if doing so hides data errors or business rule violations. Choose recovery based on semantics and genuine recoverability.

## 10. Observing a Pipeline Without Splitting the Flow

The `doOn...` operators are suitable for observational side effects such as logging, metrics, and tracing:

~~~java
Mono<OrderReceipt> result =
    orderService.process(orderId)
        .doOnSubscribe(subscription -> metrics.recordStarted())
        .doOnSuccess(receipt -> metrics.recordSucceeded())
        .doOnError(error -> metrics.recordFailed())
        .doFinally(signal -> metrics.recordTerminated(signal));
~~~

These callbacks observe the lifecycle and signals; they do not replace the Publisher's result. For `Mono`, `doOnSuccess` is also invoked when the Mono completes empty; the argument can be null. If you only want to observe actually emitted elements, use `doOnNext`.

Avoid calling `subscribe()` inside `doOnNext` to trigger secondary business tasks:

~~~java
// Avoid: creates an independent subscription.
orders.doOnNext(order ->
    notificationService.sendCreated(order).subscribe()
);
~~~

The outer pipeline does not wait for the notification, does not receive errors from the inner Publisher, and does not cancel the inner subscription when canceled. Compose the task using `flatMap` or `then`:

~~~java
Flux<Order> notified =
    orders.flatMap(order ->
        notificationService.sendCreated(order)
            .thenReturn(order),
        8
    );
~~~

Here, the notification is part of the resulting workflow. If the notification is intentionally a decoupled background task, a dedicated component should own its lifecycle, retries, load limits, and persistence rather than subscribing arbitrarily inside a callback.

## 11. Subscribing at the Consumption Boundary

A pipeline can be returned through multiple layers without executing yet. The application needs a final consumption point. With a framework like Spring WebFlux, the framework subscribes on behalf of the caller. For a standalone task at an entry point, application code can subscribe:

~~~java
Disposable task =
    reportService.generateDailyReport()
        .subscribe(
            report -> log.info("Report generated: {}", report.id()),
            error -> log.error("Report generation failed", error),
            () -> log.info("Report job completed")
        );
~~~

`subscribe` starts a subscription. With overloads returning `Disposable`, calling code can hold a handle to cancel the task when its owner shuts down. Error callbacks must be handled explicitly, especially for background work.

Do not call `subscribe()` in every service layer. If a service subscribes on its own, it no longer returns a Publisher representing the full unit of work. The caller loses the ability to compose errors, timeouts, retries, and cancellation into the same workflow.

### When to Use block?

`block()` waits synchronously to obtain a result from a Publisher. It may be necessary at an integration boundary with imperative code, but should not be used on an event loop or in the middle of a reactive pipeline:

~~~java
// Avoid in reactive services/controllers:
Customer customer = customerRepository.findById(customerId).block();
~~~

This call blocks the current thread and defeats the benefits of asynchronous processing. Return `Mono<Customer>` so the caller can continue composing. If you must integrate with a synchronous API, isolate the blocking boundary and control timeouts, threads, and lifecycle.

## 12. Testing Reactor Chains

Use `StepVerifier` to verify the signals emitted by a Publisher:

~~~java
Mono<String> greeting =
    Mono.just("reactor")
        .map(String::toUpperCase)
        .map(value -> "Hello, " + value);

StepVerifier.create(greeting)
    .expectNext("Hello, REACTOR")
    .verifyComplete();
~~~

The test verifies that one element is emitted and then the stream completes. For an empty Mono:

~~~java
StepVerifier.create(Mono.<String>empty())
    .verifyComplete();
~~~

For an error:

~~~java
StepVerifier.create(
        Mono.<String>error(new IllegalArgumentException("invalid input"))
    )
    .expectError(IllegalArgumentException.class)
    .verify();
~~~

For an asynchronous chain with an inner Publisher:

~~~java
Mono<String> composed =
    Mono.just("order-1")
        .flatMap(id -> Mono.just("processed-" + id));

StepVerifier.create(composed)
    .expectNext("processed-order-1")
    .verifyComplete();
~~~

Other useful tests:

- The source executes only when subscribed to.
- Multiple subscriptions produce the expected number of source invocations.
- Does `flatMap` apply appropriate concurrency limits and ordering?
- Does `concatMap` wait for the inner Publisher to complete?
- How does `zip` handle an empty source?
- Do errors from inner Publishers reach the intended recovery?
- Does cancellation propagate to the source and clean up resources?

Tests should verify the observable contract: values, ordering, errors, completion, demand, and cancellation. Avoid relying on internal thread details unless that is explicitly part of the requirement.

## 13. Common Misconceptions

- **Creating a Mono means the work has already started:** most Publishers only describe work; subscription starts the source according to its characteristics.
- **`Mono.just(methodCall())` defers the call:** Java evaluates arguments before calling `just`; use `fromCallable` or `defer` when deferral is needed.
- **`map` automatically flattens inner Publishers:** `map` produces nested Publishers; use `flatMap` to compose inner Publishers.
- **`flatMap` always preserves source order:** inner Publishers can complete in a different order; choose `flatMapSequential` or `concatMap` when ordering is required.
- **`then` keeps the previous step's value:** `then` discards the prior value and waits for completion; use `flatMap` if you need that value.
- **`zip` always emits when one source has a value:** `zip` requires each source to emit a value; an empty source can cause an empty result.
- **`doOnNext` is the place to compose async tasks:** observational callbacks do not compose returned Publishers; use composition operators.
- **Services should subscribe themselves to guarantee execution:** services should return Publishers; the caller or framework owns the subscription at the consumption boundary.
- **`block()` is a simple way to connect layers:** blocking stalls threads and breaks the reactive chain.
- **Fallbacks should be applied to all errors:** recovery should distinguish data, business, and infrastructure errors to avoid masking root causes.

## 14. Practice Exercise

An application needs to build an order detail page. To assemble the page, the service must:

1. Read the order by ID.
2. Read the corresponding customer information.
3. Read the list of order line items.
4. Combine all three results into `OrderDetailView`.

Design the Reactor chain:

- Should the service method return `Mono<OrderDetailView>` or `Flux<OrderDetailView>`? Why?
- If the order does not exist, how should the result be represented?
- Are the customer and line-item queries independent once the order has been retrieved? Which operator should combine them?
- If a secondary source completes empty, how will `zip` behave? Is a default value needed?
- Should the WebFlux controller return the Publisher or call `block()`?
- Write a `StepVerifier` test verifying that the view is emitted and the stream completes.

**Hint:** use `findById` to get `Mono<Order>`, `switchIfEmpty` for the not-found case, and then `flatMap` to start the two independent queries. Use `Mono.zip(customerMono, linesMono.collectList())` to combine the results and `map` to build the view. Return the Mono from the controller so the framework manages the subscription.

## Conclusion

Creating and composing Reactor chains in Java means choosing the right `Mono` or `Flux` source, connecting synchronous transformations and asynchronous inner Publishers, and returning the Publisher to the calling layer. Use `map` and `filter` for transformations, `flatMap` for asynchronous work, `concatMap` when sequential execution is needed, `zip` for independent sources, and `then` for sequential dependencies that do not need the prior value. Keep errors, demand, and cancellation in the same chain by avoiding nested subscriptions; let the caller or framework subscribe at the consumption boundary. Combining this design with `StepVerifier` lets you build service methods that are composable, testable, and well suited to the reactive model.
