# State Change Failing Predicate Errors

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, asynchronous tests do not always wait for an outcome event. Many listeners simply update an order's state, write to a database, or mark a job complete. In those cases, `Scenario` can wait for a **state change** via a state-reading function and a **predicate** describing the expected condition.

If the condition never becomes `true` before the deadline, the test fails. Do not conclude immediately that Spring Modulith failed: the issue may be **no state change occurred**, **reading the wrong object**, **a faulty predicate**, **uncommitted transaction**, **listener not executed**, or **data not yet visible to the test**.

After this lesson, you will be able to:

- Explain the mechanism of `Scenario.stimulate(…).andWaitForStateChange(…)` and the roles of the **state supplier** and **predicate**.
- Distinguish `null`/`Optional.empty()`, the intermediate state `RECEIVED`, and terminal states `READY` or `FAILED`.
- Write assertions waiting on state by `orderId` rather than `Thread.sleep(…)` or checking immediately after `publishEvent(…)`.
- Isolate causes across publisher, listener, query conditions, transactions, database, and the predicate itself.
- Detect the `FAILED` error state early rather than waiting for `READY` until timeout.
- Distinguish in-memory state from **committed database state**.
- Diagnose issues with `@ApplicationModuleTest` missing a consumer bootstrap, `@Async`, `@TransactionalEventListener(AFTER_COMMIT)`, and `@ApplicationModuleListener`.
- Combine `ApplicationModules.verify()`, `PublishedEvents`, state assertions, and CI quality gates.

## 1. What Does “State Change Failing Predicate” Mean?

Suppose the `orders` module publishes `OrderPlaced`. The `notifications` module receives that event and records notification preparation state:

```text
NO RECORD YET
      │
      ▼
  RECEIVED  ────> READY     (preparation succeeded)
      │
      └─────────> FAILED    (preparation failed)
```

A test wants to wait until the status equals `READY`:

```java
Predicate<NotificationState> isReady = state ->
        state != null
        && state.status() == PreparationStatus.READY;
```

`Predicate<T>` is a function accepting a value of type `T` and returning a `boolean`. Here, `isReady.test(state)` returns `true` only when the record exists **and** its status is `READY`.

If the listener:

- Has not created a record → supplier returns `null` → predicate `false`.
- Is still processing → status `RECEIVED` → predicate `false`.
- Completed → status `READY` → predicate `true`.
- Encountered an error → status `FAILED` → predicate stays `false`.

If the predicate only accepts `READY`, an explicitly recorded `FAILED` state still causes the test to **wait until timeout**. Therefore, when analyzing failures you need to know **what value is actually being observed**, not just that the test waited too long.

### 1.1. Components of a Wait Operation

| Component | Example | Responsibility |
| --- | --- | --- |
| **Stimulus** | Publish `OrderPlaced(orderId)` | Triggers the behavior under test |
| **Supplier** | `() -> store.findByOrderId(orderId).orElse(null)` | Reads the **fresh** state each time it is called |
| **Predicate** | `state != null && state.status() == READY` | Defines when the goal is considered met |
| **Verification** | Assert right `customerId`, template, status | Verifies payload and data once met |
| **Timeout** | Real time limit in the test | Prevents tests hanging if condition is never met |

**Key takeaway:** Reading a non-null or updated value does not mean that value **satisfies the predicate**. Conversely, a valid predicate with a supplier always returning a stale snapshot will also never complete.

## 2. Distinguishing Event-Wait Errors from State-Wait Errors

In Spring Modulith, `Scenario` supports wait styles matching different contracts:

| Consumer contract | Appropriate observation target |
| --- | --- |
| Listener publishes `NotificationPrepared` | `andWaitForEventOfType(NotificationPrepared.class)` |
| Listener updates `NotificationState` without emitting an outcome event | `andWaitForStateChange(…)` |
| Listener persists a JPA entity after commit | State/repository condition **re-read from an independent transaction** |
| Listener calls an email gateway | Verify gateway interaction or delivery outcome per contract |

Do not invent a `NotificationPrepared` event **solely to make testing easier to wait on** if the domain has no such event. Conversely, if the actual contract is an outcome event, waiting only on in-memory state will not prove the event was published.

### 2.1. Diagram for Finding the Broken Link

```mermaid
flowchart TD
    A["Scenario.stimulate()"] --> B{"OrderPlaced published?"}
    B -->|"No"| C["Check publisher/business branch"]
    B -->|"Yes"| D{"Listener in test context?"}
    D -->|"No"| E["Check module bootstrap/profile"]
    D -->|"Yes"| F{"Listener triggered and running?"}
    F -->|"No"| G["Check async/transaction/event type"]
    F -->|"Yes"| H{"State written/committed?"}
    H -->|"No"| I["Check exceptions, DB, and rollback"]
    H -->|"Yes"| J{"Supplier reads fresh value?"}
    J -->|"No"| K["Check ID/query/cache/transaction"]
    J -->|"Yes"| L{"Predicate returns true?"}
    L -->|"No"| M["Check status/predicate/data types"]
    L -->|"Yes"| N["Run assertions once condition is met"]
```

This workflow prevents repeatedly increasing timeouts when the issue is a wrong ID, wrong enum, or unbootstrapped listener.

## 3. Hands-On Example: Notification State After OrderPlaced

We use Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, and AssertJ. To focus on wait conditions, the demo repository is a `ConcurrentHashMap`; a later section explains the crucial differences when swapping in a database.

