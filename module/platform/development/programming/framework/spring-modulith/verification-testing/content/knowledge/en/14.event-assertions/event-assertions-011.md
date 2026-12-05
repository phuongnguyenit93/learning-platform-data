# Distinguishing Published Events from Completed Listeners

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, a test can prove that a service published an event while still missing bugs in the receiving module. This happens especially often with asynchronous listeners, post-commit listeners, database operations, retries, and external messaging systems.

By the end of this lesson, you can:

- Explain the differences between **event published**, **listener triggered**, **listener logic finished**, **side effect committed**, and **external consumer received the message**.
- Use `PublishedEvents` in `@ApplicationModuleTest` to verify the **publisher's** responsibility without confusing it with **listener** completion.
- Use `Scenario` to trigger business logic and wait for the **result event** produced by an asynchronous listener; filter to the exact transaction using a correlation key.
- Inspect repository/database state when the contract requires **durable** outcomes rather than merely observing an event.
- Design tests for listener failures, slow processing, retries, rollbacks, and duplicate publishing.
- Combine behavior tests with `ApplicationModules.verify()` as CI quality gates.

## 1. Five Milestones of an Event-Processing Flow

For example, the `orders` module publishes `OrderSubmitted`. The `receipts` module listens and prepares a receipt, then publishes `ReceiptPrepared`.

Milestones to distinguish:

| Milestone | Exact statement | What is **not** yet proved |
| --- | --- | --- |
| **1. Publish** | Code called `ApplicationEventPublisher.publishEvent(OrderSubmitted)` and the event was captured | Listener was invoked or succeeded |
| **2. Dispatch / scheduling** | Event was passed to the listener, or the callback was scheduled per configuration | Listener's work has finished |
| **3. Listener logic completed** | Listener executed to the normal completion point of its defined task | All database writes committed, or external systems received anything |
| **4. Durable side effect** | Transaction writing the receipt/invoice committed and data is observable accordingly | Message was delivered by a broker to all consumers |
| **5. External delivery / consumption** | An external system actually received, acknowledged, or processed the message | No future retries/duplicates, unless the protocol provides such guarantees |

Key takeaway: **an earlier milestone does not automatically prove a later one**. An event test observing milestone 1 should not be named as if it verified milestone 4.

### 1.1. What Does PublishedEvents Observe?

`PublishedEvents` in `org.springframework.modulith.test` lets tests query Spring application events published within the execution scope. For example:

```java
var sourceEvents = events.ofType(OrderSubmitted.class)
        .matching(e -> expectedOrderId.equals(e.orderId()));

assertThat(sourceEvents).hasSize(1);
```

This assertion only tells you that **exactly one `OrderSubmitted` was observed for the order under test**. It does **not** assert:

- Whether `ReceiptListener` is present in the application context.
- Whether the listener exited due to an exception, timeout, or executor rejection.
- Whether the receipt was written to the repository.
- Whether the receipt-writing transaction committed.
- Whether a Kafka/RabbitMQ message or email reached the recipient.

If the listener is synchronous and Spring uses the default synchronous multicaster, `publishEvent(…)` may return only after synchronous callbacks have run. However, that is a property of **a specific configuration**, not a general guarantee for `@Async`, `@ApplicationModuleListener`, or `@TransactionalEventListener` listeners.

## 2. Timeline: Published First, Listener Finishes Later

```mermaid
sequenceDiagram
    participant Test as Module Test
    participant Orders as OrderService
    participant EventBus as Spring Event Publisher
    participant Receipt as Async ReceiptListener
    participant Store as ReceiptStore
    participant Observer as PublishedEvents / Scenario

    Test->>Orders: submit(orderId)
    Orders->>EventBus: publishEvent(OrderSubmitted)
    EventBus-->>Observer: captures source event
    EventBus-->>Receipt: schedules callback
    Orders-->>Test: submit() returns
    Note over Test,Receipt: At this point listener may still be processing
    Receipt->>Store: prepares result
    Receipt->>EventBus: publishEvent(ReceiptPrepared)
    EventBus-->>Observer: captures result event
    Test->>Observer: waits for ReceiptPrepared of orderId
    Observer-->>Test: wait condition satisfied
```

When publisher and listener run on different threads, the observation order between "`submit()` returns" and "listener finishes writing data" is not guaranteed. Therefore, writing the following easily creates a **flaky test**:

```java
workflow.submit(orderId);

// Wrong target if the listener processes asynchronously:
assertThat(events.ofType(ReceiptPrepared.class)).hasSize(1);
```

The test might pass on a developer machine yet fail on CI because the listener runs slower. Do not fix this by switching to `Thread.sleep(500)`: sleeping for a duration does not ensure the right event arrived, and slows tests down even when the outcome is already ready.

**The right approach:** identify an *observable completion condition* for the listener and wait with a finite timeout. That condition can be a result event or committed database state.

## 3. Choosing Evidence Based on the Contract to Protect

Before writing a test, pick the business question:

| Question | Primary evidence | Tool |
| --- | --- | --- |
| Did the service publish `OrderSubmitted` exactly once? | Source event with right `orderId` | `PublishedEvents.ofType(…).matching(…).hasSize(1)` |
| Did the listener process up to "receipt prepared"? | Result event `ReceiptPrepared` with the same `orderId` | `Scenario` waiting for event then verifying |
| Did the listener successfully save the receipt to DB? | Repository reads data after commit | Integration test + wait condition |
| Did the post-commit listener run when the source transaction rolled back? | No post-commit outcome and no record | Explicit commit/rollback test |
| Did a consumer receive and process the message outside the JVM? | ACK, message state, or side effect in real consumer | Integration/contract test with transport |

### 3.1. When Is a Result Event Enough as a Completion Signal?

If the listener executes:

```java
receiptStore.put(...);
publisher.publishEvent(new ReceiptPrepared(...));
```

then `ReceiptPrepared` can prove code passed the `put` step under **the synchronous configuration of the demo store**. However, if `receiptStore` is a JPA repository and the listener's transaction is still open, the event may be published **before the data-writing transaction commits**.

Thus, define event names clearly:

- `ReceiptPreparationStarted`: listener started.
- `ReceiptPrepared`: preparation succeeded at the defined business level.
- `ReceiptPersisted`: should carry durable-data semantics only if published at the boundary with a test proving the corresponding commit.

An event's name does not by itself create technical guarantees; **publish timing and side-effect testing** clarify its meaning.

## 4. Spring Modulith Example: Asynchronous Listener Emitting a Result Event

Let's build a small example with Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, and AssertJ. In it:

- The `orders` module owns the public event `OrderSubmitted`.
- The `receipts` module contains `ReceiptListener`, `ReceiptStore`, and the `ReceiptPrepared` event.
- The listener runs via `@Async @EventListener`, so tests must not assume it finishes before `publishEvent` returns.
- `ReceiptStore` uses in-memory storage to illustrate observing outcomes; the database case is presented separately.

Package structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   └── OrderSubmitted.java
└── receipts
    ├── Receipt.java
    ├── ReceiptStore.java
    ├── ReceiptPrepared.java
    ├── ReceiptListener.java
    ├── ReceiptAsyncConfiguration.java
    └── [test] ReceiptListenerCompletionTests.java
```

Tests are placed in `com.example.shop.receipts` so `@ApplicationModuleTest` bootstraps the consumer module. It can directly publish `orders`'s public event without depending on internal services or repositories of the `orders` module.

### 4.1. Source Event and Result Event

File `src/main/java/com/example/shop/orders/OrderSubmitted.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderSubmitted(
        UUID orderId,
        UUID customerId) {
}
```

File `src/main/java/com/example/shop/receipts/ReceiptPrepared.java`:

```java
package com.example.shop.receipts;

import java.util.UUID;

public record ReceiptPrepared(
        UUID orderId,
        String templateCode) {
}
```

Both events carry `orderId` as the **correlation key**. Tests need to know the result event belongs to the exact order they just triggered, not accepting an event of the same type from another transaction.

### 4.2. Data Produced by the Listener

File `src/main/java/com/example/shop/receipts/Receipt.java`:

```java
package com.example.shop.receipts;

import java.util.UUID;

