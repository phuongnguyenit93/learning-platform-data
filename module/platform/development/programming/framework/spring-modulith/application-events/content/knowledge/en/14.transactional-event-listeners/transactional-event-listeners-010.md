# Transaction-Based Testing for Transactional Event Listeners in Spring Modulith

## 1. Why must we test with real transactions?

In Spring Modulith, one module can publish an **application event** when a business operation completes, while another module uses a **transactional event listener** to react after the source transaction ends. For instance, `orders` confirms an order and publishes `OrderConfirmed`; `notifications` sends an email, `reporting` updates projections, and `loyalty` calculates points.

If we only unit test by calling `listener.on(event)` directly, we can verify a calculation, yet we **do not prove**:

- The listener is registered with Spring for the right event type.
- The listener runs in the intended `BEFORE_COMMIT`, `AFTER_COMMIT`, or `AFTER_ROLLBACK` phase.
- The listener produces no side effects for a rolled-back transaction.
- The listener's database write transaction **actually committed**, independently of the source transaction.
- Incomplete publications are persisted for recovery after failures.
- Exceptions, retries, duplicates, and async execution behave as expected.

This lesson, **Transaction-Based Testing**, belongs to the **Transactional listener** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`. The scope covers communication between Spring Modulith modules via events, reducing coupling, protecting boundaries, and reliable handling with publishers, post-commit listeners, the event publication registry, retries, testing, and observability.

### 1.1. Learning objectives

After this lesson, learners can:

1. Distinguish testing that an event **was published** from testing that an event **was processed after commit**.
2. Use `TransactionTemplate` to control commit/rollback timing in integration tests.
3. Use `TestTransaction` to finish transactions created by Spring Test.
4. Test individual transactional listener phases and `fallbackExecution` configuration.
5. Verify asynchronous listeners with timeouts and real database outcomes instead of fixed sleeps.
6. Verify per-publication states when multiple listeners and a durable registry are present.
7. Simulate failures, retries, duplicates, crash windows, proxy-bypassing self-invocation, and transaction propagation.
8. Design repeatable, data-isolated tests effective at catching consistency regressions.

## 2. The right mental model: publish, commit, and listener completion differ

~~~mermaid
sequenceDiagram
    participant Test as Test
    participant O as orders service
    participant DB as DB / Source TX
    participant Pub as Event publisher
    participant L as Transactional listener
    participant R as Publication registry

    Test->>O: confirm(orderId)
    O->>DB: BEGIN transaction
    O->>DB: Update Order
    O->>Pub: publishEvent(OrderConfirmed)
    Pub->>R: Register publication (if configured)
    O->>DB: COMMIT
    alt Commit succeeds
        Pub-->>L: Dispatch AFTER_COMMIT
        L->>L: Process in appropriate transaction
        L-->>R: Mark completed if successful
    else Rollback
        Note over Pub,L: AFTER_COMMIT does not run
    end
    O-->>Test: Finishes per contract
~~~

The diagram depicts the **logical flow**; which thread the listener runs on, how the registry writes, and when completion is marked depend on listener type, backend, and Spring Modulith version.

In tests, ask three separate questions:

| Question | How to verify? | What it cannot conclude |
| --- | --- | --- |
| Did the publisher create the right event? | Capture published event and payload | Does not prove commit |
| Did the source transaction commit? | Read database state in an independent transaction | Does not prove listener finished |
| Did the listener complete? | Consumer side effects + publication status if present | Does not prove external consumers finished |

**Principle:** never substitute one check for another. For instance, seeing `OrderConfirmed` in `PublishedEvents` is not enough to assert emails are sent **only after commit**.

## 3. Listener semantics matrix to test

| Listener type | Typical trigger point | Outcome on source rollback | What tests must specifically verify |
| --- | --- | --- | --- |
| Default synchronous `@EventListener` | Immediately at `publishEvent(...)` | May already have run before rollback | Exceptions affecting source TX, non-DB side effects |
| `@TransactionalEventListener(BEFORE_COMMIT)` | Before commit | May have run, yet transaction later rolls back | Do not mistake callback for "committed" |
| `@TransactionalEventListener(AFTER_COMMIT)` | After successful commit | Does not run for rolled-back TX | New write transaction, post-commit errors |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | After rollback | Runs on rollback branch | Cleanup/observation and new transaction if saving to DB |
| `@TransactionalEventListener(AFTER_COMPLETION)` | After TX ends on both branches | May run after rollback | Proper handling of both outcomes |
| `@ApplicationModuleListener` | Post-commit, async, own processing transaction | Does not process events from rolled-back TX | Async waiting, errors/retries, registry, idempotency |

Spring Modulith's `@ApplicationModuleListener` is a convenient shorthand for an asynchronous, separate-transaction transactional listener. Examples require async infrastructure, a transaction manager, and version-compatible dependencies.

### 3.1. Three failure types to distinguish

**Pre-commit errors:** a synchronous callback or database transaction fails, potentially causing the source transaction to roll back.

**Post-commit errors:** source data has already committed; a listener exception cannot "undo" the finished transaction. Requires observation and recovery.

**Errors after side effect but before completion:** the listener may have updated its database or called an external service successfully, yet the publication remains incomplete. Retries must handle duplicates safely.

These are three **distinct** test groups. Having only one test where "the listener throws an exception" misses critical scenarios.

## 4. Organizing test layers

| Layer | Scope | Example tests | Limitations |
| --- | --- | --- | --- |
| **Unit test** | Java objects, listener/service called directly | Verify point calculations or event mapping | Does not exercise event infrastructure or transaction interceptors |
| **Module integration test** | One application module and its matching dependencies | Verify publisher emits events, module boundaries | Does not automatically replace multi-module or registry backend tests |
| **Transaction integration test** | Spring context, DB, transaction manager | Verify commit/rollback, callback phases, and `REQUIRES_NEW` | May lack async/registry unless configured |
| **Infrastructure integration test** | Registry persistence, executor, broker/adapter if any | Publication completed/incomplete, resubmit, restart | Higher cost, requires data isolation |
| **End-to-end / fault injection** | Multi-module flows and real failure points | Target DB down, worker crash, duplicates | Slower; run selectively yet valuable for reliability |

Separating layers keeps tests fast while proving critical contracts. Good unit tests remain necessary, but must never be used as proof that a listener works properly under `AFTER_COMMIT`.

## 5. Preparing the sample model and event

Use one running example: `orders` confirms an order; `reporting` consumes the event and updates projections. The event contract is an **immutable record**.

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

Because `reporting` is in another module, `orders` must expose the event type through its module API or a named interface:

~~~java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

### 5.1. Publisher performs business work inside a transaction

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderManagement(OrderRepository orders,
                    ApplicationEventPublisher publisher,
                    Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        var order = orders.findById(orderId).orElseThrow();
        order.requireCanConfirm();
        order.confirm();
        publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            clock.instant()
        ));
    }
}
~~~

`OrderRepository`, `Order`, domain methods, and the `Clock` bean are illustrative application components. Depending on JPA or another persistence stack, persist changes via repository/managed entities appropriately.

### 5.2. Post-commit listener

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class SalesProjectionListener {
    private final SalesProjectionService projections;

    SalesProjectionListener(SalesProjectionService projections) {
        this.projections = projections;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projections.recordConfirmedOrder(
            event.eventId(), event.orderId()
        );
    }
}
~~~

`SalesProjectionService` must be implemented by `reporting` with proper transactions and idempotency. In tests, do not check only that `on()` was called; verify **committed data changes** and, when the registry is configured, **the right listener's publication status**.

## 6. Testing phases with TransactionTemplate

`TransactionTemplate` lets tests open and finish transactions explicitly without relying on a default test transaction that rolls back after each method. With an appropriate transaction manager, `executeWithoutResult(...)` finishing normally commits unless marked rollback-only.

### 6.1. Creating a phase probe for integration tests

To verify exactly which callbacks run, use a test probe bean with thread-safe counters.

~~~java
package com.example.shop.testing;

import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class PhaseProbe {
    private final AtomicInteger immediate = new AtomicInteger();
    private final AtomicInteger beforeCommit = new AtomicInteger();
    private final AtomicInteger afterCommit = new AtomicInteger();
    private final AtomicInteger afterRollback = new AtomicInteger();
    private final AtomicInteger afterCompletion = new AtomicInteger();

    public record ProbeEvent(String id) {}

    @EventListener
    public void immediate(ProbeEvent event) {
        immediate.incrementAndGet();
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    public void beforeCommit(ProbeEvent event) {
        beforeCommit.incrementAndGet();
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProbeEvent event) {
        afterCommit.incrementAndGet();
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void afterRollback(ProbeEvent event) {
        afterRollback.incrementAndGet();
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
    public void afterCompletion(ProbeEvent event) {
        afterCompletion.incrementAndGet();
    }

    public Snapshot snapshot() {
        return new Snapshot(
            immediate.get(), beforeCommit.get(),
            afterCommit.get(), afterRollback.get(),
            afterCompletion.get()
        );
    }

    public record Snapshot(
        int immediate,
        int beforeCommit,
        int afterCommit,
        int afterRollback,
        int afterCompletion
    ) {}
}
~~~

This is a test-only bean; in a project, put it in `src/test/java` and register it per test configuration. Never put call-counting probes in production. All handlers here are synchronous; if intentionally combining async, use a different thread-safe waiting mechanism.

### 6.2. Testing transaction commit

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class PhaseCommitIntegrationTest {

    @Autowired TransactionTemplate transactionTemplate;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired PhaseProbe probe;

    @Test
    void dispatchesCommitPhases() {
        var before = probe.snapshot();

        transactionTemplate.executeWithoutResult(status -> {
            publisher.publishEvent(new PhaseProbe.ProbeEvent("commit-1"));

            // Synchronous @EventListener runs immediately upon publish.
            assertThat(probe.snapshot().immediate())
                .isEqualTo(before.immediate() + 1);

            // AFTER_COMMIT has not been called before TX finishes.
            assertThat(probe.snapshot().afterCommit())
                .isEqualTo(before.afterCommit());
        });

        var after = probe.snapshot();
        assertThat(after.beforeCommit()).isEqualTo(before.beforeCommit() + 1);
        assertThat(after.afterCommit()).isEqualTo(before.afterCommit() + 1);
        assertThat(after.afterRollback()).isEqualTo(before.afterRollback());
        assertThat(after.afterCompletion())
            .isEqualTo(before.afterCompletion() + 1);
    }
}
~~~

**Test prerequisites:** a configured transaction manager and a `TransactionTemplate` bean. If the project does not pre-register `TransactionTemplate`, declare a bean in the test from `PlatformTransactionManager`. When multiple tests share `PhaseProbe`, reset/isolate the bean or compare snapshots as shown; do not run those tests in parallel if they share mutable counters without context isolation.

### 6.3. Testing transaction rollback

~~~java
@Test
void dispatchesRollbackPhases() {
    var before = probe.snapshot();

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(new PhaseProbe.ProbeEvent("rollback-1"));
        status.setRollbackOnly();
    });

    var after = probe.snapshot();
    assertThat(after.immediate()).isEqualTo(before.immediate() + 1);
    assertThat(after.beforeCommit()).isEqualTo(before.beforeCommit());
    assertThat(after.afterCommit()).isEqualTo(before.afterCommit());
    assertThat(after.afterRollback()).isEqualTo(before.afterRollback() + 1);
    assertThat(after.afterCompletion())
        .isEqualTo(before.afterCompletion() + 1);
}
~~~

This test belongs to the same test class from the previous section. The point to prove is that a synchronous `@EventListener` **may already have run** despite rollback, whereas `AFTER_COMMIT` does not run. `BEFORE_COMMIT` is not called on this rollback-only path because the transaction manager skips the before-commit phase for a transaction already marked for rollback.

Do not mechanically generalize this exact expectation to every failure mode of every transaction manager; run integration tests against your project's real transaction manager.

### 6.4. Testing fallbackExecution

A `@TransactionalEventListener` without a source transaction does not run by default:

~~~java
@TransactionalEventListener
void on(ProbeEvent event) {
    // Does not run by default if publisher is outside a transaction.
}
~~~

If `fallbackExecution = true` is set, the callback can run outside a transaction. Tests must verify **both paths**:

- Publish inside a transaction and commit: listener runs per phase.
- Publish without a transaction: listener runs only when the fallback contract allows it.

Do not enable fallback to mask `@Transactional` on a service being bypassed or invoked improperly.

## 7. Most common trap: @Transactional tests rolling back automatically

Spring Test typically rolls back the transaction of a `@Transactional` test after the test method finishes. This is convenient for cleaning up data, yet misleading when testing `AFTER_COMMIT`.

### 7.1. Problematic test example

~~~java
@SpringBootTest
@Transactional
class OrderListenerTest {

    @Autowired OrderManagement orders;
    @Autowired SalesProjectionReader projections;

    @Test
    void wrongAssumption() {
        UUID orderId = createReadyOrder();
        orders.confirm(orderId);

        // The test transaction is still active.
        // AFTER_COMMIT has no reason to have run here.
        assertThat(projections.hasOrder(orderId)).isTrue();
    }
}
~~~

This is an **anti-pattern**; `createReadyOrder()` is a hypothetical fixture. Calling `orders.confirm(...)` with `REQUIRED` propagation joins the transaction already opened by Spring Test. When the test finishes and rolls back, `AFTER_COMMIT` listeners **are not triggered**. If the assertion reports the projection missing, it does not mean production code is broken.

### 7.2. Approach 1: use TransactionTemplate and omit @Transactional on the test

A test with no outer transaction can call the `@Transactional` service through its Spring proxy. When the service returns normally, its source transaction has committed, giving post-commit listeners a chance to process.

Alternatively, the test opens a transaction explicitly via `TransactionTemplate` to clearly control the commit point. This is usually **more readable and less coupled to test-framework behavior** when verifying post-commit behavior.

### 7.3. Approach 2: use TestTransaction to end the test's transaction

`TestTransaction` is a Spring Test API for controlling **the test-framework-managed transaction** while it is active. You can call `flagForCommit()` followed by `end()` to finish the test transaction with a commit.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.transaction.TestTransaction;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest
@Transactional
class OrderCommitListenerTest {

    @Autowired OrderManagement orders;
    @Autowired SalesProjectionReader projections;

    @Test
    void waitsForActualCommit() {
        UUID orderId = createReadyOrderFixture();
        orders.confirm(orderId);

        TestTransaction.flagForCommit();
        TestTransaction.end();

        // Next, wait with a timeout if the listener is async.
        awaitProjection(orderId);
        assertThat(projections.hasOrder(orderId)).isTrue();
    }
}
~~~

`createReadyOrderFixture()` and `awaitProjection(...)` are project-implemented helpers, not Spring-generated methods. `TestTransaction.end()` only works while a test transaction is actually active; the test must be configured with `TransactionalTestExecutionListener` and a suitable transaction manager. To start another test transaction after `end()`, use `TestTransaction.start()` per the Spring Test API.

### 7.4. Approach 3: @Commit or @Rollback(false) — use with care

Spring Test provides `@Commit` or `@Rollback(false)` to commit at the end of a test. However, assertions **inside the test method** still execute before the transaction ends, so they do not solve inline post-commit assertions.

Furthermore, committed data can pollute subsequent tests. For scenarios needing to inspect outcomes **right after commit within the same test method**, `TestTransaction.end()` or `TransactionTemplate` is usually clearer.

## 8. Testing side effects that must appear only after commit

A proper test must prove **both sides**:

1. When the source transaction **commits**, the effect is produced.
2. When the source transaction **rolls back**, the effect is not produced.

Never test only the "commit works" side, because a synchronous `@EventListener` sending email before commit would still pass the commit test despite a broken design.

### 8.1. Notification email as an easily observable example

Listener:

~~~java
@Component
class ConfirmationNotificationListener {
    private final ConfirmationSender sender;

    ConfirmationNotificationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        sender.send(event.eventId(), event.orderId());
    }
}
~~~

In integration tests, use a fake/mock `ConfirmationSender` to record send requests. The test runs the use case inside a transaction, **rolls back**, and verifies the fake received zero send requests. On the **commit** path, the fake must receive the exact matching event. If the callback is asynchronous, synchronize/wait explicitly per test mechanics.

**Do not send real emails** in commit/rollback tests. The fake adapter should reflect the contract accurately: the send request was invoked after commit, without claiming the real user received an email.

### 8.2. Verifying source state alongside side effects

In the rollback test, also re-read the order in an independent transaction to confirm the source state did not transition to `CONFIRMED`. A mock not being invoked **is insufficient** if the service actually never published the event or the listener was never registered.

In particular, if a test calls `publishEvent(...)` directly without mutating database state, it may verify the listener phase yet **fail to prove use-case consistency**.

## 9. Testing AFTER_COMMIT database writes in a separate transaction

A `@TransactionalEventListener(AFTER_COMMIT)` callback does not automatically create a new transaction. Source transaction resources may still remain bound to the thread while the callback runs; writing new database state without an appropriate committable transaction is a trap.

### 9.1. Testable production design

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AfterCommitReportingListener {
    private final ProjectionWriter writer;

    AfterCommitReportingListener(ProjectionWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        writer.write(event);
    }
}

@Service
class ProjectionWriter {
    private final ProjectionRepository repository;

    ProjectionWriter(ProjectionRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void write(OrderConfirmed event) {
        repository.applyIdempotently(event.eventId(), event.orderId());
    }
}
~~~

`ProjectionRepository` and `applyIdempotently(...)` are application code you implement. Both classes are shown package-private here for brevity; follow standard Java file layout in practice.

Separate the listener and writer into **two Spring beans** to avoid self-invocation disabling `@Transactional` under Spring proxies.

### 9.2. What must be asserted?

- The `orders` transaction commits and the order has `CONFIRMED` status.
- The projection appears when queried from a **new** transaction, not merely sitting in the test's persistence context.
- When `ProjectionWriter` fails, the `reporting` module's transaction rolls back, yet the committed source order **is not undone**.
- If the registry is enabled, the failed listener's publication remains observable and recoverable.
- Reprocessing the event does not increment projection counts.

Do not rely solely on Mockito `verify(repository).save(...)`: verifying `save` was called does not prove a new transaction committed.

### 9.3. Do not mechanically add REQUIRES_NEW to every @ApplicationModuleListener

Spring Modulith's `@ApplicationModuleListener` already incorporates separate-transaction semantics. For this listener type, understand your actual configuration before adding another `REQUIRES_NEW` transaction to avoid unnecessary nested boundaries.

What tests still must prove is that **data actually committed** and that on failure, the publication enters the right recovery state.

## 10. Asynchronous testing: wait on conditions, not guesswork sleeps

`@ApplicationModuleListener` runs asynchronously under the Spring Modulith model. Thus asserting immediately after `orders.confirm(...)` may run **before the listener finishes**.

### 10.1. Anti-pattern

~~~java
orders.confirm(orderId);
Thread.sleep(500); // Not a contract on execution duration.
assertThat(projections.hasOrder(orderId)).isTrue();
~~~

Fixed sleeps can be too short on slow CI or needlessly slow locally. Worse, they do not explain whether a test failed because the listener was never called, the database errored, or the executor was congested.

### 10.2. Use Awaitility or polling with a timeout

Example using Awaitility:

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

void awaitProjection(UUID orderId) {
    await()
        .atMost(Duration.ofSeconds(8))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
            assertThat(projections.hasOrder(orderId)).isTrue()
        );
}
~~~

`projections` is a test query bean; ensure every poll reads committed data (not stale snapshots from caches or long-lived test transactions). Tune poll frequency, timeout, and CI resources appropriately rather than treating example numbers as universal defaults.

### 10.3. Wait for the "right condition," not just method invocation

If a listener completes its method yet its database write rolls back, a latch marking "method invoked" **does not prove** success. Depending on requirements, wait for:

- The projection row appearing in the target database.
- The deduplication record having committed.
- The publication being marked completed by the registry.
- A request recorded exactly once by a fake adapter.

To prove a handler has not run **before commit**, you can hold the source transaction open in the test with a latch and observe that the listener produces no side effect yet; then allow commit and await the outcome. Design synchronization to avoid deadlocks and arbitrary timing assumptions.

### 10.4. Thread context is no proof of transaction

An async listener running on a worker does not automatically carry the publisher thread's source transaction, `SecurityContext`, MDC, or HTTP request attributes. Unit tests calling listener methods directly will **miss** this difference.

For scenarios depending on actor/tenant/correlation, carry required data in the event or an appropriate contract, test after the request finishes, and verify context setup/teardown on workers. Never rely on request ThreadLocals to verify event correctness after a restart.

## 11. @ApplicationModuleTest and PublishedEvents

Spring Modulith provides `@ApplicationModuleTest` to bootstrap a context focused on a single application module, and `PublishedEvents` to inspect events published during the test.

### 11.1. When to use module tests?

Suitable for verifying:

- Whether `orders.confirm(...)` emits `OrderConfirmed` with the right payload.
- Whether `orders` avoids importing internal implementations of `reporting`.
- Whether events are emitted at the right business milestones and skipped on validation failures.
- Whether publishing the event contract respects module boundaries.

Skeleton example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventTest {

    @Autowired OrderManagement orders;

    @Test
    void publishesEventForConfirmedOrder(PublishedEvents events) {
        UUID orderId = createReadyOrderFixture();
        orders.confirm(orderId);

        // Assert events.ofType(OrderConfirmed.class)
        // and payload using your project version's PublishedEvents API.
    }
}
~~~

`PublishedEvents` verifies **published events**, not that out-of-module listeners received them in the right phase or completed after commit. Check detailed assertion syntax against your version's API instead of guessing from examples for another release.

### 11.2. Why are multi-module tests still needed?

A module test may not load the registry backend, receiving module's listeners, or real adapters. The following checks belong in broader integration tests:

- Is `reporting`'s listener properly registered in the Spring context?
- Does `@ApplicationModuleListener` trigger after commit and finish in its own transaction?
- Does registry persistence create and mark publications as expected?
- Are receiving module side effects durable across restarts/retries?

Spring Modulith also provides:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTest {
    @Test
    void validatesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` validates structural module dependencies; it **does not replace** commit/rollback or async listener tests.

