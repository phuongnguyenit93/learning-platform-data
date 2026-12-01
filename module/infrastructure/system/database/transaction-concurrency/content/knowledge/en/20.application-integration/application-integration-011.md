# Testing Transaction Boundaries Instead of Inferring from Method Names

When testing database-backed applications, a common mistake is looking at a method name such as `saveOrder()`, `updateBalance()`, or `createPayment()` and assuming you know where a transaction starts and ends. A method name only describes the source code's intent. The actual transaction boundary depends on the transaction manager, configuration, annotations, propagation, how beans are invoked, and whether a transaction is already active at the call site.

This matters especially when writing integration tests with Spring. A test method annotated with `@Transactional` typically runs inside a transaction managed by Spring Test and rolls back after the test finishes. A service method with `@Transactional(propagation = REQUIRED)` called inside that test will join the existing transaction. Consequently, the service method returning does not mean data has committed as it would during normal application execution.

To test properly, identify and observe the **actual transaction boundary**: who opens the transaction, which calls join an existing transaction, when commit or rollback happens, and whether data is visible from an independent transaction.

## 1. Method Names Do Not Determine Transaction Boundaries

Consider this service:

```java
@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public Long createOrder(CreateOrder command) {
        Order order = Order.create(command);
        orders.save(order);
        return order.getId();
    }
}
```

The name `createOrder()` does not create a transaction by itself. A transaction is opened because the call goes through a Spring proxy and the transaction interceptor applies the `@Transactional` configuration. If the method is invoked inside an already active transaction with default `REQUIRED` propagation, it joins that transaction.

Conversely, a method named `saveOrder()` does not imply it opens its own transaction. It might:

- Be called inside another service's transaction.
- Run without a transaction if no appropriate configuration exists.
- Join the active transaction due to `REQUIRED` propagation.
- Open an independent transaction if configured with `REQUIRES_NEW`.
- Execute only part of its work inside a transaction while another part runs outside.

Therefore, when testing, inspect the call path and transaction configuration rather than inferring from verbs in method names.

With Spring Data JPA, inherited CRUD methods usually have transaction configuration on the repository implementation; custom query methods declared by the application do not necessarily carry transaction configuration automatically. Calling `repository.save()` may run in a repository-level transaction if no outer transaction exists. That is still different from an entire use case in a service having one transaction spanning multiple operations. If order, payment, and audit must succeed or fail together, place the boundary at the appropriate service/use case and test that entire invocation.

## 2. What Determines Transaction Boundaries in Spring?

An actual transaction is shaped by several components:

1. **Transaction manager:** e.g., `PlatformTransactionManager` for JDBC/JPA or a reactive transaction manager for reactive flows.
2. **Transaction configuration:** `@Transactional` annotations, XML configuration, or programmatic APIs such as `TransactionTemplate`.
3. **Propagation:** decides whether a call joins the active transaction, creates a new transaction, or requires no transaction.
4. **Invocation path:** with proxy-based transaction management, calls must pass through the proxy for the transaction interceptor to be applied.
5. **Completion point:** a transaction only commits/rolls back when the managing transaction boundary ends and completion rules execute.

Example of an annotated method:

```java
@Transactional
public void updateInventory(Long productId, int quantity) {
    // read and update data
}
```

If another service calls this bean through its proxy, the interceptor applies the transaction. If the method is called directly from another method in the same instance (`this.updateInventory(...)`), the internal call usually bypasses the proxy, so the annotation on the called method may not take effect as expected.

### Self-invocation can invalidate assumptions

```java
@Service
public class ReportService {

    public void generate() {
        writeReport();
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeReport() {
        // write report data
    }
}
```

In default proxy configuration, `generate()` calls `writeReport()` via `this`, not via the proxy. Therefore, `REQUIRES_NEW` on `writeReport()` may not be activated. A test that only calls `generate()` and checks the result does not prove `writeReport()` ran in an independent transaction.

To test properly, invoke beans from the Spring context and design clear service boundaries. If an independent transaction is needed, extract that method into a separate bean or use `TransactionTemplate` with propagation declared explicitly.

## 3. Understand Propagation Before Writing Tests

Propagation describes how a call handles an existing transaction.

| Propagation | When a Transaction Exists | When No Transaction Exists |
|---|---|---|
| `REQUIRED` (default) | Joins current transaction | Opens a new transaction |
| `REQUIRES_NEW` | Suspends current transaction and opens a new one | Opens a new transaction |
| `SUPPORTS` | Joins current transaction | Runs without a transaction created by this call |
| `MANDATORY` | Joins current transaction | Throws error because no transaction exists |
| `NOT_SUPPORTED` | Suspends current transaction and runs non-transactionally | Runs without a transaction |
| `NEVER` | Throws error if a transaction is active | Runs without a transaction |
| `NESTED` | Can create a savepoint inside the current transaction if supported by the transaction manager | Opens a new transaction per manager support |

