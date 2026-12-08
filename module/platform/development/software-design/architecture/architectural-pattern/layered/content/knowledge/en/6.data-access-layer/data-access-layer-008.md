# Managing Connection, Session, and Data Access Resource Lifecycles

The data access layer works with resources that carry significant lifecycles and costs: JDBC database connections, statements and result sets, ORM sessions, persistence contexts, and transactions. These resources must be acquired or borrowed at the right time, used within an appropriate scope, and released properly. A query can return the right result and still destabilize the application if connections are not returned to the pool, sessions are used concurrently, or transactions hold connections too long.

In the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` — learning software organization with layered architecture — this lesson focuses on managing resource lifecycles in the data access layer. The goal is to understand who owns each resource, when resources are allocated and released, how Spring manages them across transactions, and how to diagnose issues such as connection leaks or connection pool exhaustion.

## 1. Which Resources Require Lifecycle Management?

Data access APIs involve several distinct resources. They are related, but not synonymous:

| Resource | Role | Typical lifecycle |
|---|---|---|
| `DataSource` | Supplies JDBC connections; usually represents a connection pool | Configured and used throughout the application's lifetime |
| `Connection` | Represents a logical connection borrowed to perform JDBC operations | Borrowed from `DataSource`, used for an operation scope or transaction, then closed/returned |
| `Statement` / `PreparedStatement` | Executes SQL statements on a connection | Created for the needed operation, closed after use |
| `ResultSet` | Reads result rows of a query | Opened when executing a query, closed after reading finishes |
| JPA `EntityManager` | Manages entities and the persistence context | Usually bound to a unit of work or transaction according to configuration |
| Hibernate `Session` | Hibernate-specific API for working with the persistence context | Opened, used, and closed per chosen scope; usually managed by Spring in Spring apps |
| Transaction | Defines a group of operations that commit or roll back together | Begins before transactional operations and ends with commit/rollback |

`DataSource` is typically a shared object, whereas `Connection` is a resource borrowed from it. `EntityManager` and Hibernate `Session` manage object state within a persistence context; they are not connection pools. A transaction is the atomic boundary of data work, not another kind of connection.

An overall view:

```mermaid
flowchart TD
    APP[Application / application layer] --> DS[DataSource]
    DS --> POOL[Connection pool]
    POOL --> C[Borrowed Connection]
    C --> ST[Statement / PreparedStatement]
    ST --> RS[ResultSet]
    APP --> EM[EntityManager / Hibernate Session]
    EM --> PC[Persistence context]
    EM --> C
    TX[Transaction manager] -. coordinates boundary .-> EM
    TX -. coordinates boundary .-> C
```

The diagram illustrates conceptual relationships. With JPA, the application usually works through `EntityManager`; the ORM provider acquires and uses a JDBC connection underneath. With direct JDBC, application or framework code accesses `Connection` via `DataSource`.

## 2. JDBC Connection Lifecycle

A basic JDBC operation typically follows these steps:

1. Obtain a `Connection` from the `DataSource`.
2. Create a `PreparedStatement` or `Statement`.
3. Execute SQL and read `ResultSet` if applicable.
4. Close `ResultSet` and the statement when done.
5. Close `Connection` to return the resource to its allocator.

Plain JDBC example:

```java
public Optional<CustomerRow> findCustomer(
        DataSource dataSource, UUID customerId) throws SQLException {

    String sql = "select id, display_name from customer where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setObject(1, customerId);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                return Optional.empty();
            }

            return Optional.of(new CustomerRow(
                resultSet.getObject("id", UUID.class),
                resultSet.getString("display_name")
            ));
        }
    }
}

