# Verifying Events Published After Commit

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, we must verify not only that an event has the right type and payload, but also **when the event is published** relative to a transaction. This is a critical contract when application modules communicate via events: a receiving module should not act on data that the publishing module's transaction ultimately rolled back.

After this lesson, you can:

- Distinguish **publishing inside a transaction**, **handling an event after commit**, and **publishing a new event after commit**.
- Explain how `@TransactionalEventListener(phase = AFTER_COMMIT)` works and why it does not itself alter when `ApplicationEventPublisher.publishEvent(…)` is called in a service.
- Write an `@ApplicationModuleTest` combining `TransactionTemplate` and `PublishedEvents` to verify that a follow-up event is **absent before commit, present after commit, and absent after rollback**.
- Use `Scenario` when a post-commit listener runs asynchronously.
- Recognize issues involving default test rollbacks, `REQUIRES_NEW`, database commits, timeouts, and durable event delivery.
- Integrate event tests with `ApplicationModules.verify()` and CI quality gates.

## 1. Clarifying the Requirement "Event Published After Commit"

Suppose the `orders` module confirms an order and wants the `billing` module to act after the order's data is committed. There are three distinct statements:

| Statement | What actually happens | Does it guarantee the event is published only after commit? |
| --- | --- | --- |
| Service calls `publishEvent(new OrderConfirmed(…))` inside a `@Transactional` method | Spring receives the event while the transaction is still active | **No** |
| A listener marked `@TransactionalEventListener(phase = AFTER_COMMIT)` receives `OrderConfirmed` | The listener is invoked only when the source transaction commits successfully | **The initial event may still have been published before commit** |
| The `AFTER_COMMIT` listener publishes `OrderCommitObserved` | The **second** event has `publishEvent` called after the source transaction commits | **Yes, for the second event**, within the verified callback mechanism and configuration |

Therefore, the test's question must be explicit: do we want to verify **that the listener acts only after commit**, or **that a public event is published only after commit**?

This lesson uses two distinct events to avoid ambiguity:

- `OrderConfirmed`: the initial event published **inside** the order confirmation transaction.
- `OrderCommitObserved`: the follow-up event published by the `AFTER_COMMIT` listener, appearing only after the source transaction commits.

The business rule is: **If the order confirmation transaction rolls back, there must be no `OrderCommitObserved`; if it commits successfully, there is exactly one follow-up event for the corresponding `orderId`.**

> `PublishedEvents` captures events published during the test; it does not itself prove the database committed. A "post-commit" conclusion must also rely on a well-defined transaction boundary or durable outcome.

## 2. Timeline of Transactions and Events

```mermaid
sequenceDiagram
    participant Test as JUnit Test
    participant Tx as Transaction
    participant Service as OrderWorkflow
    participant Pub as Event Publisher
    participant Listener as AFTER_COMMIT Listener
    participant Events as PublishedEvents

    Test->>Tx: begin transaction
    Tx->>Service: confirm(orderId)
    Service->>Pub: publishEvent(OrderConfirmed)
    Pub-->>Events: captures OrderConfirmed
    Note over Test,Events: Can assert initial event appeared
    Note over Listener: Has not run while transaction is uncommitted
    Test->>Tx: commit
    Tx-->>Listener: invokes post-commit listener
    Listener->>Pub: publishEvent(OrderCommitObserved)
    Pub-->>Events: captures OrderCommitObserved
    Test->>Events: assert result event
```

On the rollback path:

```text
BEGIN
  └─ publish OrderConfirmed (initial event may already be captured)
      └─ ROLLBACK
          └─ AFTER_COMMIT listener is not triggered
              └─ OrderCommitObserved is not published
```

Note two limitations:

1. `publishEvent(…)` typically dispatches events through `ApplicationEventMulticaster`. With synchronous listeners, ordinary listeners may run immediately; `AFTER_COMMIT` transactional listeners are deferred to the appropriate phase.
2. Waiting for `OrderConfirmed` does **not** verify commit. When a test needs to verify the commit boundary, observe the post-commit listener or data saved from another transaction.

