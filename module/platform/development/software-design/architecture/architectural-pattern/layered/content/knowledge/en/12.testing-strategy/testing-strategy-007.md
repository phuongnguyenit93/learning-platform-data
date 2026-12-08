# Testing Commits, Rollbacks, Concurrent Writes, and Consistency

A use case may pass when testing individual methods in isolation yet corrupt data when multiple transactions update concurrently or when a midpoint step fails. For example, a funds transfer must debit the source account and credit the target account within the same transaction. If only one change persists, balances become imbalanced. If two requests read the same old balance and then write, one update can overwrite the other.

Therefore, testing a layered architecture must go beyond confirming that a service called a repository. You must verify real transaction boundaries, post-commit and post-rollback states, behavior under concurrent writes, and the data invariants the business must uphold. This lesson focuses on those tests in Java/Spring applications using JPA and relational databases.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, the goal is to learn software organization using a layered architecture. The application layer usually owns use cases and transaction boundaries; the data access layer implements persistence operations; the database enforces atomicity, constraints, and locks. Tests must confirm the layers collaborate properly at real boundaries, rather than only testing each class in isolation.

## 1. What to test in transactions?

A transaction groups multiple data operations into a single unit of work. For a relational database transaction, two critical outcomes are:

- **Commit:** changes are confirmed and become visible according to the database's isolation rules.
- **Rollback:** changes in the transaction are discarded when the transaction fails or is marked rollback-only.

Transactions are commonly described by ACID properties:

| Property | Meaning | What to test |
|---|---|---|
| Atomicity | Changes in a transaction either all succeed or are all discarded | No partial update state remains after failure |
| Consistency | A transaction moves data from one valid state to another | Business invariants and constraints remain satisfied |
| Isolation | Concurrent transactions do not observe or overwrite one another beyond allowed bounds | Concurrent read/write behavior matches chosen isolation and locking |
| Durability | After commit, changes are durably confirmed as promised by the system | Results remain readable after transaction completion; deeper physical durability needs separate operational testing |

Testing transactions is not just verifying a method carries `@Transactional`. The annotation may not apply if calls bypass the Spring proxy, a transaction may be marked rollback-only, and errors may surface only during flush or commit. Tests must observe data state after the transaction boundary actually ends.

## 2. Choosing the right test layer

Each test type should verify a specific responsibility:

| Layer / Scope | Tool or approach | Question to answer |
|---|---|---|
| Domain | Pure Java unit tests | Are balance, quantity, state, and invariant rules correct? |
| Application | Unit tests with fake/mock ports | Does the use case orchestrate properly and request the needed operations? |
| Data access | Repository integration tests | Are mappings, queries, constraints, and locking accurate against the database? |
| Transaction boundary | Spring integration tests with real transaction manager | Do commit/rollback occur at the right scope and timing? |
| API | MVC/integration tests | Are transaction and conflict errors mapped into appropriate responses? |

You do not need a database for every unit test. Domain unit tests should be fast and focused on invariants. Application unit tests can use fake repositories to check orchestration order. However, mock repositories cannot prove transaction commits, rollbacks, unique constraints, or locks work properly. Those behaviors require integration tests with a real or compatible persistence provider and database.

## 3. Testing commits: verifying data after the transaction ends

Suppose `TransferService` transfers an amount between two accounts. Both debit and credit must reside in the same transaction:

~~~java
@Service
public class TransferService {
    private final AccountRepository accounts;

    public TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(UUID sourceId, UUID targetId, BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        Account source = accounts.findById(sourceId)
            .orElseThrow(() -> new AccountNotFoundException(sourceId));
        Account target = accounts.findById(targetId)
            .orElseThrow(() -> new AccountNotFoundException(targetId));

        source.debit(amount);
        target.credit(amount);
    }
}
~~~

Assume the repository returns entities managed within the persistence context. JPA dirty checking detects changes and writes them on flush. Commit tests should invoke the service through a proxied Spring bean so the real transaction interceptor wraps the method.

~~~java
@SpringBootTest
class TransferTransactionIT {
    @Autowired TransferService transfers;
    @Autowired AccountRepository accounts;
    @Autowired TransactionTemplate transactionTemplate;

