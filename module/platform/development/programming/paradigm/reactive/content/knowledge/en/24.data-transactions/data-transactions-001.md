# Reactive Data Drivers and Adapter Limitations

A reactive application only preserves its scalability benefits if critical I/O operations do not block signal-processing threads. When working with databases, the difference between a true reactive driver and an adapter wrapping a synchronous API is crucial. Both can return a **Mono** or **Flux**, but only a driver with an asynchronous I/O API avoids holding onto a worker thread while waiting for the database to respond.

This lesson belongs to the **Data and Transactions** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches thinking in terms of asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on reactive data drivers, particularly R2DBC in the Java ecosystem, while clarifying what a JDBC adapter can and cannot provide.

## Where Does a True Reactive Driver Differ from a Blocking Adapter?

JDBC provides a synchronous API. When calling **executeQuery()** or reading results from a **ResultSet**, the calling thread must wait for the driver to complete I/O. Wrapping that call in **Mono.fromCallable()** and running it on **Schedulers.boundedElastic()** isolates the waiting from the event loop, but the underlying operation remains blocking.

A reactive driver provides an asynchronous API and returns a Publisher following the Reactive Streams contract. When the application subscribes, the driver can send commands over the network protocol and resume processing when data or completion signals arrive. The calling thread does not have to sit waiting synchronously for each I/O operation. The driver can manage sockets, buffers, and data reads using its own asynchronous mechanism.

| Characteristic | JDBC Wrapped with an Adapter | Reactive Database Driver |
|---|---|---|
| API at the application layer | Can return **Mono** or **Flux** | Returns a Publisher following a reactive API |
| Underlying I/O | Still synchronous and blocking | Implemented using the driver's asynchronous I/O mechanism |
| Scheduler | Typically requires **boundedElastic** to isolate blocking | Typically does not need to offload I/O operations to a blocking pool |
| Thread while waiting for database | Worker is held while the synchronous call waits | Does not need to hold the calling thread just to wait for network responses |
| Backpressure | Adapter must manage reading and buffering itself; JDBC has no demand protocol | Can integrate demand and emit data according to Reactive Streams, depending on driver capabilities |
| Cancellation | Does not guarantee an in-flight JDBC call stops immediately | Driver may support operation cancellation; actual effectiveness depends on driver and protocol |
| Transaction | Usually follows an imperative mechanism, may be thread-bound | Can be managed via reactive context if supported by the framework and driver |

The key point is that the return type does not prove I/O behavior. A method returning **Mono<Customer>** can still call synchronous JDBC directly during Publisher creation or inside a blocking worker. You must inspect the implementation of the driver and adapter, not just the method signature.

## R2DBC and the Reactive Data Access Contract

R2DBC (Reactive Relational Database Connectivity) defines an SPI for accessing relational databases using a reactive API. The core components include:

- **ConnectionFactory**: creates a Publisher providing a connection.
- **Connection**: represents a connection and supports transaction operations.
- **Statement**: describes a statement to be executed.
- **Result**: represents execution results and data rows.

An R2DBC driver implements the SPI for a specific database management system. Frameworks such as Spring Data R2DBC or Spring Framework's **DatabaseClient** provide a higher-level abstraction for building statements, binding parameters, and mapping data rows.

Example query using Spring **DatabaseClient**:

~~~java
DatabaseClient database = DatabaseClient.create(connectionFactory);

Flux<Customer> customers = database.sql("""
        select id, name
        from customer
        where active = :active
        order by id
        """)
    .bind("active", true)
    .map((row, metadata) -> new Customer(
        row.get("id", Long.class),
        row.get("name", String.class)
    ))
    .all();
~~~

**all()** returns a **Flux<Customer>**, suitable when a query may return multiple rows. The Publisher is consumed when subscribed to; the application does not need to call **block()** to wait for results. The driver and framework are responsible for executing the statement, reading results, and turning rows into downstream elements.

