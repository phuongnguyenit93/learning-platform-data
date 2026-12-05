# Waiting for Asynchronous Events Before Assertions

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, we verify not only dependency boundaries between application modules, but also their interaction contracts via events. A common challenge is that an event or listener result is produced **asynchronously**: if a test asserts immediately after invoking business logic, the worker thread may not have finished yet, causing flaky failures.

After this lesson, you can:

- Distinguish **event publishing**, **listener start**, **downstream event publishing by the listener**, and **side-effect completion**.
- Explain why `PublishedEvents` suits asserting directly published events, whereas an immediate assertion can be too early for events emitted by asynchronous listeners.
- Use `Scenario` in `@ApplicationModuleTest` to trigger business logic, **wait for an event of the expected type**, filter by correlation key, and verify its payload on arrival.
- Design bounded timeouts, avoid `Thread.sleep(…)`, and diagnose causes when waits time out.
- Test `@Async` listeners, post-commit listeners, and database effects according to each test's exact goal.
- Combine event tests with `ApplicationModules.verify()` as CI quality gates to catch module dependency errors and behavioral regressions.

## 1. Why Immediate Assertions Easily Fail

Suppose the `orders` module receives an order, publishes `OrderSubmitted`, and then an asynchronous listener prepares a confirmation notice and publishes `ReceiptPrepared`.

The actual execution flow may look like this:

```mermaid
sequenceDiagram
    participant Test as JUnit test
    participant Orders as OrderWorkflow
    participant Spring as Spring event publisher
    participant Worker as @Async listener
    participant Capture as Event observation

    Test->>Orders: submit(orderId)
    Orders->>Spring: publishEvent(OrderSubmitted)
    Spring-->>Capture: captured OrderSubmitted
    Spring-->>Worker: schedules event processing
    Orders-->>Test: submit() returns
    Note over Test,Worker: Listener may not have finished yet
    Test->>Capture: immediate ReceiptPrepared assertion
    Note over Test: May see empty set
    Worker->>Spring: publishEvent(ReceiptPrepared)
    Spring-->>Capture: captured ReceiptPrepared
```

If a test does the following, it risks a *race condition*:

```java
workflow.submit(orderId);

// May run before the asynchronous listener publishes ReceiptPrepared.
assertThat(events.ofType(ReceiptPrepared.class)).hasSize(1);
```

The bug is not necessarily in the business code. The test is observing the outcome **before the condition under verification has had a chance to occur**. When the CI machine is busy, the listener runs slower and the test can fail; on a developer machine, the listener finishes in time so the test passes.

The key is identifying **which milestone** the test is verifying:

| Milestone | Meaning | Appropriate verification |
| --- | --- | --- |
| `OrderSubmitted` published immediately inside `submit(…)` | Publishing contract of the service | `PublishedEvents` and direct assertion after service returns |
| Asynchronous listener publishes `ReceiptPrepared` | Result event arriving after an indeterminate delay | `Scenario` waiting for the matching event, then asserting |
| Listener finishes creating a receipt record | Durable side effect in the database | Wait for appropriate state and query repository |
| Consumer in another system received the message | Interaction via broker/HTTP | Integration test with real transport infrastructure |

> **Publishing an event does not mean event processing succeeded.** An observed `OrderSubmitted` does not prove the listener published `ReceiptPrepared`, wrote to the database, or sent a notification.

## 2. Tool for Waiting on Events: Scenario

Spring Modulith provides `Scenario` in the `org.springframework.modulith.test` package. When running `@ApplicationModuleTest`, the framework can supply this object as a JUnit method parameter.

Usage pattern:

```java
@Test
void waitsForEvent(Scenario scenario) {
    scenario.stimulate(() -> performBusinessAction())
            .andWaitForEventOfType(ExpectedEvent.class)
            .matching(event -> expectedId.equals(event.id()))
            .toArriveAndVerify(event -> {
                assertThat(event.status()).isEqualTo("READY");
            });
}
```