public record CustomerRow(UUID id, String displayName) {}
```

`try-with-resources` guarantees resources are closed whether the block completes normally or throws an exception. With a connection pool, calling `Connection.close()` on a pooled wrapper typically returns the logical connection to the pool for reuse; it does not necessarily close the physical socket immediately. When obtaining a connection directly from a driver without a pool, `close()` normally closes the physical connection.

Do not hold onto a `ResultSet` or `Statement` for use after the connection has been closed or returned to the pool. These objects depend on the connection and query execution scope.

### Why Must All Three Resource Types Be Closed?

A `ResultSet` may hold server-side cursors or resources. A `Statement` may hold execution state, parameters, or buffers. A `Connection` occupies a pool slot and can hold a database transaction or session. Neglecting to close any of them can gradually accumulate open cursors, statements, or occupied connections.

Closing resources in reverse order of opening is an easy rule to remember: close the result set, close the statement, then return the connection. `try-with-resources` enforces that order automatically when declared as shown above.

## 3. Connection Pools and Borrowed Connections

Establishing a physical database connection takes time and resources. A connection pool maintains a set of connections that multiple operations borrow and return, rather than opening and tearing down a new socket per request.

In Spring Boot, `DataSource` is typically configured to use HikariCP when dependencies and configuration match. Calling `dataSource.getConnection()` gives the application a pool-managed logical connection. Calling `close()` returns the connection to the pool once the pool or transaction manager finishes any required cleanup.

```mermaid
flowchart TD
    A[Request A] --> B[Borrow connection]
    C[Request B] --> D[Borrow connection]
    E[Request C] --> F[Wait if pool slots exhausted]
    B --> P[(Connection pool)]
    D --> P
    P --> DB[(Database connections)]
    B --> G[Return connection]
    D --> H[Return connection]
    G --> P
    H --> P
    P --> F
```

A connection pool bounds concurrent connections from the application to the database. If a pool has 20 connections currently borrowed, the next request must wait until a connection is returned or times out. Thus, a pool does not make resources infinite; it controls resource usage and enables connection reuse.

### Common Pool Parameters

With HikariCP in Spring Boot, common properties include:

| Property | Meaning | Considerations |
|---|---|---|
| `maximum-pool-size` | Maximum connections the pool can manage | Must fit the database's connection limit and total application instances |
| `minimum-idle` | Target number of idle connections to maintain | Affects responsiveness and baseline reserved resources |
| `connection-timeout` | Maximum wait time to borrow a connection from the pool | Set according to latency targets and application timeout policy |
| `idle-timeout` | Time before idle connections above minimum can be retired | Aligns with how the pool maintains idle connections |
| `max-lifetime` | Maximum lifetime of a connection in the pool | Should be shorter than lifetime limits enforced by the database or network infrastructure |
| `leak-detection-threshold` | Threshold for logging when a connection stays borrowed too long | Useful for investigating suspected leaks; does not fix leaks automatically |

Example configuration in `application.yml`:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 16
      minimum-idle: 4
      connection-timeout: 30000
      idle-timeout: 600000
      max-lifetime: 1800000
      leak-detection-threshold: 60000
```

These numbers illustrate syntax only, not a universal recommendation for every system. Measure real workloads, check database limits, instance counts, and connection hold durations. For example, if each instance has a max pool size of 16 and 8 instances are deployed, the system can request up to 128 connections from the database for this application alone, excluding workers or other services.

Increasing `maximum-pool-size` does not always increase throughput. Too many concurrent queries can overload the database, lengthening query execution times and holding pool slots even longer. Monitor active/idle connections, waiting threads, acquisition time, and SQL execution time before tuning.

## 4. Transactions Determine Connection Usage Scope

A transaction groups data operations that must succeed or fail together. In Spring applications, `@Transactional` typically declares transaction boundaries at the appropriate application or service layer. The transaction manager coordinates with JDBC or JPA to acquire, bind, and release resources as configured.

For example, transferring funds must debit the source account and credit the destination account in the same transaction:

```java
@Service
@RequiredArgsConstructor
class TransferService {
    private final AccountRepository accountRepository;

    @Transactional
    public void transfer(UUID fromId, UUID toId, Money amount) {
        Account source = accountRepository.findById(fromId)
            .orElseThrow(AccountNotFoundException::new);
        Account destination = accountRepository.findById(toId)
            .orElseThrow(AccountNotFoundException::new);

        source.debit(amount);
        destination.credit(amount);
    }
}
```

When the method is invoked through Spring's transaction proxy, the transaction manager starts or joins a transaction according to configured propagation. Repository operations participate in that same transaction; when the method returns normally, the transaction commits. If an exception matching configured rollback rules is thrown, the transaction rolls back. The connection returns to the pool when the transaction management scope finishes.

In a Spring application, do not manually call `connection.close()` on a connection managed by the transaction manager, or manually commit/roll back a connection provisioned by the framework for a transaction. Doing so can break transaction boundaries. Use `JdbcTemplate`, repositories, or appropriate transaction management APIs so the framework performs cleanup.