For queries expecting a single result, you can use **one()** or the corresponding API in the Spring version in use. Choose the right contract:

- **one()** is appropriate when the result must have at most one row; multiple rows are an error.
- **first()** takes the first row if present and does not require verifying that the query returned only one row.
- **all()** emits rows as a stream.

Use **ORDER BY** if business logic depends on row order. Databases do not guarantee result ordering when a query does not specify an order.

## Reading Data Rows as a Stream

A key benefit of a reactive API is consuming results incrementally rather than being forced to load all data into a collection. With **Flux**, downstream can transform, filter, limit, or write individual rows into another pipeline:

~~~java
Flux<CustomerSummary> summaries = database.sql("""
        select id, name
        from customer
        where active = :active
        """)
    .bind("active", true)
    .map((row, metadata) -> new Customer(
        row.get("id", Long.class),
        row.get("name", String.class)
    ))
    .all()
    .map(CustomerSummary::from);
~~~

Avoid calling **collectList()** just for convenience if the result set could be large. **collectList()** holds all elements in memory until the source completes. If downstream only needs aggregation, you can use folding operators like **reduce**, or process in bounded batches.

However, **Flux** emitting rows as a stream does not mean the database only produces one row at a time as downstream requests. The driver may prefetch, buffer data, or fetch in batches depending on the protocol and configuration. Some drivers support fetch size or cursors; others have their own limitations. Check the driver documentation and measure memory when processing large datasets.

Backpressure coordinates demand between Subscriber and Publisher in a pipeline. It can help limit the number of elements requested from upstream, but it does not guarantee every underlying layer uses the same throttling mechanism. How demand propagates to the socket, database protocol, and query execution depends on the driver. Do not assume a **request(10)** call always equates to the database reading only 10 rows from disk.

## Backpressure Does Not Replace Query Design

Even when a driver supports Reactive Streams, a query can still consume heavy resources on the database:

- A full table scan still consumes CPU and I/O on the server side.
- **ORDER BY** or large joins can require memory and sorting operations.
- A query missing an index can be slow even if downstream requests data slowly.
- The driver can buffer multiple rows before emitting them.

Therefore, combine backpressure with query design:

1. Select only the columns you need.
2. Use appropriate filter conditions and indexes.
3. Use pagination or keyset pagination for very large datasets.
4. Configure fetch size if the driver supports it and verify its actual effect.
5. Avoid collecting the entire stream into a collection unnecessarily.
6. Monitor query duration, rows read, buffering, and downstream latency.

Backpressure regulates element consumption in the pipeline. It does not make an inefficient query efficient and does not replace database resource limits.

## Reactive Transactions Must Stay Inside the Reactive Pipeline

Imperative JDBC transactions typically rely on thread-bound connections or a framework transaction context. R2DBC can support reactive transactions, where the connection is managed by the subscription context rather than assuming the entire pipeline always runs on one thread.

With Spring, **R2dbcTransactionManager** and **TransactionalOperator** let you wrap a chain of Publishers in a transaction:

~~~java
TransactionalOperator transactional =
    TransactionalOperator.create(r2dbcTransactionManager);

Mono<Void> updateOrder = database.sql("""
        update orders
        set status = :status
        where id = :orderId
        """)
    .bind("status", "PAID")
    .bind("orderId", orderId)
    .fetch()
    .rowsUpdated()
    .then(database.sql("""
        update inventory
        set reserved = reserved + 1
        where product_id = :productId
        """)
        .bind("productId", productId)
        .fetch()
        .rowsUpdated())
    .then()
    .as(transactional::transactional);
~~~

**TransactionalOperator** wraps the entire chain of operations so they participate in the same reactive transaction. If the Publisher completes normally, the transaction is committed; if the Publisher terminates with an error, the transaction manager rolls back according to its mechanism.

