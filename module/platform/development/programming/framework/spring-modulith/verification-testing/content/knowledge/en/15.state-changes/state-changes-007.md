# Transaction Visibility When Waiting for State in Spring Modulith

## 1. Why Does a Test Still Fail to See State That Was Written?

A Spring Modulith test publishes a `PaymentCaptured` event, the listener processes it, and calls a repository to save `PAID`. Even when logs confirm `save(...)` ran, `Scenario.andWaitForStateChange(...)` can still time out, because **writing data**, **committing a transaction**, and **another query seeing the data** are distinct events.

This is the **transaction visibility** problem: state is only meaningful to verification when the read path used by the test sees the expected version of the data, governed by transactions, isolation, caching, and system architecture.

In the *State change* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, understanding visibility connects `@ApplicationModuleTest`, event testing, database testing, and integration testing. Behavioral tests must go hand in hand with module boundary verification via `ApplicationModules` and dependency rules to form a regression-catching CI quality gate.

After this lesson, you will be able to:

- Distinguish `flush`, `commit`, the publisher transaction, the listener transaction, and the reader transaction.
- Explain `@TransactionalEventListener(AFTER_COMMIT)`, `@Async`, and why listeners need a dedicated write transaction.
- Identify stale data caused by JPA persistence contexts, snapshot isolation, caches, and read replicas.
- Design a `Supplier` for `Scenario.andWaitForStateChange(...)` that reads **committed** state by the right business ID.
- Investigate timeouts along the chain event → listener → transaction → database → reader → predicate.
- Build stable integration tests and add architectural verification in CI.

## 2. Two Different Questions: Changed vs. Observable?

Suppose the `payments` module publishes `PaymentCaptured(orderId)`, and the `orders` module reacts and transitions the order from `AWAITING_PAYMENT` to `PAID`.

A `repository.save(order)` call may only update a JPA-managed object. A `flush()` call may send SQL to the database while the transaction **is still uncommitted**. Other transactions normally cannot see uncommitted changes. After commit, new data becomes visible to a fresh read transaction; however, a transaction holding an old snapshot, an entity in the first-level cache, or a lagging read replica may still return stale state.

| Milestone | What happened | What is not yet guaranteed |
| --- | --- | --- |
| Listener receives event | Handler began execution. | That state was written or transaction committed. |
| Aggregate mutated in memory | Java object holds the new value. | That SQL was executed. |
| `save(...)` or `flush()` | Persistence layer received or pushed the write operation. | That the transaction committed successfully. |
| Write transaction commits | Primary database confirmed the write transaction. | That every reader, cache, or replica immediately sees the new value. |
| Supplier returns `PAID` | The test's read path saw the expected state. | That state cannot revert later, or that all other invariants hold. |

Note: the isolation level and database engine dictate visibility across transactions. This lesson uses common Spring/JPA transaction semantics; exact behavior should be verified against your project's database and configuration.

### 2.1. Timeline with a Post-Commit Listener

```mermaid
sequenceDiagram
    participant Test as Scenario
    participant Pub as Publisher transaction A
    participant Listener as Event listener
    participant Write as Write transaction B
    participant DB as Database
    participant Read as State reader transaction C

    Test->>Pub: Publish PaymentCaptured in transaction
    Pub->>DB: Write/flush initial data
    Pub->>DB: COMMIT A
    DB-->>Pub: Commit A succeeds
    Pub-->>Listener: Spring invokes listener phase AFTER_COMMIT
    Listener->>Write: Process business logic, start B
    Write->>DB: UPDATE order = PAID
    Test->>Read: Read status by orderId
    Read->>DB: SELECT
    DB-->>Read: May still be AWAITING_PAYMENT
    Write->>DB: COMMIT B
    Test->>Read: Re-read on next poll
    Read->>DB: SELECT
    DB-->>Read: PAID
    Read-->>Test: Predicate = true
```

