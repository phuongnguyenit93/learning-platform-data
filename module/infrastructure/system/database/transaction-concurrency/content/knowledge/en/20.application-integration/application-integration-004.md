# Transaction Context Across Thread Switches, Async Execution, and Reactive Streams

In Java applications, a transaction is not just a pair of `BEGIN` and `COMMIT` statements. It is also bound to an execution context: which transaction manager coordinates it, which connection or session is participating, which resources are registered, and when the transaction ends. When code switches threads, submits work to an executor, uses `CompletableFuture`, or processes via a reactive stream, that context may no longer be present where subsequent code executes.

This is a critical concern when integrating databases with asynchronous execution. A method called from inside `@Transactional` does not mean every task launched from that method automatically joins the same transaction. How context propagates depends on the transaction model in use:

- With imperative JDBC/JPA transactions and Spring `PlatformTransactionManager`, transaction resources are typically bound to the current thread.
- With reactive transactions in Spring, transaction context is propagated via Reactor `Context` within the subscription, so it can traverse scheduler/thread switches within the same reactive chain.
- With Jakarta Transactions/JTA or container-managed transactions, asynchronous execution follows the contract of the container and managed executors; you cannot assume an arbitrary Java `Executor` will carry an active transaction to another thread.

To keep a business unit atomic, you must decide explicitly whether work must run in the same transaction, in a new independent transaction, or in a reactive stream with its own transaction context. Choosing the wrong boundary can expose uncommitted data to premature reads, produce partially committed changes, or leave a worker operating on the same resource while the parent transaction still holds locks.

## 1. What Does Transaction Context Contain?

Transaction context is the set of information a transaction manager needs to coordinate a unit of work. Depending on the technology, it may include:

- The active transaction and its status: active, marked rollback-only, committed, or rolled back.
- The JDBC connection, R2DBC connection, or session managed by the transaction manager.
- Resources enlisted in the transaction such as `EntityManager`, Hibernate `Session`, or connection holders.
- Isolation level, read-only flag, timeout, and transaction attributes.
- Synchronization callbacks for before/after commit, rollback, or completion.
- Framework propagation context indicating which transaction subsequent calls belong to.

Do not equate transaction context with `ThreadLocal`, a connection, MDC, or security context. `ThreadLocal` may be how a framework stores resource references for the current thread, but a transaction also carries state and coordination rules. Copying a `ThreadLocal` value to another thread does not automatically make a connection safe to share, nor does it guarantee proper lifecycle management by the transaction manager.

## 2. Imperative Transactions in Spring Are Typically Thread-Bound

With JDBC/JPA and `PlatformTransactionManager`, Spring normally binds transaction resources to the current thread. For example, when a `@Transactional` method starts:

1. The transaction interceptor calls the transaction manager to start or join a transaction.
2. The transaction manager obtains a connection from the pool and binds the resource to the current thread.
3. Repositories/JDBC operations running on that thread can look up the bound resource and join the same transaction.
4. When the method finishes, the interceptor commits or rolls back and releases the resources according to transaction manager rules.

Simple example:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final PaymentRecordRepository payments;

    @Transactional
    public void createOrder(Order order, PaymentRecord payment) {
        orders.save(order);
        payments.save(payment);
        // Both operations participate in the current imperative transaction.
    }
}
```

If both repositories use the same transaction manager and transaction context, both changes are committed or rolled back as a single unit. The transaction context is managed within the execution scope of the thread running `createOrder`.

`@Transactional` is a mechanism for declaring transaction boundaries via Spring AOP/proxies in standard configurations. The annotation does not automatically attach the transaction to every thread spawned from that method.

## 3. What Happens When Switching to Another Thread?

Suppose a transactional method runs on thread T1 and submits a task to an executor to perform a database update:

```java
@Transactional
public void updateOrder(long orderId) {
    orderRepository.updateStatus(orderId, "PROCESSING");

    executor.execute(() -> {
        auditRepository.insert(orderId, "PROCESSING");
    });
}
```

With thread-bound imperative transactions, the task in the executor typically runs on thread T2 and **does not participate in T1's transaction**. When `updateOrder` ends, the transaction on T1 can commit or roll back independently of the audit operation on T2.

```text
Thread T1 (caller)                       Thread T2 (executor)
------------------------------------------------------------------
BEGIN transaction
UPDATE order
submit task ---------------------------> start task
                                        INSERT audit
                                        COMMIT separate transaction