    @Test
    void commitsBothSidesOfTransfer() {
        UUID sourceId = createAccount(new BigDecimal("100.00"));
        UUID targetId = createAccount(new BigDecimal("20.00"));

        transfers.transfer(
            sourceId, targetId, new BigDecimal("30.00")
        );

        AccountBalances balances = transactionTemplate.execute(status -> {
            Account source = accounts.findById(sourceId).orElseThrow();
            Account target = accounts.findById(targetId).orElseThrow();
            return new AccountBalances(
                source.getBalance(), target.getBalance()
            );
        });

        assertEquals(new BigDecimal("70.00"), balances.source());
        assertEquals(new BigDecimal("50.00"), balances.target());
    }
}
~~~

This is a structural example; `createAccount` must create data in a separate transaction, and `AccountBalances` is a test result type. `TransactionTemplate` in the read step starts a new transaction/persistence context after the service call returns. Re-reading from a fresh context confirms the result was committed, rather than merely seeing in-memory changes still sitting in the original persistence context.

A test might merely assert that the service throws no exception, but that is insufficient. Re-read the affected records and confirm both sides of the transaction changed accurately. For money, use appropriate decimal types with explicit scale, avoiding binary floating-point comparisons.

## 4. Testing rollbacks: midpoint failures leave no partial changes

If the source account lacks sufficient funds, the transfer must fail and both accounts' balances must remain unchanged. Tests must trigger the failure after the transaction begins and verify state from a new transaction.

~~~java
@Test
void rollsBackWhenBusinessOperationFails() {
    UUID sourceId = createAccount(new BigDecimal("10.00"));
    UUID targetId = createAccount(new BigDecimal("20.00"));

    assertThrows(
        InsufficientFundsException.class,
        () -> transfers.transfer(
            sourceId, targetId, new BigDecimal("30.00")
        )
    );

    AccountBalances balances = transactionTemplate.execute(status -> {
        Account source = accounts.findById(sourceId).orElseThrow();
        Account target = accounts.findById(targetId).orElseThrow();
        return new AccountBalances(
            source.getBalance(), target.getBalance()
        );
    });

    assertEquals(new BigDecimal("10.00"), balances.source());
    assertEquals(new BigDecimal("20.00"), balances.target());
}
~~~

This test confirms the application layer leaves no partial changes when a use case is rejected. You can also add a simulated failure occurring after updating the source account but before completing the target account, verifying rollback still discards all updates in the same transaction.

### 4.1. Spring rollback rules

By default, Spring marks a transactional method for rollback when it terminates with an unchecked exception (`RuntimeException` or `Error`). Checked exceptions do not trigger automatic rollback by default. If a use case must roll back on a checked exception, declare it explicitly:

~~~java
@Transactional(rollbackFor = ExternalTransferException.class)
public void transfer(...) throws ExternalTransferException {
    // Changes must roll back if this exception occurs.
}
~~~

Tests should cover the actual exception types the application uses rather than assuming all exceptions roll back identically. Also test cases where a component catches an exception and continues; the transaction may already be marked rollback-only and subsequently raise `UnexpectedRollbackException` upon commit.

### 4.2. Do not let a test's own transaction mask results

Test slices like `@DataJpaTest` normally run each test inside a transaction and roll back when the test finishes. While convenient for data isolation, this can obscure whether the service's transaction actually commits. If the test method itself carries `@Transactional`, the service call may join the outer test transaction under default propagation.

When testing service commit/rollback:

- Do not wrap the entire test in an outer transaction if the goal is checking service commit behavior.
- Call the service bean from the Spring context so calls go through the proxy.
- Re-read data in a fresh transaction or persistence context.
- If using `@DataJpaTest`, consider separating transaction tests, using programmatic transactions appropriately, or designing integration tests without an outer wrapping transaction.

Do not instantiate a service directly with `new` and expect `@Transactional` to work. The annotation only takes effect when invocations pass through Spring's transaction mechanism or an equivalent configured mechanism.

## 5. Testing concurrent writes with two independent transactions

A sequential test cannot prove the system handles two requests updating the same data properly. You need at least two independent transactions, each with its own persistence context, executed concurrently in a controlled manner.

For an entity with `@Version`, an optimistic locking scenario should ensure:

1. T1 reads the entity with its initial version.
2. T2 also reads the same entity/version before T1 writes.
3. T1 updates and commits successfully.
4. T2 attempts to update using the stale version and receives an optimistic locking conflict.
5. Re-reading the data shows T1's change is preserved and not overwritten.

