# Events Published Before, During, or After a Transaction

## 1. Two Moments That Are Easily Confused

In a Spring Modulith application, distinguish carefully between:

1. **Event publication time**: the source code calls `ApplicationEventPublisher.publishEvent(event)`.
2. **Listener execution time**: a method annotated with `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` actually begins running.

These two moments **can coincide or be separated by a commit**. Calling `publishEvent` in the middle of a transaction does not automatically mean every listener runs immediately, and a listener running after commit does not mean business code called `publishEvent` after commit.

For example, the `orders` module creates an order:

~~~java
@Transactional
public void placeOrder(UUID orderId) {
    repository.save(new OrderEntity(orderId));
    events.publishEvent(new OrderPlaced(orderId));
}
~~~

The `publishEvent` call runs **inside** `placeOrder`'s transaction. If the `notifications` module listens to `OrderPlaced` using `@TransactionalEventListener(phase = AFTER_COMMIT)`, the listener is invoked only when the transaction **commits successfully**. On rollback, that listener does not run.

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, understanding this exact sequence helps verify architectural boundaries with `ApplicationModules`, design `@ApplicationModuleTest` event tests, validate database effects, and place quality gates in CI to prevent regressions.

### Learning Objectives

After this lesson, you can:

- Distinguish publishing events **before opening**, **during**, and **after ending** a transaction.
- Predict listener behavior across `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.
- Explain why standard `@EventListener` and `@TransactionalEventListener` behave differently on rollback.
- Write module tests that explicitly commit/roll back using `TransactionTemplate`, avoiding the `@Transactional` test trap.
- Separately test that an event was **published** and that the **listener produced side effects**.
- Design listeners that safely update the database after commit, including when running asynchronously.

## 2. Spring Events and Transactions Are Two Cooperating Mechanisms

`ApplicationEventPublisher` belongs to Spring Framework; `publishEvent(Object)` can accept a plain Java record or POJO. Spring Modulith helps structure modules, verify dependencies, and provides utilities like `@ApplicationModuleTest` and the Event Publication Registry when configured.

`publishEvent` **does not open a transaction on its own**, nor does it **commit** a transaction. Transactions are governed by service calls, `@Transactional`, `TransactionTemplate`, or another transaction management mechanism.

Under default configuration:

- `@EventListener` receives events **synchronously** while Spring dispatches the event. If a transaction is active, the listener typically executes within that transaction context.
- `@TransactionalEventListener` binds callback execution to a **transaction phase**. The default phase is `AFTER_COMMIT`.
- Spring Modulith's `@ApplicationModuleListener` is a convenience annotation for transactional cross-module communication, combining asynchronous execution with a fresh transaction for the listener.

The "synchronous" statements above describe the default multicaster/listener behavior. Custom async configurations or `@Async` can alter execution timing and thread; do not assume the transaction context automatically propagates to another thread.

### Decision Table by Publication Timing

| When `publishEvent` is called | Default `@EventListener` | `@TransactionalEventListener(AFTER_COMMIT)`, default `fallbackExecution=false` |
| --- | --- | --- |
| **Before a transaction starts** | Processed immediately on the calling thread. | Not processed, because no transaction exists at publication time. |
| **Inside a transaction that later commits** | Processed at publication time; same-transaction DB changes roll back if the transaction later fails. | Invoked **after the commit succeeds**. |
| **Inside a transaction that later rolls back** | Already invoked at publication time; non-transactional external side effects may already have occurred. | Not invoked. |
| **After a transaction has ended** | Processed at publication time. | Not processed unless a new transaction exists or fallback is enabled. |

**Important:** `@TransactionalEventListener` only registers a callback when an appropriate transaction is active **at the time the event is published**. It does not "remember" an event published before a transaction and automatically run when a future transaction commits.

## 3. Publishing an Event Before a Transaction

Consider a service that publishes an event before entering a data persistence step:

~~~java
public void placeOrder(UUID id) {
    events.publishEvent(new OrderPlaced(id)); // No transaction yet.
    transactionalOrderWriter.persist(id);     // Another bean starts a transaction.
}
~~~

Assume the caller has no active transaction and `transactionalOrderWriter.persist` is invoked through a Spring proxy with `@Transactional`. Then:

1. `OrderPlaced` is published **outside any transaction**.
2. A default `@EventListener` handles it immediately.
3. A default `@TransactionalEventListener(AFTER_COMMIT)` **ignores** the event.
4. If `persist` later rolls back, Spring does not undo external non-transactional side effects that occurred in Step 2.

This is usually a business bug: `OrderPlaced` implies the order was recorded, even though persistence has not succeeded yet.

### When Might Publishing Before a Transaction Be Intentional?

Some technical events such as `ImportStarted` or `RequestReceived` are intentionally published before starting a transactional operation. This can be reasonable if the designer understands that:

- The event expresses an **intent to begin**, not committed data.
- Default transactional listeners will not run if no transaction exists at publication time.
- External effects such as HTTP requests, emails, or logs sent to another system are not protected by a future transaction.

If you want immediate handling **even without a transaction**, you can write:

~~~java
@TransactionalEventListener(fallbackExecution = true)
void on(ImportStarted event) {
    // Runs immediately when no transaction exists; runs after commit when one does.
}
~~~

With this annotation, the default phase remains `AFTER_COMMIT` when a transaction **is** active. When **no** transaction is active, `fallbackExecution=true` allows invoking the listener without waiting for a commit phase. This is an intentional semantic choice, not a workaround for rollback tests.

## 4. Publishing an Event Inside a Transaction: The Common Case

Example `orders` module:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void place(UUID orderId) {
        // Real application: validate and repository.save(orderEntity).
        events.publishEvent(new OrderPlaced(orderId));
    }
}
~~~

When `place` is called through a Spring proxy with an appropriate transaction manager, a transaction is started before entering the method body. `publishEvent` executes **inside the transaction**, yet it **does not wait for commit** to publish the object to the event mechanism.

### 4.1. The Four Phases of @TransactionalEventListener

| `TransactionPhase` | When is it invoked? | Risks / considerations |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before the commit operation. | Commit can still fail afterward; avoid sending external emails/payments here if committed state is required. |
| `AFTER_COMMIT` (**default**) | After a successful commit. | Side effects happen after source data has committed; listener errors cannot simply roll back the source. |
| `AFTER_ROLLBACK` | After the transaction rolls back. | Suitable for observation or controlled compensation; consider a fresh transaction for DB writes. |
| `AFTER_COMPLETION` | After the transaction completes, whether commit or rollback. | Must distinguish transaction outcome if business rules require acting only on success. |

Example of independent listeners:

~~~java
@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void beforeCommit(OrderPlaced event) {
    // Callback before commit.
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void afterCommit(OrderPlaced event) {
    // Only after successful commit.
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
void afterRollback(OrderPlaced event) {
    // Only after rollback.
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
void afterCompletion(OrderPlaced event) {
    // After transaction ends, regardless of outcome.
}
~~~

These snippets illustrate methods on a Spring-managed listener bean and require importing `TransactionPhase` and `TransactionalEventListener`. In a real project, avoid creating four listeners with identical side effects; each phase serves a distinct responsibility.

### 4.2. Successful Commit Timeline

~~~mermaid
sequenceDiagram
    participant Client
    participant Service as orders.OrderService
    participant Tx as Transaction Manager
    participant Bus as Event Publisher
    participant Plain as @EventListener
    participant Before as BEFORE_COMMIT
    participant After as AFTER_COMMIT

    Client->>Tx: Begin transaction
    Tx->>Service: place(id)
    Service->>Bus: publishEvent(OrderPlaced)
    Bus->>Plain: Handle synchronously at publish time
    Note over Bus,After: Transactional listeners register by phase
    Tx->>Before: Callback before commit
    Tx->>Tx: COMMIT succeeds
    Tx->>After: Callback after commit
    Tx-->>Client: Call completes
~~~

Key order to remember: **publish → regular listener runs → before commit → commit → after commit**. The diagram simplifies callbacks and Spring proxy invocation boundaries; it does not depict every flush operation or internal transaction manager callback.

### 4.3. Rollback Timeline

~~~mermaid
sequenceDiagram
    participant Client
    participant Service as orders.OrderService
    participant Bus as Event Publisher
    participant Plain as @EventListener
    participant Tx as Transaction Manager
    participant Rollback as AFTER_ROLLBACK
    participant Commit as AFTER_COMMIT

    Client->>Service: place(id)
    Service->>Bus: publishEvent(OrderPlaced)
    Bus->>Plain: Handle immediately
    Client->>Tx: Rollback transaction
    Tx->>Rollback: Callback after rollback
    Note over Commit: AFTER_COMMIT is not invoked
~~~

If a synchronous `@EventListener` writes within the **same source transaction**, its database changes typically roll back with the transaction. However, emails, HTTP calls, broker messages, or writes executed in an independent transaction are **not automatically rolled back** with the source transaction. That is why `AFTER_COMMIT` listeners are usually preferred for downstream actions that should only proceed once the business fact is confirmed.

### 4.4. Ensuring the Transaction Is Actually Applied

`@Transactional` typically operates through Spring proxies. If a method on the same object calls `this.place(id)`, the self-invocation can bypass the proxy, preventing a transaction from starting as expected. Similarly, annotating a method with `@Transactional` while invoking the service outside the Spring context creates no transaction.

Therefore, when a test fails because `AFTER_COMMIT` does not run, verify **whether a transaction is active at the moment `publishEvent` is called** before suspecting a listener bug.

## 5. Publishing an Event After a Transaction Ends

Suppose a component finishes database writes and only then calls the publisher:

~~~java
TransactionTemplate transactions = new TransactionTemplate(txManager);

transactions.executeWithoutResult(status -> {
    // Persist changes to the database.
}); // Upon normal return, this transaction has completed.

events.publishEvent(new OrderPlaced(orderId)); // No new transaction.
~~~

This is **publishing an event after a transaction** in the literal sense: the `publishEvent` call happens after `TransactionTemplate` has completed, assuming no enclosing transaction exists.

- Standard `@EventListener` runs immediately.
- `@TransactionalEventListener(AFTER_COMMIT)` with `fallbackExecution=false` **does not run**, because at **the moment the event is published** there is no active transaction on which to register a callback.
- `fallbackExecution=true` allows the listener to execute directly when no transaction exists.

**Contrast with "publish inside a transaction, handle after commit":** in the latter pattern, the event was published *before* commit and the listener was registered as a callback. The two models are not equivalent, even though the downstream work in both happens after data is saved.

### Why Not Always Publish After Commit in Business Code?

Publishing an event after `TransactionTemplate` returns introduces a gap: the data has already committed, yet the publish call could fail or the process could crash before publishing. This may be acceptable for purely observational events, but unsuitable when the business domain requires reliable recording and reprocessing.

For durable event delivery requirements, consider Spring Modulith's Event Publication Registry configured with persistent storage, or a transactional outbox depending on system architecture. Never assume simply calling `publishEvent` after commit guarantees no event will be lost.

### An Advanced Case: An afterCommit Callback Publishing a Second Event

If an `AFTER_COMMIT` listener for event A calls `publishEvent(B)`, explicitly check B's transaction context and listener policy. Inside a post-commit callback, transaction resources may still remain bound to the thread at certain points; **do not infer solely from the callback name** that everything running there behaves identically to a normal call after `TransactionTemplate` returns. For DB writes or chained events needing clear transactions, consider `REQUIRES_NEW` and integration tests covering the behavior.

## 6. Module Boundary Example: orders → notifications

With root package `com.example.shop`, the example comprises:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── internal
│   │   └── OrderEntity.java
│   └── events
│       ├── OrderPlaced.java
│       └── package-info.java
└── notifications
    ├── OrderNotificationListener.java
    └── package-info.java
~~~

The `OrderPlaced` event type belongs to `orders`'s public API:

~~~java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

~~~java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

The receiving module declares allowed dependencies:

~~~java
// notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.notifications;
~~~

The `notifications` listener:

~~~java
package com.example.shop.notifications;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderNotificationListener {

    @TransactionalEventListener // Default phase: AFTER_COMMIT.
    void on(OrderPlaced event) {
        // Perform downstream work after successful commit.
    }
}
~~~

**The `orders` module publishes** the event because `OrderService` contains the `publishEvent` call. **The `notifications` module handles** the event at the configured phase. Using events does not eliminate Java type dependencies: `notifications` still imports `OrderPlaced`, so that import must belong to a public named interface and satisfy `allowedDependencies`.

Architecture check:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` detects cyclic dependencies and unauthorized access to internal APIs. It does **not** check that a transaction committed, that a listener ran, or that an email was sent. Therefore, separate tests are needed for timeline behavior and runtime effects.