## 3. Preparing the Test Project

The examples below use Java 17+, Spring Boot, JUnit Jupiter, AssertJ, the Spring Modulith test starter, and a Spring-managed transaction manager.

Illustrative Maven dependencies:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
```

The example uses the transaction manager auto-configured by Spring Boot for the H2 datasource. Because the example focuses on **verifying event timing**, the service does not write SQL yet; in a real application, add a repository and verify state after commit. The Spring Modulith version should be managed consistently with Spring Boot via a compatible project BOM.

Layout note: place the demo classes in package `com.example.shop.orders`, belonging to the `orders` application module; place tests in the same package. Assume the application has an `@SpringBootApplication` class at root package `com.example.shop` so Spring Boot resolves configuration. If the listener lives in a separate `billing` module, the test must bootstrap the relevant modules or use a full-application integration test; `@ApplicationModuleTest`'s default `STANDALONE` mode will not automatically start every module.

## 4. Two Events Representing Two Different Milestones

File `OrderConfirmed.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(UUID orderId) {
}
```

File `OrderCommitObserved.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderCommitObserved(UUID orderId) {
}
```

Both `record` types carry only the correlation key `orderId`, which suffices for event timing tests. In production, events should carry the necessary business payload; avoid putting JPA entities or implementation details into public contracts.

### 4.1. Service Publishing the Initial Event Inside a Transaction

File `OrderWorkflow.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWorkflow {

    private final ApplicationEventPublisher publisher;

    public OrderWorkflow(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Objects.requireNonNull(orderId, "orderId");

        // In a real application: update order data here.
        publisher.publishEvent(new OrderConfirmed(orderId));
    }
}
```

If `confirm(…)` is called when **no transaction is active**, `@Transactional` starts one. If called inside an already active transaction, default `REQUIRED` propagation makes the method **join the existing transaction**; it does not commit on method return if the outer transaction has not finished.

This detail is crucial when a test wants to observe events **before** and **after** commit: an outer transaction is needed whose completion time can be actively controlled.

### 4.2. Listener Publishing the Follow-Up Event Only After Commit

File `OrderAfterCommitListener.java`:

```java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderAfterCommitListener {

    private final ApplicationEventPublisher publisher;

    public OrderAfterCommitListener(
            ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        publisher.publishEvent(
                new OrderCommitObserved(event.orderId()));
    }
}
```

`@TransactionalEventListener` binds listener invocation to a phase of the transaction containing the initial event. With `AFTER_COMMIT`, the listener runs only when that transaction **commits successfully**. On rollback, the `AFTER_COMMIT` callback is not invoked.

When the initial event is published **outside a transaction**, `@TransactionalEventListener` by default **does not fire** (`fallbackExecution = false`). Running within a real transaction in the test is a prerequisite, not merely an optimization.

In this example, the listener runs **synchronously** after commit and only publishes a new event; it writes no data. If the listener actually needs to write to the database, see the `REQUIRES_NEW` section below on opening a new transaction for the write operation.

## 5. Test Proving No Follow-Up Event Exists Before Commit

The strongest test keeps the transaction open, asserts the follow-up event has not appeared yet, then commits and asserts the follow-up event appears. We use `TransactionTemplate` to explicitly control commit timing without relying on default test transaction rollbacks.

Create `src/test/java/com/example/shop/orders/AfterCommitEventTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
class AfterCommitEventTests {

    @Autowired
    OrderWorkflow workflow;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Test
    @Transactional(propagation = Propagation.NOT_SUPPORTED)
    void publishesFollowUpEventOnlyAfterCommit(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        var template = new TransactionTemplate(transactionManager);
        template.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRED);

        // Inside the transaction: only the initial event is visible.
        template.executeWithoutResult(status -> {
            workflow.confirm(orderId);

            assertThat(events.ofType(OrderConfirmed.class)
                    .matching(event ->
                            orderId.equals(event.orderId())))
                    .hasSize(1);

            assertThat(events.ofType(OrderCommitObserved.class)
                    .matching(event ->
                            orderId.equals(event.orderId())))
                    .isEmpty();
        });