## 12. Testing the event publication registry

When using Spring Modulith's **event publication registry** with a durable backend, publications can be tracked per **target listener**. For example, `OrderConfirmed E-7` has:

~~~text
Publication P1: E-7 -> notifications listener
Publication P2: E-7 -> reporting listener
Publication P3: E-7 -> loyalty listener
~~~

If `notifications` succeeds while `reporting` fails, the statuses of P1 and P2 must be distinguished. Never treat "event published" or "one listener processed" as "all publications completed."

### 12.1. Tests require a real registry backend

To verify transaction + publication integration, tests need:

1. The corresponding backend dependency (JDBC, JPA, MongoDB, or a supported backend).
2. Registry schema/migrations created properly in the test database.
3. The transaction manager governing both business writes and publications.
4. Listeners belonging to the set managed by the registry.
5. Supported ways to query publication status in your project version.
6. Recovery/resubmission invoked or configured per test policy.

Do not infer from the presence of an `EventPublicationRepository` bean that the whole pipeline is wired properly; verify records are written, committed, queried, and marked complete.

### 12.2. Publication test matrix

| Scenario | Expected outcome |
| --- | --- |
| Source commits, listener succeeds | Publication recorded and completed per backend semantics |
| Source rolls back | No **committed** publication remains for rolled-back business state when backend shares TX appropriately |
| Listener throws exception | Not falsely marked completed; publication remains tracked for recovery |
| One of two listeners fails | Only the failing listener's publication stays incomplete |
| Resubmit after fixing infrastructure | Listener reprocesses and publication completes |
| Process stops after source commit | Committed publication remains queryable after restart |
| Side effect succeeds then crashes before completion | Reprocessing produces no duplicate side effects |
| Upgrading event class/schema | Old payloads still deserialize cleanly or migrate properly |