Example structure:

```text
src/main/java/com/example/shop/
├── ShopApplication.java              # @SpringBootApplication
├── orders/
│   └── OrderPlaced.java
└── notifications/
    ├── PreparationStatus.java
    ├── NotificationState.java
    ├── NotificationStore.java
    ├── NotificationPreparationListener.java
    └── NotificationAsyncConfiguration.java

src/test/java/com/example/shop/notifications/
    └── NotificationStateScenarioTests.java
```

In this example, the test sits inside the **event-receiving module** `notifications`. Placing an `@ApplicationModuleTest` only in `orders` and expecting the `notifications` listener to start automatically is not a safe assumption.

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

The Spring Modulith version should be managed via a BOM matching the application's Spring Boot version. Test APIs are illustrated using Spring Modulith's `Scenario` usage; verify exact method signatures if your project uses a different version.

### 3.1. Source Event from orders

File `src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, UUID customerId) {
}
```

`OrderPlaced` is a public event of the source module. The `notifications` listener imports this event via the public API; module relationship validity also requires `ApplicationModules.verify()`.

### 3.2. State to Observe

File `src/main/java/com/example/shop/notifications/PreparationStatus.java`:

```java
package com.example.shop.notifications;

public enum PreparationStatus {
    RECEIVED,
    READY,
    FAILED
}
```

File `src/main/java/com/example/shop/notifications/NotificationState.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record NotificationState(
        UUID orderId,
        UUID customerId,
        PreparationStatus status,
        String templateCode) {
}
```

This is an immutable snapshot. When the status transitions from `RECEIVED` to `READY`, the store replaces the old record with a new record. Hence, a variable holding the old record **does not mutate its status**; the supplier must perform a fresh lookup on every observation.

### 3.3. Thread-Safe Demo Store Within One JVM

File `src/main/java/com/example/shop/notifications/NotificationStore.java`:

```java
package com.example.shop.notifications;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class NotificationStore {

    private final ConcurrentMap<UUID, NotificationState> states =
            new ConcurrentHashMap<>();

    public void markReceived(UUID orderId, UUID customerId) {
        states.putIfAbsent(orderId, new NotificationState(
                orderId,
                customerId,
                PreparationStatus.RECEIVED,
                null));
    }

    public void markReady(UUID orderId, String templateCode) {
        states.computeIfPresent(orderId, (id, old) ->
                new NotificationState(
                        old.orderId(),
                        old.customerId(),
                        PreparationStatus.READY,
                        templateCode));
    }

    public void markFailed(UUID orderId) {
        states.computeIfPresent(orderId, (id, old) ->
                new NotificationState(
                        old.orderId(),
                        old.customerId(),
                        PreparationStatus.FAILED,
                        old.templateCode()));
    }

    public Optional<NotificationState> findByOrderId(UUID orderId) {
        return Optional.ofNullable(states.get(orderId));
    }

    public void remove(UUID orderId) {
        states.remove(orderId);
    }
}
```

The store uses `ConcurrentHashMap` so threads observe records via thread-safe map operations within the **same process**. This is an illustrative model and does not guarantee transactions or consistency across multiple application instances. Production may need a JPA repository, a unique constraint on `orderId`, and a dedicated retry/idempotency strategy.

### 3.4. Listener Updating State Asynchronously

File `src/main/java/com/example/shop/notifications/NotificationPreparationListener.java`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class NotificationPreparationListener {

    private final NotificationStore store;

    public NotificationPreparationListener(NotificationStore store) {
        this.store = store;
    }

    @Async
    @EventListener
    public void on(OrderPlaced event) {
        store.markReceived(event.orderId(), event.customerId());

        // In a real application, this step might load a template from the DB.
        store.markReady(event.orderId(), "ORDER_PLACED");
    }
}
```

File `src/main/java/com/example/shop/notifications/NotificationAsyncConfiguration.java`:

```java
package com.example.shop.notifications;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class NotificationAsyncConfiguration {
}
```

Thanks to `@EnableAsync`, the `@Async` listener can execute on an executor thread different from the test thread. `Scenario` must not assume the listener finished immediately after `publishEvent` returns.

**Important:** This listener **publishes no outcome event**. Therefore the consumer contract test must wait on **state**, not for an undeclared `NotificationPrepared`.

## 4. Standard Test: Fresh State Supplier and Explicit Predicate

File `src/test/java/com/example/shop/notifications/NotificationStateScenarioTests.java`:

```java
package com.example.shop.notifications;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class NotificationStateScenarioTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    NotificationStore store;

    @Test
    void waitsUntilNotificationIsReady(
            Scenario scenario,
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        try {
            scenario.stimulate(() ->
                            publisher.publishEvent(
                                    new OrderPlaced(orderId, customerId)))
                    .andWaitForStateChange(
                            () -> store.findByOrderId(orderId)
                                    .orElse(null),
                            state -> state != null
                                    && state.status()
                                       == PreparationStatus.READY)
                    .andVerify(state -> {
                        assertThat(state).isNotNull();
                        assertThat(state.orderId()).isEqualTo(orderId);
                        assertThat(state.customerId())
                                .isEqualTo(customerId);
                        assertThat(state.templateCode())
                                .isEqualTo("ORDER_PLACED");
                    });

            assertThat(events.ofType(OrderPlaced.class)
                    .matching(e -> orderId.equals(e.orderId())))
                    .hasSize(1);
        } finally {
            store.remove(orderId);
        }
    }
}
```

### 4.1. Reading Each Part of the DSL

```java
scenario.stimulate(() -> publisher.publishEvent(source))
        .andWaitForStateChange(
                () -> store.findByOrderId(orderId).orElse(null),
                state -> state != null && state.status() == READY)
        .andVerify(state -> assertThat(state.orderId()).isEqualTo(orderId));