public record Receipt(
        UUID orderId,
        UUID customerId,
        String templateCode) {
}
```

File `src/main/java/com/example/shop/receipts/ReceiptStore.java`:

```java
package com.example.shop.receipts;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class ReceiptStore {

    private final ConcurrentMap<UUID, Receipt> receipts =
            new ConcurrentHashMap<>();

    public boolean putIfAbsent(Receipt receipt) {
        return receipts.putIfAbsent(
                receipt.orderId(), receipt) == null;
    }

    public Optional<Receipt> findByOrderId(UUID orderId) {
        return Optional.ofNullable(receipts.get(orderId));
    }

    public void remove(UUID orderId) {
        receipts.remove(orderId);
    }
}
```

`ConcurrentHashMap` permits operations from worker threads without relying on a non-thread-safe `HashMap`. `putIfAbsent` helps the example avoid duplicate results within one JVM. This is **not** a durable idempotency solution for multi-instance systems.

### 4.3. Asynchronous Listener

File `src/main/java/com/example/shop/receipts/ReceiptListener.java`:

```java
package com.example.shop.receipts;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class ReceiptListener {

    private final ReceiptStore store;
    private final ApplicationEventPublisher publisher;

    public ReceiptListener(
            ReceiptStore store,
            ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @Async
    @EventListener
    public void on(OrderSubmitted event) {
        var receipt = new Receipt(
                event.orderId(),
                event.customerId(),
                "ORDER_RECEIVED");

        if (store.putIfAbsent(receipt)) {
            // Result event is published only after store accepts the receipt.
            publisher.publishEvent(
                    new ReceiptPrepared(
                            event.orderId(),
                            receipt.templateCode()));
        }
    }
}
```

File `src/main/java/com/example/shop/receipts/ReceiptAsyncConfiguration.java`:

```java
package com.example.shop.receipts;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class ReceiptAsyncConfiguration {
}
```

`@EnableAsync` lets Spring apply `@Async`. The listener must be a Spring bean and invocations must pass through Spring's proxy/dispatch mechanism; instantiating the listener with `new` does not reproduce application-context dispatch. In production, configure an appropriate executor, queue bounds, and error-handling policy.

**An important detail:** In this example, `ReceiptPrepared` proves the listener wrote data into the **in-memory store**, not that a database transaction committed. It is a small, clearly tested contract; do not interpret it more broadly.

## 5. Test: Verify the Source Event and Wait for Listener Completion

Add the Maven dependency in test scope (Spring Modulith version should be managed via a BOM compatible with Spring Boot):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

File `src/test/java/com/example/shop/receipts/ReceiptListenerCompletionTests.java`:

```java
package com.example.shop.receipts;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ReceiptListenerCompletionTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    ReceiptStore receiptStore;

    @Test
    void sourcePublishedAndAsyncListenerResultObserved(
            PublishedEvents publishedEvents,
            Scenario scenario) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        try {
            // Stimulus + wait condition organized in the same Scenario.
            scenario.stimulate(() -> publisher.publishEvent(
                            new OrderSubmitted(orderId, customerId)))
                    .andWaitForEventOfType(ReceiptPrepared.class)
                    .matching(e -> orderId.equals(e.orderId()))
                    .toArriveAndVerify(event -> {
                        assertThat(event.orderId())
                                .isEqualTo(orderId);
                        assertThat(event.templateCode())
                                .isEqualTo("ORDER_RECEIVED");
                    });

            // Independently verify publisher contract.
            assertThat(publishedEvents.ofType(OrderSubmitted.class)
                    .matching(e -> orderId.equals(e.orderId())))
                    .hasSize(1);

            // Verify listener's actual side effect after wait condition.
            assertThat(receiptStore.findByOrderId(orderId))
                    .contains(new Receipt(
                            orderId,
                            customerId,
                            "ORDER_RECEIVED"));
        } finally {
            receiptStore.remove(orderId);
        }
    }
}
```

### 5.1. Three Independent Checks That Do Not Replace Each Other

1. `Scenario` waits for **`ReceiptPrepared` for the right `orderId`** and verifies its payload. It verifies the listener reached the step of publishing the result event within the wait limit.
2. `PublishedEvents` verifies **`OrderSubmitted` was published once**. This assertion remains meaningful even if receipt-processing logic changes.
3. `ReceiptStore` verifies **the data the listener created**. If the listener accidentally publishes `ReceiptPrepared` without inserting the receipt into the store, the test catches it.

All three assertions describe one multi-step contract, yet **differ in kind of evidence**. Never remove the store check merely because the result event arrived when business rules also require accurate prepared data.

### 5.2. Why Not Assert "No Receipt Yet" Immediately After Publishing?

With a very fast async listener, it **can finish before the test thread even checks**. Therefore:

```java
publisher.publishEvent(new OrderSubmitted(orderId, customerId));