This is an **API template**: `performBusinessAction`, `ExpectedEvent`, and `expectedId` represent application code, replaced by real classes in the full example below.

The steps have clear semantics:

1. `stimulate(…)` declares **the action that triggers** the behavior under verification.
2. `andWaitForEventOfType(ExpectedEvent.class)` specifies **the event type to wait for**.
3. `matching(…)` selects the event belonging to the right transaction, e.g., sharing `orderId`. When multiple tests or transactions run close together, this condition is critical.
4. `toArriveAndVerify(…)` executes assertions once the matching event arrives. If the condition is not satisfied within the wait limit, the test fails.

`Scenario` bundles triggering and waiting into **one unified test flow**, avoiding cases where observation is registered too late after the event has already occurred. Meanwhile, `Thread.sleep(…)` only delays by wall-clock time and does not ensure the business condition succeeded.

### 2.1. Which Event Should You Wait For?

If `OrderWorkflow.submit(…)` synchronously calls `publishEvent(new OrderSubmitted(…))`, we can assert `OrderSubmitted` directly once the method returns. However, if we need to verify that the listener prepared the receipt, wait for **`ReceiptPrepared`**—the outcome emitted by the listener.

Waiting for `OrderSubmitted` again only proves the initial event was published; it does not tell you whether the listener completed receipt preparation.

## 3. Preparing the Hands-on Example