### Transactions and When Connections Are Acquired

Not every configuration acquires a connection immediately upon entering a `@Transactional` method. With certain JPA and connection-handling settings, the connection may be acquired lazily when database access is actually needed. However, the key principle is that resources are held for the transaction scope managed by the transaction manager; do not assume each SQL statement gets an independent connection or that a connection is always returned right after a single query.

Long-running transactions hold resources longer, potentially occupying pool slots, holding database locks, and reducing throughput for other requests. Therefore, keep `@Transactional` scoped to the unit of work requiring atomicity, rather than wrapping unrelated operations or prolonged external waits.

For example, avoid holding a transaction open during remote service calls:

```java
// Avoid patterns that hold connections/locks across network calls.
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    Order order = createOrder(command);
    paymentGateway.authorize(order); // May wait on the network for a long time.
    order.markPaid();
}
```

Calling a payment gateway can take seconds or time out. Keeping a database transaction open throughout holds connections and locks occupied. An alternative design splits this into short steps: persist a pending-payment state in a transaction, call the payment gateway outside the transaction, and open a new transaction to record the outcome. If multi-step guarantees are needed, design intermediate states, idempotency, retries, and compensation mechanisms; a single JDBC transaction cannot span an independent network service.

## 5. Persistence Context, EntityManager, and Hibernate Session

With JPA, `EntityManager` manages a persistence context. The persistence context tracks managed entities, maintains an identity map, and tracks pending changes to synchronize with the database. Hibernate provides `Session` as its provider-specific API. In Spring Data JPA applications, repositories typically use an `EntityManager` managed by Spring and the provider.

When an entity is loaded into a persistence context, it normally becomes a managed entity. Attribute mutations can be detected via dirty checking and synchronized to the database on flush. `flush` sends pending changes to the database; it is not the same as committing a transaction. Only a commit completes the database transaction.

Example in Spring:

```java
@Service
@RequiredArgsConstructor
class CustomerService {
    private final CustomerRepository customerRepository;

    @Transactional
    public void rename(UUID customerId, String newName) {
        Customer customer = customerRepository.findById(customerId)
            .orElseThrow(CustomerNotFoundException::new);

        customer.rename(newName);
        // Calling save() is not always strictly required:
        // a managed entity will be synchronized by dirty checking on flush.
    }
}
```

When the transaction ends, the persistence context bound to the unit of work is closed/cleared. Entities can become detached once the persistence context closes or ends its management scope. A detached entity is no longer automatically dirty-checked by the old persistence context; to update it, bring the data into an active persistence context by reloading or using merge with proper semantics.

### Who Opens and Closes the EntityManager?

In Spring applications using `@PersistenceContext`, `EntityManager` is typically injected as a proxy referencing the EntityManager bound to the current transaction or persistence scope. Do not close a Spring-injected proxy yourself. When using Spring Data JPA, let the transaction manager and framework handle this lifecycle.

If you manually create an `EntityManager` from an `EntityManagerFactory` outside Spring management, calling code must close it after use and manage transactions explicitly. Conceptual example:

```java
EntityManager entityManager = entityManagerFactory.createEntityManager();
try {
    EntityTransaction transaction = entityManager.getTransaction();
    transaction.begin();
    try {
        // Perform JPA operations within this unit of work.
        transaction.commit();
    } catch (RuntimeException exception) {
        if (transaction.isActive()) {
            transaction.rollback();
        }
        throw exception;
    }
} finally {
    entityManager.close();
}
```

This is manual management for self-managed environments; do not copy that `close()` pattern into a Spring service using a container-managed EntityManager.

### Session Is Not an HTTP Session

A Hibernate `Session` is Hibernate's unit-of-work interface to the persistence context. It is completely different from an `HttpSession` used to store web user state. An HTTP request can exist without a Hibernate Session, and a Hibernate Session can be used in a background job unrelated to HTTP.

Never hold a Hibernate Session or EntityManager as a singleton shared across requests. These objects are not designed for multiple threads mutating persistence context state concurrently. Use an appropriate transaction/unit-of-work scope and let the framework manage it in Spring applications.

## 6. Request Scope, Open Session in View, and Lazy Loading

Some web applications enable Open EntityManager in View (or Open Session in View) to keep the persistence context open for the entire HTTP request, even after the service transaction has finished. This allows lazy loading while the presentation layer builds the response.