The diagram shows **one illustrative execution schedule**, especially when the listener is asynchronous. Read transaction C may start and close multiple times during polling. The exact order depends on dispatch mechanisms, transaction configuration, and execution timing.

Even if the listener runs synchronously right after the publisher commits, you must still distinguish the publisher's commit from the commit of the new write initiated by the listener. Never infer "event published" means "state committed".

## 3. Three Transaction Boundaries to Define Clearly

### 3.1. Transaction A: Where the Event Is Published

When using `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`, a listener in this phase is bound to the transaction in which the event is published. If that transaction rolls back, the after-commit condition never fires. If no transaction is active, the listener does not run by default unless `fallbackExecution` is configured accordingly.

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentApplicationService {
    private final ApplicationEventPublisher events;

    PaymentApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void capturePayment(UUID orderId, String transactionId) {
        // Confirm payment and update records owned by the payments module.
        // Business execution logic omitted in this example.
        events.publishEvent(new PaymentCaptured(orderId, transactionId));
        // Transaction completes when the Spring-proxied method returns.
    }
}
```

The example assumes `PaymentCaptured` is a public event contract and the method is called through a Spring bean so the transaction interceptor applies. `publishEvent(...)` registers the notification; it does not guarantee an after-commit listener has finished by the time the call returns.

### 3.2. Transaction B: Where the Listener Updates State

A post-commit listener needs **its own explicit write transaction** for state-changing work. Specifically, during `AFTER_COMMIT`, the original transaction has already committed yet some resources may still be bound to the thread; writes relying on that context are prone to subtle bugs. Calling another application service through a Spring proxy with a new transaction is far easier to reason about.

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class PaymentCapturedListener {
    private final OrderPaymentService orders;

    PaymentCapturedListener(OrderPaymentService orders) {
        this.orders = orders;
    }

    @Async
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(PaymentCaptured event) {
        orders.markPaid(event.orderId(), event.transactionId());
    }
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPaymentService {
    private final OrderRepository repository;

    OrderPaymentService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void markPaid(UUID orderId, String transactionId) {
        Order order = repository.findById(orderId).orElseThrow();
        order.markPaid(transactionId);
        // With JPA, the managed entity is flushed when transaction B commits.
    }
}
```

Here `OrderRepository`, `Order`, and `PaymentCaptured` are hypothetical application components. The pattern highlights the listener **calling another bean** so a new transaction is applied via proxy; `@Transactional` on an internal direct call (self-invocation) generally does not trigger proxy-mode advice.

`@Async` requires appropriate async configuration, such as `@EnableAsync`, and executes on another thread when Spring's async mechanism is active. A transaction bound to the publisher thread **does not propagate** to the worker thread. Adding annotations alone does not substitute for real integration tests.

`Propagation.REQUIRES_NEW` here makes Transaction B's independence explicit. It is not mandatory for every listener: if no transaction is active, `REQUIRED` also creates a new transaction. For a synchronous after-commit listener running on a thread still carrying original transaction resources, `REQUIRES_NEW` clearly expresses the intent to use a separate write transaction.

### 3.3. Transaction C: Where the Test Reads State

The reader must **see B's commit**, without being pinned to an old snapshot held by the test itself. When a test does not hold a long-running transaction, a query service can normally read committed state on each fresh invocation. If explicit control is needed, use a read method invoked through a Spring proxy so each poll runs in an independent transaction.

```java
import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderStatus> statusOf(UUID orderId);
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderQueriesAdapter implements OrderQueries {
    private final OrderRepository orders;

    OrderQueriesAdapter(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    @Transactional(readOnly = true, propagation = Propagation.REQUIRES_NEW)
    public Optional<OrderStatus> statusOf(UUID orderId) {
        return orders.findStatusById(orderId);
    }
}
```