COMMIT or ROLLBACK T1 transaction
```

The exact execution order can vary depending on the scheduler, yet the two threads have independent transaction contexts. T2 may run before T1 commits; if T2 reads data T1 just wrote, it might not see the change yet or might block on a lock. If T1 rolls back, T2's independently committed operation still remains.

Common consequences:

- **Partial commit:** the async task commits successfully while the parent transaction rolls back.
- **Reading uncommitted/missing data:** the worker runs before the parent transaction commits and does not see the new row.
- **Lock waiting:** the worker needs to update the same row locked by the parent transaction; the worker ends up waiting on its own parent transaction.
- **Misleading return status:** the parent method completes and commits before the async task finishes.
- **Swallowed errors:** exceptions in the async task are not automatically propagated back to the original calling thread.

Therefore, never assume `executor.execute`, `new Thread`, `CompletableFuture.supplyAsync`, or `@Async` will inherit the active imperative transaction.

## 4. `@Async` Does Not Automatically Carry the Caller's Transaction

Spring `@Async` delegates the invocation to an executor. With imperative transaction management, the method executes on a worker thread and does not receive the caller's thread-bound transaction.

Example:

```java
@Service
public class OrderService {
    private final AuditService auditService;

    @Transactional
    public void updateOrder(long orderId) {
        orderRepository.updateStatus(orderId, "PROCESSING");
        auditService.writeAsync(orderId);
    }
}

@Service
public class AuditService {
    @Async("auditExecutor")
    public void writeAsync(long orderId) {
        auditRepository.insert(orderId, "PROCESSING");
    }
}
```

`writeAsync` runs on an executor thread. If the repository operation opens its own transaction or runs without an explicit transaction, it behaves according to its own configuration; it does not become part of `updateOrder`'s transaction.

If the worker needs its own transaction, put `@Transactional` on a service called through a Spring proxy:

```java
@Service
public class AuditDispatcher {
    private final AuditWorker worker;

    @Async("auditExecutor")
    public CompletableFuture<Void> writeAsync(long orderId) {
        worker.writeInNewCall(orderId);
        return CompletableFuture.completedFuture(null);
    }
}

@Service
public class AuditWorker {
    @Transactional
    public void writeInNewCall(long orderId) {
        auditRepository.insert(orderId, "PROCESSING");
    }
}
```

Here `AuditDispatcher` offloads work to a worker thread. The call `worker.writeInNewCall` goes through `AuditWorker`'s proxy, allowing the transaction manager to start a transaction on that thread. This transaction belongs to the worker and is independent of the caller's transaction.

In Spring proxy mode, calling another `@Transactional` method within the same object via `this.someMethod()` generally bypasses the proxy, so the advice may not be applied. Extracting transaction boundaries to another bean or using explicit transaction control helps prevent confusion.

## 5. `CompletableFuture` and Executors Also Create Execution Boundaries

`CompletableFuture` only describes asynchronous completion. It does not automatically propagate the imperative transaction of the thread that created the future to the thread executing a continuation.

```java
@Transactional
public void process(long id) {
    orderRepository.updateStatus(id, "PROCESSING");

    CompletableFuture.runAsync(() -> {
        auditRepository.insert(id, "PROCESSING");
    }, executor);
}
```

The lambda typically runs on an executor thread. It does not automatically join `process`'s transaction.

Continuation methods can run on different threads:

- `thenApply` and `thenCompose` may run on the thread that completed the previous stage or on the thread registering the continuation if the stage is already complete.
- `thenApplyAsync`, `thenComposeAsync`, and `supplyAsync` typically use the specified executor or the default common pool.
- Do not rely on a particular thread to infer transaction membership; define explicit transaction boundaries where database work is performed.

If the worker needs its own transaction, call a transactional service through a proxy or use `TransactionTemplate` inside the worker:

```java
CompletableFuture<Void> future = CompletableFuture.runAsync(() ->
    transactionTemplate.executeWithoutResult(status -> {
        auditRepository.insert(orderId, "PROCESSING");
    }), executor);