### 12.3. Do not invent APIs or table names

Querying APIs, resubmission methods, retention, and status column names can differ across Spring Modulith/backend versions. Tests should use your pinned version's public API or a test adapter querying the real schema.

Never write assertions against unverified table names or methods like `repository.markCompleted(eventId)`. One `eventId` can correspond to **multiple listeners/publications**.

### 12.4. Distinguish "none incomplete" from "none recorded"

If a test asserts "incomplete publications == 0," there are at least two possibilities:

- All expected publications completed.
- **No publications were recorded at all** due to misconfigured registry/backend or listeners.

Therefore, tests should verify both **publication creation upon publishing** and **appropriate completion state**. If the backend deletes completed publications immediately, observe supported outcomes or correlate side-effect/metric tests accurately.

## 13. Simulating failures and testing retry mechanisms

A listener must return accurate **success or failure** semantics.

### 13.1. Anti-pattern: swallowing exceptions

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        projections.recordConfirmedOrder(
            event.eventId(), event.orderId()
        );
    } catch (RuntimeException ex) {
        log.error("Projection failed", ex);
        // Returns normally -> publication may be marked completed.
    }
}
~~~

If business rules require retries, the code above creates **false completions**: the registry reports the listener done even though data was never updated.

A more recoverable version:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        projections.recordConfirmedOrder(
            event.eventId(), event.orderId()
        );
    } catch (RuntimeException ex) {
        log.error(
            "Projection failed for eventId={}",
            event.eventId(),
            ex
        );
        throw ex;
    }
}
~~~