`findStatusById(...)` is a **projection query returning an enum** implemented by a repository in the `orders` module, such as a Spring Data JPA `@Query`. Avoid having `OrderQueriesAdapter` return cached managed entities when the goal is merely reading a scalar status. This is a **design option** when you need to force every read call into a fresh transaction; not every reader needs `REQUIRES_NEW`. It carries transaction and connection overhead, which should be weighed against polling frequency.

**Critical condition:** each `Supplier` call must invoke the **query service bean through its proxy**. Calling a `@Transactional` method via `this.statusOf(...)` inside the same object skips proxy interception, and no independent read transaction is created.

## 4. Fixtures and Test Transactions: A Major Source of Confusion

By default, Spring Test rolls back a `@Transactional` test method upon completion. This is convenient for synchronous CRUD tests, yet can break after-commit event tests:

1. Test starts transaction T.
2. Test creates an `AWAITING_PAYMENT` order record without committing.
3. Test publishes `PaymentCaptured` inside T.
4. `AFTER_COMMIT` listener is never invoked because T has not committed; at the end of the test, T rolls back.
5. `Scenario` waits for `PAID` and times out.

Not every `@ApplicationModuleTest` is automatically wrapped in a transaction. The issue occurs **if the test itself or its configuration** keeps a transaction open across both the stimulus and state waiting. Inspect actual transaction boundaries rather than guessing from `@ApplicationModuleTest` alone.

### 4.1. Preparing Committed Initial Data

A proper fixture for an asynchronous scenario must create the order and commit **before** another listener or thread needs to access it. Example fixture contract:

```java
public interface OrderFixture {
    UUID createAwaitingPaymentAndCommit();
}
```

The fixture can be implemented using `TransactionTemplate` in a Spring bean, creating a transaction that finishes before the fixture method returns:

```java
import java.util.UUID;

import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

@Component
class OrderFixtureImpl implements OrderFixture {
    private final TransactionTemplate transactions;
    private final OrderRepository orders;

    OrderFixtureImpl(TransactionTemplate transactions, OrderRepository orders) {
        this.transactions = transactions;
        this.orders = orders;
    }

    @Override
    public UUID createAwaitingPaymentAndCommit() {
        return transactions.execute(status -> {
            Order order = Order.awaitingPayment(UUID.randomUUID());
            orders.save(order);
            return order.getId();
        });
    }
}
```

**Note:** the `TransactionTemplate` pattern above finishes its transaction when no outer transaction exists; with the default `PROPAGATION_REQUIRED`, it can **join** an active outer transaction and therefore will not commit before returning. Thus, if the test itself is `@Transactional`, actively design appropriate transaction boundaries (e.g., an independent fixture transaction with `PROPAGATION_REQUIRES_NEW` or ending the test transaction via Spring Test mechanisms), rather than blindly trusting a method named "AndCommit".

For example:

```java
// Illustrates configuration only when the fixture truly needs an independent transaction.
TransactionTemplate template = new TransactionTemplate(transactionManager);
template.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRES_NEW);

// template.execute(...) creates a new transaction independent of transaction T.
```

The two `TransactionManager`/`TransactionDefinition` lines above assume corresponding variables and imports exist. If using a test datasource that does not support such transactions or multiple transaction managers, select the right manager. In particular, an independent commit in a fixture will not automatically roll back with the test's transaction; use unique IDs and an appropriate cleanup mechanism.

### 4.2. `saveAndFlush` Does Not Replace Commit

```java
orders.saveAndFlush(order); // May have sent SQL to the DB.
```

`saveAndFlush(...)` can force SQL execution inside the current transaction, yet **does not mean the transaction committed**. A listener thread in another transaction still cannot see the record; the publisher's `AFTER_COMMIT` event still has not reached the commit phase. Check transaction boundaries instead of using flush as a workaround "so the event listener sees data".

### 4.3. Do Not Rely on Test Rollback to Clean Up Async Commits

If a listener uses an independent transaction and commits, rolling back the test's transaction **does not undo** that commit. Therefore, fixtures generating a fresh `orderId` per test, module-level data cleanup, or isolated databases/Testcontainers are necessary. Cleanup should happen after related async tasks have actually finished to avoid deleting data while a listener is still running.