A `REQUIRED` service method can be called inside a controller/other service's transaction, inside a test-opened transaction, or outside any transaction. The same method can exhibit different completion behavior depending on the calling context.

### Example: REQUIRED joins the caller's transaction

```java
@Service
public class CheckoutService {
    private final OrderService orders;
    private final PaymentRecordService payments;

    @Transactional
    public void checkout(CheckoutCommand command) {
        Long orderId = orders.createOrder(command.order());
        payments.createPaymentRecord(orderId, command.amount());
    }
}
```

If both child services use `REQUIRED`, they typically join the transaction opened by `checkout()`. When `checkout()` commits, their changes commit together. If an error rolls back the transaction, changes from participating services also roll back.

A test calling `orders.createOrder()` alone does not test `checkout()`'s full boundary. If business rules require order and payment record to succeed or fail together, call `checkout()` through the Spring bean in an integration test and observe the outcome after the transaction actually ends.

## 4. Pitfall: Test-Managed Transactions

Spring Test can automatically open a transaction for a test method marked `@Transactional`. By default, test-managed transactions typically roll back after the test finishes so data does not leak between tests.

Consider this test:

```java
@SpringBootTest
@Transactional
class OrderServiceTest {

    @Autowired
    OrderService orderService;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void createsOrder() {
        Long id = orderService.createOrder(command());

        assertTrue(orderRepository.findById(id).isPresent());
    }
}
```

The test can pass, yet that does not prove `createOrder()` committed. What typically happens is:

1. Spring Test opens a transaction before running the test method.
2. The test calls `orderService.createOrder()` through the proxy.
3. The service method uses `REQUIRED`, so it joins the test-managed transaction.
4. The service returns, yet the transaction is still owned by the test and has not committed.
5. The test ends, and Spring Test rolls back the transaction.

```text
Spring Test: BEGIN ───────────────────────────────────────── ROLLBACK
                 │
                 └── OrderService.createOrder() joins REQUIRED
                     save order
                     return id
```

If the test only inspects data inside the same transaction, it sees uncommitted data written by that very transaction. This test verifies object creation and saving within the current transaction, not commit behavior at the service's production boundary.

## 5. Flush Does Not Mean Commit

With JPA/Hibernate, `save()` may only update the persistence context. SQL may be sent to the database at flush or at transaction commit.

```java
orderRepository.save(order);
orderRepository.flush();
```

`flush()` synchronizes pending changes to the database within the active transaction. It is useful for surfacing certain SQL errors or constraints checked immediately when statements execute. However, flush **does not commit the transaction**.

| Operation | Meaning | Does It End the Transaction? |
|---|---|---:|
| `save()` | Places changes into persistence context/repository workflow | No |
| `flush()` / `saveAndFlush()` | Pushes pending changes to the database | No |
| `COMMIT` | Confirms transaction success and makes changes durable | Yes |
| `ROLLBACK` | Undoes uncommitted changes per transaction rules | Yes |

Therefore, a test that calls `saveAndFlush()` and re-reads data in the same transaction still does not prove commit. Some deferred constraints are only checked at commit; a test that only flushes may miss errors production hits at the end of the transaction.

## 6. How to Test That a Service Commits at the Real Boundary

If the goal is to verify that a service method opens and completes its transaction as in production, avoid wrapping the test in an outer transaction. After the service returns, read the data in an independent transaction.

Example:

```java
@SpringBootTest
class OrderCommitIntegrationTest {

    @Autowired
    OrderService orderService;

    @Autowired
    OrderRepository orderRepository;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Test
    @Transactional(propagation = Propagation.NOT_SUPPORTED)
    void serviceCommitsOrderBeforeReturning() {
        Long orderId = orderService.createOrder(command());

        TransactionTemplate readTransaction =
            new TransactionTemplate(transactionManager);

        Order persisted = readTransaction.execute(status ->
            orderRepository.findById(orderId).orElseThrow()
        );

        assertEquals(orderId, persisted.getId());
    }
}
```

Here the test has no enclosing transaction. When `orderService.createOrder()` is called, the proxy opens a transaction for the service per `@Transactional`; when the method finishes normally, the service transaction commits. Then `TransactionTemplate` opens a separate read transaction to verify the data committed and is visible from another transaction.