// This negative assertion is flaky because the listener may finish in time:
assertThat(receiptStore.findByOrderId(orderId)).isEmpty();
```

This test **does not prove** that publish and completion are two phases; it simply races against the worker thread. If you genuinely need to test "still pending while waiting", build a test fixture with a **controlled** `CountDownLatch` or barrier: hold the listener at a defined point, verify the source event was published, then release the barrier and await the result. Never use fixed sleeps instead of synchronization.

### 5.3. Why Not Publish First and Start Scenario Afterward?

To reduce the risk of tests missing very fast events, let `Scenario` coordinate both the **stimulus** and the **wait step**. Calling `publisher.publishEvent(…)` outside before registering the wait condition can prevent the test from observing the event under certain configurations.

Likewise, writing only `andWaitForEventOfType(ReceiptPrepared.class)` without filtering `orderId` can cause tests to match an event from another order. Always choose a business-meaningful correlation key.

## 6. If the Listener Does Not Publish a Result Event

Not every listener publishes `ReceiptPrepared`. Many listeners simply update a database or call an external service. In that case, choose **another completion condition**:

- A persistent status in the repository, such as `receipt.status = READY`.
- An audit record or processing log entry for the right `orderId`.
- A response/ack at the receiving system, if the contract is message delivery.
- An **intentionally added** public result event, if the domain model needs that milestone.

Do not invent a `ListenerFinished` event just to make tests easier if that event has no real business or operational meaning. You can use `Scenario`'s state-change waiting support per your Spring Modulith version's API, or another conditional waiting tool.

For an integration test with a real repository, after triggering and **committing the source transaction**, you can await the repository with Awaitility:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            var persisted = receiptRepository.findByOrderId(orderId);
            assertThat(persisted).isPresent();
            assertThat(persisted.orElseThrow().getStatus())
                    .isEqualTo(ReceiptStatus.READY);
        });
```

This is the **wait snippet of an integration test**, not a self-contained Java class. It assumes the project has `receiptRepository` returning `Optional<ReceiptEntity>`, `ReceiptStatus`, and `orderId`; imports `org.awaitility.Awaitility.await`, `java.time.Duration`, and AssertJ. Awaitility must be in test scope. Transaction triggering and fixture setup must be arranged prior to this block.

Checking the repository in a proper read transaction matters more than checking in-memory variables when the contract is **committed data surviving restarts**. Keep timeouts finite so CI pipelines do not hang indefinitely.

## 7. AFTER_COMMIT Listeners: Source Event Can Exist Before Listener Runs

Spring supports `@TransactionalEventListener(phase = AFTER_COMMIT)`. Spring Modulith also provides `@ApplicationModuleListener` to structure inter-module event handling with transactional and asynchronous semantics.

Two commonly confused situations:

### 7.1. Publisher Emits Event Inside a Transaction

```java
@Transactional
public void submit(UUID orderId) {
    // Example: save order state inside the transaction.
    publisher.publishEvent(new OrderSubmitted(orderId, customerId));
}
```

This snippet illustrates a **service method body** with `publisher` and `customerId` already in scope; import `Transactional` and `UUID` when placing it in a real class. The source event has `publishEvent` called **inside** the transaction. `PublishedEvents` can observe it even if the transaction later rolls back.

If the listener is:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderSubmitted event) {
    // Process only after the transaction containing the source event commits.
}
```

then the listener does **not** run if the source transaction rolls back; when the event is published outside a transaction and `fallbackExecution` remains `false`, the default transactional listener also does not run. Thus, "event published" and "listener completed" can diverge even when the listener has no `@Async`.

### 7.2. Outcome Table by Transaction State

| Source transaction state | Source event in PublishedEvents | `AFTER_COMMIT` listener | Post-commit side effect |
| --- | --- | --- | --- |
| Open, uncommitted | May already be captured | Has not run | Should not exist yet |
| Commit succeeded | May already be captured | Triggered | Depends on whether listener finished/committed |
| Rolled back | May still be captured | Does not run | Not created by `AFTER_COMMIT` callback |
| Published outside transaction, `fallbackExecution = false` | May be captured | Does not run | Not created by this listener |

**Testing rule:** For post-commit listeners, never rely on an auto-rollback `@Transactional` test method and conclude the listener is broken due to missing side effects. Actively create a committing transaction, e.g., using `TransactionTemplate` or `Scenario`'s stimulus transaction per your framework version.

### 7.3. Explicitly Verifying Commit and Rollback with TransactionTemplate

A pattern for verifying a synchronous post-commit listener:

```java
UUID orderId = UUID.randomUUID();
var transaction = new TransactionTemplate(transactionManager);

