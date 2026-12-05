# Testing Transactions

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable Spring Modulith modules to communicate through business events, reducing direct coupling and protecting module boundaries. When a publisher emits an event inside a transaction, when the listener is invoked and how processing resolves depend on whether that transaction commits or rolls back. Transaction testing verifies that events are processed only at the right time, data is never persisted partially, and listener errors do not corrupt business state.

An event transaction test must observe all three parts: the publisher's transaction, listener dispatch timing, and the listener's own transaction if present. Checking only that publishEvent was called is not enough to prove an event was delivered after commit or suppressed on rollback.

## 1. How do transactions affect application events?

Suppose OrderService updates an order's status to CONFIRMED and publishes OrderConfirmed in the same transaction. A listener updates a read model or sends a request to another module. If the listener runs before the transaction commits, it could read uncommitted state or produce side effects even if the original transaction later rolls back.

Spring provides transactional event listeners to tie event handling timing to the transaction that published the event. Common phases:

| Phase | When listener is invoked | When publisher transaction rolls back |
| --- | --- | --- |
| BEFORE_COMMIT | Before the transaction commits. | Does not run if transaction rolls back. |
| AFTER_COMMIT | After the transaction commits successfully. This is the default phase. | Does not run. |
| AFTER_ROLLBACK | After the transaction rolls back. | Invoked. |
| AFTER_COMPLETION | After the transaction finishes, whether commit or rollback. | Invoked. |

With @TransactionalEventListener, the listener by default requires an active transaction at the moment the event is published. If there is no active transaction, the listener is not invoked unless fallbackExecution=true is enabled. Do not enable fallback arbitrarily because the same event can then be processed along two different timing paths.

## 2. Testing commit and rollback separately

Two foundational scenarios must be tested:

- **Commit:** the transaction writes data successfully; the AFTER_COMMIT listener is invoked after commit.
- **Rollback:** the transaction is aborted; the AFTER_COMMIT listener is not invoked and data changes from the original transaction do not exist.

A test must assert observable results in the database or on a tracked collaborator. Asserting only that the publisher called ApplicationEventPublisher.publishEvent does not test transaction phases.

Publisher example:

~~~java
public record OrderConfirmed(UUID orderId) {}

@Service
@RequiredArgsConstructor
class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm();
        events.publishEvent(new OrderConfirmed(orderId));
    }
}
~~~

Listener that runs only after commit:

~~~java
@Component
@RequiredArgsConstructor
class OrderProjectionListener {

    private final OrderProjectionService projections;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        projections.refresh(event.orderId());
    }
}
~~~

In this example, OrderService writes state and publishes the event within one transaction. The listener is invoked after that transaction commits. If the transaction rolls back, the AFTER_COMMIT listener is not called.

## 3. Why `@Transactional` tests often do not trigger AFTER_COMMIT

Spring Test by default rolls back the transaction of a `@Transactional` test method after the method completes. If a test calls OrderService inside the test's transaction, the outer transaction is still open when assertions run. The AFTER_COMMIT listener has not been called yet because no real commit occurred.

A test like the following can be misleading:

~~~java
@Test
@Transactional
void publishesEvent() {
    orderService.confirm(orderId);

    // The test transaction is still open here.
    // The AFTER_COMMIT listener has not necessarily run yet.
}
~~~

Flushing is not committing. Calling EntityManager.flush() only synchronizes changes to the database within the current transaction; it does not end the transaction and does not trigger AFTER_COMMIT.

There are three common ways to control transactions in tests:

1. Do not annotate the test method with @Transactional and let the service open/commit its own transaction.
2. Use TransactionTemplate to explicitly commit or roll back.
3. Use TestTransaction in a @Transactional test to end the test transaction in the desired way.

Choose an appropriate approach and ensure assertions execute after the right transaction boundary.

## 4. Using TransactionTemplate to test commit

TransactionTemplate lets a test open a real transaction, execute operations, and let the transaction manager commit when the callback completes normally:

~~~java
@SpringBootTest
class OrderEventTransactionIntegrationTest {

    @Autowired
    TransactionTemplate transactionTemplate;

    @Autowired
    OrderService orderService;

    @Autowired
    OrderProjectionRepository projections;

    @Test
    void updatesProjectionAfterCommit() {
        transactionTemplate.executeWithoutResult(status ->
            orderService.confirm(orderId)
        );

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
            assertThat(projections.findByOrderId(orderId)).isPresent()
        );
    }
}
~~~

This is an integration test example; orderId must be created in the test fixture. Awaitility is used to wait for an asynchronous listener if the listener runs async. If the listener is synchronous AFTER_COMMIT, the assertion may pass immediately after TransactionTemplate returns.