```

The snippet above is **abbreviated for illustration**, assuming `source` and `READY` are declared or statically imported. Each piece has a specific role:

- `stimulate(…)`: places the action **inside** the test orchestration mechanism.
- Supplier `() -> store.findByOrderId(orderId).orElse(null)`: performs **a fresh read** each time it is evaluated.
- Predicate: satisfied only when the record exists and `status == READY`.
- `andVerify(…)`: verifies the **contents** once the condition has been met.

API signatures and timeout configuration can vary across Spring Modulith versions; if using a version with a different DSL, apply the matching state/predicate overload provided. The essential principle remains **waiting on a condition evaluated against freshly re-read state**, not merely waiting for the supplier to return any non-null object.

### 4.2. Why Not Pass an Unfiltered Optional and Assert Later?

A snippet prone to semantic errors:

```java
.andWaitForStateChange(() -> store.findByOrderId(orderId))
    // Cannot assume whether the API treats Optional.empty() as satisfied or not
    // without knowing the exact predicate/semantics used by the test.
```

`Optional.empty()` is still **a non-null object**. Depending on the API/default predicate, observing an `Optional` may **not be equivalent** to waiting for "the record exists". The explicit approach is:

```java
.andWaitForStateChange(
        () -> store.findByOrderId(orderId).orElse(null),
        state -> state != null
                && state.status() == PreparationStatus.READY)
```

Here the success condition lives explicitly in the test, independent of guessing whether `Optional.empty()` counts as "state changed".

### 4.3. Why Combine with PublishedEvents?

`Scenario` waiting for `READY` state only proves **the state condition was observed**. If a test accidentally reuses leftover data from a prior run, the state might already be `READY` before the new stimulus executes. Using a random `orderId` and `PublishedEvents` to verify the **source event** ties the test to the exact transaction.

Even so, `PublishedEvents` seeing `OrderPlaced` does not prove the listener succeeded. The state predicate and verification provide the complementary evidence about the consumer.

## 5. Common Bug: Supplier Captures a Stale Snapshot

This mistake is especially easy to make when state is an immutable record or DTO.

**Wrong:**

```java
NotificationState before =
        store.findByOrderId(orderId).orElse(null);

scenario.stimulate(() -> publisher.publishEvent(source))
        .andWaitForStateChange(
                () -> before,
                state -> state != null
                        && state.status() == PreparationStatus.READY);
```

The supplier `() -> before` **always returns the exact variable captured before the stimulus**, never reading `store` again. If `before == null`, the condition stays false forever; if it held `RECEIVED`, it stays `RECEIVED` even after the map contains the new `READY` record.

**Right:**

```java
scenario.stimulate(() -> publisher.publishEvent(source))
        .andWaitForStateChange(
                () -> store.findByOrderId(orderId).orElse(null),
                state -> state != null
                        && state.status() == PreparationStatus.READY);
```

The wrong/right snippets illustrate part of the DSL; in a real test, chain `andVerify(…)` to verify values. General rule:

> The state supplier must **read fresh data** on every poll, never closing over an old snapshot inside the lambda.

### 5.1. A Supplier Calling a Cached Service Can Also Return Stale State

A supplier that looks like it is re-querying:

```java
() -> cachedView.getStatus(orderId)
```

may still read from a `cachedView` holding an uninvalidated snapshot. When the listener updates the underlying database or map, the supplier keeps returning the stale value. Identify **which datastore is being queried** and how caches are refreshed.

With JPA, a first-level persistence context, an overly long test transaction, or a second-level cache can stop loaded entities from refreshing as expected. Do not assume adding more polling automatically bypasses caching.

## 6. Predicate Always False Even Though State Updated

### 6.1. Wrong Target Status

The listener actually transitions:

```text
RECEIVED -> READY
```

Yet the predicate asks for:

```java
state -> state != null
        && state.status() == PreparationStatus.FAILED
```

This is an **expectation error**. Polling more times will never solve it. Cross-check the listener's contract before changing the predicate.

### 6.2. Comparing the Wrong ID or Field

```java
state -> state != null
        && customerId.equals(state.orderId())
        && state.status() == PreparationStatus.READY
```

If `customerId` and `orderId` are two different UUIDs, the predicate fails even when the right state exists. Filter records by `orderId` and assert `customerId` inside `andVerify(…)` so data mismatches are easy to spot.

### 6.3. Comparing Strings with == Instead of equals

**Wrong:**

```java
state -> state != null && state.templateCode() == "ORDER_PLACED"
```

**Right:**

```java
state -> state != null
        && "ORDER_PLACED".equals(state.templateCode())
