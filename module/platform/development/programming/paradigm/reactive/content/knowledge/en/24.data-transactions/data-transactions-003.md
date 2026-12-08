# Data and Transactions

## Managing Connection Pools and Limiting Concurrent Queries

A reactive application can accept many requests concurrently without dedicating a thread to each database wait. However, the database still has limits on connections, running queries, and execution resources. If an application opens too many connections or sends concurrent queries beyond database capacity, latency spikes, queues grow, and requests can time out.

In reactive Java, connection pools and query concurrency limits solve two related but distinct concerns. The pool bounds how many database connections the application borrows simultaneously, while managing connection creation, reuse, and return. Operators like **flatMap** bound how many query operations a single pipeline initiates concurrently. Combining both mechanisms throttles load from the application down to the database.

### 1. Why Do Reactive Applications Still Need Connection Limits?

Non-blocking I/O keeps threads from sitting idle while waiting for the database. It does not give the database infinite processing capacity. Every connection still consumes resources in both the database and the application; every query still uses database CPU, memory, locks, buffers, and I/O.

If an endpoint receives thousands of requests and each request opens a new connection, the connection count can exceed database limits. If all requests simultaneously fire multiple queries, the database can become overloaded even while the web server accepts requests smoothly.

A pool provides a tangible bound on allocated connections. When all connections are in use, new acquisition requests must wait for a connection to be returned or fail on timeout. Waiting is managed at the pool layer; it still needs bounds to avoid unbounded accumulation.

~~~text
Multiple HTTP requests
        |
        v
Mono / Flux pipelines
        |
        v
Concurrent query limits
        |
        v
R2DBC Connection Pool
   |       |       |
   v       v       v
 Conn 1  Conn 2  Conn N
   |       |       |
   +-------+-------+
           |
           v
        Database
~~~

### 2. How Does a Pool Manage Connection Lifecycles?

An R2DBC connection pool typically manages these steps:

1. Create an initial number of connections as configured.
2. Lease an idle connection when a Publisher needs database access.
3. Create a new connection if under the limit and demand requires it.
4. Enqueue connection acquisition requests when all connections are in use.
5. Evict connections that are no longer healthy or have exceeded their lifetime.
6. Return the connection to the pool when the operation or transaction completes.

Pools reuse connections to avoid the cost of repeatedly opening and closing connections. Returning a connection to the pool does not necessarily mean the physical socket is closed; the pool can keep it idle for the next request to reuse.

With R2DBC, you can use the **r2dbc-pool** library to wrap a **ConnectionFactory** provided by the driver. **ConnectionPool** acts as the **ConnectionFactory** on the application side:

~~~java
import java.time.Duration;

import io.r2dbc.pool.ConnectionPool;
import io.r2dbc.pool.ConnectionPoolConfiguration;
import io.r2dbc.spi.ConnectionFactory;

ConnectionPoolConfiguration configuration =
    ConnectionPoolConfiguration.builder(driverConnectionFactory)
        .initialSize(5)
        .maxSize(20)
        .maxIdleTime(Duration.ofMinutes(10))
        .maxLifeTime(Duration.ofMinutes(30))
        .maxAcquireTime(Duration.ofSeconds(5))
        .maxCreateConnectionTime(Duration.ofSeconds(3))
        .build();

ConnectionPool pool = new ConnectionPool(configuration);
~~~

The example configures five initial connections and allows a maximum of twenty connections. A connection acquisition request waits at most five seconds; creating a new connection is also bounded. These values are only starting points for illustration. Choose them based on the driver, r2dbc-pool version, database limits, and actual workload.

In a Spring application, register the pool as a **ConnectionFactory** bean and let Spring manage its lifecycle. When the application shuts down, the pool must be disposed/closed properly to release connections and resources.

### 3. Meaning of Pool Limits

Configuration properties serve distinct roles:

| Property | Meaning | When to Adjust |
| --- | --- | --- |
| **initialSize** | Number of connections pre-created when the pool initializes | Increase if immediate readiness is needed, but avoid creating unnecessary connections |
| **maxSize** | Maximum connections the pool can allocate | Set according to the database connection budget and application instance count |
| **maxIdleTime** | Duration a connection can stay idle | Reduce idle connections during low traffic |
| **maxLifeTime** | Maximum lifetime of a connection | Refresh long-lived connections per infrastructure policy |
| **maxAcquireTime** | Maximum wait time to borrow a connection | Prevent requests from waiting on the pool indefinitely |
| **maxCreateConnectionTime** | Maximum time to establish a new connection | Bound wait time when the database or network has issues |

