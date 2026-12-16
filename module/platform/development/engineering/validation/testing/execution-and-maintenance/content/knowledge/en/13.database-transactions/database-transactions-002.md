# Transaction Scope in Tests and the Invoked Application

A test can create data, invoke a service, read results, and then roll back so the database stays clean. This technique is very useful for automated testing, but it is only safe when the team understands which transaction wraps the operation and which transaction the application actually opens. If the test and the application use different transactions, rolling back the test will not necessarily undo changes committed by the application. Conversely, if a test inadvertently wraps all application operations inside an uncommitted transaction, the test can produce behavior different from production execution.

**Transaction scope** is the boundary defining which database read/write operations belong to the same transaction, who begins and ends the transaction, whether a transaction joins an existing transaction, and when changes are committed or rolled back. In testing, you must distinguish transactions managed by the test framework from transactions managed by the service or application.

This lesson explains how to identify transaction boundaries between tests and the invoked application, how transaction propagation affects data, why test rollback might not undo side effects, and how to design tests that properly verify commit/rollback behavior. Examples use Java, JDBC, JPA, and Spring TestContext; the principles apply to other transaction-managing frameworks as well.

After this lesson, learners will be able to:

- Explain transaction boundaries and distinguish test-managed from application-managed transactions.
- Determine when a service joins the test's transaction and when it opens a separate transaction.
- Analyze the impact of propagation modes such as REQUIRED, REQUIRES_NEW, and NESTED.
- Understand differences between direct service invocation, HTTP calls, and asynchronous execution.
- Distinguish flush from commit and understand data visibility across transactions.
- Design rollback, commit, and cleanup tests suited to the test goal.
- Detect side effects that are not rolled back alongside a database transaction.
- Verify database state using an independent transaction and traceable evidence.

## 1. Transactions and Their Boundaries

### 1.1. What Is a Transaction?

A database transaction is a unit of work comprising one or more data operations managed as a single whole. Transactions are commonly described by the ACID properties:

- **Atomicity:** operations within a transaction are applied as a unit; on rollback, uncommitted changes belonging to the transaction are undone.
- **Consistency:** a transaction transitions data from one valid state to another according to defined constraints.
- **Isolation:** concurrent transactions are separated according to the database's isolation level.
- **Durability:** once committed successfully, changes are persisted according to the system's durability guarantees.

A transaction does not automatically encompass every activity occurring inside the same test method. It only includes operations executed through resources and transaction managers within that scope.

For example, a transaction might include:

1. Reading account balance.
2. Validating sufficient balance.
3. Debiting the source account.
4. Crediting the destination account.
5. Recording the transfer history.
6. Committing if all operations succeed.

If recording the transfer history fails before commit, balance updates within the same transaction must be rolled back to avoid a state where money is debited without being credited.

### 1.2. Transaction Boundary

A transaction boundary defines the start and end points of a transaction:

~~~text
BEGIN TRANSACTION
    read account
    validate balance
    update source account
    update destination account
    insert transfer record
COMMIT
~~~

If an error occurs before commit:

~~~text
BEGIN TRANSACTION
    read account
    update source account
    update destination account
    insert transfer record -> ERROR
ROLLBACK
~~~

This boundary can be managed via JDBC, JPA, a Spring transaction manager, or another framework mechanism. The key is identifying exactly which operations share a transaction and who is responsible for ending it.

### 1.3. One Test Method Does Not Equal One Transaction

A single test method may:

- Have no transaction at all.
- Run inside a transaction opened by the test framework.
- Call a service that opens its own transaction.
- Call multiple services using different transaction managers.
- Send an HTTP request to an application in another process, where the server opens its own transaction.
- Send a message or spawn an asynchronous task running outside the test's transaction.

Therefore, do not assume every database write triggered in a test will roll back when the test finishes.

## 2. Test-Managed and Application-Managed Transactions

### 2.1. Test-Managed Transaction

A test-managed transaction is a transaction opened and closed around a test by the testing framework. With the Spring TestContext Framework, a test method or class can be annotated with `@Transactional` so the framework manages a test transaction.

Example:

~~~java
@SpringBootTest
@Transactional
class OrderServiceTest {
    @Autowired
    OrderService orderService;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void createsOrder() {
        Order order = orderService.createOrder(testCustomer());

        assertNotNull(order.getId());
        assertEquals(1, orderRepository.count());
    }
}
~~~