```

In Java, `==` on `String` compares **reference identity**, not contents. For `enum` values, using `==` as in the sample is appropriate.

### 6.4. Unexpected Status That Goes Unobserved

If the listener has a failure path:

```java
try {
    store.markReady(orderId, templateCode);
} catch (RuntimeException ex) {
    store.markFailed(orderId);
}
```

then `status == READY` remains false forever when the final status is `FAILED`. The test will wait until timeout, even though data **already changed** from `RECEIVED` to `FAILED`.

Clarify:

- Is `FAILED` an officially recognized terminal status in business logic?
- On `FAILED`, should the system retry or fail fast?
- Is the test checking "processing finished" or "processing succeeded"?

## 7. Detecting FAILED Early with a Terminal-State Predicate

A useful strategy is separating the **wait termination condition** from the **assertion success condition**.

Instead of waiting solely for `READY`, wait for a **terminal status**:

```java
scenario.stimulate(() ->
                publisher.publishEvent(
                        new OrderPlaced(orderId, customerId)))
        .andWaitForStateChange(
                () -> store.findByOrderId(orderId).orElse(null),
                state -> state != null
                        && (state.status() == PreparationStatus.READY
                            || state.status() == PreparationStatus.FAILED))
        .andVerify(state -> {
            assertThat(state.status())
                    .as("notification preparation must succeed")
                    .isEqualTo(PreparationStatus.READY);
            assertThat(state.templateCode())
                    .isEqualTo("ORDER_PLACED");
        });
```

With this pattern:

- If `READY` → wait finishes, assertion passes when payload is valid.
- If `FAILED` → wait finishes **as soon as the terminal state appears**, assertion fails with a clear message.
- If stuck at `RECEIVED` or missing → timeout now meaningfully signals "never reached a terminal milestone".

**This is a contract-driven choice**, not a blanket rule for every state machine. If the system has other terminal states like `CANCELLED`, `EXPIRED`, or `SKIPPED`, include them in the termination predicate according to business semantics.

### 7.1. Transient States Can Be Missed by Polling

Suppose processing advances very quickly:

```text
RECEIVED -> READY -> SENT
```

If a test polls periodically and only accepts `READY` literally, it might observe `RECEIVED` on one poll and `SENT` on the next. The predicate `status == READY` is never `true` even though the system **passed through** `READY`.

Ways to handle this:

1. If the contract is "reached **at least `READY`**", define the state ordering explicitly and accept `READY` or `SENT`.
2. If you must prove *the `READY` transition occurred*, use a durable event/audit record/transition history instead of reading only current state.
3. If only the final outcome matters, wait for the final business state `SENT`.

Do not crank up polling frequency indefinitely to catch a fleeting state; that is unreliable evidence.

## 8. Error: Listener Not in @ApplicationModuleTest Context

An `@ApplicationModuleTest` for `orders` typically bootstraps only the `orders` module, while the listener handling `OrderPlaced` lives in `notifications`.

```text
Test placed in orders:
  OrderPlaced source event        [may have published]
  NotificationPreparationListener [unlikely bootstrapped]

=> NotificationStore has no record
=> supplier returns null
=> predicate stays false
```

This is a **setup/scope error**, not a status comparison bug.

### 8.1. DIRECT_DEPENDENCIES Does Not Default to Pulling Downstream Consumers

`@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` starts modules that **the module under test directly depends on**. If `notifications` imports the public event `orders.OrderPlaced`, the static dependency direction is:

```text
notifications -> orders
```

Here `notifications` is a **dependent/consumer** of `orders`, not a dependency of `orders`. Setting `DIRECT_DEPENDENCIES` on a test inside `orders` does not guarantee the `notifications` listener is loaded. Nor does `ALL_DEPENDENCIES` load unrelated modules or downstream consumers.

Options:

- Test producer `orders` independently using `PublishedEvents` to verify `OrderPlaced`.
- Test consumer `notifications` independently by firing the public event as stimulus and waiting on state.
- Use an integration test bootstrapping both producer and consumer when testing the end-to-end flow.

If you want to test `NotificationStore` yet `NotificationPreparationListener` is absent from the context, fix the test scope or registration first — never alter the predicate to fake a pass.

### 8.2. Checking Listener Registration

Questions to answer:

1. Does the listener have `@Component`/`@Service` and reside in a bootstrapped module?
2. Does the method have `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` matching the event type?
3. Was the bean excluded by `@Profile`/`@ConditionalOnProperty`?
4. Is `@EnableAsync` enabled if `@Async` is used?
5. Did the listener instantiate cleanly with all of its dependencies?

Not every absent listener triggers `NoSuchBeanDefinitionException`: a publisher can publish events cleanly without injecting any listeners.

## 9. Transaction Error: State Uncommitted so Test Cannot See It

For production code using JPA, what you usually need to observe is **committed state**, not data living inside the persistence context of an unfinished transaction.

### 9.1. Four Timing Cases

| Situation | Could source event be published? | Does listener run? | Does test from another tx see state? |
| --- | --- | --- | --- |
| Event published in open transaction | Yes | `AFTER_COMMIT` not yet run | Cannot see uncommitted changes |
| Source transaction commits | Yes | Post-commit listener can trigger | Sees state only after listener commits its write |
| Source transaction rolls back | May be recorded by `PublishedEvents` | `AFTER_COMMIT` does not run | No post-commit side effects |
| Event published outside tx with `fallbackExecution = false` | Yes | Post-commit `@TransactionalEventListener` not triggered | No state written by that listener |

`@TransactionalEventListener(phase = AFTER_COMMIT)` processes events after the transaction commits; if there is no active transaction, the default mechanism does not execute post-commit callbacks. `@ApplicationModuleListener` must also be evaluated against the transaction/async semantics of your version.

### 9.2. @Transactional Tests with Default Rollback

A case prone to timeouts:

```java
@Transactional
@Test
void waitsForAfterCommitState(Scenario scenario) {
    // If the stimulus participates in the test's transaction,
    // the AFTER_COMMIT callback has had no chance to run while waiting.
}
```

In Spring Test, a test method's transaction usually rolls back after the test ends. Waiting for an `AFTER_COMMIT` listener **inside** an open transaction is usually a setup flaw.

### 9.3. Separating Stimulus Transaction Commit

For integration tests with a `PlatformTransactionManager`:

```java
TransactionTemplate tx = new TransactionTemplate(
        transactionManager);

