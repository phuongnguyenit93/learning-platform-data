# TransactionOperations and Session Save Transaction Boundaries

Spring Session JDBC stores `HttpSession` metadata and attributes in the database. Each creation, read, update, or deletion of a session can execute one or more SQL statements. To execute related statements within clear transaction boundaries, Spring Session JDBC uses Spring's transaction mechanism, where `TransactionOperations` is the abstraction for running a callback inside a transaction.

Understanding this boundary is especially important when an application updates business data and modifies the session within the same request. A service transaction does not automatically encompass the session save operation performed by `SessionRepositoryFilter` at the end of the request. For both changes to commit or roll back together, you must ensure they participate in the same transaction manager, the same transaction context, and the right save timing.

## 1. What Is TransactionOperations?

`TransactionOperations` belongs to Spring's transaction abstraction. It provides the `execute` method to run a `TransactionCallback` inside a transaction managed by `PlatformTransactionManager`. `TransactionTemplate` is the common implementation of this interface.

Example:

```java
TransactionTemplate transactionTemplate =
        new TransactionTemplate(transactionManager);

String result = transactionTemplate.execute(status -> {
    orderRepository.save(order);
    return "saved";
});
```

`TransactionTemplate` instructs the transaction manager to start or join a transaction according to the configured propagation, execute the callback, and commit if the callback finishes normally. If the callback throws an exception matching rollback rules, the transaction rolls back. You can call `status.setRollbackOnly()` to mark a rollback without throwing an exception out of the callback.

`TransactionOperations` separates business logic from transaction management. Spring Session JDBC can also use this abstraction to wrap repository operations. As a result, saving session metadata and attributes can execute inside a JDBC transaction according to the repository's configuration.

## 2. Transaction Manager and DataSource Must Match

The transaction manager determines which resource is managed within the transaction. For Spring Session JDBC, session operations use the repository's `DataSource`. If business operations and session operations must participate in the same transaction, they typically must use the same database resource and compatible transaction manager.

Example configuring a JDBC transaction manager:

```java
@Bean
PlatformTransactionManager transactionManager(DataSource dataSource) {
    return new JdbcTransactionManager(dataSource);
}
```

`JdbcTransactionManager` manages transactions for JDBC and coordinates with the corresponding `JdbcTemplate`/`DataSource`. In older Spring Framework versions, `DataSourceTransactionManager` was commonly used. Spring Boot can auto-configure the transaction manager when a `DataSource` and appropriate dependencies are present; do not add extra beans merely to duplicate auto-configuration.

If the application has multiple `DataSource`s, clearly determine which transaction manager governs business tables and which governs Spring Session tables. Two separate transaction managers do not automatically form an atomic transaction. A transaction that commits in database A cannot be rolled back merely because database B fails.

## 3. TransactionOperations in the JDBC Repository

The Spring Session JDBC repository must perform operations such as saving session records and saving corresponding attributes. Depending on the Spring Session version, `JdbcIndexedSessionRepository` is configured with `TransactionOperations` to control the transaction surrounding JDBC operations.

A `TransactionTemplate` can be created from a transaction manager:

```java
@Bean
TransactionOperations sessionTransactionOperations(
        PlatformTransactionManager transactionManager) {
    TransactionTemplate template = new TransactionTemplate(transactionManager);
    template.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRED);
    return template;
}
```

When manually configuring `JdbcIndexedSessionRepository`, pass `TransactionOperations` into the configuration point/constructor provided by the Spring Session version in use. Repository initialization APIs can change across versions. If Spring Boot already auto-configures the repository, check the customization mechanism for your exact version before replacing the bean; do not create a second repository competing with the one used by `SessionRepositoryFilter`.

`PROPAGATION_REQUIRED` means repository operations join an existing transaction if that transaction is managed by the same transaction manager; otherwise, it starts a new transaction. This is typically the appropriate behavior so a JDBC operation can participate in an enclosing transaction when invoked inside a callback/service.

Do not confuse the repository having an internal transaction with the entire HTTP request running inside one transaction. The repository's `TransactionOperations` only wraps the operations the repository executes at the moment it is invoked.

## 4. When Does SessionRepositoryFilter Save the Session?

In a Servlet application, `SessionRepositoryFilter` wraps the request and response to map `HttpSession` to a repository-managed session. A controller may call `setAttribute`, `removeAttribute`, or `invalidate` while handling the request. Under standard save modes, session changes are flushed to the repository when the filter completes the request or when the response passes through a commit point tracked by the wrapper.