## 7. Testing Before, During, and After a Transaction with @ApplicationModuleTest

To observe the phases accurately, we build a **test-only probe**. The example below assumes the Spring Boot/Spring Modulith application has a `PlatformTransactionManager` available (provided by JPA/JDBC configuration or other transaction infrastructure).

Place the test in the `orders` module's package, without `@Transactional` on the class or methods:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.event.EventListener;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@Import(EventTimelineTests.ProbeConfiguration.class)
class EventTimelineTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired PhaseProbe probe;

    private TransactionTemplate transactions;

    @BeforeEach
    void resetProbe() {
        probe.reset();
        transactions = new TransactionTemplate(transactionManager);
    }

    @Test
    void eventBeforeOrAfterTransactionHasNoCommitCallback() {
        publisher.publishEvent(new OrderPlaced(UUID.randomUUID()));

        // No transaction yet: standard listener runs.
        assertThat(probe.immediate).isEqualTo(1);
        assertThat(probe.afterCommit).isZero();

        transactions.executeWithoutResult(status -> {
            // Publish no event inside this transaction.
        });

        publisher.publishEvent(new OrderPlaced(UUID.randomUUID()));

        // Transaction has already ended: AFTER_COMMIT is still not called.
        assertThat(probe.immediate).isEqualTo(2);
        assertThat(probe.afterCommit).isZero();
        assertThat(probe.afterCompletion).isZero();
    }

    @Test
    void eventInsideCommittedTransactionRunsCommitPhases() {
        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(new OrderPlaced(UUID.randomUUID()));

            assertThat(probe.immediate).isEqualTo(1);
            assertThat(probe.beforeCommit).isZero();
            assertThat(probe.afterCommit).isZero();
        });

        // TransactionTemplate committed upon normal return.
        assertThat(probe.beforeCommit).isEqualTo(1);
        assertThat(probe.afterCommit).isEqualTo(1);
        assertThat(probe.afterRollback).isZero();
        assertThat(probe.afterCompletion).isEqualTo(1);
    }

    @Test
    void eventInsideRolledBackTransactionSkipsCommitPhases() {
        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(new OrderPlaced(UUID.randomUUID()));
            assertThat(probe.immediate).isEqualTo(1);
            status.setRollbackOnly();
        });

        assertThat(probe.beforeCommit).isZero();
        assertThat(probe.afterCommit).isZero();
        assertThat(probe.afterRollback).isEqualTo(1);
        assertThat(probe.afterCompletion).isEqualTo(1);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfiguration {

        @Bean
        PhaseProbe phaseProbe() {
            return new PhaseProbe();
        }
    }

    static class PhaseProbe {
        int immediate;
        int beforeCommit;
        int afterCommit;
        int afterRollback;
        int afterCompletion;

        void reset() {
            immediate = 0;
            beforeCommit = 0;
            afterCommit = 0;
            afterRollback = 0;
            afterCompletion = 0;
        }

        @EventListener
        public void immediately(OrderPlaced event) {
            immediate++;
        }

        @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
        public void before(OrderPlaced event) {
            beforeCommit++;
        }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void afterCommit(OrderPlaced event) {
            afterCommit++;
        }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
        public void afterRollback(OrderPlaced event) {
            afterRollback++;
        }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
        public void afterCompletion(OrderPlaced event) {
            afterCompletion++;
        }
    }
}
~~~