Some pool versions and configurations also support bounding pending acquire requests, validating connection health, and collecting metrics. Property names or overloads may vary by version. Check the exact API for your project's dependencies instead of copying configuration from another version.

**maxAcquireTime** differs from query timeout. Acquire timeout bounds how long to wait for a connection from the pool; query timeout bounds how long a database operation executes after a connection is acquired. HTTP timeout bounds the entire request at the web layer. Distinguish these three thresholds to pinpoint where slowness occurs.

### 4. Calculating System-Wide Connection Budgets

**maxSize** applies to a single pool in a single process. If the application runs multiple replicas, total maximum connections scale with instance count:

\[
\text{Total max connections}
=
\text{maxSize per instance}
\times
\text{number of instances}
\]

For example, if there are four replicas and each allows up to twenty connections, this service alone can open up to eighty connections. The database must also reserve capacity for other services, background jobs, migrations, administration, and headroom.

Never set **maxSize** equal to the database's entire connection limit. Budget across all clients accessing the database, reserve headroom for operations, and prevent services from starving each other of connections.

| Illustrative Parameter | Value |
| --- | ---: |
| Database connection limit | 120 |
| Reserved for admin, migrations, and other tasks | 20 |
| Application budget | 100 |
| Number of application replicas | 5 |
| Initial recommended **maxSize** per replica | 20 |

These numbers only illustrate the budget calculation. Production values must account for actual queries, connection hold times, database limits, and peak load.

### 5. Limiting Concurrent Queries with flatMap

While the pool limits borrowed connections, **flatMap** limits how many inner Publishers are subscribed concurrently within a single subscription. When processing a list of IDs, you can specify concurrency explicitly:

~~~java
import reactor.core.publisher.Flux;

Flux<OrderSummary> summaries =
    Flux.fromIterable(orderIds)
        .flatMap(this::findOrderSummary, 8);
~~~

With concurrency set to eight, one subscription to the pipeline subscribes to at most eight inner lookup operations at a time. When one finishes, the operator subscribes to the next. This avoids firing hundreds of concurrent queries from a single batch operation.

Example query method using Spring **DatabaseClient**:

~~~java
import org.springframework.r2dbc.core.DatabaseClient;
import reactor.core.publisher.Mono;

record OrderSummary(Long id, String status) {}

Mono<OrderSummary> findOrderSummary(Long id) {
    return databaseClient.sql("""
            SELECT id, status
            FROM orders
            WHERE id = :id
            """)
        .bind("id", id)
        .map((row, metadata) -> new OrderSummary(
            row.get("id", Long.class),
            row.get("status", String.class)
        ))
        .one();
}
~~~

**DatabaseClient** interacts with **ConnectionFactory** and manages acquiring/releasing the connection for the operation. In the batch pipeline, **flatMap** bounds how many **findOrderSummary** calls are active from that subscription.

### 6. flatMap Concurrency Is Not an Application-Wide Limit

A common misconception is thinking **flatMap** concurrency applies globally. In reality, it typically applies per subscription. If an endpoint receives thirty concurrent requests and each uses **flatMap(..., 8)**, total concurrent inner Publishers subscribed across the application can be much greater than eight.

For example, thirty requests processing batches simultaneously can generate demand for up to 240 lookups. A pool with **maxSize=20** still grants at most twenty connections at a time; the remaining requests wait on the pool. Thus, these two limits address different scopes:

| Mechanism | Scope | What Is Bounded |
| --- | --- | --- |
| **flatMap(mapper, concurrency)** | Single subscription | Number of inner Publishers concurrently subscribed in that pipeline |
| R2DBC pool **maxSize** | Single pool in one process | Number of connections leased simultaneously by the pool |
| Application-wide limit/bulkhead | Application-designed scope | Number of active database tasks across multiple requests |
| Database connection limit | Entire database or user/database role | Number of accepted database connections |

The pool is the last line of defense for connection count, but it does not necessarily cap waiting requests. If incoming traffic is too high, the acquire queue can grow and drive latency up. When application-wide load limiting is needed, add admission control or a bulkhead at the service layer, and bound the pool's pending acquire queue if supported by your library version.

### 7. Combining Backpressure with Query Concurrency Limits