`Propagation.NOT_SUPPORTED` on the test method prevents Spring Test from creating a transaction for the test. If the test class or test method has other transaction configuration, check the effective configuration to ensure no outer transaction wraps the service call.

Another option is calling the service without `@Transactional` on the test method and running the verification query inside a new transaction. The goal remains ensuring the verification read does not share the persistence context or transaction that wrote the data.

## 7. Using TestTransaction to Explicitly End a Test Transaction

Sometimes a test needs to run multiple steps inside a test-managed transaction, yet wants to commit explicitly before verifying. Spring Test provides `TestTransaction` to control that transaction.

```java
@SpringBootTest
@Transactional
class OrderTest {

    @Autowired
    OrderService orderService;

    @Autowired
    OrderRepository orderRepository;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Test
    void commitsWhenTestTransactionEnds() {
        Long orderId = orderService.createOrder(command());

        TestTransaction.flagForCommit();
        TestTransaction.end();

        TransactionTemplate readTransaction =
            new TransactionTemplate(transactionManager);

        Order persisted = readTransaction.execute(status ->
            orderRepository.findById(orderId).orElseThrow()
        );

        assertEquals(orderId, persisted.getId());
    }
}
```

`flagForCommit()` marks the current test-managed transaction to commit upon ending; `end()` ends the transaction immediately. After `end()`, the test can read in a new transaction. If further test-managed operations are needed, `TestTransaction.start()` can open a subsequent test transaction when allowed by the framework.

This approach verifies post-commit state of the test transaction. However, distinguish the goal: a `REQUIRED` service still joined the test-managed transaction, so `TestTransaction.end()` is what committed. If you need to prove the service commits by itself before returning under production conditions, a test without an outer transaction (`NOT_SUPPORTED` or omitting `@Transactional`) is more direct.

## 8. Testing Rollback at the Proper Boundary

Not only commits need testing. If a service fails, changes belonging to its transaction must roll back according to configured rules.

Service example:

```java
@Transactional
public Long createOrderThenFail(CreateOrder command) {
    Order order = orders.save(Order.create(command));
    throw new IllegalStateException("Simulated failure");
}
```

Test without an enclosing transaction:

```java
@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void rollsBackOrderWhenServiceFails() {
    assertThrows(
        IllegalStateException.class,
        () -> orderService.createOrderThenFail(command())
    );

    boolean exists = new TransactionTemplate(transactionManager)
        .execute(status -> orderRepository.existsByBusinessKey("ORDER-TEST-1"));

    assertFalse(exists);
}
```

Once the exception escapes the transactional method, the interceptor rolls back the transaction per rules. The test opens an independent read transaction to confirm the row does not exist.

### Default rollback rules

In Spring, transactions roll back by default when a method exits with a `RuntimeException` or `Error`. Checked exceptions do not trigger rollback automatically by default. If business rules require rolling back on a checked exception, configure it explicitly:

```java
@Transactional(rollbackFor = IOException.class)
public void importData() throws IOException {
    // write multiple rows
}
```

Tests must exercise the exact exception types and rollback configuration the application intends. If a test throws a checked exception without `rollbackFor`, the outcome may differ from the test author's assumption.

## 9. Testing REQUIRES_NEW and Independent Transactions

`REQUIRES_NEW` suspends the current transaction and opens a new transaction. The inner transaction can commit independently, even if the outer transaction later rolls back.

```java
@Service
public class AuditService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String action) {
        // write audit record
    }
}
```

Suppose an outer service calls `recordAttempt()` and then throws an error. If the call passes through the proxy and the new transaction commits successfully, the audit record can still exist even though the outer transaction rolled back.

When testing, avoid accidentally having the audit method join a test-managed transaction via changed propagation or internal `this` invocation. Verify with an independent transaction after the whole flow completes.

Conceptual test example:

```java
@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void requiresNewCommitsIndependently() {
    assertThrows(RuntimeException.class, () -> outerService.runAndFail());

    boolean auditExists = new TransactionTemplate(transactionManager)
        .execute(status -> auditRepository.existsByAction("ATTEMPT"));

    assertTrue(auditExists);
}
```

For the test to be meaningful, `outerService` must be invoked through its Spring bean proxy, `AuditService` must be injected from the container, and the call to `recordAttempt()` must pass through that bean's proxy.

## 10. Testing Events That Run Only After Commit

Some actions must execute only after a transaction commits, such as emitting events, sending notifications, or updating caches. In Spring, `@TransactionalEventListener` can bind a listener to a phase such as `AFTER_COMMIT`.