        // TransactionTemplate has committed before returning.
        assertThat(events.ofType(OrderCommitObserved.class)
                .matching(event -> orderId.equals(event.orderId())))
                .hasSize(1);
    }
}
```

The test illustrates three targeted assertions:

1. **Inside the transaction**, `OrderConfirmed` appears: this proves `publishEvent` was called, **not** that commit happened.
2. **Inside the transaction**, `OrderCommitObserved` is still empty: the `AFTER_COMMIT` listener has not run yet.
3. **After `TransactionTemplate` completes successfully**, the follow-up event has exactly one instance with the expected `orderId`: the post-commit callback published the new event.

The `@Transactional(propagation = NOT_SUPPORTED)` annotation on the test prevents the test from accidentally being wrapped in an outer transaction that rolls back at the end. If an outer test transaction existed, `TransactionTemplate` with `REQUIRED` propagation would simply join it, meaning "after the template" would still be **before commit**. Using explicit boundaries keeps the proof valid.

**Scope of conclusion:** the test proves the order of publishing `OrderCommitObserved` **after the template-controlled transaction commits**. In a distributed system, this does not mean the event was durably delivered to another consumer.

## 6. Rollback Test: No Post-Commit Event May Be Published

Add the following method to `AfterCommitEventTests`:

```java
@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void neverPublishesFollowUpAfterRollback(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    var template = new TransactionTemplate(transactionManager);

    template.executeWithoutResult(status -> {
        workflow.confirm(orderId);

        // Intentionally roll back instead of committing.
        status.setRollbackOnly();
    });

    // Initial event was published before the transaction rolled back.
    assertThat(events.ofType(OrderConfirmed.class)
            .matching(event -> orderId.equals(event.orderId())))
            .hasSize(1);

    // AFTER_COMMIT listener is not invoked.
    assertThat(events.ofType(OrderCommitObserved.class)
            .matching(event -> orderId.equals(event.orderId())))
            .isEmpty();
}
```

This test verifies the **negative case**, which is critical because a happy-path commit test alone cannot catch a listener accidentally changed from `AFTER_COMMIT` to a plain `@EventListener`. With such a change, the follow-up event could be published before commit, failing the test in section 5; the rollback test also catches events published even when data was never persisted.

| Scenario | `OrderConfirmed` (initial) | `OrderCommitObserved` (post-commit) |
| --- | --- | --- |
| Transaction open, uncommitted | May exist | Absent |
| Commit succeeded, listener executed | Present | Present |
| Rollback | May still exist | Absent |
| Event published outside transaction, `fallbackExecution = false` | May exist | Absent |

This rollback test performs no SQL writes. When a real application persists orders, add an assertion that database changes were also rolled back for comprehensive verification.

## 7. When Should You Use Scenario to Wait for Post-Commit Events?

The example above uses a synchronous listener, so once `TransactionTemplate` returns, the `AFTER_COMMIT` callback has already executed. In real Spring Modulith architectures, however, receiving modules often use `@ApplicationModuleListener`, combining post-commit and asynchronous execution.

With an asynchronous listener, `TransactionTemplate` finishing its commit **does not mean** the follow-up event has been published yet. An immediate assertion can become a race condition. In that situation, use `Scenario` to trigger the operation and wait for the follow-up event.

### 7.1. Asynchronous Post-Commit Listener

Example listener inside a module bootstrapped by the test:

```java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class ReceiptModuleListener {

    private final ApplicationEventPublisher publisher;

    public ReceiptModuleListener(
            ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        // Example: work executed after commit,
        // per @ApplicationModuleListener semantics.
        publisher.publishEvent(new ReceiptPrepared(event.orderId()));
    }
}
```

And the follow-up event:

```java
package com.example.shop.orders;

import java.util.UUID;