**Test design explanation:**

1. `PhaseProbe` is a bean registered via `@TestConfiguration`, not part of production code.
2. `@EventListener` increments `immediate` during event dispatch. Four independent transactional listeners increment counters per phase.
3. The first test publishes **before and after** a transaction; no transactional phase runs because no transaction was active at publication time.
4. The second test publishes **inside** a transaction that commits successfully; only after `TransactionTemplate.executeWithoutResult` returns does it assert `BEFORE_COMMIT` and `AFTER_COMMIT`.
5. The third test explicitly rolls back; commit callbacks do not run, while `AFTER_ROLLBACK` and `AFTER_COMPLETION` run.

Assertions immediately following `executeWithoutResult` assume probe listeners execute synchronously under the default multicaster configuration. Do not use this simple counter pattern to assert completion timing of `@Async` listeners. If the project runs tests in parallel sharing the same application context, isolate the probe or disable parallel execution for this test suite.

### 7.1. The @Transactional Trap on Test Classes

The following easily produces misleading results:

~~~java
@ApplicationModuleTest
@Transactional
class MisleadingTest {
    // ... test calls publisher.publishEvent(...) and expects AFTER_COMMIT.
}
~~~

Spring Test may open an outer transaction per test and **roll it back at the end of the test**. When that happens:

