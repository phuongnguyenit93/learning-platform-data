# R2DBC: Connecting, Querying, and Mapping Results as Streams

Reactive applications need to access databases without blocking threads while waiting for I/O. Traditional JDBC typically executes queries synchronously: the thread calling `executeQuery()` must wait for the database to return results. R2DBC (*Reactive Relational Database Connectivity*) provides an SPI for accessing relational databases using Reactive Streams publishers. In Spring, `DatabaseClient`, Spring Data R2DBC, and `R2dbcEntityTemplate` help build queries, map data rows, and combine database operations with `Mono` or `Flux`.

The `REACTIVE_PROGRAMMING` module focuses on asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; it also practices `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. This lesson presents how to configure an R2DBC connection, query one or many rows, map results, manage reactive transactions, and control resources when processing data as a stream.

## 1. Where Does R2DBC Differ from JDBC?

JDBC provides a familiar blocking API: the application opens a `Connection`, creates a `Statement`, runs a query, and reads a `ResultSet` on the calling thread. This fits synchronous applications, but if used directly on WebFlux's event loop, threads serving many requests can be held while the database responds.

R2DBC defines an asynchronous API based on Reactive Streams. Acquiring a connection, executing a statement, and reading results are represented by publishers. Subscribers receive data according to demand and can cancel subscriptions when results are no longer needed.

| Aspect | JDBC | R2DBC |
|---|---|---|
| Acquiring connection | Synchronous API returning `Connection`. | `ConnectionFactory.create()` returns `Publisher<Connection>`. |
| Executing query | `Statement.executeQuery()` returns `ResultSet`. | `Statement.execute()` returns a publisher of `Result`s. |
| Reading rows | Synchronous loop over `ResultSet`. | Results can be transformed into a publisher of rows. |
| Waiting for I/O | Calling thread is typically blocked. | API is designed so threads do not need to be held while waiting for I/O. |
| Backpressure | No Reactive Streams contract in the JDBC API. | Publisher and subscriber coordinate demand per Reactive Streams. |
| Spring integration | JDBC, `JdbcTemplate`, synchronous transaction manager. | `DatabaseClient`, Spring Data R2DBC, `R2dbcTransactionManager`. |

R2DBC does not automatically make database queries faster. It changes how the application waits for I/O and coordinates results. Performance still depends on the database, driver, query plan, connection pool, indexes, and how the pipeline consumes data.

### When to Choose R2DBC?

R2DBC fits when an application already uses WebFlux/Reactor and needs to keep the I/O path asynchronous down to the database. It is also useful for multi-row read streams, where results can be processed incrementally according to demand.

JDBC can still be appropriate for blocking applications, synchronous batch jobs, or libraries that only support JDBC. Do not switch to R2DBC simply to use an API with a `Reactive` suffix; evaluate driver support, required database features, transactions, migrations, observability, and operational readiness.

## 2. Configuring the Driver and `ConnectionFactory`

The R2DBC SPI uses `ConnectionFactory` as the entry point for creating connections. Each database requires a corresponding R2DBC driver, such as PostgreSQL, MariaDB, MySQL, SQL Server, or H2. Dependencies must match the database and Spring/R2DBC version in the project.

A typical URL configuration looks like:

```text
r2dbc:postgresql://db-host:5432/orders
```

In a Spring Boot application, configuration is commonly placed in `application.yml`:

```yaml
spring:
  r2dbc:
    url: r2dbc:postgresql://localhost:5432/orders
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
```

Credentials should be sourced from environment variables or a secret manager. Do not hardcode real passwords in source control, logs, or shared examples.

When not using Spring Boot auto-configuration, you can create a `ConnectionFactory` directly:

```java
ConnectionFactory connectionFactory = ConnectionFactories.get(
    ConnectionFactoryOptions.builder()
        .option(ConnectionFactoryOptions.DRIVER, "postgresql")
        .option(ConnectionFactoryOptions.HOST, "localhost")
        .option(ConnectionFactoryOptions.PORT, 5432)
        .option(ConnectionFactoryOptions.DATABASE, "orders")
        .option(ConnectionFactoryOptions.USER, dbUsername)
        .option(ConnectionFactoryOptions.PASSWORD, dbPassword)
        .build()
);
```

`ConnectionFactories.get(...)` finds a matching driver for the connection options. The driver handles protocol communication with the database. In a Spring application, it is usually best to let the framework manage the `ConnectionFactory` and related beans so the transaction manager, repositories, and clients share the configuration.

### Connection Pool

Opening a new network connection for every operation can be expensive. In production, applications typically use an R2DBC connection pool to reuse connections. The pool needs appropriate limits on size, connection acquisition wait time, idle time, and validation policies.

A pool does not infinitely scale database capacity. If the pool allows too many concurrent connections, the database can spend excessive resources managing sessions, locks, and running queries. Set limits based on database capacity and the total number of application instances, not just a single instance.

A connection currently in use by a query or transaction should not be arbitrarily shared across multiple independent processing flows. Let `DatabaseClient` or the transaction manager handle acquiring and releasing connections per operation scope.

## 3. Querying with Spring `DatabaseClient`

`DatabaseClient` provides a fluent API for constructing SQL, binding parameters, mapping rows, and choosing how to retrieve results. It is a good choice when explicit SQL is needed while keeping results in reactive form.

```java
@Repository
class CustomerQueries {
    private final DatabaseClient databaseClient;