### 13.2. Fault-injection procedure

1. Use a test fake repository or test backend supporting a **fail once** toggle.
2. Commit the `orders` transaction so the listener receives the event.
3. On the first run, throw an exception before work completes.
4. Verify source data remains committed while listener data has not updated.
5. Verify the listener's publication is not completed (if registry is configured).
6. Disable the failure mode.
7. Invoke resubmission/recovery per your application version's API or config.
8. Await the success condition with a timeout.
9. Verify target data was persisted only once and the publication transitions to completed.

Do not assume **Spring Modulith retries automatically forever by default**. Recovery, schedules, retry conditions, or operational actions must be declared and tested per configuration.

### 13.3. Post-commit failures may not return to the HTTP caller

With async listeners, exceptions occur on workers and are handled by the executor/framework, not automatically rethrown to the already-returned controller method.

With **synchronous** `AFTER_COMMIT` callbacks, exceptions can affect the transaction-completion/caller path even though the database committed; the crucial point is that **the committed source transaction cannot be rolled back retroactively**. Tests must inspect actual database state rather than inferring from HTTP status codes.

## 14. Testing idempotency across the crash window

A critical failure scenario:

~~~mermaid
sequenceDiagram
    participant Reg as Registry
    participant L as Loyalty listener
    participant DB as Loyalty DB

    Reg-->>L: Deliver event E
    L->>DB: Begin TX
    L->>DB: Add points and record eventId
    L->>DB: Commit TX
    Note over L,Reg: Process crashes before marking completed
    Reg-->>L: Resubmit same event E
    L->>DB: Already applied eventId?
    DB-->>L: Yes, skip adding points
    L-->>Reg: Success
    Reg->>Reg: Mark completed