The example uses Java 17+, Spring Boot, JUnit Jupiter, AssertJ, and the Spring Modulith test starter. Maven dependency (version should be managed consistently via your project's Spring Modulith BOM):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Gradle:

```groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

This example places the service, events, and listener **inside the same `orders` application module**. Thus `@ApplicationModuleTest` can run a single standalone module while still containing the listener under test. If the real listener lives in another module (such as `notifications`), choose a bootstrap scope that includes that module or use an appropriate integration test; never assume `@ApplicationModuleTest` starts every module in the application by default.

### 3.1. Initial Event and Result Event

File `OrderSubmitted.java` in package `com.example.shop.orders`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderSubmitted(UUID orderId) {
}
```

File `ReceiptPrepared.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record ReceiptPrepared(
        UUID orderId,
        String templateCode) {
}
```

`OrderSubmitted` describes that an order was received. `ReceiptPrepared` describes a subsequent step: receipt content has been prepared for use. Both events share `orderId` to link the initial action with the asynchronous outcome. In production, align event boundaries and naming with actual domain semantics.

### 3.2. Service Publishing the Initial Event

File `OrderWorkflow.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderWorkflow {

    private final ApplicationEventPublisher publisher;

    public OrderWorkflow(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void submit(UUID orderId) {
        Objects.requireNonNull(orderId, "orderId");

        publisher.publishEvent(new OrderSubmitted(orderId));
    }
}
```

This is a minimal service illustrating event publishing; it does not yet persist order state in a repository. In a real application, add processing, transactions, and database checks matching the module's contract.

### 3.3. Asynchronous Listener Publishing the Result Event

File `ReceiptPreparationListener.java`:

```java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class ReceiptPreparationListener {

    private final ApplicationEventPublisher publisher;

    public ReceiptPreparationListener(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Async
    @EventListener
    public void on(OrderSubmitted event) {
        // Represents work to prepare a receipt.
        // When the work completes, publish the result event.
        publisher.publishEvent(
                new ReceiptPrepared(event.orderId(), "ORDER_RECEIVED"));
    }
}
```

For `@Async` to take effect, asynchronous execution must be enabled via `@EnableAsync`. For example, `AsyncEventConfiguration.java` in the same package:

```java
package com.example.shop.orders;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncEventConfiguration {
}
```

This configuration class is scanned by Spring along with the `orders` module in the example. When the application already has `@EnableAsync` in shared configuration, do not declare it redundantly. If using dedicated test configuration, import it into the test context.

Note:

- `@Async` only works on Spring-managed bean methods invoked through the proper proxy; instantiating the listener with `new` or self-invoking within the same instance can bypass the proxy.
- The listener above does **not** send a real email. It merely simulates completing a step and publishing the result event. This keeps the test focused on waiting for events.
- Do not use `Thread.sleep(…)` to simulate slow work in the example. The core issue is asynchronous thread scheduling, which does not guarantee a fixed completion time.

## 4. Testing Properly: Stimulate, Wait, Verify

Create `src/test/java/com/example/shop/orders/ReceiptAsyncEventTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ReceiptAsyncEventTests {

    @Autowired
    OrderWorkflow workflow;

    @Test
    void publishesOrderSubmittedSynchronously(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        workflow.submit(orderId);

        var submitted = events.ofType(OrderSubmitted.class)
                .matching(event -> orderId.equals(event.orderId()));

        assertThat(submitted).hasSize(1);
    }

    @Test
    void waitsUntilAsyncListenerPublishesReceipt(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() -> workflow.submit(orderId))
                .andWaitForEventOfType(ReceiptPrepared.class)
                .matching(event -> orderId.equals(event.orderId()))
                .toArriveAndVerify(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.templateCode())
                            .isEqualTo("ORDER_RECEIVED");
                });
    }
}
```

The two tests intentionally separate two contracts:

| Test | Behavior proved |
| --- | --- |
| `publishesOrderSubmittedSynchronously` | `OrderWorkflow.submit(…)` publishes `OrderSubmitted` for the right `orderId` |
| `waitsUntilAsyncListenerPublishesReceipt` | After triggering business logic, **a `ReceiptPrepared` event with the same ID actually arrives**, and its payload is verified |

In the second test, do not call `workflow.submit(…)` **before** the `scenario.stimulate(…)` chain. Let `Scenario` coordinate both the action and the wait step so you do not miss an event if the listener runs very fast. Matching only by event type without `matching` is also dangerous: an event of the same type from another transaction does not prove the outcome for the order under test.

### 4.1. Why Waiting for the Result Event Is Better Than Waiting a Fixed Duration

Compare:

```java
// Flaky approach: wait for an arbitrary duration.
workflow.submit(orderId);
Thread.sleep(300);
assertThat(events.ofType(ReceiptPrepared.class)).hasSize(1);
```

Problems with `Thread.sleep(300)`:

- The listener might finish after 301 ms or several seconds if CI is overloaded.
- If the listener finishes in 5 ms, the test still wastes the rest of the 300 ms.
- Sleeping 300 ms does not tell you whether a failure came from an exception in the listener, a wrong `orderId`, or the listener not starting.
- One passing run does not prove the approach is stable on other machines.

`Scenario` waits for **the exact event type and business condition**, stopping as soon as the condition is satisfied or when the wait limit is exceeded. The test is both clearer in intent and far more reliable.

## 5. Choosing Exact Matching Conditions

In an application with many orders, listeners may publish many `ReceiptPrepared` events. Always tie the wait condition to the correlation key of the operation triggered by the test:

```java
UUID targetOrderId = UUID.randomUUID();

scenario.stimulate(() -> workflow.submit(targetOrderId))
        .andWaitForEventOfType(ReceiptPrepared.class)
        .matching(event ->
                targetOrderId.equals(event.orderId())
                && "ORDER_RECEIVED".equals(event.templateCode()))
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(targetOrderId));
```

Here, the predicate ensures the test only completes when **the exact receipt for the exact order** arrives. If the listener accidentally uses a different ID, the wait times out instead of accepting an unrelated event by mistake.

There is an important design choice:

- If the goal is **to wait by ID and catch wrong payloads with a clear failure message**, put only `orderId` inside `matching` and assert `templateCode` inside `toArriveAndVerify`.
- If the goal is **to accept only an event meeting all criteria before ending the wait**, you can put both `orderId` and `templateCode` inside `matching`. When the payload is wrong, the test usually times out rather than pinpointing which field was wrong.

In many cases, filtering by **ID** and checking other fields in **assertions** produces easier-to-diagnose failure messages.

## 6. Timeouts: Tests Must Fail Within Bounds

Never let a test wait forever. When an event does not appear, a finite timeout is needed so CI reports failure and moves on.

APIs and timeout configuration mechanisms can differ across Spring Modulith versions. Consult the Javadoc/reference of **the exact dependency version you are using** to configure an appropriate wait limit on `Scenario`; avoid copying a timeout configuration call from another version without checking.

Set timeouts based on realistic conditions:

- Short and bounded for work that stays entirely inside the JVM.
- Allow headroom for database, transaction, and worker latency in CI.
- Avoid making them so large that a real failure stalls the entire pipeline significantly.
- Only extend a timeout when evidence shows the system needs more time; never use long timeouts to mask deadlocks or lost events.

**A timeout is not proof that "the event never happens".** It only proves the test **did not observe a matching event within the chosen wait window**. For a contract requiring **no event to be published**, design a clear business completion point and appropriate assertion rather than merely sleeping for a while and concluding no event will ever appear.

### 6.1. How to Diagnose When a Test Times Out

| Symptom | What to check | How to verify |
| --- | --- | --- |
| `ReceiptPrepared` not seen | Is the listener registered in the test context? | Check package, bean, bootstrap mode |
| `@Async` does not run as expected | Is `@EnableAsync` enabled? Does the call go through Spring's proxy? | Check async configuration and call path |
| Event arrives but does not match | Was `orderId` altered or mis-mapped? | Log correlation ID and assert payload as needed |
| Listener aborts midway | Exceptions in async methods do not propagate to the caller thread | Inspect logs, configure exception handler, and unit-test listener logic separately |
| Waiting for `AFTER_COMMIT` listener yields no event | Did the transaction commit, or is the test rolling back? | Check transaction boundaries and listener phase |
| Test passes locally but times out in CI | Executor or database contention, timeout too tight | Measure actual latency, inspect CI resources |
| Listener lives in another module | Was that module bootstrapped? | Adjust integration test scope |

In asynchronous tests, a timeout message is only a **symptom**. Adding logging with `orderId` and event name in the test environment helps identify whether the event was lost, had the wrong ID, or the listener failed.

## 7. @ApplicationModuleListener and Post-Commit Processing

Spring Modulith provides `@ApplicationModuleListener` for module listeners with transactional and asynchronous semantics. This case requires more care than the `@Async @EventListener` example above.

Conceptually:

```mermaid
sequenceDiagram
    participant Test as Scenario
    participant Tx as Order transaction
    participant Pub as ApplicationEventPublisher
    participant Listener as Module listener
    participant DB as Database

    Test->>Tx: stimulus: confirm order
    Tx->>DB: update state
    Tx->>Pub: publishEvent(OrderConfirmed)
    Pub-->>Tx: publish invoked
    Tx->>DB: COMMIT
    DB-->>Listener: triggers post-commit listener
    Listener->>DB: writes downstream side effect
    Listener-->>Test: publishes result event / new state
    Test->>Test: assertion when wait condition is met
```

For a listener in the `AFTER_COMMIT` phase, the initial event may be published inside the transaction, yet the listener only fires when that transaction **commits**. If a test method is wrapped in a transaction that automatically rolls back, the post-commit listener may never run. Consequently, `PublishedEvents` sees the initial event while `Scenario` waiting for the result event times out.

When testing this pattern:

1. Ensure the business action runs inside a real transaction that commits properly.
2. Use `Scenario` to organize the stimulus and wait step according to the transaction mechanism supported by your Spring Modulith version.
3. Place the wait condition on **the result event or post-listener state**, rather than only on the initial event.
4. Clean up committed data after the test using an appropriate mechanism. Never assume changes made by `Scenario`'s stimulus will automatically roll back with an outer test method transaction.

An `@ApplicationModuleListener` is a practical choice when inter-module communication needs post-commit event handling. However, if the receiving module lies outside the bootstrap scope of the current `@ApplicationModuleTest`, the listener will not run even though the annotation is completely valid.

### 7.1. Is an Arriving Event Enough to Prove the Database Updated?

Not necessarily. If the listener publishes `ReceiptPrepared` **before the receipt-writing transaction commits**, a test waiting for that event can finish while the record is not yet visible from another transaction. Therefore, define clearly which milestone the result event represents.

If the contract requires "the receipt has been durably saved", check **real data from the repository** after the transaction. In asynchronous scenarios, you can use `Scenario`'s state-change waiting utilities (per your version's API) or an equivalent conditional wait before asserting record details.