Typical flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant W as Controller/Service
    participant T as Business transaction
    participant R as JDBC SessionRepository
    participant DB as Database
    C->>F: HTTP request
    F->>W: Invoke controller
    W->>T: Start @Transactional service
    T->>DB: Write business data
    DB-->>T: SQL succeeds
    T-->>W: Service transaction commits
    W-->>F: Controller returns result
    F->>R: Save session at end of request/commit point
    R->>DB: Write metadata and attributes in repository transaction
    DB-->>R: Commit session transaction
    F-->>C: HTTP response
```

The diagram illustrates a common scenario: the service transaction finishes before the filter saves the session. Therefore, if the business database commits successfully while saving the session fails, the two outcomes can diverge. This is not necessarily a bug in `TransactionOperations`; it is a consequence of two transactions having different boundaries.

The exact order depends on how the response is committed, the flush mode, filter configuration, and whether the application opens a request-spanning transaction. Verify actual transaction boundaries with transaction logs/traces and tests rather than assuming that a controller returning means all session changes have been persisted.

## 5. Why Doesn't a Service's @Transactional Automatically Cover Session Save?

Service example:

```java
@Service
public class OrderService {

    @Transactional
    public Order createOrder() {
        Order order = orderRepository.save(new Order());
        return order;
    }
}
```

Controller calling the service and then updating the session:

```java
@PostMapping("/orders")
public String create(HttpServletRequest request) {
    Order order = orderService.createOrder();

    request.getSession(true).setAttribute("lastOrderId", order.getId());
    return "redirect:/orders/" + order.getId();
}
```

In this structure, the `createOrder()` transaction typically commits when the service method returns. The session attribute is set afterward, and the repository saves it during the filter's request completion phase. Consequently, if saving the session fails, the order may already be committed.

This is usually acceptable if the session only holds convenience data such as the latest order ID for UI navigation. Never treat a session attribute as the sole business record or assume it shares a transaction with the order.

If business logic requires both the database change and session update to succeed together, bring the `SessionRepository.save` operation into the same transaction as the business change, using the same transaction manager and compatible propagation. That requires actively managing the session via the repository instead of relying solely on the automatic end-of-request save, or an alternative design guaranteeing shared transaction boundaries.

## 6. Combining Business and Session Updates in the Same Transaction

The example below illustrates calling the session repository directly inside a transaction callback:

```java
@Service
public class CheckoutService {

    private final OrderRepository orderRepository;
    private final SessionRepository<?> sessionRepository;
    private final TransactionOperations transactionOperations;

    public CheckoutService(OrderRepository orderRepository,
                           SessionRepository<?> sessionRepository,
                           TransactionOperations transactionOperations) {
        this.orderRepository = orderRepository;
        this.sessionRepository = sessionRepository;
        this.transactionOperations = transactionOperations;
    }

    public String checkout(String sessionId) {
        return transactionOperations.execute(status -> {
            Order order = orderRepository.save(new Order());
            updateSessionAttribute(sessionRepository, sessionId,
                    "lastOrderId", order.getId());

            return order.getId();
        });
    }