```

`TransactionTemplate` starts and ends a transaction on the thread invoking `execute`/`executeWithoutResult`. The example above creates a separate transaction on the executor thread; it does not extend the caller's transaction into the worker.

If you need the async result to continue logic, compose futures and handle exceptions explicitly. However, calling `future.join()` while the caller still holds locks can make the caller wait for the worker while the worker waits on the caller's locks. This is a self-inflicted deadlock pattern to avoid.

## 6. When to Use the Same Transaction vs. a Separate Transaction?

Start from the business atomicity requirement:

| Requirement | Appropriate Structure |
|---|---|
| Multiple database operations must commit/roll back together | Execute within the same transaction context; do not offload database work to an independent thread |
| Independent task that can succeed/fail separately | Run on a worker thread and open a separate transaction in the worker |
| Only parallel CPU computation needed, no database writes yet | Offload computation to async, then return to a transaction boundary to persist results |
| Emit an event after data has committed | Use an after-commit callback/event for best-effort dispatch; use transactional outbox if durable delivery is required |
| Processing with R2DBC/reactive repositories | Use a reactive transaction manager and keep database operations within the same reactive subscription/context |
| Work distributed across multiple services/databases | Use outbox, idempotency, and saga/compensation; a single local transaction does not automatically span multiple systems |

If business rules require the order and audit record to always commit or roll back together, do not send the audit to an independent async transaction. Write both in the current transaction. If the audit is merely best-effort telemetry that can be lost, it can be emitted after commit. If the audit/event is critical data that must be reliably emitted, write an outbox row in the same transaction as the order and let a worker publish it afterward.

## 7. Do Not Launch a Worker Before Parent Data Commits

A common mistake is creating a record inside a transaction and immediately sending its ID to a worker:

```java
@Transactional
public void createOrder(Order order) {
    Order saved = orderRepository.save(order);
    dispatcher.dispatch(saved.getId());
}
```

The worker may run before the parent transaction commits. If the worker uses a separate transaction to read the order, it may not see the new row. If the worker updates the same data, it may block on the parent transaction. If the parent transaction rolls back, the worker has received a nonexistent ID.

For work that only needs to run after commit, register handling in the `AFTER_COMMIT` phase, e.g., via `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`. The listener is only invoked after the transaction commits successfully; if the transaction rolls back, listeners in this phase do not run.

However, an after-commit callback alone does not guarantee durable delivery. The process can crash after committing to the database but before sending the message. If losing the event is unacceptable, write an outbox event in the order-creation transaction. A worker polls the outbox and publishes events after commit; duplicate deliveries must be handled via idempotency/deduplication.

## 8. Propagation Does Not Carry Transactions Across Threads

Spring's propagation modes govern how a call participates in an existing transaction within the current execution context. They are not a mechanism for transferring transaction context across an executor.

| Propagation | General Meaning in Current Thread/Context | When Running on a New Thread |
|---|---|---|
| `REQUIRED` | Joins current transaction or creates a new one if none exists | Does not see caller's transaction; typically creates a new transaction if called via proxy |
| `REQUIRES_NEW` | Suspends current transaction and opens a new one | No caller transaction to suspend; opens a separate transaction |
| `SUPPORTS` | Joins if active, otherwise runs non-transactionally | Does not automatically inherit caller's transaction |
| `MANDATORY` | Requires an active transaction, otherwise throws an error | Typically fails because the new thread has no bound transaction context |
| `NOT_SUPPORTED` | Suspends current transaction and runs non-transactionally | Runs non-transactionally for that call |
| `NEVER` | Requires no active transaction | Succeeds if the new thread has no transaction; fails if one is active |
| `NESTED` | May use a savepoint inside the current transaction if supported by manager | Does not create a nested scope inside caller's transaction; worker has its own context |

For example, `REQUIRES_NEW` is often used to record an audit entry independently even if the business transaction rolls back. But if invoked from a new thread, it simply starts a new transaction on that thread; it does not "bring the old transaction over and split from it."

`NESTED` usually relies on a savepoint on the same transaction/resource. It does not turn an async task into a child unit that can commit independently inside the parent transaction.

## 9. Do Not Share Connections or Persistence Contexts Across Threads

A JDBC `Connection`, JPA `EntityManager`, or Hibernate `Session` must not be shared concurrently across threads as a shared resource. In Spring, proxy objects like repositories or an injected `EntityManager` normally look up the managed resource for the current thread/context; that does not mean an actual `EntityManager` instance can be passed to a worker and used in parallel.

Do not do the following:

- Grab the JDBC connection belonging to the caller's transaction and pass it into an executor lambda.
- Pass a Hibernate `Session` or JPA persistence context to another thread.
- Read/write the same entity managed by a persistence context concurrently across multiple threads.
- Manually copy the `TransactionSynchronizationManager` resource map or `ThreadLocal` to a worker.
- Keep the caller's transaction open while waiting on a worker that needs the very connection/row lock the caller is holding.

A worker needing database access should obtain resources through a repository/transaction manager within its own execution context. If it needs data from the caller, pass an ID or safely constructed immutable DTO; the worker re-reads the needed data after the parent transaction commits.

## 10. Reactive Transactions: Context Travels with the Subscription

Reactive programming frequently switches threads within a pipeline. If a transaction remained tied only to a thread's `ThreadLocal`, every scheduler thread switch would break the association. Therefore, Spring reactive transaction management uses Reactor `Context` to bind transaction context to the subscription.

This creates important differences:

- With imperative JDBC/JPA transactions, the current thread is normally part of the transaction context.
- With R2DBC/reactive transactions, the transaction context follows the Reactor subscriber context, independent of any single thread.
- Operators like `publishOn` or `subscribeOn` can change threads while the same subscription retains the Reactor context.
- Every database operation meant to participate in the transaction must be composed within the same reactive chain/context and use the corresponding reactive resource.

Example using `TransactionalOperator` with Spring R2DBC:

```java
@Service
public class ReactiveOrderService {
    private final OrderRepository orders;
    private final PaymentRecordRepository payments;
    private final TransactionalOperator tx;