scenario.stimulate(() ->
                tx.executeWithoutResult(status ->
                        publisher.publishEvent(
                                new OrderPlaced(orderId, customerId))))
        .andWaitForStateChange(
                () -> notificationRepository
                        .findByOrderId(orderId).orElse(null),
                state -> state != null
                        && state.getStatus() == PreparationStatus.READY)
        .andVerify(state ->
                assertThat(state.getCustomerId())
                        .isEqualTo(customerId));
```

This snippet illustrates an **integration test body**; `transactionManager`, `notificationRepository`, `publisher`, `scenario`, IDs, and repository entities must be provided by your application. Import `TransactionTemplate`, AssertJ, and the enum. Do not wrap the entire test in another transaction and assume `TransactionTemplate` with `REQUIRED` propagation commits independently; by default it joins the existing transaction.

If the listener writes to the database in its own transaction, the wait condition must read after the listener commits. For post-commit listeners, do not write data relying on the already-completed transaction without understanding resources/propagation; explicitly establish an appropriate new transaction for writes.

### 9.4. Flush Does Not Mean Commit

`entityManager.flush()` pushes SQL statements to the database yet **does not commit the transaction**. A test thread in another transaction may still not see that data under standard isolation levels.

If the supplier queries a repository reading from a cached persistence context, it might also observe records differing from a fresh reader's snapshot. So before "fixing" a predicate, check:

- Which transaction writes the data?
- Did the write succeed and commit?
- Which transaction/persistence context is the supplier using?
- What are the isolation level, caching, and refresh timing?
- Are the right ID and repository being used?

## 10. Error in Worker Thread: State Stuck at RECEIVED

When an `@Async` listener throws an exception after `markReceived` but before `markReady`, the store may remain at `RECEIVED`.

```java
@Async
@EventListener
public void on(OrderPlaced event) {
    store.markReceived(event.orderId(), event.customerId());

    // Example failure caused by a missing template.
    String template = templateService.requiredTemplate(
            "ORDER_PLACED");

    store.markReady(event.orderId(), template);
}
```

This snippet illustrates a listener with a `templateService` dependency. If `requiredTemplate(…)` throws:

- `PublishedEvents` may still show `OrderPlaced`.
- `RECEIVED` state is present and readable by the supplier.
- Predicate `status == READY` stays `false`.
- The test times out even though the true cause is an exception inside the listener.

With a `void @Async` listener, the exception does not necessarily propagate back to the thread calling `publishEvent`. You must inspect logs, executor exception handlers, publication registry, or an explicitly designed `FAILED` status.

### 10.1. Logging Progress by Correlation Key

Minimum logs should show:

```text
order.placed       orderId=<id> type=OrderPlaced
notification.start orderId=<id>
notification.state orderId=<id> status=RECEIVED
notification.error orderId=<id> reason=TemplateNotFound
notification.state orderId=<id> status=FAILED
```

This is a **suggested log template**, not actual test output. Use correlation IDs and technical details; never put personal data or secrets in logs. Having progress logs distinguishes a missing listener from a listener that started and failed.

### 10.2. Event Publication Registry Is Not Repository State

When using Spring Modulith's Event Publication Registry, an event can have publication targets tracked per listener. A registry record being pending or completed is evidence about **the event processing lifecycle** per the registry mechanism, not that `NotificationState` in the repository holds `READY`.

Do not conclude "registry completed so the database must have committed READY" without knowing the processing order and transactions. Conversely, `NotificationState` being `READY` does not on its own prove a broker delivered a message to an external system.

## 11. Predicate Failures from System Time and Auxiliary Data

A predicate checking more than an enum can fail due to time:

```java
state -> state != null
        && state.status() == PreparationStatus.READY
        && state.updatedAt().isAfter(Instant.now().minusSeconds(1))
```

This snippet illustrates what happens if `NotificationState` carries `updatedAt`. Conditions relying on `Instant.now()` make tests flaky: outcomes depend on thread latency, CI load, and read timing.

Fixes:

1. Check only `status == READY` if that is the contract to prove.
2. If timestamps are part of the contract, inject `java.time.Clock` into producer/consumer and use `Clock.fixed` in tests.
3. If checking duration between source and target states, compare two timestamps with the **same semantics**.
4. Never use `Thread.sleep` to make timestamps "old enough" or "new enough".

**Business clock** and **state-wait timeout** are two separate concerns: a fixed clock does not make schedulers or worker threads run faster.

## 12. Using Awaitility to Isolate Predicate Errors from Scenario

In some projects, you may need to verify repository state outside `Scenario`, or a Spring Modulith version may offer a different state-waiting API. Awaitility can serve as a bounded wait condition:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            var state = store.findByOrderId(orderId);

            assertThat(state).isPresent();
            assertThat(state.orElseThrow().status())
                    .isEqualTo(PreparationStatus.READY);
        });
```