**Do not infer a database commit solely from the appearance of a Spring application event.**

## 8. Checking Event Arrival vs. Checking Processing Count

`Scenario` in the example waits for **one** matching `ReceiptPrepared`. When the test passes, what is established is that **at least one matching event arrived within the wait limit**, with a verified payload.

It does not by itself prove:

- The listener was invoked only once over the entire request lifecycle.
- No duplicate event was published right after the assertion finished.
- Another consumer processed it only once under retries or redelivery.
- A message was successfully sent over a broker.

If the contract requires **no duplicates**, add count verification at a well-defined processing completion point, or verify state/unique constraints/idempotency keys in the database. For example, for receipt creation, place a unique constraint on `orderId` and verify only one receipt exists once the flow completes.

If you need to verify idempotency under retries, write a dedicated integration test that triggers the same `orderId` multiple times and checks final data alongside public events per contract. Counting one event within a wait window does not guarantee "exactly-once" delivery for a distributed system.

## 9. Anti-Patterns When Testing Asynchronous Events

### 9.1. Trigger and Sleep

`Thread.sleep(500)` does not wait for a business condition; it depends on machine speed. Replace it with `Scenario` or a conditional wait tool with a timeout.

### 9.2. Waiting for the Wrong Event

Waiting for `OrderSubmitted` in a test meant to prove a receipt was prepared creates false positives: the initial event appears even if the listener fails. Wait for `ReceiptPrepared` or actual receipt state.