public record ReceiptPrepared(UUID orderId) {
}
```

Spring Modulith's `@ApplicationModuleListener` combines transactional listener semantics with asynchronous processing. Depending on version and configuration, the listener runs in its own transaction; check your application's actual dependencies and executor setup. This example only publishes a follow-up event. If the listener also writes to a repository, publishing `ReceiptPrepared` **inside the listener's own transaction** does not necessarily prove that transaction committed; verify durable data separately.

### 7.2. Test Waiting for the Post-Commit Follow-Up Event

The following example runs in an `@ApplicationModuleTest` with the `ReceiptModuleListener` bean in the application context:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ReceiptAfterCommitScenarioTests {

    @Autowired
    OrderWorkflow workflow;

    @Test
    void waitsForReceiptAfterOriginTransactionCommits(
            Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() -> workflow.confirm(orderId))
                .andWaitForEventOfType(ReceiptPrepared.class)
                .matching(event -> orderId.equals(event.orderId()))
                .toArriveAndVerify(event ->
                        assertThat(event.orderId()).isEqualTo(orderId));
    }
}
```

`Scenario` sets up event observation and runs the stimulus in the proper test sequence. The wait condition completes only when a `ReceiptPrepared` **with the same `orderId`** is observed, or fails when the wait limit expires. This is far better than adding `Thread.sleep(…)` and hoping the listener finished.

**Two important notes:**

- If the listener resides in another module, ensure that module is bootstrapped in the integration test. Do not wait for a listener that does not exist in the test context.
- `Scenario` may execute the stimulus in its own committed transaction, so data written by the stimulus will not necessarily roll back with an outer test transaction. For tests that write to a DB, prepare cleanup and verify transaction boundaries for your Spring Modulith version.

## 8. Waiting for Events or Waiting for Committed Data?

Suppose a listener does two things: inserts an invoice into the database and publishes `InvoiceCreated`. If the listener publishes the event **before the invoice-writing transaction commits**, a test waiting for `InvoiceCreated` can finish while another transaction still cannot read the invoice record.

Therefore, state clearly what you intend to assert:

| Contract | What to wait for / verify |
| --- | --- |
| After order commit, listener receives signal | Wait for follow-up event from listener |
| After order commit, listener started processing | Wait for start signal if genuinely needed; do not infer completion |
| After order commit, invoice is durably written | Wait for repository/database condition showing invoice exists |
| Public event is published only after the invoice itself committed | Emit the event at a milestone after the invoice transaction commits and verify that milestone |
| Message was sent to Kafka/RabbitMQ | Integration test for outbox/relay/broker |

When you need to verify **data produced by a listener**, use `Scenario`'s state-waiting methods (matching your version's API) or an await condition with a finite timeout, then reload the repository using an appropriate transaction. An assertion on `PublishedEvents` **does not itself confirm the database committed**.

### 8.1. Writing to the Database in an AFTER_COMMIT Callback

When `AFTER_COMMIT` executes, the source transaction has committed, yet transaction resources may still be bound to the thread during the callback phase. Calling a repository write directly inside the callback **does not automatically create a new transaction with its own commit**.

If a listener must persist post-processing data, delegate the write operation to another Spring bean method annotated with `@Transactional(propagation = REQUIRES_NEW)` invoked through a Spring proxy:

```java
@Service
class ReceiptWriter {

    private final ReceiptRepository receipts;

    ReceiptWriter(ReceiptRepository receipts) {
        this.receipts = receipts;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void persistReceipt(UUID orderId) {
        receipts.save(new ReceiptEntity(orderId));
    }
}
```

This illustrative snippet assumes `ReceiptRepository` and `ReceiptEntity` are real project components; add imports for `Service`, `Transactional`, `Propagation`, and `UUID`. `REQUIRES_NEW` ensures the write operation gets its own transaction when properly invoked through a Spring-managed bean. Never place the annotation on a self-invoked method and expect it to start a new transaction.