This is a **test snippet** requiring `store`, `orderId`, and the appropriate Awaitility dependency. If not already on the classpath, use what your starter/test environment provides or declare it explicitly.

Debugging advantage: the assertion repeats over time and the final failure message usually reports the actual observed value (e.g., expected `READY` but was `RECEIVED`). Still:

- Do not publish the stimulus **before** setting up observation in a racy way if the test relies on synchronizing with the result.
- Do not wait for a state that business logic never produces.
- Do not use Awaitility to mask transaction boundary issues when the repository lacks committed data.
- Keep timeouts finite and test data isolated.

### 12.1. Unit Testing the Predicate as a Pure Function

To avoid waiting multiple seconds whenever a condition is wrong, unit-test the predicate directly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import java.util.function.Predicate;
import org.junit.jupiter.api.Test;

class ReadyPredicateTests {

    private final Predicate<NotificationState> ready =
            state -> state != null
                    && state.status() == PreparationStatus.READY;

    @Test
    void rejectsNullAndIntermediateStates() {
        UUID id = UUID.randomUUID();
        UUID customer = UUID.randomUUID();

        var received = new NotificationState(
                id, customer, PreparationStatus.RECEIVED, null);

        assertThat(ready.test(null)).isFalse();
        assertThat(ready.test(received)).isFalse();
    }