Backpressure lets downstream request the number of elements it can process. With a finite source, **flatMap** uses demand and concurrency to coordinate inner Publisher creation. Once concurrency is reached, subsequent source elements are held according to the operator's prefetch mechanism until a slot opens.

~~~java
import reactor.core.publisher.Flux;

Flux<ImportResult> importOrders =
    Flux.fromIterable(orderIds)
        .flatMap(
            id -> orderService.importOne(id),
            6,
            1
        );
~~~

In the example:

- **6** bounds the number of active import operations in the subscription.
- **1** is **flatMap**'s prefetch, i.e., the number of elements pre-requested from each inner Publisher as configured on the operator.

Concurrency determines how many inner branches are active; prefetch affects how many elements are pre-requested and potentially buffered. Increasing concurrency can improve throughput when the database has spare capacity, but also increases connection demand and pressure on the database.

Backpressure does not create a global limit across independent subscriptions. Nor can it make a database process faster. Combine demand, pipeline concurrency, and connection limits to throttle load across multiple layers.

### 8. Avoid Holding Connections Longer Than Needed

A connection should only be held for the duration of the query or transaction that needs it. If an application acquires a connection and then performs unrelated work such as external HTTP calls, waiting for user input, or long computations, the connection stays occupied while the database sits unused.

High-level APIs like **DatabaseClient** and Spring Data R2DBC manage the connection lifecycle per operation automatically. When working directly with connections, tie cleanup to the Publisher lifecycle across completion, error, and cancellation:

~~~java
import io.r2dbc.spi.Connection;
import io.r2dbc.spi.ConnectionFactory;
import reactor.core.publisher.Mono;

Mono<ResultSummary> executeWithConnection(
    ConnectionFactory connectionFactory
) {
    return Mono.usingWhen(
        Mono.from(connectionFactory.create()),
        connection -> executeQuery(connection),
        connection -> Mono.from(connection.close())
    );
}
~~~

**usingWhen** acquires the resource on subscription and runs cleanup when the Publisher terminates. In the example, **executeQuery** represents a function executing a query and mapping the result to **Mono<ResultSummary>**. If different cleanup logic is needed for completion, error, and cancellation, use the **usingWhen** overload providing separate cleanup handlers.

Do not store a connection in a shared field or manually share one connection across multiple independent requests. Connections carry transaction state and protocol execution state; let the pool dispense connections per appropriate usage scope.

### 9. Transactions Hold Connections Throughout the Transaction Scope

A reactive transaction typically binds a connection to the Reactor Context within the transaction scope. Database operations participating in the same transaction reuse that bound connection. The connection is only returned to the pool when the transaction finishes and cleanup completes.

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

TransactionalOperator tx =
    TransactionalOperator.create(transactionManager);

Mono<Void> createOrder =
    orderRepository.insert(order)
        .then(inventoryRepository.reserve(order.items()))
        .then(paymentRepository.recordPending(order.id()))
        .as(tx::transactional);
~~~

The example illustrates three operations participating in one transaction. In practice, configure **transactionManager** for the matching **ConnectionFactory** and verify that all repositories participate in that transaction.

A transaction holds a connection longer than a single query. If an HTTP service call or unrelated wait happens inside a transaction, the connection can remain pinned for the entire wait duration. Keep transactions short, wrapping only operations requiring database atomicity.

Do not default to running multiple queries concurrently inside the same transaction/connection using **flatMap**. The driver or database may not support concurrent statements on a single connection; execution order and consistency can also be affected. For dependent operations in the same transaction, prefer sequential chaining via **then**, **concatMap**, or an equivalent sequential pipeline.

### 10. Sizing Concurrency by Connection Hold Time

The number of connections needed depends on concurrent operations and the average time each operation holds a connection. A very fast query can share a small pool across many requests; a slow query or long transaction occupies a connection much longer.

An intuitive throughput-based estimate:

\[
\text{Average active queries}
\approx
\text{Query rate per second}
\times
\text{Connection hold time in seconds}
\]

For example, if the system executes an average of 100 queries per second and each query holds a connection for about 0.1 seconds, the average number of active queries is around 10. This is an average-load estimate; peak hours, latency distributions, and long transactions require additional headroom.

Do not increase pool size to fix every performance issue. If queries are slow due to missing indexes, lock contention, or poor execution plans, adding connections can overload the database further and worsen latency. Optimize queries and transactions before raising limits.

