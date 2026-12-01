# Connection Lifecycle and Transaction Ownership in Applications

In a database-backed application, a transaction is not merely a few SQL statements with `BEGIN` and `COMMIT`. It is also tied to a connection, an execution thread or reactive context, a business processing scope, and a resource management mechanism. If an application does not clearly define who opens the transaction, who is allowed to commit/rollback, and when the connection is returned to the pool, bugs can appear as partially committed data, long-held transactions, connection leaks, deadlocks, or session state leaking into another request.

The key principle is that **a component in the business/application layer should own the transaction boundary; repositories perform data operations within that boundary and respect the established ownership**. With plain JDBC, the code that opens the connection and transaction must be responsible for committing/rolling back and then closing the connection. With Spring or a similar framework, the transaction manager typically owns the connection and coordinates its lifecycle; the service declares the transaction boundary, and repositories do not unilaterally commit or close framework-managed connections.

## 1. Connections and Transactions Are Related but Distinct Lifecycles

A **Connection** represents a working session between the application and the database. It carries session state such as an open transaction, autocommit mode, isolation level, current schema, session variables, timeouts, and active resources.

A **Transaction** is a unit of work that the database must process according to transactional properties. A transaction begins, executes statements, and ends with a commit or rollback. In the traditional JDBC model, a transaction typically runs on a single connection.

These two lifecycles relate as follows:

```text
Application borrows connection from DataSource/pool
        |
        v
Configure or inherit transaction state
        |
        v
Execute multiple SQL statements in the transaction
        |
        +---- COMMIT: confirm changes
        |             or
        +---- ROLLBACK: undo uncommitted changes
        |
        v
Return connection to pool / close physical connection
```

Ending a transaction does not necessarily mean the physical connection is closed. When using a connection pool, calling `close()` on a borrowed connection typically returns it to the pool for reuse. A physical connection is only closed by the pool when the pool evicts it, the application shuts down, or a maintenance policy triggers.

Conversely, a connection can outlive a single transaction. After a transaction ends, the connection may be borrowed for another transaction or execute subsequent autocommit statements. Therefore, do not confuse "connection is still open" with "transaction is still open."

## 2. How Connection Pools Manage Physical Connections

Creating a new database connection for every request can be expensive in time and resources. A connection pool maintains a set of pre-established physical connections, lending them to the application and reclaiming them as needed.

Common components:

- `DataSource`: the standard entry point for the application to obtain a connection.
- Connection pool: manages physical connections, enforces limits, allocates idle connections, and reclaims returned connections.
- Pooled connection: a physical connection or wrapper managed by the pool.
- Borrowed connection: the handle the application uses; `close()` typically returns the handle to the pool.

Typical lifecycle:

1. The application calls `dataSource.getConnection()`.
2. The pool provides an idle connection; if none is available, the request may have to wait until one becomes available or the acquisition timeout expires.
3. The application executes SQL and transactions.
4. The application or transaction manager ends the transaction.
5. The application calls `close()` on the borrowed handle.
6. The pool resets necessary session state and marks the connection as available to be borrowed again.

JDBC example:

```java
try (Connection connection = dataSource.getConnection()) {
    // Use connection within this scope.
}
// close() returns connection to the pool if DataSource uses a pool.
```

Do not store a connection in a singleton field, global cache, or static variable to share across multiple requests. A connection is a stateful resource and is generally not safe for concurrent use by multiple threads.

### Pool size and connection hold time

The maximum number of connections in a pool is a resource limit. If a request borrows a connection and then makes an HTTP call for several seconds before returning it, the connection remains occupied even though the database is not executing SQL during that time. When many requests do the same, the pool can become exhausted and new requests have to wait.

Connection hold time depends heavily on transaction duration and how the application manages connections. A longer transaction holds a connection longer, reducing the number of requests that can be served concurrently. Therefore, prepare data that does not require the database before opening a transaction, perform the reads/writes that require atomicity, commit early, and only then perform external work.

## 3. Transaction Ownership

Transaction ownership answers three questions:

1. Who decides where a transaction begins?
2. Who is responsible for committing or rolling back?
3. Who releases the connection and related resources?

A straightforward design rule is that **the layer that starts a transaction is also responsible for ending it**. If a service opens a transaction, that service or the transaction manager delegated by it must ensure every execution branch either commits or rolls back. A repository usually does not commit on its own because it does not know whether the entire business workflow has completed.