    @Test
    void acceptsReadyState() {
        UUID id = UUID.randomUUID();
        UUID customer = UUID.randomUUID();

        var state = new NotificationState(
                id, customer, PreparationStatus.READY, "ORDER_PLACED");

        assertThat(ready.test(state)).isTrue();
    }
}
```

This unit test does not verify events/async/transactions; it only proves the predicate logic **returns the right boolean** for chosen inputs. Pairing fast predicate unit tests with a state-waiting integration test reveals whether the bug lies in the **condition** or in **actual data never reaching that condition**.

## 13. Diagnostic Matrix: Supplier, Predicate, or Listener?

| Observation while debugging | Priority cause | Appropriate action |
| --- | --- | --- |
| Supplier always returns `null` | No record written, wrong ID, missing listener, rollback | Check source event, listener registration, query |
| Supplier always returns `RECEIVED` | Listener stopped/failed before READY, stale snapshot/cache | Check logs/executor, verify supplier re-reads fresh data |
| Supplier sees `FAILED` | Business/technical processing error, predicate only accepts READY | Wait for terminal state and fail with clear cause |
| Supplier sees `READY` yet wait still times out | Predicate wrong ID/field/type or reading different snapshot | Unit-test predicate, log evaluation results |
| Briefly `READY` then `SENT` | Polling missed transient state | Wait for terminal state or audit transition |
| `PublishedEvents` lacks `OrderPlaced` | Publisher did not emit event | Fix stimulus/business branch |
| Event exists, listener absent from context | Test placed in wrong module | Test consumer or multi-module integration |
| `AFTER_COMMIT` listener never runs | Test rolled back / published outside transaction | Use real committed transaction |
| Listener writes DB yet test cannot see it | Uncommitted / isolation / cache | Check read/write boundaries, fresh query |
| `@Async` exception, publisher still returns | Worker error did not propagate to test thread | Logs, handler, FAILED state, registry |
| Passes on laptop, fails in CI | Race, short timeout, shared data, wall clock | Unique IDs, wait conditions, data isolation |
| `ApplicationModules.verify()` fails | Invalid dependency/named interface/cycle | Refactor architecture, do not edit predicate |

### 13.1. Watch Out for Shared Test Data

`@ApplicationModuleTest` typically caches test contexts. If `NotificationStore` is a singleton in the context, tests may share the same map. Choose unique `orderId`s, clean up by ID, and avoid letting parallel tests mutate each other's records.

In the example, `finally { store.remove(orderId); }` cleans up after the condition is observed or fails. However, if an async listener keeps running after a timeout, it **can re-insert** state after cleanup. For production-grade tests, use isolated scopes/fixtures, properly reset test databases, or manage worker lifecycles to prevent state leakage across tests.

Never rely on JUnit execution order or scheduler timing to make tests pass.

## 14. Debugging Workflow in Projects and CI

### Step 1 — Record the Exact Predicate and Observed Target

For example:

```text
Target entity: NotificationState
Correlation key: orderId = <uuid>
Supplier: findByOrderId(orderId) -> state/null
Predicate: state != null && status == READY
Observed value: RECEIVED (if evidence exists)
```

Do not write only "Scenario timeout"; the information above states **what was being waited on**.

### Step 2 — Prove the Publisher Actually Emits the Event

In a publisher test, use `PublishedEvents` to check `OrderPlaced` by `orderId`, payload, and publish count. If no event exists, fix the business branch first.

### Step 3 — Check Module and Listener

Check which module the test sits in, whether `NotificationPreparationListener` is in bootstrap scope, whether `@Profile`/`@Conditional` excluded the bean, and whether the method accepts the exact event type.

### Step 4 — Verify the State Supplier Reads Fresh Data

Avoid snapshots captured outside the lambda, queries missing `orderId` filters, and unrefreshed caches. If using JPA, inspect transactions/isolation rather than merely increasing polling.

### Step 5 — Unit-Test the Predicate

Feed `null`, `RECEIVED`, `READY`, `FAILED`, and mismatched IDs into the predicate. If expected logic is wrong, fix the assertion/contract first.

### Step 6 — Inspect Exceptions and Transactions

Search logs by correlation ID; check if `@Async` threw an error, whether `AFTER_COMMIT` committed, and whether the DB committed the state. If a `FAILED` state exists, treat it as diagnostic data rather than waiting blindly for timeout.

### Step 7 — Pick the Right Wait Point

If the listener emits a meaningful outcome event, wait for the event. If it only updates state, wait on the repository/store. With `READY/FAILED` terminal states, wait for either and then assert the successful outcome.

### Step 8 — Re-run the Smallest Test and Quality Gates

The commands below are for reference **when test execution is permitted in the project**, not results executed in this lesson:

```bash
./mvnw -Dtest=NotificationStateScenarioTests test
```

```bash
./gradlew test --tests "com.example.shop.notifications.NotificationStateScenarioTests" --stacktrace
```

After fixing, re-run `ApplicationModules.verify()` and database/transaction integration tests if changes touched them.

### 14.1. Bug Report Template

```text
Failure: state change did not satisfy predicate
Test: NotificationStateScenarioTests
Module under test: notifications
Stimulus: orders.OrderPlaced
Correlation key: orderId = <uuid>
Source event present: yes/no
Listener present/started: yes/no/unknown
Latest observed state: null/RECEIVED/READY/FAILED
Predicate expectation: status == READY
Transaction commit: yes/no/not applicable/unknown
Root cause: <verified or still a hypothesis>
Fix: <minimal change>
Validation: <actual re-run test results, if any>
```

A good report **does not claim verified** for things that are still guesses. If state logs are unavailable, write `unknown` and add instrumentation in the right place.

## 15. Distinguishing State Assertions from Module Architecture

Spring Modulith verifies architectural boundaries with `ApplicationModules.verify()`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void applicationModulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the root `@SpringBootApplication` class in the sample app. The test above does not wait on state or start listeners; it checks the dependency graph and module API rules.

For the example where `notifications` imports `orders.OrderPlaced`:

- `ApplicationModules.verify()`: checks whether the consumer's dependency on the public event is allowed and cycle-free.
- `@ApplicationModuleTest`: checks that the context contains the listener and required dependencies.
- `PublishedEvents`: checks that the publisher emits the source event properly.
- `Scenario` with a state predicate: checks that the outcome is observed within the deadline.
- Repository/integration tests: check committed data and concurrency if required by the contract.

Passing an architecture test **does not prove** state will become `READY`; passing a state test does not prove the consumer avoids importing internal classes of another module. Both quality gates must be maintained.

## 16. Anti-Patterns to Avoid

| Anti-pattern | Why it is harmful | Replace with |
| --- | --- | --- |
| `Thread.sleep(1000)` then asserting state | Depends on CI speed, racy | Condition wait with timeout |
| Supplier returning snapshot captured before stimulus | Never sees new records | Re-query on every evaluation |
| Waiting for Optional non-null | `Optional.empty()` does not mean data exists | Explicit entity/status predicate |
| Predicate using wrong ID | Valid state gets rejected | Stable correlation key |
| Comparing `String` with `==` | Compares references, not content | `Objects.equals` or `String.equals` |
| Waiting only for READY when FAILED is a valid terminal state | Timeout hides specific failure | Wait for READY/FAILED then assert READY |
| Waiting for fleeting READY state | Polling can miss it | Wait for invariant/terminal state or audit |
| Raising timeout indefinitely | Masks listener/transaction bugs | Find the first missing link |
| `DIRECT_DEPENDENCIES` on publisher to load all consumers | Wrong direction in dependency graph | Test in consumer or multi-module integration |
| `@Transactional` rollback test waiting for AFTER_COMMIT | No commit to trigger callback | Commit stimulus properly |
| Assuming `flush()` means commit | Other readers cannot see data yet | Check commit/isolation |
| Inferring DB persistence from `PublishedEvents` | Publishing does not guarantee persistence | Poll repository post-commit |
| Mocking the listener under test | Test bypasses real behavior | Mock boundaries outside scope |
| Dropping `ApplicationModules.verify()` because state tests pass | Drops invalid dependency checks | Keep both gates in CI |

## 17. CI Quality Gates: From Architecture to Durable State

A pipeline in the **Spring Modulith Verification & Testing** module should verify across layers:

| Gate | What it guards | Example failure |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(…).verify()` | Cycles, unexposed API access, allowedDependencies |
| **Publisher contract** | `@ApplicationModuleTest` + `PublishedEvents` | Missing or duplicate `OrderPlaced` |
| **Predicate unit test** | State predicate | Null, enum, ID, String comparison bugs |
| **Consumer state test** | `Scenario.andWaitForStateChange(…)` | READY not reached due to listener/state |
| **Transaction integration** | `AFTER_COMMIT`, rollback, transaction reader | Uncommitted or invisible state |
| **Database integration** | JPA/repositories, migrations, side effects | Wrong record, non-durable, constraint error |
| **End-to-end integration** | Real publisher + consumer, external infra if needed | Flow fails to complete per contract |

Helpful practices:

1. **Keep tests small:** predicate unit tests run fast; consumer tests wait on state with finite timeouts.
2. **Use unique correlation IDs:** prevent tests from reading stale data or another worker's data.
3. **Isolate test data:** especially when Spring contexts are cached and listeners run asynchronously.
4. **Avoid wall-clock coupling:** use a controllable `Clock` for business timestamps.
5. **Run integration tests with real infrastructure:** matching database, transaction manager, and module scope.
6. **Preserve full logs and exceptions:** on timeout, check the last observed state and why the predicate returned false.
7. **Never silence failures by removing assertions:** quality gates must enforce real business contracts.