~~~

### 14.1. Deduplication mechanism in the receiving module

Example marker table:

~~~sql
CREATE TABLE loyalty_processed_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Processing flow:

~~~text
BEGIN loyalty transaction
  INSERT eventId into processed_events with unique constraint
  If eventId already exists:
      do not award points again
  If insert succeeds:
      award points per loyalty module policy
COMMIT loyalty transaction
~~~

**Do not merely check then insert in two unlocked operations.** Two concurrent executions can both read "not present"; a unique constraint or atomic update is what protects against races. Inserting the processed marker and updating points must share an appropriate transaction so there is no "marked processed without awarding points" state.

### 14.2. Minimal idempotency test suite

- Deliver the same `eventId` twice **sequentially**.
- Deliver the same `eventId` from two threads **concurrently**.
- Make the listener transaction roll back midway, then retry.
- Commit business changes while leaving the publication incomplete, then resubmit.
- Emit two distinct events for the same `orderId` and verify the deduplication key matches business semantics.
- For external emails/providers, use a fake adapter simulating a timeout **after the provider accepted the request**.

A local transaction cannot commit atomically with an email/HTTP provider. When a side effect cannot be made idempotent, tests must cover reconciliation/compensation or clearly bounded guarantees.

## 15. Testing transaction propagation and proxy pitfalls