    CustomerQueries(DatabaseClient databaseClient) {
        this.databaseClient = databaseClient;
    }

    Mono<Customer> findById(long id) {
        return databaseClient.sql("""
                SELECT id, email, display_name
                FROM customer
                WHERE id = :id
                """)
            .bind("id", id)
            .map((row, metadata) -> new Customer(
                row.get("id", Long.class),
                row.get("email", String.class),
                row.get("display_name", String.class)
            ))
            .one();
    }
}
```

Key steps:

1. `sql(...)` creates an SQL operation.
2. `bind(...)` binds values to named parameters.
3. `map((row, metadata) -> ...)` transforms each row into a domain object.
4. `one()` requires at most one row and returns `Mono<Customer>`.

Named parameters like `:id` make SQL queries easier to read. `DatabaseClient` translates named parameters into the placeholders used by the driver. Never concatenate user input directly into SQL strings; parameter binding helps prevent SQL injection and handles values according to driver rules.

### Binding Null Values

If a parameter can be null, do not call `bind(name, null)`. Use `bindNull(name, Type.class)` to declare the type of the null parameter:

```java
DatabaseClient.GenericExecuteSpec spec = databaseClient
    .sql("INSERT INTO customer (email, display_name) VALUES (:email, :name)")
    .bind("email", email);

if (displayName == null) {
    spec = spec.bindNull("name", String.class);
} else {
    spec = spec.bind("name", displayName);
}

Mono<Long> inserted = spec.fetch().rowsUpdated();
```

Declaring the type informs the driver of the SQL type to use for the null value. The Java type must be compatible with the column type and the driver's conversion capabilities.

### `one()`, `first()`, and `all()`

`DatabaseClient` provides different ways to consume results:

| Method | Return Type | Semantics |
|---|---|---|
| `one()` | `Mono<T>` | Requires at most one row; emits an error if the query returns more than one row. |
| `first()` | `Mono<T>` | Takes the first row if present; remaining rows are not forwarded downstream. |
| `all()` | `Flux<T>` | Emits the query result rows as a stream. |
| `rowsUpdated()` | `Mono<Long>` | Emits the number of rows affected by a write operation. |

If a query can return multiple rows but business logic only needs any one row, `first()` may fit. However, if a deterministic result is needed, add an explicit `ORDER BY`. SQL does not guarantee row order without `ORDER BY`.

`one()` is useful when querying by a unique key and wanting to catch violated data assumptions. If a column is expected to be unique but the query returns two rows, the error from `one()` exposes the issue instead of silently picking a row.

## 4. Mapping Data Rows to Domain Objects

The R2DBC SPI represents a row with `Row` and metadata with `RowMetadata`. `DatabaseClient.map(...)` lets you map each row to the Java type used by the application.

Example mapping data types and null values:

```java
record OrderRow(
    Long id,
    String orderNumber,
    BigDecimal total,
    Instant createdAt,
    String note
) {}

