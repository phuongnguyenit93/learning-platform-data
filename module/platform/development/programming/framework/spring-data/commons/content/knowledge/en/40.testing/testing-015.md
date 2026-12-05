# Isolating Fixtures, Cleaning Up Data, and Verifying Post-Commit State

A repository test can pass when run alone yet fail inside the full suite because data from an earlier test still exists. It can also report success despite never committing: the entity still sits in the persistence context, or every assertion runs inside a transaction that the framework rolls back after the test method finishes.

In the **Testing** chapter of the **SPRING_DATA_COMMONS** module, this lesson covers managing fixtures, choosing cleanup scopes, and observing post-commit data. Repository, CRUD, query, pagination, and auditing abstractions are all affected by shared data state. Isolation mechanisms must match the transaction manager, store, and resources each test actually uses.

## 1. Identify What Needs to Be Isolated

A **fixture** is the input state prepared so a test case can execute and observe the desired behavior. It can include reference data, business entities, accounts, simulated clocks, caches, or pending messages.

Not every kind of state is rolled back alongside a single database transaction.

| State type | Example | Management typically required |
| --- | --- | --- |
| Data in test transaction | `Customer` just saved via repository sharing the same resource | Rolls back if all operations genuinely enlist in that transaction |
| Committed data | Order created for post-commit inspection | Committed cleanup or tearing down an isolated test store |
| Data in independent transaction | Write using `REQUIRES_NEW` | Clean up in a separate appropriate scope |
| Reference data | Read-only shared catalog or configuration | Read-only or controlled recreation |
| Cache and in-memory state | Application caches, counters, event collectors | Reset or dedicated namespace by design |
| External systems | Brokers, object storage, mock HTTP services | Separate lifecycle and cleanup |

Each test case needs to know what data it owns. A test suite should wipe an entire table only when it truly has exclusive ownership of that scope, such as a dedicated per-worker test database.

## 2. Separate Three Questions: Saved, Flushed, or Committed?

Consider a JPA example:

```java
PurchaseOrder saved = orders.save(order);
PurchaseOrder loaded = orders.findById(saved.getId()).orElseThrow();
```

Within the same persistence context, `loaded` may be served straight from managed state. This snippet does not by itself prove the transaction committed.

### 2.1. `save` Expresses a Repository Save Request

The implementation may insert or update the entity per the store's strategy. An ID may already be assigned before the transaction finishes. Never use ID presence as sole proof of commit.

### 2.2. `flush` Synchronizes Changes Without Ending the Transaction

In JPA, flushing sends pending statements to the database and helps surface certain mapping or constraint errors early. If the transaction rolls back afterward, changes within that scope are still discarded.

```text
save -> flush -> visible in same transaction -> rollback

Final result: no data committed from that write.
```

### 2.3. `clear` Drops the Current Persistence Context's Influence

`EntityManager.clear()` detaches currently managed entities so a subsequent read does not merely retrieve the same object from the first-level persistence context. It does not commit, nor does it clear second-level caches or query caches on its own.

### 2.4. Commits Must Be Observed Across an Appropriate Boundary

One way to organize a post-commit test:

```text
Write transaction
    prepare data to write
    perform operation
    finish and commit successfully
                |
                v
New read transaction
    read by identifier or request key
    create snapshot of data to check
    finish read transaction
                |
                v
Assertions on snapshot
                |
                v
Separate cleanup transaction, commit deletion
```

A “new transaction” means a fresh transaction boundary; the pool is not required to allocate a brand-new physical connection. What matters is not continuing to read through the uncommitted state of the write.

## 3. Understand Spring Test's Default Rollback