## 5. JPA Persistence Context: Calling `findById` Again May Not Read Fresh Data

A familiar mistake is holding onto an entity from before publishing the event:

```java
Order oldEntity = orderRepository.findById(orderId).orElseThrow();

scenario.publish(new PaymentCaptured(orderId, "TX-101"))
        .andWaitForStateChange(oldEntity::isPaid, paid -> paid);
```

If a listener on another thread updates the database, `oldEntity` can remain a stale Java instance. The supplier is called repeatedly yet **never re-reads state**.

Even the snippet below carries risk if each read still executes inside **the same JPA persistence context**:

```java
scenario.publish(new PaymentCaptured(orderId, "TX-102"))
        .andWaitForStateChange(
                () -> orderRepository.findById(orderId),
                current -> current.filter(Order::isPaid).isPresent());
```

JPA's first-level cache per `EntityManager` can return the previously loaded managed entity. That is why a query projection fetching only the needed field is often easier to use for state-waiting tests:

```java
scenario.publish(new PaymentCaptured(orderId, "TX-103"))
        .andWaitForStateChange(
                () -> orderQueries.statusOf(orderId),
                value -> value.filter(s -> s == OrderStatus.PAID).isPresent())
        .andVerify(value -> assertThat(value).contains(OrderStatus.PAID));
```

**A query projection does not automatically solve every stale-read issue.** If the read transaction holds a snapshot under its isolation level, a scalar query can still see old values. If there is a query cache, application cache, or read replica, you must understand their lifecycle and synchronization rules.

A solid fix is organizing the reader to query **committed** results through an appropriate call/transaction on each poll. Only use `EntityManager.clear()` or `refresh(...)` after understanding their impact on unflushed changes and the test transaction; never call them unconditionally inside the supplier.

## 6. Isolation Levels and Snapshots Affect Polling

Typical database isolation levels affect visibility of commits from other transactions differently. The examples below describe **common behavior** and do not replace database-specific documentation:

| Reader C scenario | Can it see B's new commit? | Notes for `Scenario` |
| --- | --- | --- |
| Each read is a new `READ_COMMITTED` transaction. | Typically yes, after B commits. | Practical read pattern for primary data when no stale cache exists. |
| Multiple queries in **the same** `READ_COMMITTED` transaction. | Depending on query timing and DBMS, statements typically see data committed before them. | If an old JPA managed entity remains, queries can still return stale state. |
| A long-lived `REPEATABLE_READ`/snapshot transaction. | May continue seeing the initial snapshot. | Long polling does not help if the snapshot never refreshes. |
| Query hitting an asynchronous read replica. | May see updates later than primary. | Timeout must align with replication contract/actual lag. |
| Query backed by application/JPA second-level cache. | May see cached data depending on invalidation policy. | Pick an appropriate read API/cache policy. |

A logical sequence:

```text
T0: Reader transaction C starts, snapshot sees status = AWAITING_PAYMENT
T1: Listener transaction B executes UPDATE status = PAID
T2: B COMMITS
T3: C reads again on the same snapshot => still AWAITING_PAYMENT
T4: C ends; reader transaction C2 starts
T5: C2 reads from primary => PAID
```

In an eventually consistent system, a consumer's public query may go through its own projection. The test must specify **which contract it intends to verify**: "primary aggregate committed" or "consumer sees the new state". The two checks have different read sources and latencies; never assume from primary table state that a read model has updated.

## 7. Writing an `@ApplicationModuleTest` Observing Post-Commit State

Assume the system has a public event contract `PaymentCaptured`, enum `OrderStatus`, and public query API `OrderQueries`. These are all illustrative application types:

```java
import java.util.Optional;
import java.util.UUID;

// Public declarations placed in separate Java files in a real project.
public record PaymentCaptured(UUID orderId, String transactionId) {}

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}

public interface OrderQueries {
    Optional<OrderStatus> statusOf(UUID orderId);
}
```