Flux<OrderRow> findRecentOrders() {
    return databaseClient.sql("""
            SELECT id, order_number, total, created_at, note
            FROM orders
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """)
        .bind("limit", 100)
        .map((row, metadata) -> new OrderRow(
            row.get("id", Long.class),
            row.get("order_number", String.class),
            row.get("total", BigDecimal.class),
            row.get("created_at", Instant.class),
            row.get("note", String.class)
        ))
        .all();
}
```

Notes when mapping:

- Column names in `row.get(...)` must match the column names or aliases returned by the query.
- Nullable values can return `null`; the record/domain constructor must accept or handle that case.
- Java types must be compatible with the driver's data types and codecs. Not all databases map the same SQL type to the same Java type.
- For JSON, enum, UUID, or database-specific types, corresponding codecs or converters may be needed.
- Fetch only the columns you need to reduce network transfer and mapping overhead.

Do not execute another query or make a network service call inside a synchronous per-row mapper. A mapper should be a lightweight transformation step. If asynchronous enrichment is needed, move to an operator after mapping:

```java
Flux<OrderView> views = findRecentOrders()
    .flatMap(order -> customerService.findById(order.customerId())
        .map(customer -> new OrderView(order, customer))
    , 8);
```

In the example, `flatMap` concurrency is limited to eight inner publishers. If output order must match query order, consider `flatMapSequential` or `concatMap`.

## 5. Querying Multiple Rows and Processing as a Stream

When a query returns multiple rows, `all()` provides a `Flux<T>`. Subscribers can request data by demand and process each row as the publisher emits it.

```java
Flux<Customer> activeCustomers() {
    return databaseClient.sql("""
            SELECT id, email, display_name
            FROM customer
            WHERE status = :status
            ORDER BY id
            """)
        .bind("status", "ACTIVE")
        .map((row, metadata) -> new Customer(
            row.get("id", Long.class),
            row.get("email", String.class),
            row.get("display_name", String.class)
        ))
        .all();
}
```

You can then chain reactive processing steps:

```java
Mono<Long> countProcessed = activeCustomers()
    .filter(customer -> customer.email() != null)
    .concatMap(customer -> customerService.refreshProfile(customer))
    .count();
```

`concatMap` preserves processing order and only starts the next inner publisher after the current one completes. If operations are independent and the downstream database/service can handle parallel load, use `flatMap` with bounded concurrency.

### `Flux` Does Not Mean Every Driver Always Streams Row by Row from the Server

An API returning `Flux<T>` lets the application consume results under the reactive contract. However, actual streaming behavior still depends on the driver, database protocol, fetch size, cursor, and configuration. A driver may fetch in batches or keep part of the data in memory before emitting downstream.

When querying large datasets, check driver documentation and configure fetching appropriately. Do not assume `all()` always means the database sends only one row per request. Also, avoid `collectList()` on unbounded results because it collects all rows into memory before emitting a list.

### Keyset Pagination for Large Datasets

For large tables, pagination with a high `OFFSET` can be expensive because the database still has to walk through many rows before the target position. Keyset pagination uses the last value of the previous page to fetch the next page:

```java
Flux<OrderRow> nextPage(long afterId, int pageSize) {
    return databaseClient.sql("""
            SELECT id, order_number, total
            FROM orders
            WHERE id > :afterId
            ORDER BY id
            LIMIT :pageSize
            """)
        .bind("afterId", afterId)
        .bind("pageSize", pageSize)
        .map((row, metadata) -> new OrderRow(
            row.get("id", Long.class),
            row.get("order_number", String.class),
            row.get("total", BigDecimal.class),
            null,
            null
        ))
        .all();
}
```

The example assumes `id` increases monotonically and is a unique sort key. If ordering relies on multiple columns, the cursor must include all required columns to construct the next condition without skipping or duplicating rows. Keyset pagination fits batch scanning and can be chained using `expand` or a reactive control loop, though data boundaries must be considered when the table continues changing during reads.

## 6. Write Operations and Affected Row Counts

`rowsUpdated()` returns a `Mono<Long>` indicating the number of rows affected by a write statement. This is a useful signal for checking the result of an insert, update, or delete.

```java
Mono<Long> updateCustomerEmail(long id, String email) {
    return databaseClient.sql("""
            UPDATE customer
            SET email = :email
            WHERE id = :id
            """)
        .bind("email", email)
        .bind("id", id)
        .fetch()
        .rowsUpdated();
}
```

The application can validate the updated row count:

```java
Mono<Void> changeEmail(long id, String email) {
    return updateCustomerEmail(id, email)
        .flatMap(updated -> {
            if (updated != 1L) {
                return Mono.error(new IllegalStateException(
                    "Expected one customer row, updated " + updated
                ));
            }
            return Mono.empty();
        });
}
```

When updating by primary key, a row count other than 1 can indicate a missing record or a violated data assumption. For bulk update statements, a row count greater than one may be expected. Validation rules must reflect business semantics.

### Inserts and Generated Values

Support for returning generated keys depends on the database and driver. With `DatabaseClient`, you can use `filter` or the generated values API provided by your Spring and driver versions. When portability is needed, check the driver documentation for `RETURNING` syntax or generated value support.

PostgreSQL example:

```java
Mono<Long> insertOrder(String orderNumber, BigDecimal total) {
    return databaseClient.sql("""
            INSERT INTO orders (order_number, total)
            VALUES (:number, :total)
            RETURNING id
            """)
        .bind("number", orderNumber)
        .bind("total", total)
        .map((row, metadata) -> row.get("id", Long.class))
        .one();
}
```

`RETURNING` is PostgreSQL syntax; do not assume every relational database management system supports it. If multiple databases need to be supported, place the differences inside the respective repository/adapter.

## 7. Using Spring Data R2DBC Repositories

When data operations fit CRUD and entity conventions, Spring Data R2DBC can reduce boilerplate SQL and manual mappers.

```java
@Table("customer")
public class CustomerEntity {
    @Id
    private Long id;
    private String email;
    private String displayName;
    private String status;