- `publishEvent` is still invoked; standard `@EventListener` methods can still run.
- `@TransactionalEventListener(AFTER_COMMIT)` does not run because the test transaction rolls back.
- If a `TransactionTemplate` uses the default `REQUIRED` propagation, it will **join the existing test transaction** rather than creating an independent commit as expected.

If the test's goal is to verify commit behavior, use a test without an outer transaction and manage it explicitly with `TransactionTemplate`, or use `TestTransaction.flagForCommit()` and `TestTransaction.end()` when Spring Test manages the test transaction. Do not enable `fallbackExecution=true` just to work around this.

### 7.2. PublishedEvents Verifies Publication, Not That Listeners Ran

In a separate test for the publishing module:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderService service;

    @Test
    void emitsOrderPlaced(PublishedEvents events) {
        UUID id = UUID.randomUUID();
        service.place(id);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
    }
}
~~~

`PublishedEvents` verifies that the business call **published the event with the right payload**. Even if a transaction later rolls back, observing the published event in a test does not imply that an `AFTER_COMMIT` listener was invoked. Separate post-commit or integration tests are needed to assert side effects.

## 8. Updating the Database Inside an After-Commit Listener

A `@TransactionalEventListener(AFTER_COMMIT)` may run while source transaction resources are still bound to the thread, even though the transaction has committed. If the listener modifies entities or saves data expecting another commit, merely calling a repository without starting a new transaction can yield unpredictable results.