However, it comes with trade-offs:

- Controllers or serializers can accidentally trigger extra queries when accessing lazy relationships.
- Query counts and database access timing become harder to observe from service code.
- The presentation layer may become coupled to entities and persistence structures instead of using proper DTOs.
- The persistence context outlives the business transaction, making resource scope harder to reason about.

For cleanly layered APIs, it is generally better to load all needed data inside the use case's transaction and map to DTOs before returning the response. To disable Open EntityManager in View in Spring Boot, configure:

```yaml
spring:
  jpa:
    open-in-view: false
```

This is an architectural choice that requires checking any flows relying on lazy loading. When disabled, all data needed for the response must be loaded while the persistence context is still open—for example via fetch joins, entity graphs, or projections. Do not toggle this setting merely to hide a lazy-loading error without reviewing data boundaries.

## 7. Transaction and Resource Management in Spring

Spring provides different mechanisms depending on data access type:

- `DataSourceTransactionManager` manages JDBC transactions over a `DataSource`.
- `JpaTransactionManager` manages JPA transactions for an `EntityManagerFactory` and can coordinate with JDBC on the same `DataSource` under compatible configurations.
- `JdbcTemplate` manages borrowing/returning connections and closing statements/result sets for JDBC operations, while participating in active Spring transactions.
- Spring Data repositories participate in transactions according to configuration and invocation; the application layer typically defines the use case transaction boundary.

Example using `JdbcTemplate`:

```java
@Repository
@RequiredArgsConstructor
class CustomerJdbcRepository {
    private final JdbcTemplate jdbcTemplate;

    public Optional<String> findName(UUID customerId) {
        List<String> names = jdbcTemplate.query(
            "select display_name from customer where id = ?",
            (resultSet, rowNumber) -> resultSet.getString("display_name"),
            customerId
        );
        return names.stream().findFirst();
    }
}
```

`JdbcTemplate` handles borrowing and returning connections as well as closing statements and result sets. When called inside an active Spring transaction, it uses the resource bound to that transaction. You do not need to acquire and close connections inside callbacks unless using low-level APIs with special requirements.

### `@Transactional` Proxy Boundaries

In Spring's default proxy configuration, `@Transactional` applies when calls pass through the proxy. An internal call from one method to another on the same instance (self-invocation) normally bypasses the proxy, so annotations on the target method may not start a new transaction as expected. Place transaction boundaries on public methods called from other beans, or use a mechanism suited to your architecture.

Traditional Spring transactions are bound to the current thread. If you launch asynchronous tasks or switch threads, do not assume the transaction and connection follow automatically. Work running on a new thread needs its own transaction boundary if it accesses data. Never pass a `Connection`, `EntityManager`, or Hibernate `Session` across threads to share.

## 8. Connection Leaks and Connection Pool Exhaustion

A **connection leak** occurs when the application borrows a connection and fails to return it in a timely manner. Over repeated requests, held connections accumulate until the pool has no free slots left. New requests wait or fail with timeouts.

Common causes include:

- Opening a JDBC connection without `try-with-resources` or `finally`.
- Return branches or exceptions skipping the close statement.
- Holding transactions open too long, such as making HTTP calls or waiting on user input inside an open transaction.
- Streaming large result sets for too long without closing resources.
- Storing connections in caches, singleton fields, or passing them across layers without clear ownership.
- Background or async tasks failing to clean up when cancelled.

Symptoms can include:

- The pool reporting all connections active for extended periods.
- Requests waiting for connections and rising timeout errors.
- Database connection counts climbing or staying abnormally high.
- Increased latency even when application CPU is low.
- Leak-detection logs showing stack traces where connections were borrowed but not returned.

HikariCP leak detection warns when a connection stays checked out beyond a configured threshold. It is a diagnostic signal; it does not mean the pool safely reclaims a connection still in use. Inspect the stack trace, transaction duration, exception paths, and long I/O operations.

### Distinguishing Leaks from Slow Queries

A connection held for a long time is not always leaked. Slow queries, database locks, waiting transactions, or processing large result sets can legitimately hold a connection open too long. A leak is when a resource is never returned per its expected lifecycle; a slow query is work still running that takes too long. Both can exhaust a pool, yet their fixes differ.