The example below illustrates synchronizing two threads. The helper `executeInNewTransaction` represents running each task in a new transaction via `TransactionTemplate` or a separate transactional bean:

~~~java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowWrite = new CountDownLatch(1);

Callable<Void> updateA = () -> executeInNewTransaction(() -> {
    Product product = products.findById(productId).orElseThrow();
    bothRead.countDown();
    allowWrite.await();
    product.reduceStock(2);
    return null;
});

Callable<Void> updateB = () -> executeInNewTransaction(() -> {
    Product product = products.findById(productId).orElseThrow();
    bothRead.countDown();
    allowWrite.await();
    product.reduceStock(3);
    return null;
});

Future<?> first = executor.submit(updateA);
Future<?> second = executor.submit(updateB);

assertTrue(bothRead.await(5, TimeUnit.SECONDS));
allowWrite.countDown();

// Collect results from both Futures and assert one commits,
// one receives an optimistic locking conflict, then re-read state.
~~~

This is a test outline; add executor setup, cleanup, timeouts, and exception classification per your project. The key is that barriers force both transactions to read the same state before either writes. Without synchronization, the test could execute sequentially and fail to reproduce the conflict.

When using two threads, make sure the connection pool has enough connections for concurrent transactions. Threads must never share an `EntityManager` or managed entities from another thread. Collect `Future` results so exceptions in background threads are not silently dropped; always release latches and shut down executors in `finally`.

## 6. Testing pessimistic locking, timeouts, and deadlocks

For pessimistic locking, tests should verify the second transaction cannot acquire a conflicting lock while the first holds it:

1. T1 opens a transaction and acquires `PESSIMISTIC_WRITE` on a row.
2. T1 keeps the transaction open after acquiring the lock.
3. T2 opens an independent transaction and requests `PESSIMISTIC_WRITE` on the same row.
4. T2 must wait, or receive a lock timeout error according to configuration.
5. When T1 commits/rolls back, T2 can proceed if it has not timed out.

For stable tests, use latches to signal when T1 holds the lock and when T2 begins requesting it. Do not rely solely on `Thread.sleep` to guess ordering. You can use test timeouts to detect T2 blocking, while distinguishing test runner timeouts from database lock timeouts.

Deadlock tests can have two transactions lock two rows in opposite orders. The database usually selects one transaction as victim and rolls it back. Such tests are sensitive to database engine, isolation, timeouts, and scheduling; run them on a database compatible with the deployment environment, avoiding assuming H2 mimics production accurately.

These tests need bounded wait times and must always release transactions/locks in `finally`. A test hanging due to unclosed transactions can exhaust the connection pool and cause cascading failures in subsequent tests.

## 7. Testing consistency: asserting invariants, not just statements

Consistency in testing should be expressed as checkable invariants. For example, with funds transfer:

~~~text
balance(source) >= 0
balance(target) >= 0
totalBalanceAfter = totalBalanceBefore
If transfer fails: both balances remain unchanged
~~~

With inventory:

~~~text
availableQuantity >= 0
Total reserved + issued quantity does not exceed allowed quantity
An order is not recorded twice for the same idempotency key
~~~

With bounded reservations:

~~~text
confirmedReservations <= capacity
Each reservation request creates at most one active reservation
~~~

These invariants may span multiple rows or tables. Checking individual entities in isolation may not be enough. Write tests that run concurrent use cases and check overall state after all transactions finish.

Database constraints like `CHECK`, `UNIQUE`, and `FOREIGN KEY` are vital safeguards. Integration tests should confirm constraints are genuinely enforced. However, do not rely solely on constraints to replace business rules: the application layer still needs clear error responses while database constraints guard integrity at the storage layer.

## 8. Testing isolation and read/write phenomena

Isolation levels determine how much one transaction can observe changes from another. Commonly discussed phenomena include:

- **Dirty read:** reading data not yet committed by another transaction.
- **Non-repeatable read:** executing the same query for a row twice in one transaction and seeing different values because another transaction committed an update.
- **Phantom read:** executing a conditional query and getting a different set of rows later because another transaction inserted or deleted matching rows.
- **Lost update:** one change overwrites another because both transactions read stale state.