```java
@Component
public class OrderEventListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreated event) {
        // handle after commit
    }
}
```

If the test method holds a test-managed transaction, the service publishing the event may finish while the `AFTER_COMMIT` listener has not yet fired because the outer transaction has not committed. A test asserting on the listener immediately after the service returns can fail even when production behavior is correct.

To test this:

- End the transaction for real by calling the service in a test without an outer transaction.
- Or explicitly call `TestTransaction.flagForCommit()` and `TestTransaction.end()` before checking the listener.
- Use a reliable observation mechanism such as a spy/mock listener, an outbox table, or database state, depending on the test's goal.

For external side effects such as sending emails, verify that the event/outbox row is written after commit or that the listener triggers in the right phase. Do not rely on a service method call succeeding to conclude an email was sent exactly once.

## 11. Async and Separate Threads Change Transaction Context

Transactions are tied to the execution context managed by the transaction manager. In Spring's common imperative model, transactions are normally bound to the current thread. When work is handed off to another thread via `@Async`, an executor, or an async callback, the calling thread's transaction does not automatically transfer to the new thread.

Example:

```java
@Async
public CompletableFuture<Void> updateSearchIndex(Long orderId) {
    // runs on executor thread
}
```

If a test checks state immediately after the calling method returns, the async work may not have finished yet. If the async work accesses the database, it may need its own transaction on the executing thread.

When testing:

- Wait for completion using `Future`, `CompletableFuture`, a latch, or an appropriate synchronization mechanism.
- Verify a transaction is opened on the executing thread if the work requires one.
- Do not assume the test thread's transaction covers async work.
- Avoid fixed `Thread.sleep()` for synchronization; it tends to make tests flaky and slow.

Reactive transaction management uses a different context propagation mechanism, typically based on Reactor Context rather than `ThreadLocal`. Do not mechanically apply imperative thread-bound rules to reactive pipelines.

## 12. Testing Boundaries with TransactionTemplate

`TransactionTemplate` is useful when you want explicit transaction boundaries in tests or in programmatic application code.

Example opening a transaction to perform a group of changes:

```java
TransactionTemplate transaction = new TransactionTemplate(transactionManager);

Long orderId = transaction.execute(status -> {
    Order order = orderRepository.save(Order.create(command));
    paymentRepository.save(PaymentRecord.forOrder(order));
    return order.getId();
});
```

When the callback finishes normally, the template completes the transaction per configuration. If the callback throws an exception matching rollback rules, the transaction rolls back.

In tests, `TransactionTemplate` can create a write transaction and a separate read transaction:

```java
Long id = writeTransaction.execute(status -> {
    Order order = orderRepository.save(Order.create(command));
    return order.getId();
});

Order persisted = readTransaction.execute(status ->
    orderRepository.findById(id).orElseThrow()
);
```

If the two templates are not configured to join a shared outer transaction, the write transaction finishes before the read transaction begins. This lets tests clearly express the condition "committed data must be visible from another transaction."

## 13. Testing Against a Real Database and Why Mocks Are Not Enough

Mocking repositories can confirm that a service called `save()` or `delete()` with expected arguments. Yet mocks do not faithfully simulate:

- The actual transaction manager.
- Commit, rollback, and propagation.
- Locking, isolation, and deadlocks.
- Database-enforced constraints.
- Flushes and deferred constraints.
- Connection pool behavior and connection-bound transactions.

Unit tests with mocks are therefore suited for testing simple orchestration logic. To test transaction boundaries, you need integration tests with a Spring context and a database whose behavior matches production closely.

### Choosing a test database

H2 or in-memory databases may be convenient for fast tests, yet locking, isolation, constraints, SQL dialect, and transaction behavior can differ from production PostgreSQL/MySQL/SQL Server. For tests involving locks, deadlocks, deferred constraints, or isolation anomalies, prefer running the same DBMS family and near-production version, typically via Testcontainers or an integration database environment.

Testcontainers spins up a real database for tests and tears down the container afterward. Even so, still configure the transaction manager, datasource, and isolation level to match the application environment.

## 14. How to Observe an Active Transaction

In Spring, `TransactionSynchronizationManager` can observe certain transaction properties in diagnostic or test code:

```java
boolean active = TransactionSynchronizationManager
    .isActualTransactionActive();

boolean synchronizationActive = TransactionSynchronizationManager
    .isSynchronizationActive();
```

This helps confirm an actual transaction exists at the inspection point. However, merely seeing `isActualTransactionActive() == true` does not prove the transaction will commit, nor does it show whether the transaction was opened by the test, the service, or a caller.