    public Mono<Void> createOrder(Order order, PaymentRecord payment) {
        return orders.save(order)
            .flatMap(saved -> payments.save(payment))
            .then()
            .as(tx::transactional);
    }
}
```

`TransactionalOperator` wraps the publisher. When the subscription runs, the reactive transaction manager starts the transaction, reactive repository operations in the chain use the connection managed in the Reactor context, and the transaction commits when the publisher completes successfully or rolls back on error/cancellation per the manager's rules.

With Spring reactive `@Transactional`, a method returning a reactive type such as `Mono` or `Flux` can be wrapped by the appropriate reactive transaction manager. The transaction is tied to the subscription/execution of the publisher, not merely the instant the Java method constructs the publisher.

## 11. Switching Schedulers in Reactor Is Not the Same as Spawning a Detached Task

Inside a reactive chain, `publishOn` and `subscribeOn` can switch where execution runs without creating an independent subscription. Reactor Context travels with the subscriber, so transaction context can still be used across scheduler hops.

```java
return orderRepository.findById(orderId)
    .publishOn(Schedulers.boundedElastic())
    .flatMap(order -> orderRepository.save(order.withStatus("PROCESSING")))
    .as(tx::transactional);
```

In this example, the operators still belong to the same publisher/subscription wrapped by `TransactionalOperator`. However, switching schedulers does not turn blocking JDBC code into a reactive database operation. If JDBC is called inside `boundedElastic`, JDBC still uses the imperative transaction model and does not automatically join the R2DBC transaction.

Do not create detached subscriptions inside a reactive chain:

```java
// Avoid: creates an independent subscription, detached from the outer chain lifecycle.
return orderRepository.findById(orderId)
    .doOnNext(order -> auditRepository.save(order.toAudit()).subscribe())
    .then();