A listener may run in the right phase while the actual use case opens transactions differently than the team expects.

### 15.1. REQUIRED joins an outer transaction

~~~java
@Transactional
public void checkout(UUID orderId) {
    orders.confirm(orderId); // REQUIRED may join the checkout TX.
    billing.prepareInternalInvoice(orderId);
}
~~~

If `orders.confirm(...)` publishes an event, the `AFTER_COMMIT` listener must wait for **the outer checkout transaction to commit**. If the billing step fails and rolls back the checkout transaction, the `AFTER_COMMIT` listener must produce no side effects.

Tests must invoke **the real `checkout(...)` entry point**, not only unit test `confirm(...)` in isolation.

### 15.2. REQUIRES_NEW can commit early

Suppose a child `REQUIRES_NEW` method publishes an event and commits independently, while the outer transaction later rolls back. A post-commit listener bound to **the inner transaction** can still run because the inner transaction genuinely committed.

Tests should verify these semantics when intentionally using `REQUIRES_NEW`. If that is not the desired business behavior, fix the transaction boundary rather than writing tests assuming "an outer rollback always cancels every event."

### 15.3. Checked exceptions and rollback rules

Under Spring's common defaults, runtime exceptions and `Error` trigger rollback, whereas checked exceptions do not automatically trigger rollback unless declared via `rollbackFor` or a matching policy.

Write two tests when business behavior depends on exception types:

- Throw a `RuntimeException` and verify transaction rollback and that `AFTER_COMMIT` does not run.
- Throw a checked exception matching configured rollback rules and verify commit/rollback obeys the contract.