Example of a multi-step money transfer operation:

```text
TransferService (owns transaction)
  ├─ AccountRepository: read and update account A
  ├─ AccountRepository: update account B
  └─ LedgerRepository: record transaction ledger

If all steps succeed: COMMIT
If any step fails: ROLLBACK everything
```

If each repository opens a connection and commits independently, a situation can occur where account A has been debited, account B has not been credited, or the ledger has not been written. Business steps that require atomicity have been split into multiple independent transactions.

Repositories should focus on querying and data mapping. The service or application use case orchestrates repositories within a shared transaction. In systems with a transaction manager, repositories participate in the existing transaction via the mechanism provided by the framework.

## 4. Transaction Lifecycle with Plain JDBC

JDBC allows applications to manage transactions directly through `Connection`.

By default, a connection usually has `autoCommit = true`: each statement executes as its own transaction and commits automatically upon completion according to the driver/database. To group multiple statements into one transaction, the application sets `autoCommit` to `false`, executes the statements, and then calls `commit()` or `rollback()`.

Example:

```java
public void transfer(
        DataSource dataSource,
        long fromId,
        long toId,
        BigDecimal amount) throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            debit(connection, fromId, amount);
            credit(connection, toId, amount);
            insertLedger(connection, fromId, toId, amount);

            connection.commit();
        } catch (Exception ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw new TransferException("Transfer failed", ex);
        }
    }
}
```

Key points:

- The same `Connection` is passed to the operations so all statements participate in the same transaction.
- `commit()` is called only after all mandatory steps succeed.
- On error, roll back the transaction before returning the connection.
- `try-with-resources` ensures `close()` is called even when an exception occurs.
- If rollback also fails, retain the rollback error as a suppressed exception so the original cause is not lost.

In production code, catch and classify exceptions appropriately according to method signatures and retry policies. Do not catch `Throwable` and continue using a connection that may be in an indeterminate state.

### Do not commit inside repositories

A JDBC repository can accept a connection from the service:

```java
public final class AccountRepository {
    public void debit(Connection connection,
                      long accountId,
                      BigDecimal amount) throws SQLException {
        String sql = """
            UPDATE accounts
            SET balance = balance - ?
            WHERE id = ? AND balance >= ?
            """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setLong(2, accountId);
            statement.setBigDecimal(3, amount);

            if (statement.executeUpdate() != 1) {
                throw new InsufficientFundsException();
            }
        }
    }
}
```

The repository does not call `connection.commit()` or `connection.close()`. It only closes the statement it created itself. The service owns the connection and transaction, so it decides when to commit/rollback and closes the connection at the end.

Passing the connection explicitly can be useful in plain JDBC to make ownership visible. An application can also encapsulate the transaction in a helper or Unit of Work to avoid passing the connection through too many layers, as long as boundaries and responsibilities remain clear.

### Be careful when changing autoCommit

Set `autoCommit` to `false` before starting the group of statements requiring a transaction. Do not arbitrarily toggle `autoCommit` mid-transaction: JDBC may commit the active transaction when switching from `false` to `true`, depending on the driver and specified semantics. When using a pool, restore the connection state before returning it or let the pool manage resetting it.

If a connection is already participating in a framework-managed transaction, repository code must not alter `autoCommit`. Doing so can break the framework's transaction boundary.

## 5. Returning Connections to the Pool Properly

A borrowed connection must be returned whether the transaction succeeds or fails. In plain JDBC, `try-with-resources` is the standard approach:

```java
try (Connection connection = dataSource.getConnection()) {
    // Database work
}
```

With a connection pool, `close()` usually closes the logical handle and returns the connection to the pool. Do not invoke pool-specific APIs to close the physical connection after every request.

If a transaction is open, end the transaction before returning the connection. Many pools attempt to roll back uncommitted transactions when a connection is returned and reset its state, but you should not rely on this fallback behavior as normal procedure. The application should commit or roll back explicitly.

### Session state can persist across borrows

A reused connection can carry over session state if the pool or driver does not reset it completely. That state may include:

- `autoCommit`.
- Isolation level.
- Read-only mode.
- Current schema/catalog.
- Session variables or temporary settings.
- An open transaction or leftover savepoints.
- Network/socket timeouts or driver-specific attributes.

Pools usually reset several standard JDBC properties when a connection is returned, but the ability to reset session-specific state depends on the pool, driver, and database. If the application runs `SET search_path`, `SET ROLE`, changes the timezone, or sets session variables, restore the state within the same usage scope or configure appropriate pool reset behavior.