```

Calling `subscribe()` inside an operator launches an independent execution stream. It is not coordinated as part of the parent publisher; transaction context, errors, and completion timing can diverge. Compose with `flatMap`, `concatMap`, `then`, or an appropriate operator so the framework sees the entire unit of work.

Similarly, calling `block()` inside a reactive chain typically breaks the non-blocking model and can cause deadlocks or errors when running on non-blocking schedulers. Return the publisher instead of subscribing or blocking manually.

## 12. Multiple Subscriptions Mean Multiple Executions

Reactive publishers are generally lazy. Creating a `Mono` or `Flux` does not necessarily execute the query right away; work runs upon subscription. If a transactional publisher is subscribed to twice, there can be two executions and two separate transactions.

```java
Mono<Void> operation = orderService.createOrder(order, payment);

operation.subscribe();
operation.subscribe(); // May execute the business logic a second time.
```

Do not call subscribe repeatedly just to "get the result." Return the publisher to the framework layer or subscribe exactly once at the application boundary. For side effects, use idempotency to guard against unintended re-execution of the publisher.

Reactor's `retry()` also resubscribes to the publisher. If the transaction operator is placed appropriately, each retry can start a new transaction; do not assume a rolled-back transaction will be reused. Define operator ordering carefully and ensure retries re-run the entire required business unit.

## 13. Do Not Mix JDBC and R2DBC Expecting Them to Share a Transaction

JDBC and R2DBC have different connection types, transaction managers, and context storage mechanisms. A `DataSourceTransactionManager`/JDBC transaction does not automatically coordinate `R2dbcTransactionManager`, and vice versa.

For instance, inside a reactive transaction using R2DBC, if code calls a synchronous JDBC repository, the JDBC call usually does not join the R2DBC transaction. It may open its own connection/transaction or run in autocommit mode. If the JDBC call commits and the R2DBC transaction rolls back, the data written via JDBC can still persist.

Coordinating multiple resources requires an explicitly supported mechanism such as JTA/XA in an appropriate environment, or an outbox/saga design with eventual consistency. Do not assume two different transaction managers will automatically share a transaction simply because they are invoked from the same method.

## 14. Virtual Threads Do Not Automatically Propagate Transactions Across Tasks

Virtual threads make it cheaper to create many lightweight threads, but they do not change the rules of thread-bound imperative transactions. While a method executes continuously on a single virtual thread, the framework's `ThreadLocal`-based context can still work as supported. However, when code submits a task to another virtual thread, the new task is on a different thread and does not automatically inherit the calling thread's transaction.

```java
@Transactional
public void update(long id) {
    repository.update(id);

    Thread.startVirtualThread(() -> {
        repository.writeAudit(id); // Does not automatically join caller's transaction.
    });
}
```

Apply the same principles as with traditional executors: either keep database work inside the current transaction, or open a separate transaction in the new task. Virtual threads do not make a JDBC connection or persistence context safe for concurrent sharing.

## 15. Jakarta Transactions/JTA and Managed Asynchronous Execution

In Jakarta EE applications, transactions may be container-managed via JTA. Containers define specific rules for EJB asynchronous invocations, `ManagedExecutorService`, and contexts propagated across components. Do not assume the caller's transaction will be propagated to an async task simply because the task was submitted through a container-managed executor.

Typically, an asynchronous method has its own transaction boundary according to the component's transaction attributes; caller and worker do not by default form a single transaction spanning two threads. Check the contracts of your container, Jakarta Concurrency, and transaction manager. Do not use raw threads or unmanaged executors to interact with container-managed resources where the platform requires managed execution.

If atomicity across multiple resources or services is required, evaluate JTA/XA, outbox, or sagas instead of trying to pass a transaction object across threads.

## 16. Testing Transactions with Async or Reactive Code

Tests can also mask context propagation bugs. For example, a Spring test annotated with `@Transactional` typically runs its transaction on the test thread and rolls back when the test finishes. If the test triggers an `@Async` worker, the worker may run its own transaction and commit real data. The test thread's rollback will not roll back what the worker committed.

Testing considerations:

- Wait for async tasks to finish and assert their results/exceptions; do not let the test exit while the worker is still running.
- Clean up data committed by workers via fixtures or explicit cleanup rather than relying on test-thread rollback.
- Test the case where the parent transaction rolls back after submitting a task to verify whether the worker runs unintendedly.
- Test the worker running both before commit and after commit to uncover visibility issues.
- For reactive transactions, only an actual subscription triggers the publisher; use tools like `StepVerifier` to drive and await chain completion.
- Test publishers being subscribed multiple times if side effects or retries exist.
- Verify rollback when the publisher emits an error or is cancelled with the reactive transaction manager.

## 17. Diagnosing Lost Transaction Context

When a repository call unexpectedly runs outside a transaction or commits separately, record the following information:

- Thread name and execution path when the transaction started and when the repository was called.
- Which transaction manager is used: JDBC/JPA, R2DBC, or JTA.
- Whether a transaction is active/rollback-only in the current context.
- Which connection/resource is bound or which reactive context is in use.
- Whether the call went through a Spring proxy or was a self-invocation.
- Whether the task went through an executor, `@Async`, `CompletableFuture`, a raw thread, or a detached Reactor subscription.
- Whether the parent transaction committed before the worker read data.
- Whether exceptions were propagated back to the caller or swallowed in a future/async callback.
- Whether JDBC and R2DBC or multiple transaction managers are mixed.

In imperative Spring, `TransactionSynchronizationManager.isActualTransactionActive()` can help diagnose the current thread's state, though it is not a mechanism for propagating transaction context. In reactive flows, inspect context through the framework's reactive APIs and ensure repository operations stay inside the same subscription.

Do not log sensitive contents or connection credentials. Log correlation IDs, transaction boundaries, thread names, transaction manager names, operation names, and commit/rollback outcomes.

## 18. Key Takeaways

- In imperative Spring JDBC/JPA, transaction context is usually bound to the current thread; executors, `@Async`, and `CompletableFuture` do not automatically inherit the caller's transaction.
- An async worker needing its own transaction must open one on the worker thread, e.g., via a `@Transactional` service called through a proxy or `TransactionTemplate`.
- `REQUIRES_NEW` opens a new transaction in the current context; it does not carry a transaction across threads. `NESTED` typically uses a savepoint and likewise does not create an async child transaction.
- Never pass a JDBC connection, JPA `EntityManager`, or Hibernate `Session` across threads to share.
- If work must run after the parent transaction commits, use an after-commit callback; if durable event emission is required, use a transactional outbox.
- Spring reactive transactions are tied to the Reactor Context/subscription; scheduler hops within the same chain can retain the context.
- Do not call detached `subscribe()` or `block()` inside a reactive chain to run database work outside the transaction.
- JDBC and R2DBC typically use separate transaction managers/resources; do not assume they share a single transaction.
- Virtual threads do not automatically propagate transactions to other virtual threads.
- Async worker transactions can commit even if a test or parent transaction rolls back; test and clean up separately.

When switching threads or moving to asynchronous execution, define clearly who owns the transaction and where it ends. Keep operations requiring atomicity within the same context; for independent work, open a separate transaction in the worker; for reactive pipelines, keep all database operations inside the same subscription and Reactor context. Clear boundaries prevent partial commits, reading uncommitted data, and holding transactional resources for too long.