If the service opens its own transaction with default REQUIRED propagation, the service call joins the transaction created by TransactionTemplate. When the callback completes, the outer transaction commits and triggers the listener. If the test already has an outer transaction, TransactionTemplate may join that transaction; therefore, avoid accidentally keeping an uncommitted test transaction open.

## 5. Using TransactionTemplate to test rollback

To test rollback, mark the transaction rollback-only before the callback completes:

~~~java
@Test
void doesNotRunAfterCommitListenerOnRollback() {
    transactionTemplate.executeWithoutResult(status -> {
        orderService.confirm(orderId);
        status.setRollbackOnly();
    });

    assertThat(orderRepository.findById(orderId))
        .get()
        .extracting(Order::getStatus)
        .isEqualTo(OrderStatus.PENDING);

    assertThat(orderProjectionRepository.findByOrderId(orderId))
        .isEmpty();
}
~~~

After TransactionTemplate returns, the transaction has rolled back. The AFTER_COMMIT listener is not called; write model data and publication records from the original transaction are not committed either. Tests should verify both source data and the read model to catch cases where a side effect is written outside the expected transaction.

If the listener is async, there is no need to wait for an AFTER_COMMIT listener that will not be invoked; however, the test can use a spy or counter to verify zero invocations over a reasonable check window. Avoid relying on long fixed sleeps.

## 6. Using TestTransaction with test transactions

When you need a transaction managed by Spring Test, TestTransaction lets you end the current transaction with an intentional commit or rollback:

~~~java
@SpringBootTest
@Transactional
class OrderEventCommitTest {

    @Autowired
    OrderService orderService;

    @Autowired
    OrderProjectionRepository projections;

    @Test
    void afterCommitListenerRuns() {
        orderService.confirm(orderId);

        TestTransaction.flagForCommit();
        TestTransaction.end();

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
            assertThat(projections.findByOrderId(orderId)).isPresent()
        );
    }
}
~~~

To test rollback, use flagForRollback() before TestTransaction.end(), then verify the AFTER_COMMIT listener did not run and data was not committed. TestTransaction.end() terminates the current transaction; if the test needs a new transaction for subsequent assertions, use TestTransaction.start() as needed.

Do not call TestTransaction.flagForCommit() just to make a test pass if the test is meant to verify default rollback behavior. The goal is explicit control over the transaction outcome the test is proving.

## 7. Testing each transaction phase

Not every listener uses AFTER_COMMIT. If the application uses other phases, test the exact timing:

| Phase | Test scenario |
| --- | --- |
| BEFORE_COMMIT | Inside the transaction, verify the handler is called before commit; if the handler throws an appropriate exception, check whether the transaction rolls back as configured. |
| AFTER_COMMIT | Commit the transaction and verify the handler is called; on rollback, verify it is not called. |
| AFTER_ROLLBACK | Roll back the transaction and verify the rollback handler is called. |
| AFTER_COMPLETION | Verify the handler is called after both commit and rollback and can distinguish completion status if needed. |

A BEFORE_COMMIT listener can participate in the transaction outcome; its error can prevent commit. An AFTER_COMMIT listener cannot roll back the original transaction because that transaction has already completed. If an AFTER_COMMIT listener fails, a separate appropriate retry/recovery mechanism is required.

Do not use AFTER_COMPLETION for side effects that must occur only on commit, because this phase also runs after rollback. If you only need to react to rollbacks, use AFTER_ROLLBACK.

## 8. Testing @ApplicationModuleListener

In Spring Modulith, @ApplicationModuleListener is a convenient choice for cross-module listeners. This annotation combines asynchronous execution with a transactional event listener in the AFTER_COMMIT phase and a dedicated transaction for listener processing per Spring Modulith configuration.

Because the listener is asynchronous, the publisher can return before the handler completes. Tests must wait for a bounded-time completion signal, such as a written projection, a released latch, or a resulting emitted event.

~~~java
@Component
class InventoryListener {

    private final InventoryService inventory;

    InventoryListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserve(event.orderId());
    }
}
~~~

When testing, verify:

- The publisher transaction committed before the listener started.
- The listener runs on an asynchronous thread as configured.
- A listener failure does not roll back the already-committed publisher transaction.
- The listener's own transaction commits or rolls back independently.
- The publication is marked completed when the listener succeeds per registry semantics.
- The publication remains incomplete when the listener fails per configuration and is recoverable.

Do not assume another thread automatically shares the publisher's transaction or persistence context. Transactions do not propagate across threads; the listener needs its own transaction if it mutates data.

## 9. Testing listener transaction propagation

A standard AFTER_COMMIT listener runs after the original transaction has completed. Transaction resources may still be bound during the completion callback, yet additional writes to those same resources are not automatically committed as a new transaction. If the listener needs to write to the database, open a new transaction using the appropriate propagation.

Example:

~~~java
@Component
class AuditListener {