Do not assume the next request will receive a clean connection in every respect if the application has modified session state beyond what the pool knows how to reset.

## 6. Connections Are Not Safe to Share Across Multiple Threads

A JDBC `Connection` typically holds shared transaction and session state. Multiple threads issuing SQL on the same connection can interleave operations inside the same transaction, causing data corruption and unpredictable behavior. JDBC does not provide a general guarantee that a single connection can be used concurrently by multiple threads safely.

Dangerous design example:

```java
@Component
public class SharedDatabaseClient {
    private Connection connection; // Do not share like this across requests.
}
```

If a singleton bean holds a connection and multiple requests call it concurrently, request A's transaction can become mixed with request B's statements. One request can also commit or roll back the transaction another request is using.

A better design is to hold a shared `DataSource` (a thread-safe pool), while each transaction borrows its own connection:

```text
Request A -> borrow connection A -> transaction A -> return connection A
Request B -> borrow connection B -> transaction B -> return connection B
```

Do not pass request A's connection to a background thread and continue using it in parallel. If work needs to run asynchronously, design a new transaction inside the thread/worker executing that work or use a framework-supported context propagation mechanism.

## 7. Transaction Boundaries in Spring

Spring can manage transactions through `PlatformTransactionManager` and the `@Transactional` annotation. In imperative applications with JDBC/JPA, the transaction manager coordinates the transaction and typically binds database resources to the current execution context, commonly the current thread.

A service can declare:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final InventoryRepository inventory;

    public OrderService(OrderRepository orders,
                        InventoryRepository inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void confirmOrder(long orderId) {
        Order order = orders.findForUpdate(orderId);
        inventory.reserve(order.items());
        orders.markConfirmed(orderId);
    }
}
```

When the method is invoked through the Spring proxy, the transaction interceptor starts or joins a transaction according to the configured propagation. Repositories using the same `DataSource` and integrated with the Spring transaction manager can participate in the connection bound to the current transaction.

In this model:

- The service defines the business boundary that requires atomicity.
- The transaction manager starts, commits, or rolls back the transaction.
- Repositories execute queries and participate in the current transaction.
- The application does not obtain an independent connection outside the transaction manager for operations that need to share the same transaction.

If a repository calls `dataSource.getConnection()` directly and executes SQL outside Spring's management mechanism, it may receive a different connection and that operation will not participate in the transaction managed by the service. For JDBC in Spring, use `JdbcTemplate` or `DataSourceUtils`/the corresponding integration mechanism; for JPA, use the framework-managed `EntityManager`.

### @Transactional works through proxies

In the common proxy mode, calls from outside the bean go through the proxy so Spring can apply transaction advice. Calling another `@Transactional` method via `this.someMethod()` within the same object is typically self-invocation and bypasses the proxy; the annotation on the called method may not create a new transaction boundary as expected.

Example:

```java
public void process() {
    this.writeInTransaction(); // May bypass the transaction proxy.
}