Do not only assert that the method threw an exception; re-read the database and side effects to confirm how the transaction actually ended.

### 15.4. Self-invocation loses @Transactional

~~~java
@Service
class OrderBatchService {
    void process(UUID orderId) {
        confirm(orderId); // Internal call bypasses default proxy.
    }

    @Transactional
    public void confirm(UUID orderId) {
        publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, Instant.now()
        ));
    }
}
~~~

With standard Spring AOP proxies, `this.confirm(...)` bypasses the transaction interceptor. Without another outer transaction, default transactional listeners may **not run**. Tests must call the real business entry point, verify a transaction is active, and avoid using `fallbackExecution = true` to hide the issue.

A clearer solution is moving the transactional method to **another Spring bean** or using `TransactionTemplate` when explicit control is needed.

## 16. Testing module boundaries and event contract evolution

Spring Modulith organizes application modules by boundaries. Perfect transaction tests do not excuse a consumer importing `orders.internal.OrderRepository`.

### 16.1. Contract between two modules

`orders` owns `OrderConfirmed`. `reporting` should depend only on the public API package or a named interface like `orders::events`, never on internal entities or repositories.

~~~java
// reporting/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.reporting;
~~~

Check module dependencies via `ApplicationModules.of(ShopApplication.class).verify()`.

### 16.2. Testing pending events across upgrades

If the registry stores serialized events, an incomplete event can be replayed **after deploying a new application version**. Changing records, renaming packages, or removing fields can break deserialization of older payloads.

Add compatibility tests:

1. Seed publication data **produced with the old event structure** (a known sample/fixture matching the serializer).
2. Boot the application with the new version's event classes and serialization.
3. Read back and dispatch the publication via your version's mechanism.
4. Verify the listener handles old data semantically accurately or uses a clear migration.

Do not unit test only the new record's constructor; test **persisted payloads** if they are part of recovery commitments.

## 17. Isolating test data and avoiding flakiness

A transaction test can pass in isolation yet fail in the full suite due to leftover data, threads, or publications from other tests.

### 17.1. Isolation rules

- Generate fresh `eventId` and `orderId` values per test.
- Never share mutable entity state across tests running in parallel.
- When the registry is enabled, clean up data **in a supported way** before/after suites; never delete publications currently being processed by another worker.
- Avoid tests depending on test-method execution order.
- For async listeners, await expected work completion before cleaning up the database.
- With multiple transaction managers, explicitly specify which manager tests use.
- For singleton mocks/fakes counting invocations, reset per test or compare controlled deltas.
- Do not run tests sharing a registry/executor and identical data in parallel without isolation design.
- For critical database transaction semantics, use a test environment mirroring production DB (e.g., containerized database) instead of assuming an in-memory DB behaves identically.

### 17.2. An open test transaction can hide real data

A post-commit assertion still running inside a previously opened test transaction may read **snapshots/cached entities** that miss updates just committed by a listener. Read from a fresh transaction or an explicit query path instead.

When using `TestTransaction.end()`, recognize that the test transaction has ended and do not assume subsequent repository accesses still share the same isolation or persistence context.

### 17.3. Optimizing speed while still proving outcomes

Focus tests by layer:

1. Fast unit tests for all logic branches.
2. Targeted transaction integration tests for phases and commit/rollback.
3. Registry tests with a real backend for completion/retries.
4. Select fault-injection/end-to-end tests for crash windows.

You do not need a broker and multiple databases for **every** unit test. However, scenarios relying on publication durability must be verified with real infrastructure in key tests.

## 18. Hands-on exercise: catching a post-commit bug

### 18.1. Scenario

A team has `orders` and `reporting` modules:

~~~java
@Transactional
public void confirm(UUID orderId) {
    var order = orders.findById(orderId).orElseThrow();
    order.confirm();
    publisher.publishEvent(new OrderConfirmed(
        UUID.randomUUID(), orderId, clock.instant()
    ));
}
~~~

Handler:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderConfirmed event) {
    projections.save(new OrderProjection(event.orderId()));
}
~~~

A `@SpringBootTest @Transactional` test calls `confirm(...)` and immediately checks the projection; the test fails. The developer then switches the handler to `@EventListener` and the test passes. In production, projection writes occasionally behave unexpectedly.

### 18.2. Root-cause analysis

1. The auto-rolling-back test prevented `AFTER_COMMIT` from running.
2. Switching to `@EventListener` broke the guarantee of **reacting only after commit**, allowing projections to appear for rolled-back orders.
3. The `AFTER_COMMIT` handler writing to the database lacked an **explicit new transaction**; real commits must be verified.
4. If recovery is needed when `reporting` fails, `AFTER_COMMIT` alone is insufficient; evaluate registry, handler failures, and idempotency.

### 18.3. Required fixes