    private final AuditRepository auditRepository;

    AuditListener(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    void on(OrderConfirmed event) {
        auditRepository.save(AuditEntry.forOrder(event.orderId()));
    }
}
~~~

In tests, verify the audit record exists after the listener finishes and remains visible when opening a fresh read transaction. Also verify that if the listener throws an exception, the original transaction still remains committed; the separate audit transaction rolls back and the publication requires recovery according to the configured mechanism.

@ApplicationModuleListener already provides a dedicated transaction for the listener per annotation semantics. Avoid adding unnecessary propagation without reason; understand transaction boundaries clearly so you do not accidentally create nested transactions.

## 10. Testing the Event Publication Registry

The Event Publication Registry tracks publications to transactional listeners. The registry records the publication inside the event-publishing transaction and marks it completed when the listener succeeds. This allows testing consistency between the publisher transaction, event delivery, and completion status.

Key integration test scenarios:

1. Publisher transaction commits: the publication record is saved for transactional listeners.
2. Publisher transaction rolls back: publication records from that transaction do not exist after rollback.
3. Listener succeeds: the publication is marked completed.
4. Listener throws an exception: the publication remains incomplete and can be retrieved for recovery per configuration.
5. Listener is resubmitted: the handler processes safely and the publication completes upon success.

APIs for querying or resubmitting publications may differ across Spring Modulith versions. Use the API provided by the pinned application version and avoid relying directly on internal registry table names in tests.

The registry requires a persistent publication repository if testing recovery across restarts. In-memory stores cannot prove durability across process restarts. In integration tests, use a database matching production configuration to verify transactions and persistence.

## 11. Testing failure windows and idempotency

An important scenario: the listener committed its side effect, yet the process stopped before the registry marked the publication completed. When the application recovers, the publication may be redelivered. Tests must prove the handler does not apply the side effect a second time.

For example, a listener creates a reservation by orderId. You can place a unique constraint on orderId or store the processed eventId in the same transaction as the reservation. When the event is redelivered, the handler detects the duplicate and exits safely.

Assertions to include:

- One eventId creates only one reservation or audit action.
- Retrying after rollback can re-apply previously uncommitted changes.
- Retrying after an already-committed side effect does not duplicate the effect.
- A publication completes only when the listener processes successfully.
- One succeeding listener does not automatically mark another listener's publication complete.

Do not test duplicates solely by calling the handler method twice with a mocked repository. Include at least one integration test verifying unique constraints, transaction rollbacks, and inbox persistence on a real database.

## 12. Testing multiple listeners and multiple transactions

One event can be received by multiple transactional listeners. Each listener has its own publication and processing transaction. If listener A commits successfully while listener B fails, A's data remains committed; B's transaction does not automatically roll back A.

Example where OrderConfirmed is received by an Inventory listener and a Notification listener:

| Scenario | Outcome to verify |
| --- | --- |
| Both listeners succeed | Both publications are completed and both side effects exist. |
| Inventory succeeds, Notification fails | Inventory side effect persists; Notification publication remains incomplete. |
| Inventory rolls back, Notification succeeds | Notification completes independently; Inventory requires recovery. |
| Publisher rolls back | No AFTER_COMMIT listener processes events from that transaction. |

Tests should not assume completion ordering between asynchronous listeners. Use separate wait conditions for each side effect or publication state. If business rules require Notification to be sent only after Inventory succeeds, model that step dependency via a result event or process manager instead of relying on thread ordering.

## 13. Transaction isolation and concurrency testing

Transaction tests must cover contention scenarios where two events or two listeners update the same aggregate/read model concurrently. A sequential test cannot catch lost updates, unique constraint races, or optimistic locking conflicts.

Scenarios to include:

- Two events updating the same order in two transactions.
- One transaction committing while another rolls back.
- Two concurrent deliveries of the same eventId.
- A listener updating a projection while the publisher emits a newer event.
- Deadlocks or optimistic lock conflicts classified and retried according to policy.

Use barriers/latches to coordinate two concurrent transactions rather than sleeping and hoping a race occurs. Verify invariants after both transactions finish, such as only one reservation existing and aggregate versions never moving backward.

Default isolation levels can differ across databases. If correctness depends on specific locking or constraints, run integration tests against the same database type as production; H2 may not faithfully reproduce PostgreSQL/MySQL locking, isolation, or constraint behavior.

## 14. Testing without a transaction and fallbackExecution

If an event is published outside a transaction, @TransactionalEventListener does not run by default. You can enable fallbackExecution=true so the listener is still invoked when no transaction is active:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
void on(OrderConfirmed event) {
    // Handles the event even when published outside a transaction.
}
~~~

Tests must cover both cases: publishing inside a transaction and publishing outside a transaction. Verify the listener runs according to the chosen policy. When fallbackExecution is enabled, an event published outside a transaction has no commit boundary to wait on; the handler runs via the fallback mechanism with no atomicity guarantee relative to any other database change.

If business rules require events to always be bound to a commit, keep fallbackExecution=false and ensure publishers run inside transactions. This test catches call paths that accidentally bypass transactions.

## 15. Testing transactions with @RecordApplicationEvents

Spring Test provides @RecordApplicationEvents to capture application events published during a test. You can inject ApplicationEvents and inspect published events:

~~~java
@SpringBootTest
@RecordApplicationEvents
class OrderEventPublicationTest {