Do not deduce exact behavior solely from an isolation level name without knowing the database. Implementations of `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, predicate locks, and snapshots differ across database engines. Tests must run against the target database or one with compatible semantics, synchronizing transactions to accurately reproduce the phenomenon.

For example, if a use case must guarantee two reservations never exceed capacity, a test checking transactions one at a time is insufficient. Launch multiple transactions reading remaining capacity simultaneously and trying to book, then assert total final reservations do not exceed the limit. Depending on the model, solutions include optimistic versioning on an aggregate row, pessimistic locking, conditional atomic updates, unique constraints, or stronger isolation.

## 9. Transactions and side effects outside the database

A database transaction does not automatically roll back sent emails, HTTP requests to other services, or messages published to a broker. If a service executes in this order:

1. Save the order.
2. Send confirmation email.
3. Database transaction rolls back.

The user may receive an email for an order that does not exist. Rollback tests that inspect only the database will miss this side effect.

For messages or events needing consistency with data, a common solution is the transactional outbox: within the same transaction, write both the business data and an outbox record; a separate worker reads the outbox and publishes messages. Tests should verify:

- When the business transaction rolls back, the outbox record also does not exist.
- When the transaction commits, both business data and outbox are persisted together.
- The publisher may retry on errors, so consumers must test idempotency or deduplication.
- Successful publishing is never assumed to happen atomically with the database commit.

For multi-service workflows, sagas and compensating actions may be needed instead of a single distributed ACID transaction. Tests must verify final state and compensation behavior on step failure, rather than expecting a local database rollback to undo external services.

## 10. Choosing a suitable test database

Embedded databases like H2 enable fast testing of basic mappings and queries. However, locking behavior, isolation, SQL dialects, deferred constraints, data types, and deadlocks can differ from production.

For simple commit/rollback tests, an embedded database may suffice if relevant semantics match. For concurrent writes, pessimistic locks, deadlocks, isolation, or engine-specific SQL, use a real database via Testcontainers or an equivalent integration environment. The closer the database version and mode match production, the higher the confidence in results.

You do not need to run every unit test against containers. Stratify the suite:

- Domain/application unit tests run fast without a database.
- Repository and transaction integration tests use an appropriate database.
- A few end-to-end tests verify wiring from API to database.
- Load or chaos testing in a suitable environment if evaluating high load or infrastructure failures.

## 11. Avoiding pitfalls in transaction testing

- **Test method has its own transaction:** the test transaction may wrap the service transaction and roll back at the end, masking real commit behavior.
- **Re-reading in the same persistence context:** entity caches can return in-memory state instead of reading committed database state. Use a fresh transaction/context or clear the persistence context.
- **Using mocks to prove ACID:** mock repositories only prove method calls; they do not prove database rollbacks or locks.
- **Testing only one transaction:** sequential tests cannot uncover lost updates or deadlocks.
- **Using sleep for coordination:** thread ordering is unguaranteed; use latches/barriers and deliberate timeouts.
- **Not collecting exceptions from Futures:** failures in background threads may be swallowed, yielding false passes.
- **Checking only row counts:** an existing row does not prove balances, quantities, or business limits remain valid.
- **Failing to clean up data and locks:** a failing concurrency test can leave threads, transactions, or data that break later tests.
- **Assuming the test database equals production:** tests can pass while locking/constraint behavior in production differs.

## 12. Checklist for building the test suite

For each write use case, identify:

1. Which method or component holds the transaction boundary?
2. On success, which changes must commit together?
3. Which errors must roll back, and which exceptions require `rollbackFor`?
4. Can concurrent writes occur on a single row or across multiple rows?
5. Which isolation, versioning, lock, or constraint protects invariants?
6. Are there tests with two independent transactions and synchronized contention timing?
7. Are outcomes re-read from a fresh transaction/persistence context?
8. How are out-of-database side effects handled via outbox, idempotency, or sagas?
9. Is the test database sufficiently compatible with production for the behavior being verified?

A strong test suite does not try to prove the entire database with mocks or a single end-to-end test. It combines unit tests for rules, integration tests for persistence and transactions, and controlled concurrency tests for critical invariants. By testing commits, rollbacks, conflicts, and overall state, the development team gains reliable evidence that layers coordinate properly and data stays consistent under errors or concurrent load.