### 11. Timeouts and Connection Wait Queues

When the pool runs out of connections, new requests wait for one to be returned. An overly long wait queue can cause requests to pile up, consume memory, and eventually time out at the HTTP layer.

Establish deliberate bounds:

- **Acquire timeout:** maximum time to wait for a connection from the pool.
- **Connection creation timeout:** maximum time to establish a new connection.
- **Query timeout:** maximum time to wait for a query to finish if supported by the driver/API.
- **Request timeout:** maximum time allowed for the entire request at the web layer.
- **Pending acquire limit:** limit on requests waiting to borrow a connection if supported by the pool version.

Timeouts should be ordered sensibly. For instance, acquire timeout should be shorter than request timeout so the application can return a controlled overload error before the request expires. Query timeout should reflect SLAs and query characteristics; setting it too low can abort valid queries.

When an acquire timeout occurs, distinguish whether the pool was exhausted, the database was unresponsive, or new connections could not be created. Contextual metrics and logs help identify the root cause instead of recording only a generic error.

### 12. Monitoring Pool Health

A well-configured pool must be observed under realistic load. Useful metrics include:

| Metric | Question to Answer |
| --- | --- |
| Connections in use (acquired/active) | Is the pool frequently hitting **maxSize**? |
| Idle connections | Are too many connections idle, or does the pool lack ready connections? |
| Created/allocated connections | Is the pool continuously opening and destroying connections? |
| Pending acquire requests | Is pool saturation occurring? |
| Average and high-percentile acquire time | How long do requests wait to obtain a connection? |
| Acquire timeout count | Are requests being rejected due to failing to acquire a connection? |
| Query and transaction duration | Which operations are holding connections the longest? |
| Connection creation or auth failures | Are there database, network, or credential issues? |

If the pool frequently hits **maxSize** and acquire latency climbs, inspect slow queries, long transactions, excessive concurrency, or an undersized pool. If idle connections stay consistently high, the pool may be over-allocated relative to demand. Never look only at active connections; correlate with query latency, database CPU, lock waits, and timeout rates.

Different r2dbc-pool versions and Spring integrations expose different metrics. Enable metrics according to your version's actual API and feed them into your observability system such as Micrometer when integrated in the project.

### 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Opening a new connection per request without pooling | Increases handshake, auth overhead, and database pressure | Use an R2DBC connection pool |
| Setting **maxSize** equal to the entire database limit | Other services lose connection budget | Calculate totals across all replicas and clients |
| Using unbounded **flatMap** in large batches | One subscription can launch too many concurrent queries | Set appropriate concurrency |
| Treating **flatMap** concurrency as an app-wide limit | Multiple requests multiply concurrent branches | Use pools and bulkheads/admission control |
| Increasing pool size whenever queries are slow | Can overload the database further | Inspect query plans, indexes, locks, and transactions |
| Holding connections during external HTTP calls | Pool exhausts quickly even when DB is mostly idle | Move external work outside transaction/connection scope |
| Sharing one connection across multiple requests | State and transaction contention | Let the pool lease connections per usage scope |
| Omitting acquire timeouts | Requests may wait on the pool indefinitely | Set timeouts and monitor queues |
| Running concurrent statements in one transaction without checking driver support | Protocol errors or unpredictable ordering | Serialize operations on the connection when needed |

### 14. Workflow for Sizing Pool Size and Query Concurrency

When configuring a reactive service accessing a database, follow these steps:

1. Determine the database connection limit and the budget reserved for other applications.
2. Multiply replica count by planned **maxSize** to compute total potential open connections.
3. Measure connection hold times, query durations, and transaction durations.
4. Choose concurrency per batch pipeline based on database load and batch size.
5. Set appropriate acquire timeout, query timeout, and pending acquire queue limits.
6. Keep transactions short and avoid non-database I/O while holding a connection unless necessary.
7. Monitor active, idle, pending acquire, acquire latency, query latency, and timeouts under representative load.
8. Tune each limit based on measurements, then re-verify whenever replica count or workload changes.

In the REACTIVE_PROGRAMMING module, managing pools and concurrent queries connects pipeline backpressure to real database resource limits. Pools limit borrowed connections; concurrency bounds inner Publishers per subscription; admission control protects the whole application under heavy request volume. Combining these bounds with timeouts, short transactions, and metrics keeps throughput stable without pushing excessive pressure onto the database.