@Transactional
public void writeInTransaction() {
    // ...
}
```

If a separate transaction boundary is needed, place the logic in another bean and call it through the proxy, or use `TransactionTemplate`/explicit transaction APIs. Also pay attention to method visibility, proxy type, and framework configuration; do not assume the annotation applies to every kind of call.

## 8. Propagation and Ownership with Nested Transactions

Spring defines propagation to decide how a called method behaves when a transaction is already active. Common modes:

| Propagation | General Behavior |
|---|---|
| `REQUIRED` | Joins the current transaction; if none exists, creates a new transaction. This is the common default. |
| `REQUIRES_NEW` | Suspends the current transaction and creates a new independent transaction. |
| `SUPPORTS` | Joins if a transaction exists; otherwise runs non-transactionally according to manager semantics. |
| `MANDATORY` | Requires an active transaction; throws an error if none exists. |
| `NOT_SUPPORTED` | Suspends the current transaction and runs non-transactionally. |
| `NEVER` | Requires no active transaction; throws an error if one is active. |
| `NESTED` | If supported, uses a nested transaction typically based on a savepoint within the current transaction. |

### REQUIRED: the same atomic unit

```java
@Transactional
public void placeOrder() {
    paymentService.recordPayment(); // Default REQUIRED
    inventoryService.reserveStock(); // Default REQUIRED
}
```

If both methods join the current transaction, their changes commit or roll back together with the outer transaction. The called method does not own independent commit authority.

### REQUIRES_NEW: independent transaction

`REQUIRES_NEW` suspends the outer transaction and uses a new transaction. It is useful when a secondary operation is intentionally meant to commit independently, such as saving an audit record that should persist even if the main workflow fails. However, understand the consequence: an outer transaction rollback cannot undo changes already committed in the new transaction.

```java
@Transactional
public void processOrder() {
    orderRepository.markProcessing();
    auditService.recordAttemptInNewTransaction();
    throw new IllegalStateException("Fail main work");
}
```

If the audit method uses `REQUIRES_NEW` and commits successfully, the audit record may remain even though the order-processing transaction rolled back. That may be desirable if the audit records an attempt; it is inappropriate if the record is interpreted as "order processed successfully."

`REQUIRES_NEW` can also require an additional connection while the outer transaction still holds its own connection. If many threads hold an outer transaction and wait for an inner transaction, a small pool can run out of connections and create cascading waits. Account for pool capacity, concurrent threads, and `REQUIRES_NEW` nesting depth.

### NESTED and savepoints

`NESTED` typically uses a savepoint inside the same physical transaction if supported by the transaction manager and driver. It allows rolling back a portion of work to the savepoint while the outer transaction can continue. It is not equivalent to `REQUIRES_NEW`: a nested transaction does not commit independently to the database.

Not every transaction manager supports nested semantics for all resource types. Verify actual support before relying on it.

## 9. Rollback Rules and Exceptions in Spring

Spring by default typically rolls back when a `@Transactional` method exits with a `RuntimeException` or `Error`. Checked exceptions do not automatically trigger rollback under common defaults; `rollbackFor` can be declared if business rules require it.

Example:

```java
@Transactional(rollbackFor = IOException.class)
public void importOrder() throws IOException {
    // If IOException escapes the method, the transaction is rolled back.
}
```

If code catches an exception and does not rethrow it, the transaction interceptor may see the method complete normally and commit. Therefore, decide explicitly which exceptions cause the transaction to fail:

```java
@Transactional
public void updateOrder() {
    try {
        repository.update();
    } catch (DataAccessException ex) {
        // If you only log and swallow the error, the transaction might still commit
        // or may already be marked rollback-only depending on the error/provider.
        throw ex;
    }
}
```

Some persistence or transaction manager errors may mark the transaction `rollback-only`. In that case, even if code catches the exception and continues, the outermost commit may throw `UnexpectedRollbackException`. Do not treat catching exceptions as a way to recover a broken transaction.

If you need to handle an error and continue, determine whether rolling back to a savepoint or moving part of the work to a separate transaction is appropriate. Do not keep using a persistence context after an error where the provider requires the transaction to end.

## 10. Transactions and Thread/Async Boundaries

In imperative Spring applications, transaction resources are typically bound to the current thread. When code switches to another thread via `@Async`, `Executor`, `CompletableFuture`, or a manually created thread, the current transaction does not automatically follow.

Example:

```java
@Transactional
public void createOrder() {
    orderRepository.insertOrder();

    CompletableFuture.runAsync(() ->
        orderRepository.insertAudit()
    );
}
```

`insertAudit()` may run on a different thread, outside `createOrder()`'s transaction. If the outer transaction rolls back, the audit insert may still commit separately (depending on how the repository obtains connections and configuration). This can create inconsistent data.

If asynchronous work should run after the transaction commits, publish a post-commit event or write to an outbox inside the transaction and let a worker process it. If the work needs its own transaction, open a new transaction in the worker/service invoked on that thread.

Do not pass a JDBC `Connection`, `EntityManager`, or imperative transaction handle across threads for concurrent use. Pass the data/command to process, and let the worker own its own connection and transaction.

### Reactive transactions differ from imperative transactions

In a reactive stack such as Spring WebFlux with R2DBC, transaction context does not rely on thread-locals in the same way as imperative code. Resources are typically attached to the Reactor Context and must be preserved across the reactive pipeline. Do not mechanically apply thread-local rules to reactive transactions; use `TransactionalOperator` or reactive transaction manager mechanisms, and keep operations within the same reactive chain/context.

Conceptual example:

```java
return transactionalOperator.transactional(
    orderRepository.insert(order)
        .then(inventoryRepository.reserve(order.items()))
);
```

Calling `.subscribe()` nested inside a transaction chain or splitting the pipeline can cause work to run outside the intended transaction context. Let the caller manage subscription and pipeline composition.

## 11. Timeouts and Connection Lifecycle Limits

Database-related timeouts usually serve different purposes:

| Timeout | What does it limit? |
|---|---|
| Connection acquisition timeout | Time spent waiting to borrow a connection from the pool. |
| Connect timeout | Time to establish a physical connection to the database. |
| Socket/network timeout | Time waiting for network activity or server response per driver behavior. |
| Query/statement timeout | Maximum duration for a single SQL statement. |
| Lock timeout | Time waiting for an incompatible lock. |
| Transaction timeout | Time budget for a transaction as supported by the framework/manager. |
| Overall request deadline | Total time the caller accepts for the entire request, including pool wait, SQL, retries, and application processing. |

A query timeout does not necessarily terminate a transaction in the exact same way across all drivers. A framework-level transaction timeout may also fail to immediately cancel a hung JDBC statement if the driver does not support cancellation properly. Coordinate timeouts across the pool, driver, database, transaction manager, and HTTP layer.

Do not set all timeouts to the exact same number without considering ordering. For example, the request deadline should exceed the total time usable for the database plus response processing; connection acquisition timeout should be smaller than the remaining deadline; statement timeout must allow valid queries to run without consuming the entire request budget.

## 12. Connection Leaks and Transaction Leaks

A **connection leak** happens when the application borrows a connection and fails to return it to the pool. A **transaction leak** happens when a transaction is not ended on time, holding locks or snapshots longer than expected. These two issues often occur together, though they are not identical.

Common causes:

- Not using `try-with-resources` or `finally` in plain JDBC.
- An exception escaping before `close()` is called.
- Starting a transaction and then waiting for user input or making HTTP calls before committing.
- Creating a transaction in an async task without ending it when the task is cancelled.
- A repository opening its own connection and forgetting to close it.
- Manually managing connections while a framework is also managing transactions.
- Leaving database cursors/streams open for too long.

Symptoms may include:

- Pool active connections hitting the maximum limit.
- Growing number of waiting connections.
- Acquisition timeouts occurring.
- Database sessions lingering in `idle-in-transaction`.
- Locks held for long durations, causing other transactions to wait or deadlocks to increase.
- Memory growth due to result sets/cursors or entity contexts retaining data.

Monitor pool metrics such as active, idle, pending/waiting threads, acquisition time, and usage duration. Enable leak detection thresholds in appropriate environments to capture stack traces where connections are borrowed for too long. A leak detector typically only warns when a connection exceeds a threshold; it does not fix an incorrect lifecycle by itself.

## 13. Do Not Hold Transactions While Calling External Services

A common anti-pattern:

```java
@Transactional
public void placeOrder(Order order) {
    orderRepository.insert(order);
    paymentClient.charge(order); // Can take several seconds or time out.
    inventoryRepository.reserve(order.items());
}
```

While waiting for the payment service, the database transaction may still hold a connection, a snapshot, and locks. If the external service is slow, multiple waiting transactions can exhaust the pool and reduce throughput.

Design alternatives:

- Perform non-transactional preparation steps before opening the transaction.
- Use a short transaction to create the order in a pending state and write a command/outbox record.
- Have a worker call the external service after commit.
- Upon receiving the result, open a new transaction and transition state using a conditional statement.
- Use idempotency keys and saga/compensation if a multi-service workflow requires recovery.

Not every workflow can be collapsed into a single database transaction. When external services are involved, model intermediate states and compensating actions instead of holding a connection open for the entire network wait.

## 14. An Architecture Pattern with Clear Ownership

The following model helps clarify responsibilities:

```text
HTTP Controller
    |
    v