A clear solution: extract data-writing responsibility into a bean using `REQUIRES_NEW`:

~~~java
@Service
class NotificationLogWriter {

    private final NotificationLogRepository logs;

    NotificationLogWriter(NotificationLogRepository logs) {
        this.logs = logs;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(UUID orderId) {
        logs.save(new NotificationLog(orderId));
    }
}

@Component
class NotificationLogListener {

    private final NotificationLogWriter writer;

    NotificationLogListener(NotificationLogWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        writer.record(event.orderId());
    }
}
~~~

This snippet illustrates bean separation; `NotificationLogRepository`, `NotificationLog`, and imports are omitted. The `record` method must be invoked **through the Spring proxy**, since internal calls via `this.record(...)` may not apply `@Transactional`.

Before adding `REQUIRES_NEW`, verify there is an appropriate transaction manager and bound concurrent transaction usage, especially under high event volume. Verify actual persistence state with database integration tests.

### 8.1. When Should You Use @ApplicationModuleListener?

If cross-module handling is post-commit work that can run asynchronously, Spring Modulith provides `@ApplicationModuleListener`:

~~~java
@Component
class NotificationListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Handled with Spring Modulith's transactional and async semantics.
    }
}
~~~

This annotation combines the mechanisms for a transactional listener, async execution, and a fresh transaction. Do not simultaneously attach an equivalent listener that performs the same side effect unless two consumers are genuinely intended.

