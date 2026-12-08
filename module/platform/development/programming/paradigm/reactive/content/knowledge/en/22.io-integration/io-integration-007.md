# Isolating JDBC and Blocking Libraries When Replacement Is Not Yet Possible

In a reactive application, a JDBC call or synchronous library can hold a thread until the I/O operation finishes. If that call runs on the WebFlux event loop or on a thread emitting signals for multiple requests, one slow query can delay many other processing flows. When replacing JDBC with a reactive driver or replacing a legacy library with an asynchronous API is not yet feasible, you can still integrate them more safely by isolating the blocking portion on an appropriate Scheduler and bounding the amount of incoming work.

This lesson belongs to the **I/O Integration** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches thinking in asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on bringing JDBC and blocking libraries into Reactor when replacement is not yet practical, while clarifying constraints around threads, transactions, connection pools, and cancellation.

## Why can JDBC stall a reactive pipeline?

JDBC is a synchronous API. When calling `executeQuery`, `executeUpdate`, or reading a `ResultSet`, the calling thread typically has to wait for the driver and database to finish work. While waiting, that thread cannot process other signals.

A reactive server like WebFlux usually uses a small number of event-loop threads shared across many connections. If a controller calls JDBC directly on the event loop, the blocking operation holds the request-handling thread while waiting on the database. Many concurrent requests will contend for those limited threads and increase overall system latency.

The same problem occurs with legacy libraries:

- Synchronous HTTP clients or legacy SOAP clients.
- Vendor SDKs that expose only blocking methods.
- Synchronous file access or system APIs that wait on I/O.
- Document processing libraries that perform synchronous I/O internally.

Putting these calls into a `Mono` or `Flux` pipeline does not automatically make them non-blocking. You must identify the blocking boundary and move that execution onto a Scheduler dedicated to I/O-waiting tasks.

## Using fromCallable with subscribeOn

For a JDBC call returning a single result, you can use `Mono.fromCallable`:

~~~java
Mono<Customer> findCustomer(String customerId) {
    return Mono.fromCallable(() ->
            jdbcTemplate.queryForObject(
                "select id, name from customer where id = ?",
                customerRowMapper,
                customerId
            ))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

Two parts of the pipeline solve two distinct problems:

- `fromCallable` defers invoking JDBC until subscription and converts thrown exceptions into `onError` signals.
- `subscribeOn(Schedulers.boundedElastic())` moves source execution onto a Scheduler suited for blocking tasks with variable wait times.

As a result, the thread calling subscribe does not directly wait on the JDBC query. When the query completes, the result or error is forwarded along the reactive pipeline.

Do not use `Mono.just` to wrap the result of a blocking call:

~~~java
// The JDBC call executes immediately when this method is called.
Mono<Customer> unsafe = Mono.just(
    jdbcTemplate.queryForObject(sql, customerRowMapper, customerId)
);
~~~

The argument to `Mono.just` is evaluated before the `Mono` is created. Adding `subscribeOn` afterward cannot retroactively move a call that already occurred. Put the call inside `fromCallable`.

For operations returning no value, use `Mono.fromRunnable`:

~~~java
Mono<Void> updateLastSeen(String customerId) {
    return Mono.fromRunnable(() ->
            jdbcTemplate.update(
                "update customer set last_seen = current_timestamp where id = ?",
                customerId
            ))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

`fromRunnable` emits completion once the Runnable finishes and emits an error if it throws an exception. This fits write operations where the caller only needs to know whether it succeeded or failed.

## Isolating any blocking library

The same principle applies to synchronous SDKs:

~~~java
Mono<LegacyResponse> callLegacyService(LegacyRequest request) {
    return Mono.fromCallable(() ->
            legacyClient.execute(request))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

Place the adapter at the integration boundary. Higher service layers work purely with `Mono` or `Flux` without needing to know whether the underlying call uses JDBC or a blocking SDK. Once the library is replaced with a true reactive API, you can swap the adapter implementation with minimal impact on caller contracts.

If a library already offers an official asynchronous or reactive API, prefer that API. Do not push a non-blocking HTTP client onto `boundedElastic` simply because it performs I/O. The Scheduler should reflect the actual runtime behavior of the method.

## Managing connections and resources within the blocking call

When using `JdbcTemplate`, Spring manages acquiring and returning connections through its own mechanisms. With raw JDBC, ensure connections, statements, and result sets are closed directly inside the blocking block:

~~~java
Mono<List<Customer>> loadCustomers(DataSource dataSource) {
    return Mono.fromCallable(() -> {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(
                     "select id, name from customer");
             ResultSet resultSet = statement.executeQuery()) {

            List<Customer> customers = new ArrayList<>();
            while (resultSet.next()) {
                customers.add(new Customer(
                    resultSet.getString("id"),
                    resultSet.getString("name")
                ));
            }
            return List.copyOf(customers);
        }
    }).subscribeOn(Schedulers.boundedElastic());
}
~~~

The entire sequence of acquiring the connection, executing the statement, reading results, and closing resources lives within one synchronous call. `try-with-resources` guarantees resources close when the block finishes or throws. `fromCallable` keeps that whole block on a `boundedElastic` worker.

Do not acquire a connection on one thread and hold it across multiple reactive steps that may switch schedulers. JDBC connections and imperative transactions are typically bound to a thread or framework resource-management context. Keeping a connection open while awaiting another Publisher holds the pool connection longer than necessary and makes transactions unpredictable.

For large result sets, avoid loading an entire table into a `List` if the application can process by pages. Each page can be a short, independently scheduled blocking operation, or use a cursor whose lifecycle is managed completely within a single blocking block. Never pass a `ResultSet` outside a block that has already closed the connection.

## JDBC transactions must stay entirely within the blocking operation

Imperative JDBC transactions usually rely on a connection held open throughout the transaction. With Spring's JDBC-style transaction manager, resources are normally bound to the current thread. Thus, a clear integration pattern is to place the entire imperative transaction inside one `Callable`:

~~~java
Mono<Order> updateOrder(String orderId) {
    return Mono.fromCallable(() ->
            transactionTemplate.execute(status -> {
                orderRepository.updateStatus(orderId, "PAID");
                inventoryRepository.reserveFor(orderId);
                return orderRepository.findById(orderId);
            }))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

`transactionTemplate.execute` starts, commits, or rolls back the transaction within the same synchronous call. Repository operations inside execute on the same thread within that transaction scope.

Do not split an imperative JDBC transaction across multiple reactive operators and assume the transaction follows the subscription across scheduler switches:

~~~java
// Do not use this pattern to carry a JDBC transaction across async boundaries.
Mono<Order> unsafe = beginJdbcTransaction()
    .then(loadOrderReactive())
    .publishOn(Schedulers.parallel())
    .flatMap(this::updateOrderReactive);
~~~

If `beginJdbcTransaction` uses ThreadLocal or thread-bound connections, switching schedulers can cause subsequent steps to run outside the opened transaction. Reactive transactions require drivers and transaction managers with reactive support, such as R2DBC. If the system still uses JDBC, keep synchronous transactions inside a single blocking unit with reasonable duration and bounds.

Do not hold a JDBC transaction open while waiting on another network call. Long connection hold times reduce capacity for other requests and raise the risk of timeouts or deadlocks. If a business process spans both a database and an external service, design appropriate transaction boundaries, intermediate states, and compensation mechanisms instead of stretching one JDBC transaction across the whole workflow.

## Limiting concurrency to protect the connection pool

`Schedulers.boundedElastic()` bounds worker threads by configuration, yet that does not mean the number of JDBC calls automatically matches connection pool size. If many concurrent subscriptions wait for connections, the pool can exhaust while tasks keep occupying workers waiting.

For a stream of IDs that need individual record loads, limit concurrent inner Publishers using `flatMap`:

~~~java
Flux<Customer> customers = customerIds
    .flatMap(this::findCustomer, maxConcurrent);
~~~

`maxConcurrent` is an application-chosen limit based on connection pool capacity, database load, and other workflows sharing the pool. Do not set it to the full maximum pool size if other requests also need database access. Leave headroom for critical operations and monitor connection acquisition wait time.

If sequential processing is needed, use `concatMap`:

~~~java
Flux<UpdateResult> updates = updateRequests
    .concatMap(this::applyBlockingUpdate);
~~~

`concatMap` subscribes to the next inner Publisher only after the current one finishes. This lowers concurrency and preserves input order, though throughput may be lower. Use it when ordering is a business requirement or when you want to cap load at one operation at a time.

Do not fire thousands of blocking tasks concurrently hoping the scheduler will regulate every resource by itself. Consider worker limits, pipeline concurrency limits, connection pool size, and database capacity together.

## Timeouts, errors, and retries

You can apply a pipeline timeout to cap how long the subscriber waits:

~~~java
Mono<Customer> customer = findCustomer(customerId)
    .timeout(Duration.ofSeconds(2))
    .onErrorMap(TimeoutException.class,
        error -> new CustomerLookupTimeoutException(customerId, error));
~~~

A reactive timeout limits how long the pipeline waits for signals. However, subscription cancellation does not guarantee an already-started JDBC call stops immediately. The driver may continue executing until the query returns or is canceled via driver-specific mechanisms.

Therefore, also configure timeouts at the proper layers:

- JDBC/driver query timeout or statement timeout.
- Network/socket timeout if supported by the driver.
- Pool connection acquisition timeout.
- Service-layer business deadline.

These limits address different waiting phases. A reactive timeout does not replace a database query timeout.

`retry` should apply only to transient errors safe to retry. For read operations, bounded retries can fit if the error is classified as transient. For write operations, you must know whether the prior attempt committed; otherwise, retrying can execute side effects twice. Use idempotency keys, unique constraints, or reconciliation when operations may be resent.

Example of bounded retry for transient connection errors:

~~~java
Mono<Customer> customer = findCustomer(customerId)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
        .filter(this::isTransientDatabaseFailure));
~~~

Retry attempts and backoff intervals should align with SLAs, connection pool capacity, and database resilience. Unfiltered retries can amplify outages when the database is already overloaded.

## Cancellation does not guarantee immediate JDBC termination

When a client closes a connection or downstream cancels a subscription, Reactor propagates cancellation upstream. A Publisher can cancel timers, abort HTTP requests, or release resources if the underlying API supports it. Yet an already-running blocking JDBC call usually cannot be stopped instantaneously by `dispose` or `cancel` alone.

This has an operational consequence: an expired request may no longer need its result, yet the worker remains occupied until the JDBC call finishes. If many such queries happen, workers and connection pool slots can stay occupied even after clients disconnect.

To mitigate this risk:

- Configure query timeouts and network timeouts at the driver.
- Cap the number of concurrent blocking operations.
- Keep transactions short and close connections inside the same blocking block.
- Monitor long-running queries, pending pool acquires, and active worker counts.
- Prefer reactive drivers when the system needs end-to-end cancellation and backpressure to the database.

Never treat client request cancellation as proof that the database stopped the query or rolled back the transaction. For write commands, determine final state through persisted status or transaction IDs.

## Testing blocking adapters

You can test that the call runs only on subscription and that thrown exceptions become error signals:

~~~java
AtomicInteger calls = new AtomicInteger();

Mono<Integer> source = Mono.fromCallable(() -> {
    calls.incrementAndGet();
    return 42;
}).subscribeOn(Schedulers.boundedElastic());

assertEquals(0, calls.get());

StepVerifier.create(source)
    .expectNext(42)
    .verifyComplete();

assertEquals(1, calls.get());
~~~

This test verifies adapter laziness. By itself, it does not prove every call runs on the right thread; if you need to assert scheduler usage, inject a Scheduler into the adapter and control it in tests, or inspect threads at the blocking boundary in integration tests.

Testing errors from a blocking library:

~~~java
IOException original = new IOException("legacy storage unavailable");

Mono<String> source = Mono.fromCallable(() -> {
    throw original;
}).subscribeOn(Schedulers.boundedElastic());

StepVerifier.create(source)
    .expectErrorMatches(error -> error == original)
    .verify();
~~~

Testing concurrency limits can use an active-task counter and a controllable test source. The goal is to confirm concurrent JDBC calls never exceed the adapter's configured limit. In integration tests, also verify that the connection pool does not exhaust under expected load and that driver timeouts take effect as expected.

## When should JDBC be replaced with R2DBC?

Isolating JDBC is a practical integration strategy when reactive drivers or libraries are unavailable, or when replacement is out of scope for the project. Still, JDBC remains blocking I/O. `boundedElastic` protects the event loop by shifting waiting to another worker, not by making the whole path to the database non-blocking.

Consider R2DBC or a reactive driver when:

- The system needs high connection concurrency and wants to avoid holding threads while awaiting the database.
- Backpressure and cancellation must propagate all the way to database operations.
- The architecture already uses a reactive transaction manager.
- The driver, database, and observability ecosystem fully support deployment needs.

Migration has costs: APIs, transactions, mapping, testing, and operations may differ from JDBC. Do not swap drivers just to make a method signature return `Mono`; evaluate both runtime behavior and transaction semantics.

## Common mistakes

| Practice | Problem | Fix |
|---|---|---|
| Calling JDBC directly in a reactive controller | Can block the event loop | Wrap with `fromCallable` and `subscribeOn(boundedElastic())` |
| Using `Mono.just(jdbcCall())` | JDBC runs immediately during pipeline assembly | Use `Mono.fromCallable` |
| Using `publishOn` to shift a source JDBC call | `publishOn` only changes downstream signal processing | Use `subscribeOn` for blocking sources |
| Using `Schedulers.parallel()` for JDBC | Occupies CPU workers while waiting on I/O | Use a Scheduler suited for blocking work |
| Holding a JDBC connection across multiple async steps | Transactions and connections may lose thread affinity | Keep transactions inside one blocking block or use a reactive driver |
| Leaving JDBC inner Publishers unbounded | Can exhaust the connection pool and grow queues | Use bounded `flatMap` or `concatMap` |
| Relying only on reactive `timeout` | JDBC may keep running after cancellation | Configure timeouts at driver, statement, and pool layers |
| Retrying all write errors | Can duplicate side effects | Classify errors and enforce idempotency |

## Principles for designing blocking adapters

Before integrating JDBC or a synchronous library into a reactive pipeline, determine:

1. Which methods are genuinely blocking and which parts can use native reactive APIs?
2. Is the entire blocking call wrapped inside `fromCallable` or `fromRunnable`?
3. Is `subscribeOn(boundedElastic())` placed at the blocking source?
4. Are connections, statements, result sets, and transactions opened and closed within the same execution scope?
5. Does pipeline concurrency align with connection pool capacity and database limits?
6. Are timeouts clearly separated across pipeline, driver, statement, and pool layers?
7. If cancellation occurs, how long can blocking work continue, and how are side effects reconciled?
8. Do tests verify laziness, error signals, concurrency limits, and driver behavior?

Isolate the call at the adapter boundary, shift it onto a Scheduler suited for I/O-waiting tasks, keep transactions and resources within a bounded synchronous unit of execution, and cap concurrency according to pool capacity. This approach allows reactive pipelines to integrate legacy systems while keeping blocking boundaries and operational limits clearly visible.