To verify boundaries, combine this observation with:

- Inspecting which transaction manager and propagation apply.
- Verifying whether calls pass through proxies.
- Following transaction/SQL logs when needed.
- Ending the transaction and reading data from an independent transaction.
- Verifying rollback by confirming data does not exist after the transaction ends.

Do not add internal assertions to every test solely to check annotations. Verify outcomes outside the transaction, because that is the business behavior callers rely on.

## 15. Test Scenarios Prone to Wrong Conclusions

| Test Approach | Wrong Conclusion That May Be Drawn | Better Way to Test |
|---|---|---|
| `@Transactional` test method calling a `REQUIRED` service | Service committed before returning | Call the service in a test without an outer transaction, or explicitly end the test transaction |
| Calling `saveAndFlush()` then asserting in the same transaction | Data is committed | Read from an independent transaction/connection after commit |
| Calling a transactional method via `this` | `REQUIRES_NEW`/`REQUIRES_*` annotation was applied | Call through the Spring proxy or use `TransactionTemplate` |
| Mocking repositories and asserting `save()` was called | Database will commit or roll back properly | Integration test with a real transaction manager and DB |
| Checking `AFTER_COMMIT` before the test transaction ends | Listener is broken | Commit the transaction first and only then assert on the listener |
| Calling `@Async` then asserting immediately | Async work finished | Await future/latch or bounded synchronization mechanism |
| Running lock-logic tests only on H2 | Production DB will lock just like H2 | Test on the same DBMS family and production isolation level |
| Throwing a checked exception expecting default rollback | Spring always rolls back | Configure `rollbackFor` appropriately and verify after the transaction |

## 16. Designing an Integration Test for Transactions

When verifying a business operation with transaction boundaries, proceed in this order:

1. **Write down the invariant to verify.** For example, order and payment record must commit or roll back together.
2. **Identify the transaction owner.** Which service, test, or outer transaction opens the transaction?
3. **Determine propagation for each call.** Do child services use `REQUIRED`, `REQUIRES_NEW`, or another mode?
4. **Check invocation paths.** Are beans obtained from the Spring context and called through proxies? Are there self-invocations or async boundaries?
5. **Choose the right test type.** Unit tests for pure logic; integration tests with a real database for commit/rollback/locks/constraints.
6. **Create an independent observation boundary.** After the transaction ends, read data from another transaction or confirm data was rolled back.
7. **Test the right error types.** Runtime exceptions, checked exceptions, deadlocks, serialization failures, and constraint violations can have different recovery rules.
8. **Clean up deliberately.** Tests that actually commit must clean up data via fixtures/cleanup or dedicated databases/containers; do not rely on automatic rollback if the transaction committed.

## 17. Self-Check

**Scenario 1:** A `@Transactional` test method calls a `@Transactional(REQUIRED)` service method. The service returns normally. Can you conclude the service's transaction has committed?

**Answer:** No. The service normally joins the test-managed transaction. The transaction only finishes when Spring Test commits or rolls back the test transaction.

**Scenario 2:** A test calls `repository.saveAndFlush()` and finds the row inside the same transaction. What does that prove?

**Answer:** It shows the change was flushed to the database and is visible inside the current transaction. It does not prove the transaction committed; a rollback can still discard the change.

**Scenario 3:** A `@Transactional(REQUIRES_NEW)` method is called via `this.method()`. Is a new transaction guaranteed to open?

**Answer:** Not in default proxy mode. Self-invocation bypasses the proxy, so the transaction interceptor may not apply the called method's annotation.

**Scenario 4:** To verify a service commits before returning, what should the test do?

**Answer:** Do not wrap the service call in a test-managed transaction. Invoke the service bean through the Spring proxy, let the service transaction finish, and read the data using an independent transaction.

**Scenario 5:** You test an `AFTER_COMMIT` listener, yet the listener has not run right after the service returns. What is the likely cause?

**Answer:** The service may be participating in an outer test-managed transaction. The listener only runs when the transaction actually commits, so the transaction must finish before asserting.

**Scenario 6:** A service runs inside a transaction and calls an `@Async` method that updates the database. Does the service's transaction automatically transfer to the async thread?

**Answer:** Not in the standard imperative thread-bound model. The async work needs its own transaction if required, and the test must wait for the work to complete before checking results.

When testing transactions, observe the data on the far side of the commit or rollback boundary. Method names, isolated annotations, or a successful flush are never enough to prove the real boundary. Only when you identify the transaction owner, propagation, proxy call path, and completion point will tests accurately reflect how the application behaves in production.