When investigating, compare connection borrow duration against SQL execution time, transaction duration, thread states, and active/idle connection counts. Do not simply raise pool size to mask the symptom.

## 9. Timeouts, Cancellation, and Safe Cleanup

Timeouts should be designed across multiple layers:

- Connection acquisition timeout limits how long a request waits on the pool.
- Query timeout limits statement execution time if supported by the driver and database.
- Transaction timeout limits unit-of-work duration as supported by the transaction manager.
- HTTP or message consumer timeouts limit processing time at the communication layer.

These timeouts complement each other rather than replacing one another. An HTTP client timeout does not guarantee the database query was cancelled; a connection acquisition timeout does not bound SQL runtime once a connection is obtained. Configure them according to service objectives and driver/database capabilities.

When an operation is cancelled or fails, resources must be released through clear ownership. With manual JDBC, use `try-with-resources`. With Spring transactions, let the transaction manager perform rollback and cleanup. Do not swallow exceptions after rollback if the caller needs to know the operation failed; translate errors into results or business exceptions per contract.

## 10. Monitoring Data Access Resource Health

Lifecycle management should be verified in live operation. Useful metrics include:

| Metric | Meaning | Signs to investigate |
|---|---|---|
| Active connections | Connections currently borrowed | Near maximum for prolonged periods |
| Idle connections | Connections currently idle in the pool | Consistently 0 under low load, or excessive unused idle connections |
| Pending threads | Threads waiting for a connection | Sustained growth, request timeouts |
| Connection acquisition time | Time spent obtaining a connection | Rising even when SQL is not proportionally slower |
| Query duration | Query execution time | Long queries holding connections |
| Transaction duration | Time a transaction stays open | Transactions spanning unrelated operations |
| Leak detection logs | Warnings for long-held connections | Repeated occurrences from the same call path or stack trace |

In Spring Boot Actuator/Micrometer environments, pools expose metrics depending on versions and configuration. Configure dashboards and alerts around trends rather than brief spikes. Combine metrics with slow-query logs, request traces, and transaction telemetry to pinpoint where resources are held.

## 11. Testing Lifecycles and Cleanup

Test both query outcomes and resource release:

- **JDBC repository unit tests:** use fakes/mocks or a test database to verify statements and result mapping; with manual JDBC APIs, verify statements, result sets, and connections close even on exceptions.
- **Transaction integration tests:** verify multiple operations commit together on success and roll back when one step fails.
- **Pool load tests:** observe active, idle, pending counts, and timeouts under rising concurrent requests.
- **Failure tests:** simulate database disconnects, query timeouts, or mid-transaction exceptions to verify resource cleanup and proper error propagation.
- **Async tests:** verify work on another thread opens its own transaction and does not share the calling thread's session/connection.

With Spring, note that test frameworks often open a test-scoped transaction and roll it back after each test. While convenient for test data isolation, that does not necessarily prove the service's own transaction boundaries behave properly in production. Include integration tests invoking services through the Spring context and verifying database state after commit/rollback.

## 12. Design Principles for Clear Resource Ownership

When designing the data access layer, agree on several core principles:

1. **Whoever opens a resource is responsible for closing or returning it.** Use `try-with-resources` for manual resources; for Spring-managed resources, do not close them outside framework contracts.
2. **Keep resource scopes short and purposeful.** Do not hold connections during non-database business processing, network waits, or user waits.
3. **Wrap consistent units of work in transactions.** Choose boundaries by use case and commit/rollback conditions, not arbitrarily across long requests.
4. **Never share non-thread-safe resources.** Do not share connections, EntityManagers, or Hibernate Sessions across threads.
5. **Separate pool lifetime from connection lifetime.** `DataSource`/pools are long-lived; connections are borrowed and returned per operation or transaction.
6. **Observe rather than guess.** Use metrics and logs to distinguish leaks, slow queries, lock contention, and undersized pools.
7. **Use frameworks within their intended scope.** `JdbcTemplate`, Spring Data JPA, and transaction managers reduce cleanup bugs; manual JDBC still has its place, but resource management must be explicit.

A well-organized data access layer knows more than just how to send SQL or map entities. It also ensures every connection, session, and transaction lives within the right scope, terminates cleanly, and stays observable in operation. As a result, database resources are shared predictably across requests while the application and business layers stay focused on orchestration and use-case rules.