With async listeners, `publishEvent` or `TransactionTemplate` may finish **before** side effects complete. Tests must wait on a **business condition**, such as the notification record appearing in the database, instead of calling `Thread.sleep(200)` and guessing the listener ran.

Example when the project includes Awaitility:

~~~java
transactions.executeWithoutResult(status ->
        publisher.publishEvent(new OrderPlaced(orderId)));

await().atMost(Duration.ofSeconds(10))
       .untilAsserted(() ->
           assertThat(notificationLogs.existsByOrderId(orderId)).isTrue());
~~~

This is an integration-test **assertion snippet**, not a standalone test: the project needs Awaitility, `notificationLogs`, `transactions`, and the corresponding imports. Spring Modulith also provides the `Scenario` utility to verify asynchronous flows. For rollbacks, a finite wait window only provides evidence within that observation window; combine it with publication/callback checks when high confidence is required.

## 9. Transaction Rollback and Event Reliability

Suppose the `orders` module persists an order and publishes an event in the same transaction. Three common cases arise:

| Scenario | Order data | `AFTER_COMMIT` listener | Meaning |
| --- | --- | --- | --- |
| Source transaction commits, listener succeeds | Committed | Invoked, completed | Expected happy path. |
| Source transaction rolls back | Not committed | Not invoked | No downstream side effects created for a failed order. |
| Source transaction commits, after-commit listener fails | Committed | Invoked but errored | Cannot simply roll back the source transaction; requires error policy, retries, and idempotency. |

Key limitation: `@TransactionalEventListener(AFTER_COMMIT)` **binds processing to commit**, but does not guarantee durable delivery in all failure modes, nor does it provide exactly-once delivery on its own.

When the application uses Spring Modulith's **Event Publication Registry** with appropriate persistence and configuration, you can track publications to transactional listeners, completion states, and reprocessing policies. Even so, consumers should still design **idempotency** as needed: for example using an `eventId` or suitable business key to prevent duplicate writes if an event is redelivered.

An event in the Spring application context is not automatically a broker message, does not automatically have an outbox, and does not automatically retry unless those mechanisms are configured.

## 10. CI Quality Gates for Event Publication Timing

Lessons in `SPRING_MODULITH_VERIFICATION_TESTING` should combine static boundary verification with runtime tests:

| Quality gate | Risk prevented | Sample test |
| --- | --- | --- |
| **Module boundary** | Receiving module accesses internal classes or creates cyclic dependencies. | `ApplicationModules.of(ShopApplication.class).verify()` |
| **Event publication** | Business logic omits event or emits wrong payload. | `@ApplicationModuleTest` + `PublishedEvents` |
| **Transaction phases** | Listener runs in wrong phase or runs on rollback. | `TransactionTemplate` + `BEFORE_COMMIT`/`AFTER_COMMIT`/`AFTER_ROLLBACK` probe |
| **Database integration** | Post-commit DB write fails to commit in a new transaction. | Integration test verifying persisted records after callback. |
| **Async/retry** | Flaky tests, missed events, or duplicate side effects. | State-based waits, idempotency tests, and registry tests if used. |

Configure the pipeline to run the project's standard test tasks (for example `./gradlew test` or `./mvnw test` if the project uses the corresponding wrapper) and fail when critical checks fail. If tests require a database, use a test environment with proper transaction semantics and isolate fixtures between CI runs.

**Do not rely on one test type to infer everything:** `ApplicationModules.verify()` does not prove listeners ran; `PublishedEvents` does not prove the transaction committed; a passing commit integration test does not prove rollbacks are handled properly.

## 11. Common Mistakes