In Spring TestContext with imperative transactions configured, `@Transactional` on a test class or method normally creates a test-managed transaction and rolls back by default after the test finishes. Lifecycle methods such as `@BeforeEach` and `@AfterEach` typically run inside that transaction. See [Spring TestContext transaction management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

This helps keep many repository tests independent, yet you must distinguish:

- A test-managed transaction managed by the test infrastructure.
- A transaction opened or joined by an application service.
- A transaction explicitly managed by test code via programmatic APIs.

If a service uses standard propagation with the same manager, it may join the test transaction. If the service opens an independent transaction, changes committed in that transaction do not automatically roll back with the outer test transaction.

### 3.1. Cleanup Inside a Rolled-Back Transaction Can Leave Nothing Persisted

Suppose the previous case left a committed record behind. The next case deletes it in `@BeforeEach`, yet the next case's transaction eventually rolls back:

```text
Before test: old record exists
During test: DELETE old record
End of test: ROLLBACK includes the DELETE
After test: old record exists again
```

Therefore, never assume `deleteAll()` inside a lifecycle method durably cleans up data from prior runs.

### 3.2. Real HTTP Calls Can Cross Different Boundaries

If a test calls a running server over HTTP, server-side writes typically happen on a separate thread and transaction. A transaction wrapping the client-side test method does not wrap server processing.

Similarly, work running on another thread does not automatically carry the imperative test-managed transaction over to it. Design test data and cleanup around the actual execution scope.

### 3.3. Preemptive Timeouts Can Change the Scope

Timeout utilities that run the test body on another thread can prevent operations from joining the transaction bound to the original test thread. Spring explicitly notes this for mechanisms such as `assertTimeoutPreemptively`.

Never conclude “the framework rolls everything back” if you changed the execution model with separate threads, HTTP, or asynchronous tasks.

## 4. Choose an Isolation Strategy Matching the Test Goal

| Strategy | Suitable when | Limitations to manage |
| --- | --- | --- |
| Per-test rollback | Verifying operations in the same transaction without needing real commit | Does not test after-commit; excludes out-of-scope resources or transactions |
| Dedicated database or schema per worker | Parallel tests needing independent data | Startup, configuration, and teardown overhead |
| Data with unique request key or namespace | Running multiple cases on controlled shared infrastructure | Every query and cleanup must filter by the exact scope |
| Reset all test data | Environment is exclusively owned | Cannot run concurrently with cases retaining data in the same scope |
| Create and commit, fresh read, commit cleanup | Verifying post-commit data | Must clean up even when assertions fail |

A test suite can combine strategies. For instance, immutable catalog reference data is loaded once, while each test's order data carries its own request key.

### 4.1. Naming Helps Track Ownership

Example request key:

```java
String requestKey = "commit-test-" + UUID.randomUUID();
```

If a request key is already a business property, use it to correlate and clean up a test case's data. You do not need to add a test-only column to every entity.

Unique keys reduce collisions across cases, yet do not automatically isolate full-table queries, `deleteAll` calls, external resources, or shared mutable reference data.

### 4.2. Fixed Data Should Only Pin What Needs Testing

You can fix business statuses, quantities, and timestamps, but avoid forcing the first generated ID to equal 1 or sequences to stay contiguous. Rollbacks do not guarantee every ID generator resets to its prior value.

For auditing, use controllable test time and actor sources rather than assertions depending on wall-clock time shifting across runs.

## 5. Example Post-Commit Verification with `TransactionTemplate`

### 5.1. Example Assumptions and Contract

The example selects Spring Data JPA with a relational database and a `PlatformTransactionManager` named `orderTransactionManager`. Both the repository and manager share the exact same resource.

Entity `PurchaseOrder` has:

- A `Long` generated ID.
- A unique `requestKey`.
- `status` and `quantity`.
- Factory `pending(requestKey, quantity)` creating a new order with status `PENDING`.

Repository:

```java
import org.springframework.data.repository.CrudRepository;

import java.util.Optional;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByRequestKey(String requestKey);

    long countByRequestKey(String requestKey);
}
```

These derived queries are assumed to be supported by the JPA module and mapping in the example. This lesson does not spell out the full entity or connection configuration.

Test case goal: after the write transaction finishes successfully, a fresh transaction sees exactly one order with the saved request key and properties. Test configuration disables second-level caching and query caching so stored-state reads are not masked, and reads from an appropriate primary data source rather than a lagging replica.

### 5.2. Test Class with Cleanup in a Separate Transaction

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@SpringJUnitConfig(OrderCommitTestConfiguration.class)
class PurchaseOrderCommitTest {

    @Autowired
    private PurchaseOrderRepository orders;

    @Autowired
    @Qualifier("orderTransactionManager")
    private PlatformTransactionManager transactionManager;

    private TransactionTemplate independentTransaction;
    private String requestKey;

    @BeforeEach
    void prepareScope() {
        assertFalse(TransactionSynchronizationManager
                .isActualTransactionActive());

        independentTransaction = new TransactionTemplate(transactionManager);
        independentTransaction.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);

        requestKey = "commit-test-" + UUID.randomUUID();
    }

    @Test
    void committedOrderIsVisibleInAnotherTransaction() {
        Long savedId = independentTransaction.execute(status -> {
            PurchaseOrder saved = orders.save(
                    PurchaseOrder.pending(requestKey, 2));
            assertNotNull(saved.getId());
            return saved.getId();
        });

        assertNotNull(savedId);

        OrderSnapshot snapshot = independentTransaction.execute(status -> {
            PurchaseOrder loaded = orders.findByRequestKey(requestKey)
                    .orElseThrow();
            return new OrderSnapshot(
                    loaded.getId(),
                    loaded.getRequestKey(),
                    loaded.getStatus(),
                    loaded.getQuantity());
        });

        assertNotNull(snapshot);
        assertEquals(savedId, snapshot.id());
        assertEquals(requestKey, snapshot.requestKey());
        assertEquals("PENDING", snapshot.status());
        assertEquals(2, snapshot.quantity());

        Long count = independentTransaction.execute(status ->
                orders.countByRequestKey(requestKey));
        assertNotNull(count);
        assertEquals(1L, count.longValue());
    }

    @AfterEach
    void cleanCommittedData() {
        if (independentTransaction == null || requestKey == null) {
            return;
        }

        independentTransaction.executeWithoutResult(status ->
                orders.findByRequestKey(requestKey).ifPresent(orders::delete));

        Long remaining = independentTransaction.execute(status ->
                orders.countByRequestKey(requestKey));
        assertNotNull(remaining);
        assertEquals(0L, remaining.longValue());
    }

    record OrderSnapshot(
            Long id,
            String requestKey,
            String status,
            int quantity) {
    }
}
```

`OrderCommitTestConfiguration` is a project-provided configuration creating the repository, entity manager, and appropriate transaction manager. This test class has no outer `@Transactional`; the first assertion confirms that during setup.

Each `execute` call creates a fresh transaction boundary per configuration. Only after the write callback returns and the template's commit step finishes normally does the test move to the read transaction. A snapshot is constructed inside the read transaction so lazy entity graphs are not carried outside where they might accidentally trigger extra queries.

`@AfterEach` does not sit inside a test-managed transaction in this design, so the template-managed cleanup transaction finishes and commits on its own. It still runs when ordinary test assertions fail. If the process terminates abruptly, lifecycle methods are not an absolute guarantee; the test environment needs an appropriate teardown or scope-reset mechanism.

### 5.3. What the Example Still Does Not Prove

This tests post-commit persistence for operations wrapped by the template. It does not prove a multi-step service places its own transaction boundary properly: the test's template could be supplying a boundary the real service lacks.

To test a service, invoke the real service bean through its proxy without an outer test transaction, trigger a failure at the business step under test, and read the outcome using a separate observation transaction. Never accidentally use a test transaction to mask a service lacking an atomic boundary.

An exception thrown after commit, such as a callback error, also does not automatically prove data rolled back. When requirements concern final state, observe stored state per contract rather than relying solely on the caller catching an exception.

## 6. When a Test-Managed Transaction Already Exists: End It Explicitly

Spring provides `TestTransaction` to interact with test-managed transactions. After preparing and acting inside the current transaction, you can request a commit and end it:

```java
import org.springframework.test.context.transaction.TestTransaction;