In a typical Spring TestContext configuration, the transaction rolls back when the test finishes. This isolates data between test runs. However, rollback only affects changes within that test-managed transaction.

Verify that the test actually uses the intended transaction manager and datasource. If a repository or service uses a different datasource, the test transaction does not automatically cover that resource.

### 2.2. Application-Managed Transaction

An application-managed transaction is opened during application business processing, for example via `@Transactional` on a service or using the framework's transaction API.

~~~java
@Service
public class TransferService {
    @Transactional
    public void transfer(long sourceId, long targetId, BigDecimal amount) {
        accountRepository.debit(sourceId, amount);
        accountRepository.credit(targetId, amount);
        transferRepository.insert(sourceId, targetId, amount);
    }
}
~~~

The service's transaction may:

- Join an existing transaction.
- Open a new transaction.
- Suspend the current transaction.
- Use savepoints or nested behavior if supported by the platform.
- Not open a transaction if propagation configuration forbids participation.

Actual behavior depends on the framework, transaction manager, datasource, and how the method is invoked.

### 2.3. Comparing the Two Transaction Types

| Characteristic | Test-Managed | Application-Managed |
|---|---|---|
| Who starts it? | Test framework | Service/application or transaction API |
| Goal | Isolate test state | Ensure business data integrity |
| When it ends | Follows test lifecycle | Follows application processing boundary |
| Default outcome | Spring TestContext typically rolls back | Follows application commit/rollback and rollback rules |
| Scope | Resources managed by the test transaction manager | Resources participating in the service's transaction |
| Risk when confused | Assuming all side effects will roll back | Service may commit independently of the test |

The two transaction types are not mutually exclusive. Within a test, an application service can join a transaction opened by the test. But that only happens when invocation style, propagation, and the transaction manager permit it.

## 3. When Does the Application Join the Test's Transaction?

This is the most critical question when writing database integration tests.

### 3.1. Direct Service Call in the Same Process

Suppose a test calls an injected Spring bean:

~~~java
@SpringBootTest
@Transactional
class InventoryServiceTest {
    @Autowired
    InventoryService inventoryService;

    @Test
    void reservesStock() {
        inventoryService.reserve("SKU-100", 2);
    }
}
~~~