transaction.executeWithoutResult(status -> {
    publisher.publishEvent(new OrderSubmitted(orderId, customerId));

    // Here the source event is published,
    // yet the AFTER_COMMIT callback is not allowed to have finished yet.
});

// TransactionTemplate has finished and committed (if no error).
// Only now verify the post-commit outcome.
assertThat(receiptRepository.findByOrderId(orderId)).isPresent();
```

This is a **test-body pattern**, assuming `transactionManager`, `publisher`, `customerId`, and a real repository exist; notably, the repository must be written by the listener inside a valid transaction. For asynchronous listeners, do not assert immediately on the last line; **wait for the repository record to appear**. Do not run this snippet inside an outer test transaction and assume the template committed: default `REQUIRED` propagation may simply join the existing transaction. When you need independent boundaries, use `@Transactional(propagation = NOT_SUPPORTED)` on the test or appropriate transaction setup.

A rollback test should use `status.setRollbackOnly()` and verify the post-commit listener **creates no outcome**. When proving "creates no outcome" with async execution, use a proper completion point or observation cycle rather than waiting a few milliseconds and concluding no event will ever appear.

## 8. Completing Listener Logic Differs from Committing the Database

An `@ApplicationModuleListener` may run in its own transaction. Suppose the listener does:

```java
@ApplicationModuleListener
void on(OrderSubmitted event) {
    repository.save(new ReceiptEntity(event.orderId()));
    publisher.publishEvent(new ReceiptPrepared(event.orderId(), "READY"));
}
```

This snippet is **illustrative**, assuming `ReceiptEntity`, `repository`, and `publisher` exist in the actual class. It shows `ReceiptPrepared` is published **inside the listener body**, potentially **before the listener's transaction commits**. A test waiting for `ReceiptPrepared` thus only proves code reached the result-event publish call; it is not enough to conclude the JPA insert committed.

Distinguish:

1. **Listener ran to the end of its logic:** observable via return, result event, or callback at a well-defined point.
2. **Listener's transaction committed:** requires checking persistence after the transaction, or emitting an event only at the post-commit phase of that transaction itself.
3. **Target in an external system received the outcome:** requires external transport/ACK contracts and tests.

When writing to the database from an `AFTER_COMMIT` callback of the source transaction, note that transaction resources may still be bound to the thread during the callback phase. Downstream writes should run in a new transaction when appropriate, such as a Spring bean method with `@Transactional(propagation = REQUIRES_NEW)` invoked via a Spring proxy.

An accurate testing recipe is: **wait for the exact state guaranteed by the contract**, without treating "event arrived" as "data persisted" when those two milestones are not unified by design.

## 9. Listener Errors and Retries: Published Can Still Pass

### 9.1. Exceptions in Synchronous Listeners

Under the default synchronous event multicaster, exceptions from a listener can propagate back to `publisher.publishEvent(…)`. Thus tests must verify the error policy: does it roll back the source transaction, allow other listeners to continue, or record error state?

### 9.2. Exceptions in Asynchronous Listeners

With `@Async`, a `void` method can throw an exception on a worker thread. The thread calling `publishEvent(…)` has already returned, so `assertThatThrownBy(() -> publisher.publishEvent(...))` is **not** a reliable way to catch worker exceptions.

In the example, if the listener throws before creating `ReceiptPrepared`:

- The assertion on `OrderSubmitted` may still pass.
- The `Scenario` test waiting for `ReceiptPrepared` will time out and fail.
- Any repository test will see an incomplete state.

To aid diagnostics, log with `orderId`, configure an `AsyncUncaughtExceptionHandler`, or implement an appropriate failure-handling mechanism. Systems with retries may need `FAILED` states, dead-letter records, registries, or attempt metadata.

### 9.3. Does the Event Publication Registry Mean Listener Completion?

Do not equate them. Spring Modulith's **Event Publication Registry** tracks publications for supported listener groups, such as publications processed by transactional event listeners. With multiple listeners, there can be multiple target publications; each publication has its own status and completion lifecycle.

| Observation | Conclusion that can be drawn |
| --- | --- |
| `PublishedEvents` captures source event | Event was published within test scope |
| Registry has pending publication | System is tracking work to be processed/completed by listener per config |
| Registry marks publication completed | Listener mechanism marked completion per registry convention |
| Repository has record after commit | A durable side effect occurred |
| External consumer sends ACK | An external delivery/receipt step is confirmed per protocol |

The registry helps verify lifecycle and recovery, yet **does not replace** business assertions for each consumer. The registry marking completion also does not prove an email reached the recipient's inbox or that an external system will never reprocess the message. How completed publications are stored/purged depends on implementation and configuration.

### 9.4. Idempotency When a Listener Receives an Event Multiple Times

Even when the publisher emits an event only once in a test, a consumer can receive the message multiple times when transport supports redelivery or the system retries. Define an idempotency key (such as `orderId` or a stable `eventId`) and use appropriate constraints/transactions.

With the `ReceiptStore` demo, `putIfAbsent` keeps one receipt per order within one JVM. With a production database, you need unique constraints, race-condition handling, and test cleanup. Distinguish:

- **Exactly one event published in the test**.
- **Listener may be invoked multiple times yet creates only one business outcome**.
- **Exactly-once message delivery in a distributed system**: requires dedicated infrastructure guarantees and design, never inferred from `hasSize(1)`.

## 10. Multiple Listeners for the Same Event

One `OrderSubmitted` may be received by `ReceiptListener`, `AuditListener`, and `NotificationListener`. Exactly one source event still does not prove **all listeners** finished.

```mermaid
flowchart TD
    A["OrderSubmitted published once"] --> B["Receipt listener"]
    A --> C["Audit listener"]
    A --> D["Notification listener"]
    B --> E["Receipt persisted?"]
    C --> F["Audit persisted?"]
    D --> G["Notification sent/queued?"]
    E --> H["Verify each outcome"]
    F --> H
    G --> H