    @Autowired
    OrderService orderService;

    @Autowired
    ApplicationEvents applicationEvents;

    @Test
    void publishesOrderConfirmed() {
        orderService.confirm(orderId);

        assertThat(applicationEvents.stream(OrderConfirmed.class))
            .hasSize(1);
    }
}
~~~

@RecordApplicationEvents verifies that an event was published; it does not prove that AFTER_COMMIT listeners ran or that the transaction committed. To test transaction phases, combine it with TransactionTemplate/TestTransaction and assertions on side effects or listener invocations.

If the test has an outer transaction, the event may already be recorded in ApplicationEvents while listeners are still waiting for commit. Clearly distinguish "published" from "processed by listener."

## 16. Visualizing event phases with diagrams

Commit flow:

~~~mermaid
sequenceDiagram
    participant T as Publisher transaction
    participant P as ApplicationEventPublisher
    participant L as AFTER_COMMIT listener
    participant D as Listener database transaction
    T->>T: Update write model
    T->>P: Publish event
    P-->>T: Register transactional listener
    T->>T: Commit
    T->>L: Invoke listener
    L->>D: Begin REQUIRES_NEW
    D->>D: Apply side effect
    D->>D: Commit
~~~

Rollback flow:

~~~mermaid
sequenceDiagram
    participant T as Publisher transaction
    participant P as ApplicationEventPublisher
    participant L as AFTER_COMMIT listener
    T->>T: Update write model
    T->>P: Publish event
    P-->>T: Register transactional listener
    T->>T: Rollback
    Note over L: AFTER_COMMIT listener is not invoked
~~~

Both diagrams illustrate logical ordering. With asynchronous listeners, listener startup may occur on another thread after commit; tests must wait for completion instead of assuming synchronous timing with the publisher call.

## 17. Common mistakes when writing transaction tests

| Test mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Marking test @Transactional and asserting listener ran immediately | Test transaction has not committed. | Use TransactionTemplate or TestTransaction to commit before asserting. |
| Calling flush and expecting AFTER_COMMIT | Flush does not end a transaction. | Commit a real transaction. |
| Using fixed sleep for async listeners | Processing time varies and tests flake. | Wait on conditions with a bounded timeout. |
| Only verifying publishEvent | Does not prove phase or side effects. | Check database/listener/publication state. |
| Catching exceptions in listener and only logging | Framework may treat the listener as completed. | Rethrow or record explicit failure/quarantine outcome. |
| Using H2 for all transaction behaviors | May differ from production DB in locks/isolation. | Add integration tests with a production-compatible database. |
| Assuming listeners A and B have a fixed order | Independent async listeners do not guarantee completion order. | Verify independently or model orchestration explicitly. |
| Testing only success, skipping rollback | Misses events processed despite source transaction failure. | Include separate commit and rollback tests. |
| Not checking duplicates | Crash windows can duplicate side effects. | Test idempotency and database unique constraints. |

## 18. Transaction testing checklist

- Tests clearly distinguish published events from listener processing.
- AFTER_COMMIT tests verify listeners run only after commit.
- Rollback tests verify AFTER_COMMIT does not run and data is not committed.
- BEFORE_COMMIT, AFTER_ROLLBACK, and AFTER_COMPLETION are tested if the application uses them.
- No-transaction tests verify fallbackExecution behavior.
- Tests do not accidentally hold an outer test transaction open when a real commit is required.
- Async listener tests await completion using conditions and bounded timeouts.
- Listener-specific transaction tests verify side effects commit independently.
- Event Publication Registry is tested for commit, rollback, listener failure, and recovery.
- Failure windows and idempotency are tested so duplicates do not repeat side effects.
- Multi-listener tests verify independent publications and transactions.
- Concurrency tests cover duplicates, lock conflicts, and data invariants.
- Integration tests use an appropriate database to verify isolation, locking, and constraints.
- Health/observability checks do not replace transaction correctness assertions.

Testing transactions protects the boundary between business state changes and event delivery. When tests control commit/rollback, respect listener phases, properly await async completion, and verify the publication registry alongside database side effects, applications can catch pre-commit event delivery, lost post-rollback handling, out-of-transaction writes, and post-recovery duplicates early.