The test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentTransactionVisibilityTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries orderQueries;

    @Test
    void afterCommitListenerEventuallyMakesPaidStateVisible(Scenario scenario) {
        UUID orderId = fixture.createAwaitingPaymentAndCommit();

        assertThat(orderQueries.statusOf(orderId))
                .contains(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(orderId, "TX-104"))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> orderQueries.statusOf(orderId),
                        status -> status.filter(s -> s == OrderStatus.PAID)
                                        .isPresent())
                .andVerify(status ->
                        assertThat(status).contains(OrderStatus.PAID));
    }
}
```

Here:

1. `OrderFixture` must create and commit the initial state, with a fresh ID per test.
2. `Scenario.publish(...)` triggers the event in the test; the exact transaction/event semantics of `Scenario` and project configuration govern when an `AFTER_COMMIT` listener receives the event.
3. The listener handles the event and commits its own write transaction.
4. `OrderQueries.statusOf(...)` reads current state through a stable observation API.
5. The predicate returns true only for `Optional.of(PAID)`; `Optional.of(AWAITING_PAYMENT)` and `Optional.empty()` are not accepted.
6. If the illustrative 8 seconds pass without seeing `PAID`, the test fails with a timeout, prompting review of both writer and reader.

**Module scope:** `@ApplicationModuleTest` does not necessarily bootstrap every module in the application. If the publisher, listener, or reader lives in a dependent module that is excluded, place the test in the right module, configure appropriate mode/dependencies, or use a broader-scoped integration test. Never fix visibility by importing a repository from another module's `internal` package.

### 7.1. What Must a Good State Reader Satisfy?

| Property | How to check |
| --- | --- |
| Reads from the right source | Can see commits from the write transaction corresponding to the test goal. |
| Bound to the right business ID | Always calls `statusOf(orderId)` for the current stimulus. |
| Never holds stale entities | Supplier invokes the query service on every poll. |
| Purely read-only | Never calls `save(...)`, publishes events, or mutates state inside the Supplier. |
| Explicit transactions | Does not retain an old snapshot/persistence context when needing to see new commits. |
| Reasonable cost | Small query projection, avoiding large object graphs and unnecessary locks. |
| Respects Modulith boundaries | Reader is a public API or named interface permitted by the owning module. |

Calling a supplier repeatedly only helps if **each read has a chance to observe new state**.

## 8. Verifying Transaction Visibility with Intentional Failure Cases

A solid test suite should catch transaction bugs, not just happy paths.

### 8.1. Writer Rollback

If the listener throws an exception after modifying the entity but before commit, the database contains no new state. The predicate waiting for `PAID` must **not pass**. You can inspect logs/exceptions and prove transaction rollback; tests should fail within a bounded timeout rather than hanging indefinitely.

### 8.2. Test Holding a Stale Entity

Fetch an aggregate before publishing the event and use `oldEntity::isPaid` to wait. The test may time out even when the database is already `PAID`. Switch the supplier to a public query service reading committed state and compare the results; perform this exercise only in an isolated test environment.

### 8.3. Long-Lived Snapshot Read Transaction

Hold a single read transaction open while a listener commits in another transaction. On DB engines with corresponding snapshot semantics, the reader may fail to see changes. End the read transaction, open a fresh one, and compare; run this practice only in an isolated test environment.

### 8.4. `AFTER_COMMIT` Never Triggered

Publish the event inside a test transaction that gets rolled back while the listener requires `AFTER_COMMIT`. Observe that the listener never produces the expected state. Then structure the stimulus inside a transaction that genuinely commits and re-test—never use `Thread.sleep(...)` to "fix" it.

### 8.5. Committed, Yet Read Model Lags

If primary holds `PAID` while the public query API reads a projection updated asynchronously by events, the query will only see `PAID` once the projection consumes the update. Consumer tests must wait for **consumer-visible state**; do not switch to reading primary tables if that bypasses the contract under test.

## 9. Diagnosing Timeouts: From Commit to Read

When `Scenario.andWaitForStateChange(...)` times out, collect these signals:

| Observation | Grounded conclusion | Next action |
| --- | --- | --- |
| No listener logs. | Event arrival at handler is unconfirmed. | Inspect test context, event type, publish transaction, `AFTER_COMMIT`. |
| Listener runs but writer rolls back. | New state was never committed. | Inspect exceptions, business rules, transaction propagation. |
| Writer logs commit; primary still has old state. | Need to verify right ID, table, and transaction. | Compare `orderId` and actual logs/SQL/commits. |
| Primary is `PAID`; test query still sees old state. | Issue lies in reader visibility or read source. | Inspect persistence context, isolation, caches, replicas, IDs. |
| Supplier sees `PAID`, yet test fails. | Predicate may be wrong or test observes a different object. | Log actual values; inspect condition and correlation ID. |
| State changes only after CI timeout. | Real latency exceeds wait budget. | Measure event → commit → visible latency; address bottleneck or legitimate budget. |
| Test passes immediately without state changing. | Predicate only checks non-null/`isPresent`. | Wait specifically for `PAID` or another invariant. |

Recommended investigation order:

1. **Check fixture:** was initial state committed? Is the test's ID accurate and unique?
2. **Check event:** which transaction published it? Did it commit? Do event type and correlation ID match the handler?
3. **Check listener:** is the bean in the test context? Are `@Async`/`AFTER_COMMIT` active? Any exceptions or retries?
4. **Check writer:** which transaction does the service write in? Does it commit? Was `saveAndFlush` mistaken for commit?
5. **Check primary database:** for the same ID, what is the current state after commit?
6. **Check reader:** does every poll execute a fresh query? Is there an old snapshot transaction or stale JPA-managed entity?
7. **Check predicate:** does the wait condition match the workflow's final state?
8. **Check timeout:** adjust only after identifying legitimate latency versus infrastructure failures.

For analysis, log non-sensitive details: `orderId`, event type, event publish timestamp, listener start and commit timestamps, last state observed by the supplier, and reader isolation level if needed. Avoid exposing real payment data.

## 10. Predicates, Terminal States, and Timeout Limits

When the system has a terminal `PAYMENT_FAILED` state, a predicate waiting only for `PAID` can time out even after the listener completed with failure. If `PAYMENT_FAILED` is truly terminal in the scenario, stop on either value and let the assertion demand `PAID`:

```java
scenario.publish(new PaymentCaptured(orderId, "TX-105"))
        .andWaitForStateChange(
                () -> orderQueries.statusOf(orderId),
                status -> status.filter(s ->
                        s == OrderStatus.PAID
                        || s == OrderStatus.PAYMENT_FAILED).isPresent())
        .andVerify(status ->
                assertThat(status).contains(OrderStatus.PAID));