## 18. Practice Exercises

Using `OrderPlaced`, `NotificationPreparationListener`, and `NotificationStateScenarioTests`:

1. **Happy path:** publish an event with a new `orderId`, wait for `NotificationState.status == READY`, and verify `customerId` and template.
2. **Snapshot bug:** read a `NotificationState` before the stimulus and write a supplier returning only that variable. Explain why polling never sees the updated map.
3. **Wrong predicate:** replace `READY` with `FAILED` and predict the test will wait until timeout if the listener always succeeds.
4. **Wrong string comparison:** write a predicate using `templateCode() == "ORDER_PLACED"`. Explain why you must not rely on String interning.
5. **Wait on terminal state:** change the condition to `READY || FAILED`, then assert `READY`; simulate a failure path producing `FAILED` so the test fails early with a clear message.
6. **Transient state:** extend the enum with `SENT`, simulate `RECEIVED → READY → SENT`; show why polling only `READY` can miss the transition.
7. **Missing listener:** remove `@Component` or move the test to `orders` `STANDALONE`, and explain why the supplier returns `null`.
8. **Async listener failure:** throw an exception after `markReceived`; observe state stuck at `RECEIVED` and locate the exception in worker logs.
9. **AFTER_COMMIT:** change the listener to a transactional event listener; test publishing outside a transaction, rollback, and real commit. Contrast the outcomes.
10. **Persistence:** replace `NotificationStore` with a JPA repository; write a state predicate reading the record **post-commit**, accounting for the persistence context cache.
11. **Two concurrent orders:** create two distinct `orderId`s and ensure the supplier never reads the other order's status by mistake.
12. **Predicate unit test:** test `null`, `RECEIVED`, `READY`, `FAILED` without starting a Spring context.
13. **Architecture gate:** run `ApplicationModules.verify()` and verify `notifications` only imports `orders`'s public event API.
14. **CI:** build a diagnostic matrix for every state-wait timeout: publisher, listener, transaction, supplier, predicate, DB.

**Completion criteria:** the learner states accurately *what the supplier is reading*, *what the predicate requires*, *what the actual state is*, and explains why they do not match. Tests avoid arbitrary sleeps, detect `FAILED` early, and never confuse in-memory state with committed database data.

## 19. Self-Check Questions

**Question 1.** `Scenario` waits for `status == READY`, yet the supplier always returns `null`. Should you change the predicate to `state == null` to pass the test?

**Answer:** No. You must determine why no state exists: publisher did not emit, listener is missing from context, wrong `orderId`, error, or uncommitted transaction. Changing the predicate breaks the contract.

**Question 2.** How does `() -> before` differ from `() -> store.findByOrderId(orderId).orElse(null)`?

**Answer:** The first lambda returns a captured snapshot and never refreshes; the second re-reads from the store on every evaluation and can observe updates.

**Question 3.** The supplier returns `FAILED`, yet the predicate only accepts `READY`. Does the timeout prove the listener did not run?

**Answer:** No. The listener likely ran and wrote `FAILED`. Wait for terminal states and assert the success outcome to fail fast with a clear cause.

**Question 4.** Why is `Optional.empty() != null` insufficient to conclude a repository contains a record?

**Answer:** `Optional.empty()` is an object containing no value. The predicate must check `isPresent()` and the inner status, or the supplier must convert absence to `null` before explicit checks.

**Question 5.** State transitions very quickly through `RECEIVED → READY → SENT`. Can a test polling only `READY` time out even when processing succeeded?

**Answer:** Yes. Polling can miss a brief intermediate state. Wait on an invariant or terminal state, or record transitions via events/audits if required by the contract.

**Question 6.** `PublishedEvents` has one `OrderPlaced`, yet state stays `RECEIVED`. What does that prove?

**Answer:** It only proves the source event published; the consumer may have stopped before `READY`, thrown an exception, or data visibility is delayed. Inspect the listener and state source.

**Question 7.** `entityManager.flush()` was called. Why might a test from another transaction still not see `READY`?

**Answer:** Flushing does not commit the transaction; visibility also depends on isolation and caching. Tests must observe post-commit data per contract.

**Question 8.** If `ApplicationModules.verify()` passes, is the state predicate guaranteed to succeed?

**Answer:** No. Architecture checks do not verify runtime listeners, transactions, or data. Dedicated module/state/integration tests are required.

**Question 9.** Why shouldn't you raise the timeout if the supplier always queries the wrong `orderId`?

**Answer:** The condition can never be satisfied because the test is reading the wrong record; waiting longer does not fix the query or correlation key.

## Conclusion

**State change failing predicate errors** should be diagnosed by locating the **first data milestone not meeting the contract**. Check the source event with `PublishedEvents`, confirm the listener is in the right `@ApplicationModuleTest` context and triggered, then separate two questions: **is the supplier reading fresh state?** and **does the predicate accept the intended target state?**. With `@Async` and `AFTER_COMMIT`, inspect exceptions, commits, and database visibility; when state has `READY/FAILED` outcomes, wait on terminal states then assert success to reduce ambiguous timeouts. Combining `Scenario`, standalone predicate tests, `ApplicationModules.verify()`, and integration tests in CI catches event-processing regressions while preserving Spring Modulith architectural boundaries.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Asynchronous Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
- [Spring Framework Reference — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage)