TestTransaction.flagForCommit();
TestTransaction.end();
```

`flagForCommit()` only sets the intent; `end()` terminates the current transaction and executes the corresponding commit or rollback.

Afterward, you can read in a new explicitly managed transaction, or call `TestTransaction.start()` when suited to the test structure. Manage the full lifecycle carefully: do not call `start` while the old transaction is still active, and do not assume already-committed data will disappear when a subsequent read transaction rolls back.

Committed data in this pattern still needs separate cleanup. Use an appropriately configured cleanup template as in the previous example, with `try/finally` or a lifecycle method running outside the ended transaction.

### 6.1. Why Adding `@Commit` Alone Is Not Enough for Post-Commit Assertions

`@Commit` configures the test-managed transaction to commit when it ends. Assertions inside the test method body still run before the framework ends that transaction.

Therefore:

```text
Test body runs assertions
        |
        v
Test method exits
        |
        v
Test infrastructure handles commit
```

Never name a test “post-commit observation” merely because `@Commit` is present while all reads still happen inside the unfinished transaction.

### 6.2. Lifecycle Outside Transactions

Spring's `@BeforeTransaction` and `@AfterTransaction` support running logic before and after test-managed transactions. They suit certain designs that prepare or verify state outside the test transaction.

Choose the clearest design among explicit templates, `TestTransaction`, and lifecycle callbacks instead of mixing every mechanism in one test until nobody can tell which transaction is active.

## 7. Cleaning Up Data Following the Relationship Graph

Real data rarely consists of only a single order table. Order lines, inventory reservations, outbox rows, and related metadata may exist.

Without appropriate cascading, cleanup normally must delete dependent rows before parent rows. Example SQL scoped by request key:

```sql
DELETE FROM order_line
WHERE order_id IN (
    SELECT id FROM purchase_order WHERE request_key = ?
);