    // constructors, getters and setters
}

public interface CustomerRepository
        extends ReactiveCrudRepository<CustomerEntity, Long> {

    Flux<CustomerEntity> findByStatus(String status);

    Mono<CustomerEntity> findByEmail(String email);
}
```

`ReactiveCrudRepository` provides CRUD operations returning `Mono` or `Flux`. Query methods can be derived from method names if the query expression is supported by Spring Data. For complex queries or when explicit SQL control is needed, you can use `@Query` or `DatabaseClient`.

Service example:

```java
@Service
class CustomerService {
    private final CustomerRepository repository;

    CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    Flux<CustomerEntity> activeCustomers() {
        return repository.findByStatus("ACTIVE");
    }

    Mono<CustomerEntity> rename(long id, String name) {
        return repository.findById(id)
            .switchIfEmpty(Mono.error(
                new CustomerNotFoundException(id)
            ))
            .map(customer -> {
                customer.setDisplayName(name);
                return customer;
            })
            .flatMap(repository::save);
    }
}
```

`findById` returns `Mono.empty()` if not found. `switchIfEmpty` turns the empty case into a domain error. `flatMap(repository::save)` chains the asynchronous save operation into the pipeline.

### `save` Is Not Always Just an INSERT

Spring Data R2DBC uses entity information and new/existing state to decide whether to insert or update according to version and entity rules. For entities with generated IDs, understand how newness is detected; when explicit control is needed, use `Persistable` or an appropriate ID strategy. Do not assume every `save` call always creates a new row.

## 8. Using `R2dbcEntityTemplate` for Flexible Entity Operations

`R2dbcEntityTemplate` provides a fluent API for entity queries and operations without creating repository methods for every case.

```java
Flux<CustomerEntity> findActiveCustomers(R2dbcEntityTemplate template) {
    Query query = Query.query(
        Criteria.where("status").is("ACTIVE")
    ).sort(Sort.by(Sort.Order.asc("id")));

    return template.select(query, CustomerEntity.class);
}
```

You can use `insert`, `update`, `delete`, and corresponding query APIs to manipulate entities. `R2dbcEntityTemplate` fits when you want Spring Data's mapping metadata but need dynamic queries or more flexible operations than repositories provide.

Choosing a tool by abstraction level:

| Tool | When Appropriate |
|---|---|
| `ReactiveCrudRepository` | Common CRUD and query methods, clean repository API. |
| `R2dbcEntityTemplate` | Dynamic queries, flexible entity operations, still using mapping metadata. |
| `DatabaseClient` | Explicit SQL, complex joins/aggregations, or direct statement control needed. |
| Direct R2DBC SPI | Low-level adapters, specific driver features, or manual connection/statement management needed. |

Avoid mixing multiple data access layers in the same method without a clear reason. Choosing one appropriate abstraction keeps transactions, mapping, and testing more consistent.

## 9. Managing Connections and Results at the R2DBC SPI Level

In most Spring applications, `DatabaseClient` and repositories manage connections per operation. When writing low-level adapters, remember that `ConnectionFactory.create()` returns a publisher and `Connection.close()` is also a publisher. Never open a connection and skip closing it.

Example reading a single row using the SPI and managing the connection with `Mono.usingWhen`:

```java
Mono<Customer> findOne(ConnectionFactory factory, long id) {
    return Mono.usingWhen(
        Mono.from(factory.create()),
        connection -> Mono.from(
                connection.createStatement(
                    "SELECT id, email FROM customer WHERE id = $1"
                )
                .bind(0, id)
                .execute()
            )
            .flatMap(result -> Mono.from(result.map((row, metadata) ->
                new Customer(
                    row.get("id", Long.class),
                    row.get("email", String.class)
                )
            ))),
        connection -> Mono.from(connection.close()),
        (connection, error) -> Mono.from(connection.close()),
        connection -> Mono.from(connection.close())
    );
}
```

This example illustrates the key points:

- `Mono.from(factory.create())` acquires a connection from the factory.
- `createStatement(...).bind(0, id)` creates a statement and binds a positional parameter.
- `execute()` returns a publisher of `Result`s.
- `Result.map(...)` maps a row into an object.
- `usingWhen` closes the connection on complete, error, and cancel.

Placeholder syntax and binding depend on the driver. The example uses `$1` in PostgreSQL style. For queries returning multiple rows, use `Flux.usingWhen` and convert `Result.map(...)` into a `Flux`; ensure the result is consumed properly and the connection is only closed after the result-reading publisher completes or is canceled.

In typical Spring application code, prefer `DatabaseClient` or Spring Data because they reduce the risk of mishandling connections and transactions. Only use the SPI directly when lower-level control is required and you understand the lifecycle of `Connection`, `Statement`, and `Result`.

## 10. Reactive Transactions with `R2dbcTransactionManager`

Reactive transactions need to coordinate connections and transaction state along the subscription context. Spring provides `R2dbcTransactionManager` to manage transactions for a `ConnectionFactory`, and `TransactionalOperator` to compose transactions with `Mono`/`Flux`.

```java
@Configuration
class DatabaseConfiguration {
    @Bean
    R2dbcTransactionManager transactionManager(
            ConnectionFactory connectionFactory) {
        return new R2dbcTransactionManager(connectionFactory);
    }