In a real system, `@ApplicationModuleListener` can be used instead when it fits the module processing model. What matters is distinguishing the **source** transaction from the **downstream write** transaction.

## 9. When the Source Event Itself Must Only Be Published After Commit

In many designs, `OrderConfirmed` is published **inside** the transaction and an `AFTER_COMMIT` listener consumes it. This is a valid model, as the source event itself represents the domain change being performed.

However, if the contract states **that `OrderPubliclyAvailable` itself may only be published after commit** (not just its listener running after commit), you can register a transaction synchronization callback:

```java
@Transactional
public void confirmAndPublishAfterCommit(UUID orderId) {
    // Write order changes inside the transaction here.

    TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    publisher.publishEvent(
                            new OrderPubliclyAvailable(orderId));
                }
            });
}
```

This example assumes the service has `publisher` and defines `OrderPubliclyAvailable`. Relevant imports: `org.springframework.transaction.annotation.Transactional`, `org.springframework.transaction.support.TransactionSynchronization`, `org.springframework.transaction.support.TransactionSynchronizationManager`, and `java.util.UUID`.

An actual active transaction is required when registering synchronization; in production code, prefer clear organization or an internal domain event + `@TransactionalEventListener(AFTER_COMMIT)` to keep services less coupled to infrastructure. Both approaches need tests checking **no public event before commit, present after commit, absent on rollback**.

**Durability warning:** an `afterCommit` callback runs in-process. If the process crashes immediately after DB commit and before the callback publishes the event, a message can be lost. When reliable event delivery across external systems is needed, consider a **transactional outbox**, **Event Publication Registry**, and retries per system architecture. Testing callback order in one test does not replace crash-recovery testing.

## 10. Common Pitfalls

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `OrderCommitObserved` appears before commit | Listener uses plain `@EventListener` instead of `@TransactionalEventListener(AFTER_COMMIT)` | Check annotation and add pre-commit assertion |
| `OrderConfirmed` appeared yet listener did not run | Initial event published outside a transaction or transaction rolled back | Check real transaction and `fallbackExecution` |
| `AFTER_COMMIT` test times out | Test has an auto-rollback transaction without committing | Use `TransactionTemplate` or `Scenario` with explicit commit boundary |
| Test passes locally but fails in CI | Async listener had not finished at assertion time | Use `Scenario` to wait for event/state with finite timeout |
| Post-commit event is right but downstream DB lacks data | Listener is in its own transaction or not yet committed | Wait for repository state and inspect downstream transaction |
| `AFTER_COMMIT` listener writes DB but data is not persisted | Reused source transaction resources after commit | Use a writer bean with proper `REQUIRES_NEW` |
| Initial event still visible on rollback | `publishEvent` was invoked before rollback | Do not use initial event to infer commit; verify post-commit event |
| Test picks up event from another request | Filtered only by type, not by ID | Use `matching(…)` with correlation key |
| Post-commit event captured yet external consumer did not receive it | Missing outbox/retry, or process/transport failure | Test durable delivery mechanisms and publication status |

## 11. CI Quality Gates and Architectural Boundaries

Post-commit tests fit into the broader goal of **Spring Modulith Verification & Testing**: verifying correct module dependencies and correct runtime business behavior.

| Goal | Verification tool |
| --- | --- |
| Module does not improperly depend on internal packages of another module | `ApplicationModules.verify()` |
| Service publishes the right initial event type and payload | `@ApplicationModuleTest` + `PublishedEvents` |
| Listener publishes follow-up event only after commit | `TransactionTemplate` + pre/post-commit assertions |
| Rollback produces no post-commit outcome | Explicit rollback test |
| Post-commit listener runs asynchronously | `Scenario` and wait conditions on event or state |
| Durable data persisted | Repository/integration tests across appropriate transaction |

Example architectural verification test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void checksModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the project's root Spring Boot configuration class and must be replaced with the actual class. This check protects module boundaries, yet **does not** prove events are published after commit; both test types must coexist when the contract requires it.