If a test-managed transaction is active, the service uses the same transaction manager, and the service method has `REQUIRED` propagation (Spring's common default), the service call typically joins the existing transaction. Database changes belong to the test transaction and are rolled back when the test ends.

Conditions to verify:

- The test transaction started before calling the service.
- The service is invoked through an appropriate transaction interception mechanism.
- The service and test share the same transaction manager or transactional resource.
- No propagation setting opens an independent transaction.
- Code does not switch to a different thread.

### 3.2. Calling Methods Without Passing Through a Proxy

In Spring proxy mode, `@Transactional` is typically applied when calls go through a proxy. A method inside the same object calling another method on itself (self-invocation) can bypass the proxy and fail to trigger transaction advice as expected.

Example:

~~~java
@Service
public class OrderService {
    public void process() {
        saveOrder(); // self-invocation
    }

    @Transactional
    public void saveOrder() {
        orderRepository.save(new Order());
    }
}
~~~

If `process()` directly calls `saveOrder()` on the same instance, the annotation on `saveOrder()` may not take effect in default proxy mode. Design clear service boundaries or call through the appropriate bean/proxy; never look solely at an annotation and assume a transaction certainly exists.

### 3.3. Different Transaction Managers or Datasources

An application may use multiple datasources or transaction managers—for example, an orders database and a reporting database. A test transaction bound to transaction manager A does not automatically roll back changes on datasource B.

Record:

- The transaction manager bean used by the test.
- The service's transaction manager.
- Corresponding datasources or entity manager factories.
- Coordination mechanisms if multiple resources exist.
- Whether transactions are managed in a distributed manner.

Do not assume two repositories run in the same transaction just because they are called from the same service method.

## 4. Transaction Propagation and Its Impact on Tests

Propagation defines how a method joins an existing transaction or creates a new one. In Spring, common values include REQUIRED, REQUIRES_NEW, SUPPORTS, MANDATORY, NOT_SUPPORTED, NEVER, and NESTED.

### 4.1. REQUIRED

`Propagation.REQUIRED` is the common default. If a transaction already exists, the method joins it; otherwise, the framework opens a new transaction.

~~~java
@Transactional(propagation = Propagation.REQUIRED)
public void reserveStock(String sku, int quantity) {
    inventoryRepository.decrease(sku, quantity);
}
~~~

In a transactional test, this method usually shares the test transaction if using the same transaction manager and called through the proxy. When the test rolls back, the method's changes roll back as well.

### 4.2. REQUIRES_NEW

`Propagation.REQUIRES_NEW` suspends the current transaction and opens an independent transaction for the invoked method. The new transaction can commit as soon as the method completes successfully, even if the outer transaction later rolls back.

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAuditRecord(String action) {
    auditRepository.save(new AuditRecord(action));
}
~~~

If a `@Transactional` test calls this audit service, the audit record may commit independently. When the test finishes and rolls back the outer transaction, the record committed in the REQUIRES_NEW transaction can still persist.

This is a common reason tests leave data behind despite being marked for rollback. When testing services that use REQUIRES_NEW, prepare dedicated cleanup or verify independent transaction states.

### 4.3. NESTED

`Propagation.NESTED` can create a nested transaction based on a savepoint within the current transaction if supported by the transaction manager and database. Rolling back the nested portion can revert to the savepoint without rolling back the entire outer transaction.

NESTED is not the same as REQUIRES_NEW: a nested transaction typically remains inside the outer physical transaction. Support depends on the transaction manager, driver, and database; do not assume every JPA configuration supports it.

### 4.4. Other Propagation Modes

| Propagation | General Behavior | Testing Notes |
|---|---|---|
| REQUIRED | Joins current transaction or opens a new one | Usually joins test transaction if sharing manager |
| REQUIRES_NEW | Suspends current transaction, opens a new one | Can commit and survive test rollback |
| SUPPORTS | Joins if present; otherwise runs non-transactionally | Behavior depends on context and resources |
| MANDATORY | Requires an active transaction | Fails if called outside a transaction |
| NOT_SUPPORTED | Suspends current transaction and runs without one | Can cause side effects outside test rollback |
| NEVER | Requires no active transaction | Fails if called when a test transaction is active |
| NESTED | Uses nested transaction/savepoint if supported | Verify actual platform support |

### 4.5. Verifying Propagation via Database State

Do not merely assert that the method returned successfully. Inspect the data from a separate transaction after the test transaction ends.

A test may require two phases:

1. Inside the test transaction, invoke the service and verify intermediate state.
2. End the transaction intentionally via commit or rollback.
3. Use an independent transaction to confirm whether the data exists.

Reading back solely from the same persistence context can expose uncommitted changes, creating the false impression that the data was durably persisted.

## 5. Default Rollback in Spring TestContext

### 5.1. Default Behavior

In Spring TestContext, a test method annotated with `@Transactional` typically runs inside a test-managed transaction and rolls back upon completion. `@Rollback` or `@Commit` can control the outcome.

~~~java
@SpringBootTest
@Transactional
class CustomerRepositoryTest {
    @Autowired
    CustomerRepository repository;

    @Test
    void insertsCustomerAndRollsBack() {
        repository.save(new Customer("qa-user-01"));

        assertTrue(repository.existsByEmail("qa-user-01@example.test"));
    }
}
~~~

After the test, the transaction is rolled back by default, so data is not committed to the database. Subsequent tests must not rely on data created by an earlier test.

### 5.2. @Rollback and @Commit

You can explicitly request a commit:

~~~java
@Test
@Transactional
@Commit
void persistsReferenceData() {
    repository.save(new Customer("qa-user-02"));
}
~~~

Or use:

~~~java
@Test
@Transactional
@Rollback(false)
void persistsReferenceData() {
    repository.save(new Customer("qa-user-03"));
}
~~~

Tests that commit data can introduce dependencies across runs, so they require namespaced data and explicit cleanup afterward. Do not use commit simply to make data visible to other tests without a lifecycle management plan.

### 5.3. Programmatic Control with TestTransaction

Spring TestContext provides `TestTransaction` to control the test transaction when a test needs to commit or end a transaction mid-test.

~~~java
@Test
@Transactional
void commitsThenVerifiesWithNewTransaction() {
    repository.save(new Customer("qa-user-04"));

    TestTransaction.flagForCommit();
    TestTransaction.end();

    TestTransaction.start();
    assertTrue(repository.existsByEmail("qa-user-04@example.test"));
}
~~~

This example illustrates the concept: flag the current transaction for commit, end it, then start a new test transaction to verify. Ensure the test context and transaction manager are configured properly. Committed data requires independent cleanup.

### 5.4. `@Transactional` Attributes in Tests

Do not assume every attribute of `@Transactional` on an application method carries the exact same meaning when placed on a test method. For Spring TestContext test-managed transactions, attribute support is limited: `value` and `transactionManager` select the transaction manager; propagation only supports `NOT_SUPPORTED` and `NEVER` to disable the test-managed transaction. Since Spring 6.2, rollback rules `rollbackFor`, `rollbackForClassName`, `noRollbackFor`, and `noRollbackForClassName` are also supported. Attributes such as isolation, timeout, and readOnly are not applied the same way as on application-managed transactions. Check the documentation for your exact Spring version before relying on these attributes.

A test-managed transaction is bound to the test method lifecycle. Callbacks such as `@BeforeEach` and `@AfterEach` generally execute inside the test's transaction; `@BeforeAll` and `@AfterAll` run outside individual test method transactions. If fixtures are created in `@BeforeAll`, do not assume they will roll back with an individual test's transaction.

## 6. When Tests Call the Application via HTTP or Another Process

### 6.1. Test Transactions Do Not Wrap Server-Side Transactions

In integration tests calling HTTP endpoints, the test and the application typically run in separate threads or processes. A transaction opened by the test framework on the test thread is not automatically propagated across HTTP requests to the server.

~~~text
Test process
  BEGIN test transaction
  HTTP POST /orders
                    Application process
                      BEGIN application transaction
                      INSERT order
                      COMMIT
  ROLLBACK test transaction
~~~

In this diagram, the server-side transaction commits independently. Rolling back the test transaction does not delete the order created by the HTTP request.

This is especially important for Spring Boot random-port tests, applications running on a real server, test containers, or staging environments.

### 6.2. Managing Data for HTTP Integration Tests

You can choose among the following strategies:

- Use cleanup APIs or administrative endpoints restricted to the test environment.
- Create data with a namespace/run ID for precise deletion.
- Use a dedicated database/schema/container per run.
- Use server-side fixture setup/teardown or transaction hooks if explicitly supported by the application.
- Use database snapshot/restore when supported by the platform and cost-effective.

Do not rely on `@Transactional` on the test method to roll back changes committed on the server.

### 6.3. Distinguishing In-Process and Out-of-Process Calls

| Call Type | Can Test Transaction Wrap Service Operations? | How to Verify |
|---|---|---|
| Direct repository call on same thread | Yes, if sharing transaction resource/manager | Verify active transaction |
| Spring service bean via proxy on same thread | Yes, if propagation joins existing transaction | Check manager and propagation |
| Service call via HTTP | Typically no | Check server transaction and cleanup |
| Call via message broker | Not automatically | Track consumer transaction and message lifecycle |
| Async call to another thread | Not automatically | Verify new transaction in worker |
| Service using a different datasource | Not by default | Check transaction manager/resource |

## 7. Transactions and Asynchronous Execution

### 7.1. Thread-Bound Transactions

In Spring's common imperative transaction model, transaction resources are bound to the current thread. When work moves to another thread, the active transaction is not automatically transferred.

Example:

~~~java
@Transactional
public void submitOrder(OrderRequest request) {
    orderRepository.save(toOrder(request));
    asyncNotifier.notifyOrderCreated(request);
}
~~~

If `notifyOrderCreated` executes via an executor or `@Async` on another thread, the worker does not automatically join the calling thread's transaction. The worker needs its own transaction if it performs database writes.

### 7.2. Risk of Reading Uncommitted Data

If an async worker runs before the outer transaction commits, the worker may not see the newly written data. Depending on the isolation level, databases usually forbid other transactions from reading uncommitted data. The worker might receive an ID yet find no matching record when querying.

One solution is emitting the signal only after commit, or using an outbox mechanism to persist events in the same transaction as business data.

### 7.3. After-Commit Events

Spring supports transaction-bound event listeners with phases such as AFTER_COMMIT. The listener runs only after the transaction commits successfully.

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onOrderCreated(OrderCreatedEvent event) {
    notificationService.sendOrderConfirmation(event.orderId());
}
~~~

In a test-managed transaction that rolls back by default, an AFTER_COMMIT listener may not run because the transaction never commits. If a test must verify post-commit listeners, perform an intentional commit or test separately through an appropriate integration flow.

### 7.4. Never Assume Database Rollback Reverts External Side Effects

Emails, HTTP calls, dispatched messages, filesystem writes, cache updates, and calls to payment providers are not automatically rolled back alongside a database transaction. Depending on business requirements, use an outbox, transaction synchronization, or compensating actions.

Tests must identify which side effects are reversible, which must be mocked/sandboxed, and which require dedicated cleanup.

## 8. Flush, Commit, and Data Visibility

### 8.1. Flush Is Not Commit

With JPA/Hibernate, `flush()` synchronizes changes in the persistence context to the current database connection. It does not end the transaction and does not make data durable or visible to other transactions.

~~~java
entityManager.persist(order);
entityManager.flush();

// SQL has been sent to the database within the current transaction.
// The transaction can still roll back.
~~~

Some constraint errors only surface during flush because changes previously sat in the persistence context. Hence, tests verifying SQL or constraint failures may need an explicit flush.

### 8.2. Commit Ends the Transaction Successfully

Commit confirms the transaction's changes. After commit, other transactions can observe the data according to the database's isolation level and semantics.

If a test merely calls repository save and immediately reads back from the same persistence context, it has not proven the data was committed. To test cross-transaction visibility, end the current transaction and read from an independent transaction.

### 8.3. Persistence Context Caching Can Skew Test Results

A JPA persistence context keeps managed entities in memory. Re-reading the same entity may return values from the first-level cache without issuing a fresh query.

In some tests, you can use:

~~~java
entityManager.flush();
entityManager.clear();
~~~

`flush()` synchronizes changes to the database; `clear()` detaches entities from the persistence context so subsequent reads must reload from the database. However, this still does not commit the transaction. It only prevents tests from drawing conclusions based on in-memory managed objects.

### 8.4. Example: Testing a Database Constraint

~~~java
@Test
@Transactional
void duplicateEmailViolatesUniqueConstraint() {
    repository.save(new Customer("same@example.test"));
    repository.save(new Customer("same@example.test"));

    assertThrows(
        DataIntegrityViolationException.class,
        entityManager::flush
    );
}
~~~

This example depends on the schema having a unique constraint and how exceptions are translated by the persistence provider. Some databases or providers may only detect errors at flush or commit. Tests should pinpoint the actual failure point rather than assuming all constraints are checked identically.

## 9. Isolation Levels and Cross-Transaction Data Visibility

### 9.1. Isolation Levels

Isolation levels define how concurrent transactions observe each other's changes. Common levels:

| Isolation | General Characteristics |
|---|---|
| READ_UNCOMMITTED | May permit dirty reads if supported by the database |
| READ_COMMITTED | Reads only data committed at read time |
| REPEATABLE_READ | Provides more stable repeated reads; specifics depend on database |
| SERIALIZABLE | High isolation; reduces anomalies but may increase contention |

Identical isolation level names do not guarantee identical implementations across all databases. Check the actual engine, version, and configuration.

### 9.2. Dirty Reads and Uncommitted Data

At common isolation levels such as READ_COMMITTED, transaction B cannot see uncommitted data from transaction A. Consequently:

1. Test transaction A inserts an order without committing.
2. A worker or HTTP request in transaction B queries for that order.
3. Transaction B does not find the order.
4. The test may mistakenly conclude the service failed to create the data.

Before concluding, verify whether transaction A committed and whether transaction B uses the same database/schema.

### 9.3. Non-Repeatable Reads and Phantom Reads

Depending on the isolation level, a transaction may read the same row twice and receive different values, or execute the same query and see newly added records. These are phenomena to understand when testing concurrency.

Concurrency tests should explicitly specify:

- Isolation level of each transaction.
- Start and commit timing.
- Locks or optimistic versions.
- Thread ordering and barriers.
- Expected outcome on conflict.
- How data is cleaned up after the test completes.

Avoid fixed sleeps to simulate transaction ordering when deterministic synchronization via latches, barriers, or explicit test hooks is possible.

## 10. Rollback Rules and Exceptions in Application Transactions

### 10.1. Spring Application Transaction Rollback Rules

In Spring, application transactions by default typically roll back when a method throws a `RuntimeException` or `Error`. Checked exceptions do not trigger rollback by default unless a rollback rule is configured.

Example:

~~~java
@Transactional
public void createInvoice() throws IOException {
    invoiceRepository.save(new Invoice());
    throw new IOException("external document generation failed");
}
~~~

Without a rollback rule configured, a checked exception like IOException may not roll back the transaction under Spring's defaults. This can cause the invoice to be committed even though the method threw an exception.

You can configure:

~~~java
@Transactional(rollbackFor = IOException.class)
public void createInvoice() throws IOException {
    invoiceRepository.save(new Invoice());
    throw new IOException("external document generation failed");
}
~~~

Distinguish application transaction rollback rules from Spring TestContext's test-managed transactions. The test framework may roll back the entire test transaction by default when finishing, even if the application method has different rollback rules; yet a REQUIRES_NEW transaction that committed independently will still not be rolled back by the outer transaction.

### 10.2. Transactions Marked Rollback-Only

When an error occurs inside a participating transaction, the transaction manager or framework may mark the current transaction as rollback-only. Even if the caller catches the exception and continues, the final commit can fail or roll back.

Tests should verify the final outcome of the transaction rather than only asserting that an exception was caught. If the transaction was marked rollback-only, the final state may differ from what the caller intended.

### 10.3. Testing Rollback Rules

To test actual application rollback rules:

1. Invoke the service through a real transaction proxy.
2. Perform a database change before the exception point.
3. Complete the application transaction along its real path.
4. Read data using an independent transaction.
5. Verify whether data exists or not according to the rollback rule.
6. Clean up committed test data if any.

A test method wrapped by a test-managed transaction can obscure the service's own commit/rollback outcome. Choose a test design that lets you observe the application's transaction boundary.

## 11. Designing Tests by Transaction Goal

Not every test needs the same strategy. Select transaction management based on what needs to be verified.

### 11.1. Testing Repository Logic in a Rollback Transaction

Suitable for verifying queries, mappings, and constraints inside a test-managed transaction.

- Use a dedicated test database.
- Open a transaction around the test.
- Prepare fixtures.
- Execute operations and assertions.
- Roll back after the test.
- Avoid external side effects that cannot roll back.

### 11.2. Testing an Application Service Joining an Outer Transaction

Used when verifying a service joins a test-managed transaction via REQUIRED propagation.

- Call the service bean through its proxy.
- Confirm the same transaction manager is used.
- Assert state within the transaction.
- Confirm rollback when the test ends.
- Add separate tests to verify real commits if required by business logic.

### 11.3. Testing REQUIRES_NEW or Independent Commits

Used when verifying an independent transaction:

- Create data with a unique ID.
- Call the REQUIRES_NEW service.
- End the outer test transaction with rollback.
- Query using a new transaction or independent connection.
- Confirm the independent data persists.
- Clean up committed data using a dedicated mechanism.

### 11.4. HTTP Integration Tests

Used when testing full server flows:

- Call the real endpoint.
- Verify status and response.
- Inspect the database via an independent transaction.
- Do not rely on test-client rollback.
- Clean up data via admin APIs or fixture namespaces.
- Check asynchronous side effects and eventual consistency.

### 11.5. Strategy Selection Matrix

| Goal | Suitable Transaction | Data Cleanup Approach |
|---|---|---|
| Repository query/mapping | Test-managed rollback | Transaction rollback |
| REQUIRED service joining test transaction | Test-managed rollback | Transaction rollback |
| REQUIRES_NEW service | Independent transaction | Dedicated cleanup after verification |
| Commit behavior | Real application transaction commit | Cleanup by ID/run namespace |
| HTTP endpoint | Server-managed transaction | Cleanup API or database reset |
| Async worker | Worker's transaction | Await, verify, and clean up independently |
| AFTER_COMMIT event | Transaction must commit | Clean up side effects after test |
| Concurrency/isolation | Multiple independent transactions | Clean up after all workers complete |

## 12. Practical Example: Test Rollback Missing an Independent Transaction

Suppose an order placement flow executes:

1. Save the order.
2. Write an audit record via a service using REQUIRES_NEW.
3. Emit a post-commit notification event.

The test is annotated with `@Transactional` and calls the order service directly.

### 12.1. Transaction Diagram

~~~mermaid
sequenceDiagram
    participant T as Test transaction
    participant O as OrderService
    participant A as AuditService
    participant DB as Database
    participant E as Event listener

    T->>O: createOrder()
    O->>DB: INSERT order (REQUIRED)
    O->>A: writeAudit()
    Note over T,A: REQUIRES_NEW suspends outer transaction
    A->>DB: INSERT audit
    A->>DB: COMMIT audit transaction
    A-->>O: return
    O-->>T: return order
    Note over T,DB: Test ends and rolls back outer transaction
    T->>DB: ROLLBACK order transaction
    Note over E: AFTER_COMMIT listener does not run if outer transaction rolled back
~~~

### 12.2. Observable Outcomes

- The order insert belongs to the test transaction and is rolled back.
- The audit record commits inside REQUIRES_NEW and can remain persisted.
- The AFTER_COMMIT event listener does not run because the outer transaction did not commit.
- A test checking only the order count after rollback may miss the persisting audit record.

### 12.3. How to Test Correctly

- Use unique IDs for both order and audit records.
- Verify the audit record using an independent transaction after the test transaction ends.
- Confirm the event listener runs only when the outer transaction commits.
- Use an intentional commit test or separate integration test for after-commit behavior.
- Clean up committed audit records via dedicated fixture cleanup.
- Record run ID and resource IDs for traceability.

## 13. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Assuming `@Transactional` on a test rolls back all changes | REQUIRES_NEW or HTTP server transactions still commit | Identify transaction managers and boundaries for each operation |
| Calling a service directly and assuming annotations always apply | Self-invocation can bypass proxies | Check invocation paths and transaction interception |
| Using multiple datasources with only one transaction manager | Part of the data is not rolled back with the rest | Identify resources and coordination mechanisms |
| Reading back only within the persistence context | Sees cached data even if uncommitted | Flush/clear or query from an independent transaction |
| Confusing flush with commit | Wrong conclusions about durability and visibility | End the transaction, then verify from another transaction |
| HTTP tests relying on test method rollback | Server already committed data independently | Clean up via API or dedicated namespaces |
| Assuming async workers inherit transactions | Workers miss uncommitted data or commit separately | Manage transactions inside workers and synchronize completion |
| Not checking rollback rules for checked exceptions | Data can commit unexpectedly | Configure `rollbackFor` and test final outcomes |
| Using `@Commit` to share fixtures across tests | Order-dependent tests and leftover data | Create isolated fixtures and controlled cleanup |
| Not awaiting events/workers before cleanup | Cleanup runs too early or workers recreate data | Await completion and verify final state |
| Checking only the exception | Unknown whether transaction committed or rolled back | Query state via an independent transaction |

## 14. Transaction Boundary Verification Workflow

Apply this workflow whenever tests involve a database:

1. **Define the goal:** testing queries, rollback, commit, propagation, concurrency, or side effects.
2. **List resources:** datasources, transaction managers, entity managers, queues, caches, and external services.
3. **Trace call flow:** test calls repository/service directly, via proxy, HTTP, or async.
4. **Mark transactions:** begin, join, suspend, commit, and rollback points.
5. **Check propagation:** REQUIRED, REQUIRES_NEW, NESTED, or non-transactional behavior.
6. **Prepare isolated data:** use IDs and namespaces scoped by test/run.
7. **Execute operations:** log timestamps, transaction context, and resource IDs.
8. **End transactions intentionally:** commit or roll back according to the goal.
9. **Verify independently:** query from a new transaction or connection when needed.
10. **Check side effects:** events, messages, emails, caches, and async workers.
11. **Clean up:** delete committed resources or resources outside the test transaction.
12. **Record evidence:** run ID, redacted SQL/logs, transaction status, and verification results.

## 15. Evidence and Traceability

A transaction test report should enable investigators to understand which transactions ran and the final data state.

| Category | Information to Store |
|---|---|
| Identification | Run ID, test ID, attempt, timestamp |
| Application | Build, commit, service, and endpoint |
| Database | Engine/version, schema, datasource alias |
| Transaction | Manager, propagation, isolation, begin/end |
| Execution | In-process, HTTP, async, worker/thread |
| Data | Fixture version, entity ID, run namespace |
| Outcome | Commit/rollback, exception, rollback-only |
| Verification | Independent transaction, query result, row count |
| Side effects | Event/message ID, delivery status, cleanup |
| Evidence | Test report, log reference, correlation ID |

Do not log passwords, connection strings with credentials, tokens, or personal data in reports. Use datasource aliases, secret references, and sanitized data IDs.

### 15.1. Example Transaction Report

~~~yaml
run_id: DB-TX-TEST-042
test_id: OrderServiceTest.requiresNewAuditSurvivesOuterRollback
environment: integration-test
application_build: build-1842
database:
  engine: PostgreSQL
  schema: test_run_042
transaction:
  test_managed: true
  application_propagation: REQUIRES_NEW
  outer_result: ROLLED_BACK
  inner_result: COMMITTED
verification:
  method: independent_connection
  order_record_exists: false
  audit_record_exists: true
cleanup:
  audit_record: CLEANED
evidence:
  test_report: junit-report.xml
  log_reference: db-tx-run-042
~~~

This structure is illustrative. Actual values should come from the run and transaction observability tools; never infer commit status solely because a method returned normally.

## 16. Transaction Test Review Checklist

### Boundaries and Ownership

- [ ] Identified test-managed vs. application-managed transactions.
- [ ] Identified the transaction manager and datasource used by the test.
- [ ] Verified services are called through proxies when transaction advice is required.
- [ ] Identified which transactions join, suspend, or open new transactions.
- [ ] Accounted for HTTP, async, message, and thread boundaries.

### Commit, Rollback, and Visibility

- [ ] Distinguished flush from commit.
- [ ] Checked whether persistence context caching affects assertions.
- [ ] Verified propagation and rollback rules.
- [ ] Accounted for checked exceptions and rollback-only states.
- [ ] Used an independent transaction when verifying commits.
- [ ] Checked isolation level and data visibility.

### Data and Side Effects

- [ ] Fixtures use run-specific IDs/namespaces.
- [ ] Independently committed data has dedicated cleanup.
- [ ] Async workers are awaited before verification or cleanup.
- [ ] AFTER_COMMIT events are tested using transactions that actually commit.
- [ ] Non-database side effects are mocked, sandboxed, or compensated.
- [ ] Cleanup only deletes data owned by the test.

### Reporting

- [ ] Run ID, build, schema, and database version are recorded.
- [ ] Transaction manager, propagation, and isolation are recorded.
- [ ] Commit/rollback results are verified with evidence.
- [ ] Logs and reports contain no secrets or sensitive data.
- [ ] Tests do not depend on data created by other tests.

## 17. Quality Metrics for Transaction Testing

| Metric | Meaning | How to Use It |
|---|---|---|
| Transaction leak count | Number of times tests leave unexpected data behind | Spot REQUIRES_NEW, HTTP, or async side effects |
| Rollback verification rate | Percentage of tests verifying data actually rolled back | Catch tests relying solely on annotations |
| Independent commit test coverage | Coverage of real commit behavior | Ensure critical business flows are verified |
| Cleanup failure rate | Failure rate of cleaning up committed data | Improve fixtures and database permissions |
| Cross-test data collision | Frequency of tests colliding on another test's data | Improve namespacing and isolation |
| Async completion timeout | Tests failing to await worker completion | Review synchronization and timeouts |
| Transaction boundary mismatch | Frequency where actual transactions differ from design | Inspect proxies, managers, and propagation |
| Test data residue age | Age of remaining test data | Manage TTLs and periodic cleanup |

Do not optimize solely for the number of tests using default rollback. A suite can leave a clean database yet fail to verify real commits, after-commit events, independent transactions, or real HTTP behavior. Balance fast isolated tests with integration tests that verify real transaction boundaries.

## 18. Key Operational Principles to Remember

- One test method does not mean a single transaction.
- Explicitly identify who opens and closes each transaction.
- Expect a service to join the test transaction only when sharing the resource/manager with compatible propagation.
- Understand REQUIRED, REQUIRES_NEW, NESTED, and other propagation modes.
- Test rollback does not undo independently committed transactions.
- Test transactions do not automatically propagate across HTTP, message brokers, or async threads.
- Flush synchronizes the persistence context to the database without committing.
- Verify commit/rollback via an independent transaction when required by the goal.
- Verify post-commit side effects and worker-created data.
- Use namespaced fixtures and explicit cleanup for committed data.
- Record transaction context, run ID, and evidence so results are reproducible.

Properly managing transaction scope ensures tests accurately reflect how the application handles data at runtime. When teams distinguish test transactions from service transactions, understand propagation, and verify state via independent transactions, tests avoid both hazards: leftover garbage data and false passes caused by observing uncommitted changes within the current transaction.