- Restore `AFTER_COMMIT` semantics or use `@ApplicationModuleListener` as appropriate.
- Extract projection writes into a bean using its own transaction when needed.
- Use `TransactionTemplate` or `TestTransaction.end()` to genuinely commit the source transaction in integration tests.
- Add a rollback test asserting no new projection exists for uncommitted orders.
- If the handler is async, await the projection using polling with a timeout.
- Enable a registry backend and add listener-failure, resubmission, and duplicate tests if reporting data requires high reliability.
- Verify `reporting` depends only on `orders`'s public contract.

### 18.4. Acceptance table

| Scenario | Expected outcome |
| --- | --- |
| Source commits | Order is `CONFIRMED` and projection is created after commit |
| Source rolls back | Order is not `CONFIRMED`, no projection is created |
| Reporting DB fails | Order remains committed, listener error is tracked |
| Retry succeeds | Projection is created and publication completes |
| Retry same event twice | Does not create two projections or double-count metrics |
| Listener code changes after deploy | Old publications still deserialize or migrate cleanly |
| Module boundary verify | No dependency on `orders.internal` from `reporting` |

### 18.5. Advanced: verify timing without relying on sleeps

Design a test with two synchronization signals:

1. The publisher emits an event inside a transaction **not yet allowed to commit**.
2. The test asserts no `AFTER_COMMIT` side effect has occurred.
3. The test allows the source transaction to commit.
4. The test awaits the listener-success signal with a timeout.

For async listeners or multiple workers, use `CountDownLatch`, `CompletableFuture`, or a barrier mechanism **without deadlocking**. The test proves **conditional ordering**, not merely "slept 500 ms."

## 19. Transaction-based testing checklist

- [ ] Clearly know where the source transaction begins and ends.
- [ ] Never use `publishEvent(...)` or `PublishedEvents` as proof the database committed.
- [ ] Test both commit and rollback, not only the happy path.
- [ ] Choose properly among `@EventListener`, `@TransactionalEventListener` phases, or `@ApplicationModuleListener`.
- [ ] Have tests verifying `AFTER_COMMIT` does not run when the source rolls back.
- [ ] If tests use `@Transactional`, handle the auto-rollback trap via `TestTransaction` or an alternative design.
- [ ] If post-commit callbacks write to the DB, verify a new transaction exists and actually commits.
- [ ] Async listeners are verified by **final outcome with a timeout**, not fixed `Thread.sleep`.
- [ ] Tests use transaction/registry infrastructure representative of production.
- [ ] Failing listeners do not swallow exceptions causing false publication completion.
- [ ] Registry tracks state per **listener**, not only per event.
- [ ] Resubmission/recovery tests match your specific version and backend.
- [ ] Idempotency/deduplication is verified when reprocessing the same event.
- [ ] Tested the scenario where side effect completed yet completion was not marked.
- [ ] Tested late/out-of-order aggregate events if consumers depend on versions.
- [ ] Do not rely on source request thread context as part of event replay contracts.
- [ ] Tested transaction propagation, rollback rules, and self-invocation where applicable.
- [ ] Tests do not interfere with one another via leftover fixtures, registry rows, or executors.
- [ ] Verified boundaries between application modules.

## 20. Self-assessment questions and references

### Questions

1. Why does a unit test calling `listener.on(event)` not prove the listener runs after commit?
2. Why can `@SpringBootTest @Transactional` prevent `AFTER_COMMIT` from running?
3. How does `TransactionTemplate` differ from `TestTransaction` in integration-test usage?
4. After `TestTransaction.flagForCommit(); TestTransaction.end();`, what outcomes can be verified?
5. Can a synchronous `@EventListener` execute when the source transaction later rolls back?
6. Is a `BEFORE_COMMIT` listener proof that the DB committed successfully?
7. Why can a post-commit `AFTER_COMMIT` callback writing to the database require `REQUIRES_NEW`?
8. Why does verifying mock `repository.save(...)` not prove the projection committed?
9. When `@ApplicationModuleListener` runs asynchronously, which conditions should tests wait on?
10. Why does the registry reporting zero incomplete publications not prove any publication was ever registered?
11. If two listeners receive the same event yet only one fails, how should state be verified?
12. If a listener commits a side effect before marking completion, what does idempotency protect?
13. What outcome can a test with `REQUIRES_NEW` inside a rolling-back outer transaction produce?
14. What consequence does self-invoking a `@Transactional` method in the same bean have for transactional listeners?
15. When externalizing to a broker, does a producer's completed publication prove the consumer finished processing?

### Official references

- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener`, phases, and fallback.
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): `@Transactional` on tests, default rollback, and `TestTransaction`.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`, `REQUIRES_NEW`, `NESTED`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional event listeners, publication registry, and recovery.
- [Spring Modulith — Application Module Tests](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest` and verifying published events.
- [Awaitility](https://github.com/awaitility/awaitility): waiting on asynchronous conditions with timeouts in Java tests.

**Takeaway:** Testing transactional listeners must separately verify **committed business facts**, **the listener phase actually running**, and **durable consumer persistence** as three distinct concerns. Spring Modulith structures event delivery and publication tracking, yet reliable tests still require driving real transactions, data isolation, fault injection, idempotency, and recovery. Never fix a failing post-commit test by removing `AFTER_COMMIT`; fix **the transaction boundary or how the test is written** first.