In CI, include architectural tests, commit tests, rollback tests, and `Scenario` tests in the JUnit test step (e.g., `mvn test` or `./gradlew test`). Configure finite timeouts, independent fixtures, and cleanup for tests that commit real data. Accidentally changing a listener from `AFTER_COMMIT` to immediate execution will fail the pre-commit/rollback tests, preventing regressions before merge.

## 12. Hands-on Exercise

Use `OrderWorkflow`, `OrderAfterCommitListener`, and `AfterCommitEventTests`:

1. **Successful commit:** prove `OrderConfirmed` exists inside the transaction while `OrderCommitObserved` appears only after `TransactionTemplate` commits.
2. **Rollback:** use `status.setRollbackOnly()`; verify there is no `OrderCommitObserved` for the `orderId` under test.
3. **Intentionally introduce a bug:** replace `@TransactionalEventListener(AFTER_COMMIT)` with `@EventListener`. Observe the pre-commit/rollback tests fail; revert the annotation.
4. **No transaction:** write a test publishing `OrderConfirmed` via `ApplicationEventPublisher` **outside a transaction**, without calling `OrderWorkflow.confirm(…)`. Explain why the default transactional listener is not triggered.
5. **Asynchronous:** try `@ApplicationModuleListener` and `Scenario`, ensuring `ReceiptPrepared` matching `orderId` is triggered.
6. **Durable data:** add a repository and a test asserting that the record is visible only after commit from a new transaction; verify rollback genuinely saves no changes.
7. **Reliability:** explain what happens if the process crashes between commit and the event-publishing callback, then propose an outbox or registry if the domain requires reliable event delivery.

**Completion criteria:** tests detect follow-up events appearing before commit, missing after commit, or appearing after rollback; distinguish presence of the initial event from data commit and downstream listener outcomes.

## 13. Knowledge Check

**Question 1.** A `@Transactional` service calls `publishEvent(new OrderConfirmed(id))`. Can you conclude `OrderConfirmed` is published only after commit?

**Answer:** No. `publishEvent` is called while the transaction is active. A `@TransactionalEventListener(AFTER_COMMIT)` listener can wait for commit before processing, but it does not change when the initial event is published.

**Question 2.** Why might a default-rollback `@Transactional` test fail to trigger an `AFTER_COMMIT` listener?

**Answer:** Because the test transaction ends with a rollback, so there is no successful commit event to invoke the `AFTER_COMMIT` callback.

**Question 3.** `PublishedEvents` observes the initial event even though the transaction rolled back. Is the framework broken?

**Answer:** No. The initial event was published before the rollback, so the capturer can see it. To verify post-commit outcomes, observe an `AFTER_COMMIT` listener or persisted data.

**Question 4.** When an `AFTER_COMMIT` listener uses `@Async`, should you assert the follow-up event immediately after the transaction commits?

**Answer:** Do not rely on that timing. Committing only triggers or schedules the listener; use `Scenario` or a finite conditional wait to await the result.

**Question 5.** Does an event published inside an `afterCommit` callback guarantee delivery over a broker if the process crashes?

**Answer:** No. An in-process callback can be lost if the application crashes at the wrong moment. Durable mechanisms such as an outbox/registry and retry strategies are required when the contract demands it.

## Conclusion

To **verify events published after commit**, first distinguish the initial event published inside the transaction from a follow-up event emitted only from a post-commit callback. An `@ApplicationModuleTest` using `TransactionTemplate` and `PublishedEvents` can prove **no follow-up event before commit, exactly one after commit, and none after rollback**. When listeners run asynchronously, use `Scenario` to wait for the appropriate event or state; when durable data must be verified, query the repository across the proper transaction boundary. Combining these tests with `ApplicationModules.verify()` lets CI quality gates catch both architectural violations and interaction regressions across Spring Modulith modules.

## References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith API — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Javadoc — TransactionalEventListener](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html)
- [Spring Framework Javadoc — TransactionTemplate](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionTemplate.html)