Application Service  <--- owns use case and transaction boundary
    |
    +---- OrderRepository
    |
    +---- InventoryRepository
    |
    +---- PaymentRecordRepository
    |
    +---- OutboxRepository
    |
    v
Transaction Manager / JDBC Connection
    |
    v
Database
```

The controller validates the request and invokes the use case. The application service determines the group of changes requiring atomicity. Repositories do not commit on their own. The transaction manager or plain JDBC code manages connections, transactions, and cleanup. An outbox worker runs after commit in its own transaction.

In plain JDBC, the application service can use a `TransactionRunner` that accepts a callback and provides a connection within the transaction scope. In Spring, the service can use `@Transactional`, while repositories use integrated APIs to join the transaction manager. The two approaches differ in implementation, yet both require clear ownership boundaries.

## 15. Auditing Transaction Ownership During Debugging

When an unexpected change fails to roll back or the connection pool becomes exhausted, determine:

1. Which method/use case started the transaction?
2. How many connections are borrowed within a single request?
3. Do all repositories participate in the same transaction manager?
4. Does any SQL statement open an independent connection on its own?
5. Who calls `commit`, `rollback`, and `close`?
6. Was any exception caught and swallowed, causing an unintended commit?
7. Was any `@Transactional` method invoked via self-invocation?
8. Is `REQUIRES_NEW` requiring extra connections or committing independently?
9. Are async/reactive operations detached from the transaction context?
10. Does the transaction hold a connection while waiting on HTTP, a message broker, or a user?
11. Does the pool reset isolation, `autoCommit`, `readOnly`, and session state after returning a connection?
12. Do query, lock, and transaction timeouts fit within the request deadline?

Logs should include request/trace ID, transaction boundary, connection borrow duration, transaction duration, commit/rollback outcome, and final error. Avoid logging sensitive data or credentials. When investigating production issues, combine application logs with pool metrics and database session/transaction views.

## 16. Common Design Mistakes

- **Each repository obtains a connection and commits:** a multi-step use case is split into multiple transactions, potentially leaving partial state.
- **Closing framework-managed connections:** can break resources actively used by the transaction manager. Use the framework's integrated APIs.
- **Failing to close plain JDBC connections:** the pool gradually drains because connections are not returned.
- **Sharing one connection across multiple requests/threads:** transactions and session state can become mixed.
- **Holding transactions during HTTP calls:** connections and locks are held while waiting on external services.
- **Assuming `close()` always closes the socket:** with a pool, it usually returns the handle to the pool.
- **Changing `autoCommit` inside a framework-managed transaction:** can cause unintended commits or make the transaction manager lose control.
- **Assuming `@Transactional` applies on self-invocation:** the proxy may be bypassed.
- **Assuming a transaction automatically follows `CompletableFuture` or new threads:** imperative transactions are normally tied to the current thread/context.
- **Using `REQUIRES_NEW` without sizing the pool:** the outer transaction still holds a connection while the inner transaction needs another.
- **Swallowing exceptions:** the transaction may commit or already be marked rollback-only, producing confusing results.
- **Using a single timeout across all layers:** requests may exceed deadlines or queries may be cancelled prematurely.

## 17. How to Design Connection and Transaction Lifecycles

When implementing a use case that accesses a database, decide:

1. Which component owns the use case's transaction boundary?
2. Which data must commit or roll back together?
3. Which API will repositories use to join the current transaction?
4. Where is the connection acquired from the pool and where is it returned?
5. Do all exit paths via exception, timeout, or cancellation perform rollback and cleanup?
6. Are connections held while calling external services or waiting for users?
7. Are there thread switches or reactive context transitions; how is transaction context managed?
8. Is `REQUIRES_NEW`/`NESTED` propagation used, and what are the consequences for atomicity/pool capacity?
9. Which session state is altered, and who restores it before returning the connection?
10. Do acquisition, query, lock, transaction, and request timeouts fit within the overall budget?
11. Which metrics detect connection leaks, long transactions, and pool saturation?

If a use case requires multiple database operations to succeed together, place the transaction boundary in the application service or transaction runner encompassing all those operations. Let one component be responsible for ending the transaction and releasing the connection. Repositories only manipulate data within the scope handed to them; async workers own their own transactions; and external calls should not extend connection hold times.

## 18. Conclusion

A connection represents a working session with the database; a transaction is a unit of data change to commit or roll back. Connection pools reuse physical connections, so calling `close()` on a borrowed handle usually returns it to the pool. Applications must understand session state and never share a stateful connection across multiple threads.

Transaction ownership should live at the use case boundary: plain JDBC code is responsible for acquiring the connection, starting the transaction, committing/rolling back, and closing the connection; with Spring, the transaction manager coordinates connections and transactions via proxies/context, while the service defines the business scope and repositories join the active transaction. Propagation, exceptions, async boundaries, and timeouts all affect this ownership. By keeping transactions short, cleaning up on every branch, and avoiding external calls while holding connections, applications reduce connection leaks, pool exhaustion, and consistency bugs caused by fragmented or overextended transactions.