1. **"Publishing inside a transaction means the event is only created after commit."** False. `publishEvent` runs immediately; only certain listeners are deferred to transaction phases.
2. **"Publishing after TransactionTemplate returns will run AFTER_COMMIT listeners."** False if no new transaction exists at publication time and `fallbackExecution=false`.
3. **"@EventListener is always safe against rollback."** False for external non-transactional effects; side effects may already have occurred before rollback.
4. **"@TransactionalEventListener runs by default when no transaction exists."** False. By default, events without an active transaction do not trigger the listener.
5. **"BEFORE_COMMIT proves the commit succeeded."** False: the transaction can still fail after the callback.
6. **"A @Transactional test calling TransactionTemplate produces a real commit."** Not necessarily: default propagation can cause `TransactionTemplate` to join the test transaction and then roll back.
7. **"An after-commit listener calling a repository persists durably on its own."** Not guaranteed. Post-commit DB writes usually require a new transaction.
8. **"Seeing the event in a module test proves every module finished processing."** False. Publication, listeners, and final database state or side effects must be tested independently.
9. **"@ApplicationModuleListener finishes before the publishing method returns."** Never assume this, as the listener has asynchronous semantics.

## 12. Scenario Exercise

In a payment system, `PaymentService` publishes `PaymentSucceeded`. The `shipping` module listens for the event to mark the order eligible for shipment.

Consider three versions:

~~~java
// A: publish before opening the transaction that saves the payment.
events.publishEvent(new PaymentSucceeded(paymentId));
paymentWriter.persistSuccess(paymentId);

// B: publish inside a @Transactional method.
@Transactional
public void pay(UUID paymentId) {
    paymentRepository.markSucceeded(paymentId);
    events.publishEvent(new PaymentSucceeded(paymentId));
}

// C: transaction completes first, then publish.
transactions.executeWithoutResult(status ->
    paymentRepository.markSucceeded(paymentId));
events.publishEvent(new PaymentSucceeded(paymentId));
~~~

Assume A and C are called with no enclosing transaction; `paymentWriter.persistSuccess` opens its own transaction. The `shipping` listener uses default `@TransactionalEventListener`.

**Questions:**

1. In A, does the `shipping` listener run? What happens if `persistSuccess` fails?
2. In B, if the transaction commits successfully, when does the listener run? What if it rolls back?
3. In C, does the listener automatically run because the transaction *already* committed?
4. If C enables `fallbackExecution=true`, under what semantics does the listener run?
5. Which test confirms `payment` publishes the right event? Which test confirms `shipping` only updates data after commit?

**Suggested Answers:**

1. No, because when A publishes the event there is no transaction and fallback is off by default; a later persistence failure does not change the fact that the event was already published.
2. In B, publication happens inside the transaction; the `AFTER_COMMIT` listener runs only after a successful commit. On rollback, that listener does not run.
3. No. In C, the transaction already completed before publication, so the listener has no transaction on which to register a callback.
4. When no transaction exists, fallback allows the listener to run immediately; it does not retroactively attach to an already-finished commit.
5. Use `@ApplicationModuleTest` with `PublishedEvents` in `payment`; use module/integration tests controlling transactions and verifying final data in `shipping`, including a rollback test.

## 13. Implementation and Verification Checklist

- [ ] Identify the exact **`publishEvent` call site** and **whether a transaction is active at that point**.
- [ ] Distinguish "publishing an event" from "invoking a listener at a transaction phase."
- [ ] Choose `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` based on business requirements.
- [ ] Keep `fallbackExecution=false` when only transactional events are valid; if enabling fallback, document a clear reason.
- [ ] Separately test events published outside a transaction, inside a committed transaction, and inside a rolled-back transaction.
- [ ] Do not let `@Transactional` on a test accidentally prevent the commit under test.
- [ ] If a listener writes to the database after commit, use an appropriate new transaction and test durable persistence.
- [ ] For async listeners, wait on business conditions instead of fixed sleeps.
- [ ] The event payload belongs to an exposed module API; receiving modules do not import internal implementations.
- [ ] Include `ApplicationModules.verify()`, `PublishedEvents`, and integration tests in CI.
- [ ] If using the registry/retries, test downstream failures, reprocessing, and idempotency.

**Conclusion:** The question "Is an event published before, during, or after a transaction?" must be answered by **when `publishEvent` is called**, and only then by examining **the listener phase, commit/rollback outcome, and actual side effects**. Distinguishing these steps clearly yields accurate Spring Modulith tests, prevents invalid dependencies, and catches regressions in CI.