DELETE FROM outbox_event
WHERE aggregate_key = ?;

DELETE FROM purchase_order
WHERE request_key = ?;
```

This illustrates ordering and scope, assuming the matching schema. Bind parameter values using the data-access API in use; never concatenate request keys directly into SQL strings.

### 7.1. Distinguish Technical Cleanup from Business Deletion Behavior

Calling a repository for cleanup may trigger callbacks, cascades, or module auditing. Bulk deletes or direct SQL may bypass part of the entity lifecycle and leave an open persistence context holding stale data.

If the goal is test infrastructure cleanup, pick a clear, scope-appropriate mechanism. If the goal is testing business deletion, go through the exact business API to verify—never run cleanup SQL and conclude repository deletion works.

### 7.2. `TRUNCATE` and Sequence Resets Are Not Universal Across Stores

Locking, foreign keys, transactions, and ID generator behavior during truncation depend on the database. Never apply one reset script across all environments without accounting for those differences.

Even when tests need an empty table restored, resetting sequences is not always necessary. Usually it is enough to capture the ID returned on save and use it in assertions.

### 7.3. Never Swallow Cleanup Errors

If cleanup fails, the test suite must make clear that leftover data may remain in the environment. Never catch the exception and log success or ignore it completely.

Useful diagnostics include the request key, the resource group being cleaned, and the failing step. Preserve the original business failure alongside cleanup details so a secondary error does not obscure the primary root cause.

## 8. SQL Fixtures Need Explicit Transactions and Timing

Spring TestContext supports `@Sql` to run statements or scripts before and after tests. Transaction modes and managers can be configured; see [executing SQL scripts in tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html).

However, an “after test” label alone does not tell whether the script cleans up data durably. Determine:

1. Which transaction is active when the script runs?
2. Does it join the test transaction or run in a separate transaction?
3. Does that transaction eventually commit or roll back?
4. Can it suffer lock contention against an unfinished test transaction?
5. Does it select the right datasource and transaction manager when the application uses multiple stores?

A cleanup script in a separate transaction may have to wait or block on another unfinished transaction. Therefore, do not simply toggle an isolated option and ignore lifecycle ordering.

Do not mix schema creation, reference data seeding, and per-case data deletion into one hard-to-reason-about mechanism. Choose matching scopes: schema per environment, reference data per suite, mutable data per case or namespace.

## 9. Running in Parallel: Isolated Data and Isolated Operations

Two tests using different request keys can still interfere if one calls `deleteAll()` or counts the entire table.

```text
Test A creates order request-A
Test B creates order request-B
Test A wipes the entire table
Test B reads back request-B -> data is gone
```

A parallel-safe design must examine simultaneously:

- Each test's write and read data scope.
- Cleanup operation scope.
- Whether shared reference data is mutated.
- Which background jobs might process fixtures.
- Whether external resources and cache keys share namespaces.

You can assign separate databases or schemas per worker, or filter data by owned keys. Never rely on test execution order as a fix for data dependencies.

`@DirtiesContext` flags that the Spring `ApplicationContext` must be rebuilt, yet does not automatically delete committed data in an external database. Resetting in-memory objects and resetting storage resources are two different jobs.

## 10. After-Commit, Asynchronous Work, and Out-of-Scope Stores

### 10.1. Post-Commit Listeners Need a Real Commit

`@TransactionalEventListener` binds handlers to transaction phases; the default phase is `AFTER_COMMIT`. A test that only rolls back will not trigger post-commit behavior in the same way. See [Spring transaction-bound events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

If a post-commit listener writes new data, specify an appropriate transaction for that write; never assume the already-completed transaction will commit a second time for new changes.

### 10.2. Commit Does Not Mean All Background Tasks Finished

A successful commit may only have inserted an outbox row. Consumers dispatching messages or updating other systems may run afterward.

For asynchronous tasks, await an observable condition with an explicit deadline, such as outbox status or events recorded by a test collector. Never use a fixed sleep and assume every environment is fast enough.

Cleanup must also coordinate with active background work. Deleting a fixture while a background worker is still processing it can cause the worker to recreate data after cleanup and break later tests.

### 10.3. Reading from a Replica or Search Index Is a Different Contract

Reading in a fresh transaction on the primary data source differs from reading an asynchronously updated replica or search index. When the goal is testing eventual visibility, specify the desired condition and timeout explicitly instead of confusing replication lag with an uncommitted original transaction.

### 10.4. Reactive Flows Require Managing Publisher Lifecycles

With reactive stores, transactions rely on the reactive context and execution pipeline. Do not apply an imperative test rollback to an independent subscription and conclude data will be cleaned up.

Await completion of the transactional write publisher per the corresponding infrastructure, chain the read step in an appropriate observation scope, and perform cleanup with subscribed, awaited, and error-checked work as well. Firing `.subscribe()` for cleanup and returning immediately from the test can leave cleanup unfinished.

Transaction and cleanup capabilities also depend on the store: do not assume every store has flushing, foreign keys, isolation, and multi-record commits like the JPA example.

## 11. Test Cases That Evaluate the Fixture Lifecycle Itself

| Scenario | Expected observation |
| --- | --- |
| Run a test twice consecutively | The second run does not depend on leftover data from the first |
| Assertion fails after commit | Lifecycle cleanup still runs in normal test execution |
| A write step rolls back | Separate read transaction does not see discarded changes |
| Write succeeds and commits | Fresh read transaction sees the exact snapshot by key |
| Data has child records | Cleanup handles all relationships and leaves no orphans |
| Two tests run concurrently | One test's cleanup does not delete the other test's data |
| After-commit task is triggered | Observed via synchronization mechanism and clear completion condition |
| Cached environment | Assertions do not merely observe stale in-memory objects |
| Multiple transaction managers exist | Writes, reads, and cleanup use the exact resource under test |

If a test only passes in one specific execution order, inspect fixture ownership and cleanup boundaries before adding retries. If a test only passes when skipping real commits, inspect when constraints, callbacks, and transaction-completion errors fire.

A trustworthy test must account for where data comes from, who is allowed to change it, when commits complete, how a fresh observer reads the outcome, and how all state belonging to the case is reclaimed. When these boundaries are clear, repository, derived query, pagination, projection, and auditing tests become far less order-dependent and reflect storage behavior accurately.