Do not call **subscribe()** or **block()** in the middle of a reactive transaction. Doing so can create an independent subscription, detaching the operation from the transaction context managed by **TransactionalOperator**. Return the Publisher to the caller and let the framework control subscription.

Do not open a reactive transaction and call imperative JDBC inside it expecting JDBC to join automatically. JDBC transaction managers and R2DBC transaction managers manage different types of connections. If a business flow needs to update both JDBC and R2DBC, design explicit data consistency boundaries; do not assume a single transaction manager automatically creates a distributed transaction for both.

## Connection Pools Still Need Bounds

A reactive driver does not make connections an infinite resource. Every connection has overhead in the database, driver, and pool. If the application issues too many concurrent queries, the pool can be exhausted, requests have to wait for a connection, and latency rises.

When processing a stream of requests, bound concurrency at the application layer:

~~~java
Flux<OrderSummary> summaries = orderIds
    .flatMap(orderId -> orderRepository.findSummary(orderId),
        maxConcurrent);
~~~

**maxConcurrent** should be chosen based on pool size, database capacity, and traffic from other endpoints sharing the pool. Do not set concurrency equal to the maximum number of connections if the system still needs connections for other critical transactions.

Key metrics to monitor:

- Active and waiting connections.
- Wait time to acquire a connection from the pool.
- Concurrent query count and query execution duration.
- Timeouts, connection errors, and cancellations.
- Buffer or prefetch levels used by the driver.

If the data source emits faster than downstream can consume, verify whether the pipeline supports backpressure and has bounded queues. Avoid using unbounded **onBackpressureBuffer()** as a cure for overload; it can turn backpressure into out-of-memory errors.

## Cancellation and In-Flight Queries

When downstream cancels a subscription, the cancellation signal propagates upstream through the pipeline. A reactive driver may support canceling queries or stopping result reads, but the degree of support depends on the driver, protocol, and database. In some cases, the driver stops emitting data to the application while the server-side query continues running for a while.

Do not equate cancellation with rollback:

- Canceling result reading does not necessarily undo a write statement that has already executed.
- Canceling a subscription does not prove the server stopped the query immediately.
- A transaction manager may roll back when a subscription is canceled within a transaction scope, but exact behavior must be verified with the driver and framework.

For write operations, design idempotency and reconciliation capabilities. If a client loses connection after sending a command, the application may not know whether the database committed or not. Use transaction IDs, unique keys, or business states to determine the outcome instead of automatically resending every command.

## What Can a JDBC Adapter Do and Where Are Its Limits?

When JDBC cannot yet be replaced, synchronous calls can be isolated with **Mono.fromCallable()** and **Schedulers.boundedElastic()**:

~~~java
Mono<Customer> findCustomerWithJdbc(String customerId) {
    return Mono.fromCallable(() ->
            jdbcTemplate.queryForObject(
                "select id, name from customer where id = ?",
                customerRowMapper,
                customerId
            ))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

This approach has practical value:

- Keeps the event loop from directly waiting on JDBC.
- Integrates synchronous APIs into service **Mono**/**Flux** signatures.
- Translates exceptions into **onError** signals.
- Allows setting reactive timeouts, bounding concurrency, and observing execution duration.

However, an adapter does not change the nature of JDBC:

- The **boundedElastic** worker is still held while the query waits.
- JDBC does not provide Reactive Streams demand per row.
- Cancellation does not guarantee an in-flight driver call stops immediately.
- Imperative transactions still need to be kept within an appropriate synchronous execution scope.
- If the adapter loads the entire **ResultSet** into a **List**, memory still grows with result size.

Thus, an adapter is an isolation and compatibility solution, not a reactive driver. It fits when gradually migrating a legacy system or when load and latency stay within acceptable bounds. If the goal is handling high concurrency without holding threads while waiting for I/O, consider a native reactive driver.

## Testing Reactive Drivers and Transactions

Unit tests can verify that a pipeline emits data and errors as expected:

~~~java
StepVerifier.create(customerRepository.findActiveCustomers())
    .expectNextMatches(customer ->
        customer.id() != null && customer.active())
    .expectNextCount(2)
    .verifyComplete();
~~~

For queries with large results, verify that the pipeline can consume elements one by one without forcing everything into a collection. You can use **take(n)** to verify the stream emits the required number of rows and cancels the subscription afterward:

~~~java
StepVerifier.create(customerRepository.findAll().take(3))
    .expectNextCount(3)
    .verifyComplete();
~~~

Transaction tests need to verify both commit and rollback. An integration test can:

1. Run a successful update chain and verify that data is committed.
2. Intentionally emit an error in the second step and verify that changes from the first step are rolled back.
3. Cancel the subscription during a long-running operation and observe the transaction manager's cleanup/rollback behavior.
4. Run against a real driver and database in the test environment, because mock Publishers do not faithfully simulate the protocol, pool, or server-side cancellation.

Do not test solely with mock **Mono.just(...)** and conclude that the driver is non-blocking or handles backpressure properly. Those properties must be verified in integration tests by measuring timings and observing execution threads.

## When Should You Choose a Reactive Driver?

A reactive driver fits when the application needs to handle high concurrent I/O, wants to avoid holding threads while waiting on the database, and needs to integrate transactions into reactive pipelines. Before migrating, verify:

- Does the database have a supported and sufficiently mature reactive driver?
- Are the required SQL features, data types, stored procedures, and dialects supported?
- Do transactions, isolation levels, and locking meet business requirements?
- Are the connection pool and observability compatible?
- Can the team operate and debug the new technology stack?

If the system primarily uses JDBC, load is moderate, and replacing the driver is costly, a well-bounded blocking adapter can be a reasonable choice during a transition period. Measure performance and define clear thresholds for migration rather than treating a reactive driver as a mandatory goal for every application.

## Common Mistakes

| Practice | Problem | How to Handle |
|---|---|---|
| Assuming returning **Mono** means the driver is non-blocking | An adapter might still call synchronous JDBC | Check the implementation and execution threads |
| Using JDBC on the event loop | Blocks threads serving many requests | Isolate with **fromCallable** and **boundedElastic** until the driver can be replaced |
| Using **collectList()** for large datasets | Holds the entire result set in memory | Process as a stream, pages, or bounded batches |
| Assuming backpressure limits all buffers in the database | The driver and protocol may prefetch or buffer | Check driver fetch behavior and configuration |
| Calling **subscribe()** inside a reactive transaction | Creates a subscription outside the transaction context | Compose Publishers and let the caller subscribe |
| Assuming cancellation always stops queries or rolls back | The driver/server may still be executing | Test the driver, configure timeouts, and reconcile side effects |
| Scaling concurrency with request count without considering the pool | Connection pool and database can become overloaded | Limit **flatMap** concurrency and monitor the pool |
| Using a JDBC adapter as a long-term non-blocking solution | Workers are still held while waiting for I/O | Consider a native reactive driver when load demands it |

## Selection and Integration Principles

Before choosing a driver or adapter for a data pipeline, determine:

1. Does the underlying API actually use asynchronous I/O or merely wrap blocking calls?
2. Is data emitted as a stream or collected in full before returning?
3. To what extent does the driver support backpressure, and where do buffering/prefetching still occur?
4. Are transactions managed by thread or by reactive context?
5. Are the connection pool, concurrency, and timeouts sized to database capacity?
6. To what extent does cancellation stop reading, cancel queries, or roll back?
7. Do integration tests run against a real driver and database to verify these behaviors?

A reactive driver provides an asynchronous I/O foundation and can coordinate demand, transactions, and subscription lifecycles within one pipeline. A JDBC adapter helps integrate legacy systems and protect the event loop, though workers still wait on I/O and JDBC limitations remain. Distinguishing both approaches accurately helps choose a data architecture aligned with load, consistency requirements, and operational capability.