```

When `PAYMENT_FAILED` is observed, the scenario stops waiting and the assertion fails immediately, distinguishing a business error from a visibility issue. Do not use this pattern if `PAYMENT_FAILED` is only a transient state that can retry to `PAID`.

Timeout should be derived from legitimate system and test-environment latency, while staying below the overall test method or CI job limit. Never use fixed `Thread.sleep(...)`: it cannot fix old snapshots, missing commits, missing listeners, or wrong predicates. When state arrives early, conditional waiting finishes early.

## 11. Protecting Architectural Boundaries When Solving Visibility

A harmful quick workaround in tests is reaching into another module's internal repository or `EntityManager` to "read straight from the table". That might expose the state, yet introduces unwanted dependencies.

In Spring Modulith:

- The publishing module publishes events via its public API or a permitted named interface.
- The receiving module owns its listener, write transactions, aggregates, and repositories.
- Cross-module tests observe state through a query API **publicly owned by the module**.
- If the consumer's read model is a separate API, tests matching the consumer contract must observe that read model.
- Verify structural dependencies separately, since passing state tests do not prove valid architecture.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithBoundaryTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(MySpringBootApplication.class).verify();
    }
}
```

`MySpringBootApplication` is an illustrative class. Depending on the application, use `@ApplicationModule(allowedDependencies = ...)` and `@NamedInterface` to declare permitted dependencies. `ApplicationModules.verify()` catches invalid imports and boundary violations, while `@ApplicationModuleTest`/`Scenario` verifies post-commit behavioral outcomes.