```

When the contract requires all three consumers to finish, tests need **three independent pieces of evidence**. Waiting for `ReceiptPrepared` and concluding audit and notification finished is a false positive.

If listeners belong to multiple application modules, `@ApplicationModuleTest` in one module **does not start all of them by default**. Maintain:

1. Module tests per listener: publish the public event and verify the corresponding side effect.
2. Selected multi-module/full-application integration tests for critical fan-out flows.
3. Architecture tests to guard dependencies on public APIs rather than internal classes.

Do not enforce completion ordering across independent listeners unless required by contract, especially when they run asynchronously or in separate transactions.

## 11. Anti-Patterns and Fixes

| Anti-pattern | Why it is wrong or incomplete | Replacement |
| --- | --- | --- |
| `hasSize(1)` on source event and naming test `listenerCompleted` | Only observes the publisher | Wait for result event or side effect |
| Asserting async outcome right after `publishEvent` | Race condition with worker | Use `Scenario` or wait for state |
| `Thread.sleep(500)` before assertion | Unrelated to business condition, flaky | Conditional wait with finite timeout |
| Waiting for result event without filtering `orderId` | May match event from another transaction | `matching(e -> orderId.equals(e.orderId()))` |
| Listener publishes event before commit and test concludes DB is durable | Event appears before transaction finishes | Wait for repository after commit |
| `@Transactional` rollback test waiting for `AFTER_COMMIT` listener | Post-commit callback is never triggered | Controlled committing stimulus |
| Testing only listener A and claiming all listeners finished | Multiple consumers run independently | Verify each listener's outcome |
| `assertThatThrownBy(publishEvent)` to catch `@Async` exceptions | Exception occurs on another thread | Check error state, result event, and exception handler |
| Counting registry rows as publisher call counts | Registry may track multiple listeners/targets | Distinguish counting units and processing states |
| Result event has wrong data yet test only waits for existence | Misses wrong payload | Verify ID, values, and persisted outcome |

## 12. CI Quality Gates and Architecture Verification

The **Spring Modulith Verification & Testing** module has two complementary layers of protection.

**Architectural verification:** `ApplicationModules.verify()` catches dependency violations between application modules, such as the `receipts` module directly accessing an internal repository of `orders`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityVerificationTests {

    @Test
    void moduleBoundariesAreRespected() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the project's root `@SpringBootApplication` class, to be replaced with your actual class name. This check does **not** prove listeners finished running.

**Behavior verification:** `@ApplicationModuleTest` + `PublishedEvents` protects the publisher contract; `Scenario` and repository tests protect listener outcomes. Both are needed when a system communicates via events to decouple module responsibilities.

In the CI pipeline (e.g., `mvn test` or `./gradlew test`):

- Run architectural tests to block improper inter-module API access.
- Run source-event tests to catch missing events, duplicates, and wrong payloads.
- Run listener tests waiting for outcomes with correlation keys and finite timeouts.
- Run necessary integration tests for transactions, databases, retries, or external infrastructure.
- Prepare isolated fixtures and cleanup after committing tests; do not ignore timeout failures without diagnosing them.

An effective quality gate must **fail for the right reason**: missing publish, unexecuted listener, uncommitted side effect, or boundary violation each have their own distinct verification.

## 13. Hands-on Exercise

Using `ReceiptListener`, `ReceiptStore`, and `ReceiptListenerCompletionTests` from sections 4–5:

1. **Happy path:** publish `OrderSubmitted` for an `orderId`, wait for `ReceiptPrepared`, and assert `Receipt` has the right `customerId`/`templateCode`.
2. **Disable listener:** temporarily remove `@EventListener` or prevent the listener from registering in context. Verify `PublishedEvents` still has the source event while the test waiting for `ReceiptPrepared` fails; revert.
3. **Listener throws exception:** intentionally throw an exception before `store.putIfAbsent`. Explain why `publishEvent` can return normally when the listener runs `@Async`, while the result-waiting test times out.
4. **Result event with wrong payload:** change `templateCode` on `ReceiptPrepared` while keeping `orderId` right. The test must report a payload assertion failure rather than only checking existence.
5. **Controlled race test:** add a test fixture using `CountDownLatch` to hold the listener before the write operation; verify the source event was published, then release the latch and wait for the result. Do not use `Thread.sleep`.
6. **After commit:** replace the listener with a transactional listener. Test commit and rollback of the source transaction; demonstrate that publishing the source event does not mean the post-commit listener is called.
7. **Durable outcome:** replace `ReceiptStore` with a JPA repository. Wait for the record to appear **after commit**, and test a unique constraint to avoid duplicates when redelivered.
8. **Multiple consumers:** add an independent `AuditListener`. Verify receipt and audit via two separate states without concluding audit finished just because receipt is ready.

**Completion criteria:** learners can explain which milestone is under test, tests catch cases where the source event exists but the listener did not finish, no arbitrary sleeps are used, and result events are not confused with a committed database.

## 14. Knowledge Check

**Question 1.** Does `assertThat(events.ofType(OrderSubmitted.class)).hasSize(1)` prove `ReceiptListener` prepared the receipt?

**Answer:** No. It verifies the source event was published; you need to wait for the result event or inspect the listener's side effects.

**Question 2.** Why do `@Async` listeners make immediate assertions fail intermittently?

**Answer:** Because the thread calling the publisher can continue while the listener is still processing. Results depend on thread scheduling and machine load.

**Question 3.** `Scenario` observes `ReceiptPrepared`. Is it certain the JPA transaction committed?

**Answer:** Not necessarily. If the event was emitted before the listener's commit, the transaction may still be active. Read data after commit or use an explicitly designed post-commit milestone.

**Question 4.** A source event is published inside a transaction and then the transaction rolls back. Does an `AFTER_COMMIT` listener run?

**Answer:** No, if the listener follows standard transactional mechanics without special configuration. The event capturer may still observe the source event because it was published before rollback.

**Question 5.** One event has two listeners, and a test waiting for listener A's outcome passes. Does that prove listener B succeeded?

**Answer:** No. Each listener requires its own side-effect or result-event evidence per its contract.

**Question 6.** The Event Publication Registry marks a publication completed. Does that prove the email was read by the recipient?

**Answer:** No. The registry tracks publication processing lifecycles per configuration; it does not replace delivery/consumption confirmations from an email provider or external system.

## Conclusion

In Spring Modulith, **published event** and **completed listener** are two distinct claims. Use `PublishedEvents` for publisher contracts, `Scenario` to wait for result events when listeners are asynchronous, and post-commit repository checks when contracts require durable side effects. With `@TransactionalEventListener`, `@ApplicationModuleListener`, retries, and multiple consumers, always define clear transaction boundaries, correlation keys, and completion conditions. Combine behavior tests with `ApplicationModules.verify()` so CI catches both architectural violations and event-based communication regressions.

## References

- [Spring Modulith Reference — Testing application modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with application events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Framework Reference — Transaction-bound events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Annotation-driven event listeners](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events-annotation)
- [Spring Framework Reference — Asynchronous method execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