### 9.3. Not Filtering by Correlation Key

An event of the same type from another transaction can mislead the test. Always use `orderId`, `paymentId`, or an appropriate correlation ID.

### 9.4. Checking Only Event Existence and Ignoring Payload

`toArriveAndVerify` should verify meaningful data such as IDs, outcome types, or amounts. Even if you only need to wait, explicitly state what contract is being proved to avoid overly broad tests.

### 9.5. Assuming Async Exceptions Propagate to the Test Thread

A `void` `@Async` listener can throw an exception on a worker thread while the thread calling `submit(…)` returns normally. Check executor logs/handlers and keep dedicated unit tests for listener logic so errors surface clearly.

### 9.6. Overusing Test Transaction Rollbacks

`AFTER_COMMIT` listeners require a commit. If a test automatically rolls back, assertions can time out even when business code is correct. Choose transactions and fixture cleanup deliberately.

### 9.7. Mocking Real Listeners in Integration Tests

Mocking listeners can help unit-test a publisher, but it does not prove `@Async`, transactions, and event dispatch work in the real application. Keep an integration test with real listeners and proper data to verify the entire pipeline.

## 10. Module Boundary Tests and CI Quality Gates

The broader goal of **Spring Modulith Verification & Testing** is catching both **architectural** and **behavioral** defects:

| Contract to protect | Appropriate test |
| --- | --- |
| Module does not reference internal packages of other modules | `ApplicationModules.verify()` |
| Service publishes the right initial event type and payload | `@ApplicationModuleTest` + `PublishedEvents` |
| Asynchronous listener publishes result event | `@ApplicationModuleTest` + `Scenario` |
| Listener updates database after commit | Integration test with transaction/wait condition and repository |
| Message reaches another system via broker | Integration/contract test with real broker or transport |

Architectural verification can be written in a standalone JUnit test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In this example, `ShopApplication` is the actual Spring Boot application class, which must be replaced with your project's name. This test checks module boundary rules; it does not verify that listeners finished processing.

Include these tests in the pipeline's test step (e.g., `mvn test` or `./gradlew test`). A meaningful quality gate should:

1. Run architectural tests to catch improper dependencies between modules.
2. Run initial event-publishing tests to protect publisher contracts.
3. Run `Scenario` tests for critical async outcomes and post-commit listeners.
4. Use bounded timeouts, independent fixtures, and data cleanup after committing tests.

An asynchronous test timing out on CI must be diagnosed, not simply skipped or given an unbounded wait time.

## 11. Hands-on Exercise

Using `OrderWorkflow`, `ReceiptPreparationListener`, and `ReceiptAsyncEventTests`:

1. **Happy path:** run the test waiting for `ReceiptPrepared`. Verify `orderId` and `templateCode` match the fixture.
2. **Intentionally omit the result event:** temporarily remove `publishEvent(new ReceiptPrepared(…))` in the listener. Confirm the waiting test cannot complete and fails within the timeout limit, then revert.
3. **Wrong correlation ID:** change the listener to publish `ReceiptPrepared` with `UUID.randomUUID()`. The test filtering by the stimulus's `orderId` must fail.
4. **Wrong payload:** keep the ID right but change `templateCode` to another value. The test should report a field assertion failure rather than just a timeout; filter in `matching` only by ID and assert the template.
5. **Missing @EnableAsync:** experiment with async configuration in the demo environment. Analyze why a test might still pass if the listener accidentally runs synchronously, and identify that a dedicated configuration/thread check is needed if asynchrony is an architectural requirement.
6. **Transactions:** replace the listener with a transactional listener running after commit in a real project. Write a test waiting for the side effect and demonstrate that the commit condition must be satisfied.
7. **Split modules:** move the listener to a `notifications` module and check bootstrap scope. Use an integration test starting the required modules to protect the interaction path.

**Completion criteria:** tests detect missing result events, wrong IDs, or wrong payloads; do not rely on `Thread.sleep`; use bounded wait conditions; and clearly state whether what was verified is an emitted event or a committed side effect.

## 12. Knowledge Check

**Question 1.** Why might `assertThat(events.ofType(ReceiptPrepared.class)).hasSize(1)` right after `submit(…)` fail?

**Answer:** `submit(…)` can return while the `@Async` listener is still running. The result event has not been published yet at the time of the assertion.

**Question 2.** Why use `matching(event -> expectedId.equals(event.orderId()))` when waiting for an event?

**Answer:** So an event of the same type from another transaction does not falsely satisfy the wait. The correlation key ties the stimulus to the exact outcome under test.

**Question 3.** A test needs to prove the listener prepared a receipt. Should it wait for `OrderSubmitted` or `ReceiptPrepared`?

**Answer:** `ReceiptPrepared`, because that is the outcome emitted by the listener. `OrderSubmitted` only shows the initial action published its event.

**Question 4.** A `@TransactionalEventListener(phase = AFTER_COMMIT)` listener does not run when a test rolls back. Does the test timeout prove the listener is broken?

**Answer:** No. You must inspect transaction boundaries and ensure a commit actually occurs before concluding the listener has a bug.

**Question 5.** `Scenario` waited successfully for one `ReceiptPrepared`. Is that enough to prove only a single receipt is saved in the database?

**Answer:** Not yet. You need to inspect database state and idempotency/count constraints after processing completes.

## Conclusion

For asynchronous events, tests must **wait for the right business condition** before asserting. `PublishedEvents` fits directly published events; `Scenario.stimulate(…).andWaitForEventOfType(…).matching(…).toArriveAndVerify(…)` lets you wait for a result event by `orderId` and verify its payload upon arrival. Distinguish published events from completed listeners or committed transactions, configure finite timeouts, and add side-effect tests when contracts involve the database. Combine these tests with `ApplicationModules.verify()` so CI quality gates govern both architectural dependencies and Spring Modulith runtime behavior.

## References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith API — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith API — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Framework Reference — Annotation-driven event listeners](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events-annotation)
- [Spring Framework Reference — Task Execution and Scheduling: @Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