    private static <S extends Session> void updateSessionAttribute(
            SessionRepository<S> repository, String sessionId,
            String attributeName, Object attributeValue) {
        S session = repository.findById(sessionId);
        if (session != null) {
            session.setAttribute(attributeName, attributeValue);
            repository.save(session);
        }
    }
}
```

This code illustrates the transaction pattern; the actual generic type of `SessionRepository` must match the injected Spring Session implementation. The conditions for both operations to share a transaction are that the session repository and `OrderRepository` use the same database resource/transaction manager, and the repository's `TransactionOperations` joins the existing transaction (typically `REQUIRED`).

Do not call `sessionRepository.save` using a different transaction manager and conclude the two changes are atomic. Also do not both modify the same session via `HttpSession` in the request and actively reload/resave the session via the repository without understanding dirty tracking and filter save timing; the two session copies can act as two snapshots and overwrite each other.

If business operations and sessions reside in two different databases, a local transaction cannot guarantee atomicity across both stores. Consider outbox/saga patterns or accept that the session is secondary reproducible state.

## 7. Propagation and Its Impact on Session Save Transactions

Propagation defines how an operation joins an existing transaction:

| Propagation | Behavior | Impact When Used for Sessions |
|---|---|---|
| `REQUIRED` | Joins current transaction or creates a new one | Suitable when the session repository should join a business transaction on the same manager |
| `REQUIRES_NEW` | Suspends current transaction and creates an independent transaction | Session can commit even if the outer business transaction rolls back; usually unsuitable when atomicity is needed |
| `SUPPORTS` | Joins if a transaction exists; otherwise runs non-transactionally | Can leave the operation non-transactional when invoked outside a transaction |
| `MANDATORY` | Requires an active current transaction | Useful to enforce that the caller provides a transaction; throws an error if none exists |
| `NOT_SUPPORTED` | Suspends current transaction and runs non-transactionally | Detaches session operations from the business transaction |
| `NEVER` | Requires no active current transaction | Usually unsuitable for operations needing a JDBC transaction |

Example configuring propagation for `TransactionTemplate`:

```java
TransactionTemplate template = new TransactionTemplate(transactionManager);
template.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRED);
```

Do not set `REQUIRES_NEW` merely to avoid locks or make session saves faster. If the session commits independently, rolling back the business transaction cannot automatically undo already committed session changes. Choose propagation according to consistency requirements and test the outcome when the callback fails.

## 8. Isolation and Concurrency When Updating Sessions

Isolation levels control how transactions see each other's changes in the database. Levels such as `READ_COMMITTED`, `REPEATABLE_READ`, or `SERIALIZABLE` have varying semantics depending on the DBMS. Session repositories typically execute short read/write operations; avoid raising system-wide isolation to high levels just to solve a single session's race condition.

Two requests can read a session concurrently and both write attributes. Even though the repository uses transactions, transactions do not automatically merge two independently restored session objects. For example, A and B both read an old `cart`, A adds product X, B adds Y, and B saves its snapshot last; update X can be overwritten.

Appropriate measures depending on business requirements:

- Store a reference ID in the session and keep cart/balance/order state in transactional business tables.
- Use optimistic locking/version columns in business tables.
- Use database-level atomic operations for counters or additive updates.
- Keep transactions short and avoid network calls while a transaction is open.
- Test two concurrent requests sharing the same session.

`TransactionOperations` guarantees that JDBC statements inside the same transaction commit or roll back consistently; it does not provide a distributed lock over the entire `HttpSession` and does not prevent object-level lost updates.

## 9. Rollback When Saving the Session Fails

If the session repository saves metadata and attributes within the same transaction, an SQL error between statements can cause that transaction to roll back, avoiding a half-written state within the transaction scope. The rollback scope depends on how the repository and transaction manager execute statements.

However, if the business transaction already committed before the filter saved the session, rolling back the session save cannot roll back the already committed business work. For example, an order was created, yet `SPRING_SESSION_ATTRIBUTES` fails due to a dropped database connection; the order still exists.

Do not catch session save errors and return a success redirect as if all state were persisted. Identify which data is the source of truth and what response to return when session save fails. If the client retries an order-creation request, use an idempotency key or unique business constraint to prevent duplicate orders.

For sessions holding only convenience state, the application can let the user continue by reloading state from the database on a subsequent request. For sessions holding authentication state, handle read/write errors cautiously; never create an empty session and treat it as an authenticated user.

## 10. Transaction Synchronization and Post-Commit Tasks

Spring provides transaction synchronization to register callbacks when a transaction finishes. For example, `TransactionSynchronizationManager` can register `afterCommit` to run tasks that should execute only after the business transaction commits.

```java
TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                // Emit a signal or trigger a task after the transaction commits.
            }
        }
);
```

The `afterCommit` callback is useful for tasks depending on committed data. It does not automatically start a new transaction for database writes inside the callback; if further writes are needed, open an appropriate transaction. Nor does it guarantee execution if the process dies immediately after commit before the callback finishes.

For notifications or work that must be delivered reliably, a transactional outbox is usually better: write an outbox record inside the same business transaction, then let a worker read and dispatch it later. Do not rely on in-memory callbacks as the sole mechanism for critical messages.

Do not rely on `afterCommit` to make an end-of-request session save part of an already completed transaction. The session save performed by the filter may happen at a different point. If session and business data must share a transaction, structure the repository call inside that transaction itself.

## 11. Timeouts and Transaction Duration

Transaction timeouts limit how long a transaction is allowed to run. A session repository should perform brief operations: reading metadata, writing attributes, updating last access time, or deleting sessions. Never hold a database transaction open while a user uploads a file, calls an external API, or waits on a long workflow.

You can configure a timeout on `TransactionTemplate`:

```java
TransactionTemplate template = new TransactionTemplate(transactionManager);
template.setTimeout(5);
```

The value `5` is only an example; appropriate timeouts depend on the DBMS, connection pool, latency, and workload. If the timeout is too short, session saves can fail under load; if too long, a stalled transaction can hold connections and locks for too long.

Spring's transaction timeout does not replace JDBC driver connection/socket timeouts or DBMS query timeouts. Configure and monitor all related limits together.

## 12. Reading and Writing Sessions Inside @Transactional

You can use `@Transactional` in a service to manage business JDBC operations. If the service explicitly invokes `SessionRepository` and the repository participates in the same transaction manager, those operations can share the transaction:

```java
@Transactional
public void updateOrderAndSession(String sessionId, String orderId) {
    orderRepository.markProcessed(orderId);
    updateSessionAttribute(sessionRepository, sessionId,
            "lastProcessedOrder", orderId);
}
```

In this example, `updateSessionAttribute` is a generic helper similar to the earlier example, accepting `SessionRepository<S>` with the repository's concrete session type.

Important conditions:

- `orderRepository` and the session repository use the same transaction manager or compatible transaction context.
- The session repository's `TransactionOperations` joins the current transaction rather than splitting into `REQUIRES_NEW`.
- The session is saved via the repository while the transaction is still open.
- No late save from the filter overwrites the directly updated session with an older snapshot.

That last condition is especially important when the same request both uses the `HttpSession` wrapper and operates directly on `SessionRepository`. Avoid two write paths on the same session in a single request without a synchronization design. If you must do so, control a single source of session state and write integration tests verifying write ordering.

## 13. Testing Transaction Boundaries

Tests should verify actual transaction behavior rather than merely checking that a method has an annotation:

| Test Case | How to Execute | Expected Outcome to Verify |
|---|---|---|
| Normal repository save | Create session and save attributes | Metadata and attributes commit |
| Error between save statements | Cause one SQL operation during save to fail | Changes in the repository transaction roll back as designed |
| Business rollback | Write order then throw exception in same transaction as session repository | Both changes roll back if truly sharing the same transaction manager/context |
| Business commits before session save | Service commits, then simulate filter save failure | Business data remains committed; session save fails independently |
| `REQUIRED` | Call repository inside an active transaction | Repository joins existing transaction when using the same manager |
| `REQUIRES_NEW` | Intentionally use an independent transaction in test | Session can commit even when the outer transaction rolls back |
| Two DataSources | Use different transaction managers | Verify there is no automatic atomicity across the two stores |
| Concurrent update | Two requests modify session attributes concurrently | Detect lost updates and verify handling strategy |
| Transaction timeout | Simulate slow DB operation | Transaction is bounded per configuration and error is handled |
| Multiple instances | Write session from instance A, read on B | Same database and transaction policy applied consistently |

An important test is deliberately causing an error after writing a business row but before the session save finishes, then inspecting both states. This clarifies the real commit boundary and prevents false expectations that the filter will roll back a finished service transaction.

When using `@Transactional` in tests, keep in mind the test framework may roll back transactions at the end of a test. If you need to verify visibility of commits from another connection, commit explicitly or run the test through a real HTTP request/transaction boundary.

## 14. Observing Transactions and Repository Errors

When session saves become slow or fail, monitor:

- Repository transaction duration and SQL call counts.
- Connection pool usage, pending connection waits, and timeouts.
- Deadlocks, lock waits, serialization failures, and constraint errors.
- Error rates when writing `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`.
- Timing of filter session saves relative to service transaction commits.
- Number of requests where business commits succeed but session saves fail.

Transaction logs should provide enough context to correlate requests, services, and repositories without containing plaintext session IDs, cookies, or sensitive attribute contents. You can log request correlation IDs, endpoints, instances, transaction outcomes, and database error codes.

When using multiple transaction managers, give each manager a clear name and specify the appropriate manager on `@Transactional` or `TransactionTemplate`. Avoid relying on a `@Primary` bean in multi-database applications, as services might accidentally use the wrong transaction manager.

## 15. Design Principles

- Understand `TransactionOperations` as the abstraction executing a callback in a transaction; `TransactionTemplate` is the common implementation.
- Use the same transaction manager and `DataSource` when business data and session saves must share a transaction.
- Understand that session saves via `SessionRepositoryFilter` usually happen at the end of the request/commit point, potentially after the service transaction has finished.
- Do not treat `@Transactional` on a service as a transaction spanning the entire HTTP request.
- Choose propagation explicitly; `REQUIRED` joins an existing transaction, while `REQUIRES_NEW` creates an independent boundary.
- Do not use transactions as a substitute for controlling object-level lost updates on session attributes.
- Keep transactions short; do not hold connections while calling network services or streaming responses.
- Separate session save failures from business commit outcomes; use idempotency for retryable requests.
- Do not mix `HttpSession` updates and direct repository updates on the same session without controlling save order.
- Test rollbacks, commits, timeouts, multiple DataSources, and concurrent requests against a real database.

`TransactionOperations` enables Spring Session JDBC to execute session persistence operations inside controlled transactions. What determines atomicity is not merely whether the repository has transactions, but whether session operations and business data truly share the same transaction manager, context, and commit point. When boundaries are clearly defined, applications can handle errors, retries, and sessions much more consistently in multi-instance environments.