    @Bean
    TransactionalOperator transactionalOperator(
            R2dbcTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
```

A service can place multiple database operations inside the same transaction:

```java
Mono<OrderEntity> createOrder(
        OrderEntity order,
        TransactionalOperator tx,
        OrderRepository orderRepository,
        InventoryRepository inventoryRepository) {

    Mono<OrderEntity> work = orderRepository.save(order)
        .flatMap(saved -> inventoryRepository.reserve(
                saved.getProductId(), saved.getQuantity()
            )
            .thenReturn(saved)
        );

    return tx.transactional(work);
}
```

`tx.transactional(work)` coordinates the transaction for the publisher. If the publisher completes normally, the transaction is committed; if it emits an error, the transaction is rolled back according to the transaction manager's mechanism. Repositories must participate in the same transaction manager and `ConnectionFactory` to share the transaction context.

### Reactive Transactions Do Not Rely on ThreadLocal Like Imperative Transactions

In a reactive pipeline, signals can traverse multiple threads. Transaction state is attached to the Reactor Context via Spring's management mechanism rather than relying on all steps always running on the same thread. Therefore, keep operations in the same publisher chain and avoid nested manual subscriptions or calling `block()` inside a transaction.

Avoid:

```java
Mono<OrderEntity> unsafe = tx.transactional(
    orderRepository.save(order)
        .doOnNext(saved -> inventoryRepository
            .reserve(saved.getProductId(), saved.getQuantity())
            .block())
);
```

`block()` creates a separate subscription and breaks the reactive transaction chain. Use `flatMap`, `then`, or an appropriate operator to chain subsequent operations.

### Transactions Must Be Short and Cover Only Atomic Work

Do not hold a transaction open while calling slow network APIs or waiting for users. A long transaction holds connections and possibly locks, reducing throughput and increasing timeout risk. If a workflow needs to call an external service and then update the database, consider sagas, outbox/inbox, or compensating workflows instead of holding a database transaction across network calls.

## 11. Database Error Handling and Conditional Retries

R2DBC errors can stem from connectivity, timeouts, constraint violations, SQL syntax, mapping, or transactions. Classify errors before choosing an operator.

```java
Mono<Customer> loadCustomer(long id) {
    return customerRepository.findById(id)
        .switchIfEmpty(Mono.error(new CustomerNotFoundException(id)))
        .onErrorMap(R2dbcTransientResourceException.class,
            error -> new DatabaseUnavailableException(error));
}
```

`onErrorMap` translates technical errors into application-level errors. Do not map every exception to the same generic error if you need to distinguish not found, constraint violation, and database unavailable.

### Retries Are Only Safe When Operations Are Repeatable

A read query can usually be retried on transient connection errors. A write command might already have been executed by the database while the response was lost; blind retries can create duplicate records or repeat side effects.

```java
Mono<Customer> readWithRetry(long id) {
    return customerRepository.findById(id)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientDatabaseFailure));
}
```

For write operations, use idempotency keys, unique constraints, or appropriate transaction boundaries before retrying. Retries must bound attempts, use backoff, and avoid retrying permanent data errors such as constraint violations.

### Do Not Hide Errors with Empty Values

`onErrorResume(error -> Mono.empty())` turns an error into an empty completion. This can mislead callers into thinking no data exists or that the operation succeeded without a result. Only use an empty fallback when business logic explicitly defines that the error can be ignored.

## 12. Backpressure, Streaming, and Database Resources

A `Flux<Row>` can emit many rows on demand, yet the query still holds a connection while results are being consumed. If downstream processes slowly, the connection may be held longer than expected.

Guidelines:

- Select only required columns instead of `SELECT *`.
- Apply filtering, sorting, and limits in SQL to reduce data transferred to the application.
- Read in batches or use keyset pagination for large datasets.
- Avoid `collectList()` if the row count has no clear upper bound.
- Do not call slow network APIs while holding a cursor/connection if it can be split into a separate stage.
- Limit concurrency of parallel queries according to the connection pool and database capacity.
- Set timeouts for queries and connection acquisition wait times.
- Monitor pool usage, query latency, borrowed connections, and per-row processing time.

Example limiting concurrent queries:

```java
Flux<CustomerSummary> summaries = customerIds.flatMap(
    id -> customerRepository.findById(id)
        .map(this::toSummary),
    12
);
```

A concurrency of 12 means at most 12 inner publishers are active via `flatMap`. The right value depends on pool size, connections reserved for other flows, query duration, and database limits. Do not set concurrency equal to pool size while forgetting that health checks, other transactions, and other requests also need connections.

### Backpressure Does Not Replace Query Limits

Backpressure regulates element emission and consumption inside the pipeline. It does not automatically bound query cost, the number of rows the database must scan, or how much data the driver has already fetched. Optimize SQL, indexes, fetch strategy, and pagination alongside demand.

## 13. Do Not Mix Blocking JDBC into an R2DBC Pipeline

R2DBC only retains its non-blocking benefits if the entire I/O path is free from synchronous blocking APIs. If one step still requires JDBC or a blocking library, isolate it on `Schedulers.boundedElastic()`.

```java
Mono<LegacyCustomer> loadLegacyCustomer(long id) {
    return Mono.fromCallable(() -> jdbcDao.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

Do not run JDBC on the event loop or `Schedulers.parallel()`. Do not use `block()` to bridge JDBC with R2DBC. When possible, migrate that data access to a reactive driver to keep the pipeline non-blocking end to end.

## 14. Testing Queries and Mapping with `StepVerifier`

Because repositories and `DatabaseClient` return publishers, service logic can be tested with `StepVerifier`. Unit tests typically mock repositories to verify how the pipeline handles results, empty, and errors.

Example testing a result:

```java
when(customerRepository.findById(42L))
    .thenReturn(Mono.just(new CustomerEntity(42L, "a@example.test")));

StepVerifier.create(customerService.loadCustomer(42L))
    .assertNext(customer -> {
        assertEquals(42L, customer.getId());
        assertEquals("a@example.test", customer.getEmail());
    })
    .verifyComplete();
```

Testing the not-found case:

```java
when(customerRepository.findById(99L))
    .thenReturn(Mono.empty());

StepVerifier.create(customerService.loadCustomer(99L))
    .expectError(CustomerNotFoundException.class)
    .verify();
```

Testing real SQL mapping requires an R2DBC-compatible test database, such as Testcontainers with the matching database image or H2 R2DBC if the syntax and features used are compatible. Mocked unit tests cannot catch column name errors, parameter binding issues, data type mismatches, SQL dialect errors, or real transaction behavior.

### Cases to Test

- Queries returning exactly one row, zero rows, and more than one row when using `one()`.
- `first()` selecting rows according to a deterministic `ORDER BY`.
- `all()` emitting the expected number of rows without unintentionally buffering all data.
- Null parameters bound via `bindNull` with the right type.
- SQL types correctly mapped to Java types, including timestamps, decimals, UUIDs, and enums if used.
- `rowsUpdated()` returning expected row counts for update/delete conditions.
- Transactions committing on success and rolling back on error.
- Retries applying only to transient errors without repeating unintended side effects.
- Cancellation stopping result consumption and returning the connection to the pool.
- Query timeouts and connection acquisition timeouts handled properly.

For transaction tests, verify database state after the transaction finishes, not just that the publisher emits complete. For cancellation tests, observe the connection pool or resources to confirm connections are returned.

## 15. Practical Scenario: Reading Orders and Totals as a Stream

An API needs to return a list of recent orders along with their total amounts. You can let the database perform the join and aggregation instead of loading each table and issuing multiple separate queries:

```java
record OrderSummary(
    Long orderId,
    String orderNumber,
    BigDecimal total,
    Instant createdAt
) {}

Flux<OrderSummary> recentOrderSummaries(int limit) {
    return databaseClient.sql("""
            SELECT o.id AS order_id,
                   o.order_number,
                   COALESCE(SUM(l.quantity * l.unit_price), 0) AS total,
                   o.created_at
            FROM orders o
            LEFT JOIN order_line l ON l.order_id = o.id
            GROUP BY o.id, o.order_number, o.created_at
            ORDER BY o.created_at DESC, o.id DESC
            LIMIT :limit
            """)
        .bind("limit", limit)
        .map((row, metadata) -> new OrderSummary(
            row.get("order_id", Long.class),
            row.get("order_number", String.class),
            row.get("total", BigDecimal.class),
            row.get("created_at", Instant.class)
        ))
        .all();
}
```

The API can expose the result as a reactive response:

```java
@GetMapping("/orders/recent")
Flux<OrderSummary> recentOrders(
        @RequestParam(defaultValue = "50") int limit) {
    int safeLimit = Math.min(Math.max(limit, 1), 200);
    return orderQueries.recentOrderSummaries(safeLimit);
}
```

`limit` is bounded in the application and bound into the query. SQL join and aggregation reduce database round trips compared to N+1 queries. `Flux` lets the server stream results; page size still needs bounds to protect the database and application.

If an API needs a consistent transaction across multiple queries, place the database publishers inside the same `TransactionalOperator`. If there is only a single read query, an explicit transaction is usually unnecessary unless business isolation requirements demand it.

## 16. Checklist for Building R2DBC Data Access

- Choose an R2DBC driver compatible with your database and framework version.
- Manage URLs, usernames, and passwords through secure configuration.
- Configure the connection pool with limits based on total database load.
- Use `DatabaseClient`, `ReactiveCrudRepository`, or `R2dbcEntityTemplate` according to the query control needed.
- Bind all input values; use `bindNull` for typed null parameters.
- Choose `one()`, `first()`, `all()`, or `rowsUpdated()` based on cardinality and result semantics.
- Add `ORDER BY` when row order matters.
- Map each row using a lightweight mapper; avoid other I/O inside the mapper.
- Handle large datasets via streaming, batching, or keyset pagination; avoid collecting everything into a list.
- Use `usingWhen` if managing connections directly at the SPI; ensure cleanup on complete, error, and cancel.
- Use `R2dbcTransactionManager`/`TransactionalOperator` for reactive transactions.
- Keep transactions short; do not call `block()` or nested `subscribe()` inside transactions.
- Classify database errors; retry with limits and only on operations safe to repeat.
- Bound concurrency according to pool size and database capacity.
- Do not run blocking JDBC on the event loop; isolate legacy I/O on `boundedElastic`.
- Test both publisher logic and real SQL using an R2DBC-compatible database.

R2DBC brings relational database access into the Publisher–Subscriber model so applications can compose queries, mapping, and transactions with `Mono`/`Flux`. `DatabaseClient` and Spring Data R2DBC manage most of the connection lifecycle, while `usingWhen` fits direct SPI usage. By combining demand, bounded queries, connection pools, reactive transactions, and testing against a real database, pipelines can process data asynchronously while maintaining resource control and consistency.