## 12. Quality Gate in CI

To catch transaction visibility regressions, a quality gate should include:

1. **Module structure verification:** run `ApplicationModules.of(...).verify()`.
2. **Writer/handler tests:** success, error, and rollback cases reflected in persisted state and transaction outcomes.
3. **Visible-state tests:** `Scenario` waiting on state via boundary-compliant APIs, with bounded predicates and timeouts.
4. **Deterministic infrastructure:** database, async executor, and required Testcontainers/read models active in the test environment.
5. **Independent data:** each scenario uses its own ID; cleanup accounts for asynchronous commits.
6. **Sufficient logs for investigation:** on timeout, event ID, writer commit, and last supplier state can be cross-checked.
7. **Gate genuinely blocks failures:** timeouts, assertions, or dependency violations fail the CI step.

For a Gradle project collecting JUnit tests in the `test` task, for example:

```bash
./gradlew test
```

If integration tests live in a separate task/test suite, CI must run that too. Do not assume all integration tests run under `test`. Automatic retries without investigation can hide stale context or broken transaction setup.

## 13. Practice Exercises

**Exercise A — Distinguishing flush and commit:** in a test database with two transactions, have the writer update status and flush without committing; have a reader in an independent transaction attempt to read. After the writer commits, open a new reader and compare results. Record the active isolation level.

**Exercise B — Fixing a long-lived test transaction:** create an `AWAITING_PAYMENT` fixture inside a `@Transactional` test method with an `AFTER_COMMIT` listener. Analyze why the event may not be handled. Restructure fixture/stimulus within proper commit boundaries and verify the listener updates state.

**Exercise C — Stale JPA entity:** retain an `Order` before the event and use a method reference as the supplier. Then switch to a query projection via a read service with a fresh transaction. Compare values returned by both observation approaches after the writer commits.

**Exercise D — Isolation and snapshots:** compare a read path holding a long `REPEATABLE_READ` transaction against fresh reader transactions on a supporting DB engine. Explain why running the same SQL does not guarantee seeing the same data across the two models.

**Exercise E — Terminal error:** create a listener that writes `PAYMENT_FAILED` and commits. Wait for both terminal states while the assertion expects `PAID`; confirm the test fails on business outcome instead of wasting time until timeout.

**Exercise F — Quality gate:** place visible-state tests alongside `ApplicationModules.verify()`. Experimentally import another module's `internal` repository on a practice branch and verify the architecture gate catches it; then revert the experiment.

**Completion criteria:** you can explain transactions A/B/C; fixtures and writers commit explicitly; the supplier reads state that can see commits; predicates match domain state; timeouts are bounded; and CI catches both behavioral regressions and invalid module dependencies.

## 14. Takeaways and References

In Spring Modulith testing, success is not merely **state was modified**, it is **the expected state was observed through the contract-compliant read path**. `flush` does not equal `commit`; `AFTER_COMMIT` listeners do not automatically inherit a write transaction; stale JPA entities or snapshot isolation can keep a supplier waiting indefinitely. Verify boundaries across publisher → listener → writer → reader, and use `Scenario` with business-meaningful predicates.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and waiting for state changes.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, transactions, and event publication.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` phases, commits, and fallbacks.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`, `REQUIRES_NEW`, and transaction semantics.
- [Spring Framework — Transaction Isolation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html): `@Transactional` configuration and isolation.
