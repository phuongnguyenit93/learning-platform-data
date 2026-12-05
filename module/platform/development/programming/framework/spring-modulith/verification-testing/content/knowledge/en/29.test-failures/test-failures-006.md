# Scenario Not Receiving Events Errors

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, a test using `Scenario` can fail because **the expected event is not observed within the wait time**. That alone is not enough to conclude Spring Modulith "dropped the event": the cause may lie in the publisher, `@ApplicationModuleTest` scope, the listener, transaction boundaries, the `matching(…)` condition, an asynchronous error, or the exact timing when the test begins observing.

This lesson helps you:

- Distinguish **source event published**, **listener invoked**, **outcome event published**, and **side effects committed**.
- Read the symptom of `Scenario` not receiving an event to pinpoint the **broken link**, rather than merely increasing the timeout.
- Use `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario.stimulate(…).andWaitForEventOfType(…).matching(…).toArriveAndVerify(…)` for their proper purposes.
- Understand why a test in the `orders` module might not start a listener belonging to the `notifications` module; choose tests inside the consumer module or integration tests spanning the needed modules.
- Properly handle `@Async`, `@TransactionalEventListener(phase = AFTER_COMMIT)`, and `@ApplicationModuleListener` scenarios.
- Write tests with a **correlation key**, an observable completion condition, and a finite timeout, without relying on `Thread.sleep(…)`.
- Distinguish `Scenario` failures from `ApplicationModules.verify()`, `ApplicationContext` errors, and repository/JPA errors.
- Combine module tests, event assertions, and CI quality gates to prevent regressions.

## 1. When Do We Say “Scenario Did Not Receive an Event”?

Suppose the `orders` module publishes `OrderPlaced` and the `notifications` module listens to prepare a notification. Upon completion, the listener publishes `NotificationPrepared`.

```text
Order service
    └── publish OrderPlaced              [source event]
           └── NotificationListener      [consumer]
                  ├── create NotificationDraft
                  └── publish NotificationPrepared  [outcome event]
```

The test wants to know **the listener prepared the notification**, so it waits for `NotificationPrepared` rather than merely counting `OrderPlaced`:

```java
scenario.stimulate(() -> publisher.publishEvent(
                new OrderPlaced(orderId, customerId)))
        .andWaitForEventOfType(NotificationPrepared.class)
        .matching(e -> orderId.equals(e.orderId()))
        .toArriveAndVerify(e ->
                assertThat(e.customerId()).isEqualTo(customerId));
```

This snippet is **a test body**, assuming a `publisher` bean, `Scenario`, ID variables, and AssertJ imports already exist. `Scenario` orchestrates triggering an action and waiting for an event condition via the Spring Modulith Test API.

If the wait expires without a matching `NotificationPrepared`, there are multiple hypotheses:

1. `OrderPlaced` was never published.
2. `OrderPlaced` was published, yet the listener is not in the test `ApplicationContext`.
3. The listener is present, yet does not match the published event type.
4. The listener requires a transaction commit, while the test rolls back or publishes outside a transaction.
5. The listener was invoked, yet threw an exception or stopped before publishing the outcome event.
6. The outcome event was published, yet had a **different `orderId`** so it missed the predicate.
7. The outcome event is a different type, or the test waited for the source event by mistake.
8. The listener succeeded, yet has no contract to "publish an outcome event" at all.
9. The event arrived after the timeout due to slow/stalled executor/DB/broker.

**A timeout is a symptom of an unmet condition, not the diagnosis itself.**

## 2. Four Milestones to Verify Independently

| Milestone | Reasonable evidence | What remains unproven |
| --- | --- | --- |
| **Source published** | `PublishedEvents.ofType(OrderPlaced.class)` by `orderId` | Consumer processed it |
| **Listener triggered** | Log/spy in listener or trace with correlation ID | Listener completed successfully |
| **Listener reached business milestone** | `Scenario` observes `NotificationPrepared` | Database transaction committed if event was published pre-commit |
| **Durable side effects** | Repository reads result after commit | Broker/email delivered to external system, if any |

```mermaid
sequenceDiagram
    participant Test as JUnit / Scenario
    participant Pub as ApplicationEventPublisher
    participant Rec as NotificationListener
    participant Store as NotificationStore

    Test->>Pub: publish OrderPlaced(orderId)
    Note over Test,Pub: PublishedEvents can observe source event
    Pub-->>Rec: Dispatch / schedule callback
    Pub-->>Test: Stimulus returns
    Note over Test,Rec: If async, listener may still be running
    Rec->>Store: Write NotificationDraft
    Rec->>Pub: publish NotificationPrepared(orderId)
    Pub-->>Test: Scenario observes outcome event
    Test->>Test: Verify payload and side effects
```

When `Scenario` reports no `NotificationPrepared`, do not rush to edit `OrderPlaced` logic. Inspect **each milestone** in order and locate the first one lacking evidence.

### 2.1. Do Not Wait for the Source Event When the Goal Is Listener Completion

```java
scenario.stimulate(() -> orders.place(orderId))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify(e -> { /* ... */ });
```

If `orders.place(…)` genuinely publishes `OrderPlaced`, this test only proves **the source event reached the observation mechanism**. It does not prove a listener in `notifications` created a notification. Wait for the listener's own outcome event or side effect when that is the contract under protection.

### 2.2. Is PublishedEvents Passing While Scenario Times Out a Contradiction?

No. For example:

```java
assertThat(events.ofType(OrderPlaced.class)
        .matching(e -> orderId.equals(e.orderId())))
        .hasSize(1);
```

The assertion above states there was exactly **one source event for an order**. Meanwhile `Scenario` is waiting for **`NotificationPrepared`** from the listener. The two conditions are independent: the source published correctly while the consumer was missing, failed, or never reached the outcome-publishing point.

A good diagnostic habit is writing a **separate publisher contract test** and a **separate listener contract test**, instead of letting a single timeout obscure information about all steps.

## 3. Distinguishing Three Failure Categories

| Prominent symptom | Phase occurred | What to inspect |
| --- | --- | --- |
| `Failed to load ApplicationContext`, `NoSuchBeanDefinitionException` | Before `@Test` runs | Wiring, bean scope, profile, datasource, bootstrap |
| `Scenario` waits for event and times out | Context initialized, stimulus executed | Source, listener, transaction, predicate, async |
| `ApplicationModules.verify()` reports dependency violation | Module architecture verification | Public API, named interface, cycles, allowedDependencies |

A system can suffer from these issues **simultaneously**. Yet a `Scenario` timeout must not be "fixed" by disabling `ApplicationModules.verify()`; nor is an architectural violation solved simply by raising a timeout.

## 4. Case Study: Async Consumer Module

The example uses Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, and AssertJ. Two modules are used:

```text
src/main/java/com/example/shop/
├── ShopApplication.java               # @SpringBootApplication
├── orders/
│   └── OrderPlaced.java                # public event of orders
└── notifications/
    ├── NotificationDraft.java
    ├── NotificationPrepared.java
    ├── NotificationStore.java
    ├── NotificationPreparationListener.java
    └── NotificationAsyncConfiguration.java

src/test/java/com/example/shop/notifications/
    └── NotificationScenarioTests.java
```

**Key design point:** `NotificationScenarioTests` lives inside the **consumer module `notifications`**. It directly publishes a public `OrderPlaced` event as stimulus, testing `notifications`'s processing capability in isolation without needing to start `orders`'s internal services.

The consumer module must import a **public event type** from the publisher module; this dependency must be permitted under the application's architectural rules. This test only illustrates event handling and does not replace `ApplicationModules.verify()`.

Add the Maven test dependency using a Spring Modulith BOM compatible with Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 4.1. Source Event from orders

File `src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID customerId) {
}
```

`OrderPlaced` is public data, carrying no JPA entity or internal implementation. `orderId` serves as the correlation key so the test does not pick up events from another transaction by mistake.

### 4.2. Outcome Event and State of notifications

File `NotificationPrepared.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record NotificationPrepared(
        UUID orderId,
        UUID customerId,
        String templateCode) {
}
```

File `NotificationDraft.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record NotificationDraft(
        UUID orderId,
        UUID customerId,
        String templateCode) {
}
```

File `NotificationStore.java`:

```java
package com.example.shop.notifications;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class NotificationStore {

    private final ConcurrentMap<UUID, NotificationDraft> drafts =
            new ConcurrentHashMap<>();

    public boolean saveIfAbsent(NotificationDraft draft) {
        return drafts.putIfAbsent(draft.orderId(), draft) == null;
    }

    public Optional<NotificationDraft> findByOrderId(UUID orderId) {
        return Optional.ofNullable(drafts.get(orderId));
    }

    public void remove(UUID orderId) {
        drafts.remove(orderId);
    }
}
```

The in-memory store merely illustrates an observable side effect. `ConcurrentHashMap` supports concurrent multi-thread access within a single JVM; it is **not a durable database** and does not replace unique constraints/idempotency across multiple instances.

### 4.3. Asynchronous Listener

File `NotificationPreparationListener.java`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class NotificationPreparationListener {

    private final NotificationStore store;
    private final ApplicationEventPublisher publisher;

    public NotificationPreparationListener(
            NotificationStore store,
            ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @Async
    @EventListener
    public void on(OrderPlaced event) {
        var draft = new NotificationDraft(
                event.orderId(),
                event.customerId(),
                "ORDER_PLACED");

        if (store.saveIfAbsent(draft)) {
            // This is the outcome milestone after the demo store has saved.
            publisher.publishEvent(new NotificationPrepared(
                    draft.orderId(),
                    draft.customerId(),
                    draft.templateCode()));
        }
    }
}
```

File `NotificationAsyncConfiguration.java`:

```java
package com.example.shop.notifications;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class NotificationAsyncConfiguration {
}
```

`@EnableAsync` activates asynchronous execution via `@Async`; ensure this configuration is present in the test context and the listener is a Spring bean. In production, configure an intentional executor, error-handling policy, and observability.

**Semantics in the example:** `NotificationPrepared` means the listener saved a `NotificationDraft` into the **in-memory store**. Do not infer that an email was sent or a database committed. If replacing the store with JPA, the timing of outcome event publication and database commit must be verified separately.

## 5. Writing Scenario Properly: Stimulate Then Wait by orderId

File `src/test/java/com/example/shop/notifications/NotificationScenarioTests.java`:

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
class NotificationScenarioTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    NotificationStore store;

    @Test
    void receivesOrderPlacedAndPreparesNotification(
            Scenario scenario,
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        try {
            scenario.stimulate(() ->
                            publisher.publishEvent(
                                    new OrderPlaced(orderId, customerId)))
                    .andWaitForEventOfType(NotificationPrepared.class)
                    .matching(e -> orderId.equals(e.orderId()))
                    .toArriveAndVerify(result -> {
                        assertThat(result.customerId())
                                .isEqualTo(customerId);
                        assertThat(result.templateCode())
                                .isEqualTo("ORDER_PLACED");
                    });

            assertThat(events.ofType(OrderPlaced.class)
                    .matching(e -> orderId.equals(e.orderId())))
                    .hasSize(1);

            assertThat(store.findByOrderId(orderId))
                    .contains(new NotificationDraft(
                            orderId, customerId, "ORDER_PLACED"));
        } finally {
            store.remove(orderId);
        }
    }
}
```

### 5.1. Why Does This Avoid Race Conditions Unlike Immediate Assertions?

`Scenario` coordinates both the **stimulus** and the outcome wait step via the Spring Modulith testing API. We do not call `publisher.publishEvent(…)`, wait an arbitrary guessed duration, and then assert the outcome event.

The three checks serve distinct roles:

1. `Scenario` waits for `NotificationPrepared` **with the matching `orderId`** and checks its contents.
2. `PublishedEvents` confirms exactly one `OrderPlaced` was published during the test.
3. `NotificationStore` confirms the listener's side effect with the exact payload.

The three pieces of evidence do not replace one another. A test seeing only `OrderPlaced` does not know the listener succeeded; a test waiting only for the outcome event could still miss an invalid payload or stored state.

### 5.2. Why Does matching(orderId) Matter?

Without ID filtering:

```java
.andWaitForEventOfType(NotificationPrepared.class)
.toArriveAndVerify(event -> {
    // May receive an event from another order if the test context
    // has multiple concurrent async tasks running.
});
```

Filtering by correlation key:

```java
.andWaitForEventOfType(NotificationPrepared.class)
.matching(event -> orderId.equals(event.orderId()))
.toArriveAndVerify(event -> {
    assertThat(event.customerId()).isEqualTo(customerId);
});
```

An overly broad predicate can cause a test to **pass falsely** on another transaction's result. An overly narrow predicate or accidentally comparing `customerId` against `orderId` will make `Scenario` **time out** even though the listener published the event.

### 5.3. Why Not Use Thread.sleep?

```java
publisher.publishEvent(new OrderPlaced(orderId, customerId));
Thread.sleep(300);
assertThat(events.ofType(NotificationPrepared.class)).hasSize(1);
```

Three problems:

- The listener might finish after 300 ms in CI, making the test flaky.
- If it finishes in 1 ms, you still waste 300 ms sleeping needlessly.
- There is no mechanism ensuring the observed event matches the right `orderId`.

`Scenario` waits for a **business condition** with a sensible real time limit. Never treat raising the wait time as a default fix when the event in reality never appears.

## 6. Failure Case 1: Test in the Wrong Module, Listener Not Bootstrapped

This is a very important cause in Spring Modulith.

Suppose you place `OrderPlacedScenarioTests` inside package `com.example.shop.orders`:

```java
package com.example.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderPlacedScenarioTests {
    // Trying to wait for NotificationPrepared from notifications.
}
```

Under default module test scoping, Spring bootstraps the **`orders` module** and does not automatically bootstrap the `notifications` consumer just because it listens to `orders.OrderPlaced`.

```text
Test in orders, STANDALONE mode:
  orders.OrderService           [present]
  notifications.NotificationPreparationListener [may be absent]

orders.publishEvent(OrderPlaced) → published
  but no notifications listener in context
  → NotificationPrepared never appears
  → Scenario timeout
```

### 6.1. Why Might DIRECT_DEPENDENCIES Still Not Fix It?

`@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` expands along **the modules the test's module directly depends on**. If `notifications` is a **consumer** of an event from `orders`, the static dependency direction is likely:

```text
notifications → orders (imports OrderPlaced)
```

Not:

```text
orders → notifications
```

So when the test lives in `orders`, enabling `DIRECT_DEPENDENCIES` **does not automatically** pull `notifications` into the context. Even `ALL_DEPENDENCIES` follows dependencies of the module under test, which does not mean all **dependent modules** are started.

### 6.2. Choose the Fix Based on the Test Objective

| Actual objective | Test location/approach | Should you wait for `NotificationPrepared`? |
| --- | --- | --- |
| Prove `orders` publishes the right event | `@ApplicationModuleTest` in `orders` + `PublishedEvents` | Not required |
| Prove `notifications` handles `OrderPlaced` | `@ApplicationModuleTest` in `notifications`, publishing event as stimulus | Yes |
| Prove full `orders → notifications` flow | Integration test bootstrapping **both real modules** | Yes |

If you use a full-application integration test like `@SpringBootTest`, it can include both publisher and consumer, at the cost of execution time and isolation. Do not convert every module test to full context just to silence a timeout; keep your objective explicit.

### 6.3. Diagnosing Whether the Listener Exists in the Context

Check:

- Does the listener class have `@Component`/`@Service` and reside in a bootstrapped module?
- Does `@EventListener` have the right method signature accepting the exact event type?
- Is there a `@Profile` or `@ConditionalOnProperty` excluding the listener?
- Was the class placed in another module's package outside the `@ApplicationModuleTest` scope?
- If the listener depends on a database/gateway, did the context successfully instantiate that bean?

If a listener is not registered without throwing an instantiation exception, `Scenario` may time out instead of failing with `NoSuchBeanDefinitionException`: because the publisher does not necessarily inject the listener through its constructor.

## 7. Failure Case 2: Mismatched Predicate and Event Type

A listener may publish `NotificationPrepared` while the test waits for a different event or ID.

### 7.1. Waiting for the Wrong Event Type

```java
// Listener publishes NotificationPrepared.
publisher.publishEvent(new NotificationPrepared(
        orderId, customerId, "ORDER_PLACED"));

// Test waits for NotificationSent: different contract.
.andWaitForEventOfType(NotificationSent.class)
```

These two lines belong to two separate places in code, placed side by side for comparison rather than being a self-contained Java snippet. If the contract only specifies "notification prepared", `NotificationSent` (if it exists) might mark a later milestone after actual delivery; changing the listener to emit the wrong milestone just to turn a test green is incorrect.

### 7.2. Comparing the Wrong Correlation Key

```java
UUID orderId = UUID.randomUUID();
UUID customerId = UUID.randomUUID();

// Wrong: orderId is being compared against customerId.
.matching(e -> customerId.equals(e.orderId()))
```

Because the predicate never matches, `Scenario` never receives a qualifying event even though the event was published. Within the same event type, prefer **filtering by transaction ID** and asserting other payload fields inside `toArriveAndVerify(…)`.

### 7.3. Event Transformed via Wrapper or Changed Contract

For example, a service previously emitted `NotificationPrepared` and now emits `NotificationQueued` to represent a different processing step. The test must be updated **to match the newly approved contract**, rather than blindly renaming strings until the timeout vanishes. A new event name may carry different commit/delivery semantics.

In a Spring event environment, also distinguish actual event payloads from wrapper/transport messages if the application uses event adapters or an integration bus. A `Scenario` test observes **Spring application events within the context**, and does not automatically intercept messages dispatched over an out-of-JVM broker.

## 8. Failure Case 3: Transactional Listener Not Triggered

`@TransactionalEventListener` only processes events during the configured transaction phase. Most commonly:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    // Only executes when the source transaction commits successfully.
}
```

The snippet above is an illustrative method; import `TransactionalEventListener`, `TransactionPhase`, and the event type. With the default `fallbackExecution = false`, an event published **outside an active transaction** does not trigger the transaction-bound listener for the selected phase.

### 8.1. Four Publish/Commit States

| Event publishing context | Can `PublishedEvents` see `OrderPlaced`? | Does `AFTER_COMMIT` listener run? |
| --- | --- | --- |
| Inside an open transaction | Yes | Not yet, because not committed |
| Inside a committed transaction | Yes | Triggered after commit |
| Inside a rolled-back transaction | May still see published event | No |
| Outside a transaction, `fallbackExecution = false` | May see event | No |

Therefore, `Scenario` waiting for `NotificationPrepared` can time out due to **no commit occurring**, not because `@EventListener` is missing.

### 8.2. @Transactional Tests That Auto-Rollback

An anti-pattern:

```java
@Transactional
@Test
void expectsAfterCommitListener(Scenario scenario) {
    // The test transaction may roll back after the method,
    // so the AFTER_COMMIT callback is not triggered while waiting.
}
```

In many Spring integration tests, `@Transactional` test methods are rolled back once the test finishes. If `Scenario` waits for an `AFTER_COMMIT` listener **inside that method**, the test transaction has not committed yet, leading to a timeout.

### 8.3. Explicitly Committing the Stimulus with TransactionTemplate

For integration tests with a `PlatformTransactionManager`, you can have `Scenario` execute a stimulus wrapped in a committed transaction:

```java
TransactionTemplate tx = new TransactionTemplate(
        transactionManager);

scenario.stimulate(() ->
                tx.executeWithoutResult(status ->
                        publisher.publishEvent(
                                new OrderPlaced(orderId, customerId))))
        .andWaitForEventOfType(NotificationPrepared.class)
        .matching(e -> orderId.equals(e.orderId()))
        .toArriveAndVerify(result ->
                assertThat(result.customerId())
                        .isEqualTo(customerId));
```

This is a **test body snippet** assuming `transactionManager`, `publisher`, `scenario`, `orderId`, and `customerId` are available. Import `TransactionTemplate` and wire the appropriate transaction manager bean. Do not nest this under an outer `@Transactional` test and assume the inner transaction committed: default `REQUIRED` propagation merely joins the existing transaction. When independent commit control is needed, avoid an outer test transaction or configure propagation per design.

**Specifically:** a listener only runs post-commit when the event is published inside an **active transaction**, not merely because Spring has a DataSource.

### 8.4. @ApplicationModuleListener

Spring Modulith supports `@ApplicationModuleListener` for writing application-module listeners that handle events tied to asynchronous/transactional semantics. Exact execution details and supporting infrastructure should be checked against your version.

When testing such a listener, verify:

1. Is the listener present in the test context?
2. Was the source event published inside a transaction that committed?
3. Did the executor run the callback?
4. Did the listener finish and publish the contract's outcome event?
5. If using the Event Publication Registry, is the publication target pending or marked complete?

Do not treat `@ApplicationModuleListener` and synchronous `@EventListener` as completely identical in callback timing. Above all, do not use `Scenario` to wait for post-commit outcomes if the test never creates a real commit.

## 9. Failure Case 4: Errors in Worker Thread or Listener

With `@Async`, an event may be dispatched while the callback throws an exception on a worker thread. The test calling `publishEvent(…)` can return normally; an exception in a `void` async listener **is not necessarily propagated back to the test thread**.

Example of a listener failing before emitting the outcome event:

```java
@Async
@EventListener
public void on(OrderPlaced event) {
    var template = templateRepository.findByCode("ORDER_PLACED")
            .orElseThrow(() ->
                    new IllegalStateException("Template not configured"));

    publisher.publishEvent(
            new NotificationPrepared(
                    event.orderId(), event.customerId(), template.code()));
}
```

This snippet illustrates a listener in a class that already holds `templateRepository` and `publisher` dependencies, not a self-contained source file. If the repository cannot find the template:

- `OrderPlaced` may still have been published once.
- The listener was invoked, yet failed before publishing `NotificationPrepared`.
- `Scenario` waiting for the outcome times out.
- Logs/executor exception handlers may hold the real failure trace.

### 9.1. Log with the Right Correlation ID

Inside listeners, log state alongside a stable `orderId` or `eventId` to correlate entries:

```text
event.source       orderId=... type=OrderPlaced
listener.started   orderId=... listener=NotificationPreparationListener
listener.failed    orderId=... reason=TemplateNotFound
event.result       orderId=... type=NotificationPrepared  (absent)
```

This is a **suggested log format**, not actual collected logs. Do not log PII or sensitive payloads; include correlation IDs and technical details sufficient for diagnosis.

### 9.2. An Exception Does Not Mean the Event Was Not Published

`assertThatThrownBy(() -> publisher.publishEvent(source))` can help with synchronous listeners propagating errors back to the multicaster; it is **not** a general way to catch errors in `@Async` listeners. For async, observe outcomes or failure state directly rather than relying on exception propagation to the test thread.

### 9.3. EventPublicationRegistry and Retries

In a Spring Modulith system with the Event Publication Registry, publication status can help reveal which listener target has not completed under the supported mechanism. Distinguish:

| Evidence | Appropriate conclusion |
| --- | --- |
| `PublishedEvents` has `OrderPlaced` | Source event was published within the test scope |
| Registry shows pending publication target | Listener work is tracked and not yet marked completed |
| Registry marks completion | Publication mechanism recorded completion per its semantics |
| `Scenario` observes `NotificationPrepared` | Outcome event reached the observer within the wait window |
| Repository after commit holds `NotificationDraft` | Data side effect persisted per contract |

One source event can be tracked for **multiple listener targets**; registry publication count does not necessarily equal publish count. Nor does the registry itself prove an email reached the end user. Never delete registry records to hide a failing listener in tests.

## 10. Failure Case 5: Event Arrived Yet Scenario Still Fails

Some issues occur directly inside **test logic**:

### 10.1. Publishing Before Setting Up the Wait Step

```java
publisher.publishEvent(new OrderPlaced(orderId, customerId));

// Do not treat this as a standard way to wait for the stimulus above:
scenario.stimulate(() -> { })
        .andWaitForEventOfType(NotificationPrepared.class)
        .matching(e -> orderId.equals(e.orderId()))
        .toArriveAndVerify(e -> { /* ... */ });
```

This pattern leaves a gap between the real stimulus and `Scenario`'s observation setup. In some contexts, the event can arrive before the wait step is established as expected. The clean approach is **putting the publish call inside `scenario.stimulate(…)`**.

### 10.2. Predicate Using Unnormalized Data

For instance, `orderId` is a UUID in the event, while the test compares against a formatted string or another fixture's data. When `matching(…)` returns false, the event is filtered out of the wait condition.

Verify:

- Do both sides use the same ID type and correlation key definition?
- Does the event carry the ID before or after mapping?
- Did the test generate a fresh ID outside the stimulus instead of reusing the dispatched ID?
- Could an event from another concurrent test accidentally satisfy an overly broad predicate?

### 10.3. Timeout Too Short or System Slowness

A finite wait limit is necessary so CI does not hang, yet do not pick a value that only works on an idle laptop. If events **genuinely** arrive late on CI runners, check executor queues, thread pools, network, database, locks, and processing time.

Only **adjust timeouts** when evidence shows the event can arrive and that latency fits within the SLA/test envelope. If the listener is unregistered or the transaction always rolls back, raising the timeout merely makes the test wait longer before failing.

### 10.4. Waiting for One Event Does Not Prove No Duplicates Exist

`Scenario` waits for one matching `NotificationPrepared` and passes; a duplicate outcome event could still arrive afterwards. If the contract requires at most one notification per order, add idempotency and persistent state assertions or verify publish counts at a controlled completion point.

This is a limitation of **waiting until a condition is satisfied**, not a bug in `Scenario`.

## 11. When the Listener Publishes No Outcome Event

Many consumers only write to a database, update audit logs, or call external gateways. In that case, `andWaitForEventOfType(NotificationPrepared.class)` will time out **by design** if no `NotificationPrepared` exists.

Choose a wait condition reflecting the actual contract:

| Listener contract | Sensible wait condition |
| --- | --- |
| Listener emits business event `NotificationPrepared` | Wait for the event via `Scenario` |
| Listener writes status `READY` in DB | Poll repository until status appears post-commit |
| Listener sends message to a broker | Verify publish/ACK per transport contract |
| Listener sends a real email | Verify the corresponding gateway; do not infer from source event alone |
| Listener updates a cache | Observe cache post-action with suitable test fixtures |

With a JPA repository and Awaitility, an *integration test body snippet* looks like:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            var draft = notificationRepository.findByOrderId(orderId);
            assertThat(draft).isPresent();
            assertThat(draft.orElseThrow().getStatus())
                    .isEqualTo(NotificationStatus.READY);
        });
```

This snippet assumes `notificationRepository.findByOrderId(…)` returns `Optional<NotificationEntity>`, `NotificationStatus.READY` exists, and requires importing `org.awaitility.Awaitility.await`, `java.time.Duration`, and AssertJ. It is not a complete test class. You must configure the source transaction and ensure the real listener is bootstrapped, rather than polling the DB unconditionally.

**With databases:** `NotificationPrepared` may be published inside the listener body before the JPA transaction commits. Hence, when the contract is durable data, waiting for the **post-commit record** matters more than merely observing an outcome event.

## 12. Diagnostic Matrix: Locating the Broken Link

| Observation | Priority hypothesis | Verification step |
| --- | --- | --- |
| No `OrderPlaced` for ID | Publisher took another branch or did not publish | Test publisher separately with `PublishedEvents` |
| `OrderPlaced` exists, listener bean missing | `@ApplicationModuleTest` only bootstrapped source module | Place test in consumer or bootstrap needed modules |
| Listener bean exists, receives no event | Wrong `@EventListener`, type, profile, condition | Verify listener registration and method signature |
| Listener is `AFTER_COMMIT`, test rolls back | No commit occurred so callback did not fire | Use a controlled committed transaction |
| Listener is `AFTER_COMMIT`, published outside tx | `fallbackExecution = false` | Wrap stimulus in a transaction if contract requires |
| Listener started then failed | Exception in worker/DB/gateway | Check logs by ID, exception handlers, failure state |
| `NotificationPrepared` published with different ID | Wrong `matching` predicate or wrong payload | Compare source/outcome IDs and event mapping |
| Result appears yet DB has not committed | Event published prior to listener commit | Poll repository after commit |
| Result arrives after timeout | Real latency/executor/lock or too-tight timeout | Profile processing time, align wait condition to SLA |
| No outcome event in contract | Listener only produces side effects | Wait for state change, do not invent test-only events |
| Test fails intermittently in CI | Race, shared state, sleeps, background jobs | Unique IDs, cleanup, test isolation, condition waiting |
| Architecture gate fails concurrently | Invalid module dependency | Fix module boundaries using `ApplicationModules.verify()` |

## 13. Eight-Step Debugging Workflow Applicable in CI

### Step 1 — Identify Exactly What the Test Is Waiting For

Record the event name in `andWaitForEventOfType(…)`, the ID in `matching(…)`, the stimulus type, and the timeout. Distinguish source from outcome.

### Step 2 — Verify the Publisher First

Write a small test for the publisher in the module owning the use case. Using `PublishedEvents`, assert the source event **has the right ID, right payload, and right publish count**. If the publisher never emits the event, there is no reason to start debugging the consumer's executor.

### Step 3 — Inspect Test Context and Module Scope

Identify which module `@ApplicationModuleTest` is placed in, its mode, and which module owns the listener. Do not assume `DIRECT_DEPENDENCIES` from the producer will start every downstream consumer.

### Step 4 — Inspect Listener Registration and Type

Was the listener created as a Spring bean? Is `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` properly applied? Could `@Profile`/`@ConditionalOnProperty` have excluded it?

### Step 5 — Inspect Transactions

If the listener relies on `AFTER_COMMIT`, determine **inside which transaction** the source event is published, whether that transaction committed, and whether the test rolls back by default.

### Step 6 — Inspect Async Errors and Payloads

Search logs by `orderId` and trace listener start/fail/finish. Compare the outcome event against the test type and predicate. If using a registry, inspect pending publication targets and processing status.

### Step 7 — Align Wait Conditions to the Contract

If an outcome event exists, use `Scenario`. If only repository state exists, poll post-commit repository state. Never merely increase `Thread.sleep`.

### Step 8 — Re-run Small Test and Quality Gates

When permitted to execute in the project, run the specific test:

```bash
./mvnw -Dtest=NotificationScenarioTests test
```

Or:

```bash
./gradlew test --tests "com.example.shop.notifications.NotificationScenarioTests" --stacktrace
```

These are **illustrative commands**, not commands executed for this lesson. After fixing, also run `ApplicationModules.verify()` and related integration tests if scope, dependencies, transactions, or JPA changed.

### 13.1. Diagnostic Note Template

```text
Failure: Scenario did not observe NotificationPrepared
Test module: notifications
Source event: orders.OrderPlaced
Correlation: orderId = <id in log>
Publisher event observed: yes/no
Listener present in context: yes/no
Listener type: @Async @EventListener / AFTER_COMMIT
Transaction committed: yes/no/not applicable
Listener exception: <details or none>
Result event observed: yes/no, payload id
Root cause: <verified hypothesis>
Fix: <minimal change>
Validation: <actual test results, if run>
```

Do not conclude "listener did not run" solely from a wait timeout without logs or registration evidence. If a milestone has not been verified yet, mark it **unknown** rather than filling in an unverified claim.

## 14. Verifying Architectural Boundaries Alongside Scenario

In Spring Modulith, event-driven communication still creates a **static dependency** when a consumer imports a publisher's event type. For example:

```text
notifications.NotificationPreparationListener
  └── imports orders.OrderPlaced
```

That must be permitted by API and module rules, especially when `allowedDependencies` or `@NamedInterface` is used. Architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the illustrative root `@SpringBootApplication` class; replace it with your project's actual class name.

**Two errors never to confuse:**

- `ApplicationModules.verify()` fails because `notifications` imports an internal type of `orders` or forms a module cycle → **architectural** error.
- `Scenario` times out because the test module lacks the listener or never committed → **runtime/test orchestration** error.

A valid public interface/event does not automatically put a listener bean in the context; conversely, a bean bootstrapping does not prove the module dependency graph is valid.

## 15. Anti-Patterns and Replacements

| Anti-pattern | Risk | Replacement |
| --- | --- | --- |
| Waiting for `OrderPlaced` and naming the test `notificationCompleted` | Only verifies publisher | Wait for `NotificationPrepared` or consumer state |
| Using `Thread.sleep(1000)` | Flaky CI, wasted time | Use condition-based `Scenario`/Awaitility |
| Omitting `matching(orderId)` | May pick up another transaction's event | Stable correlation key |
| Only increasing timeouts | Hides missing listener/rollback/code bugs | Diagnose milestones first |
| `DIRECT_DEPENDENCIES` on producer to load all consumers | Wrong module dependency direction | Test in consumer or multi-module integration test |
| `@Transactional` rollback test waiting for `AFTER_COMMIT` | Listener never runs before commit | Commit stimulus explicitly |
| Asserting `@Async` listener exceptions on `publishEvent` | Worker thread handles errors separately | Observe status/logs/outcomes |
| Seeing `PublishedEvents` source event and assuming listener succeeded | Confuses publish with completion | Verify outcome event/side effects |
| Waiting for an event outside the listener's contract | Times out even when system is right | Wait for actual business state |
| Fixing by enabling app-wide component scan | Defeats module isolation | Configure targeted scope |
| Using an outcome event fired before DB commit to prove durability | Conclusion exceeds evidence | Poll repository post-commit |
| Skipping the module architecture gate | Risks internal type imports/cycles | Run `ApplicationModules.verify()` in CI |

## 16. CI Quality Gates for Event Assertions

The **Spring Modulith Verification & Testing** module combines two kinds of guarantees: **module boundaries** and **runtime behavior**. A pipeline can be organized as:

| Gate | Checks | What to inspect if failing |
| --- | --- | --- |
| Architecture | `ApplicationModules.verify()` | Public API, named interfaces, cycles, dependency rules |
| Publisher module | `@ApplicationModuleTest` + `PublishedEvents` | Source events, payload, publish count |
| Consumer module | `@ApplicationModuleTest` + `Scenario` | Listener registration, event type, matching, async |
| Transaction integration | `@TransactionalEventListener`/`@ApplicationModuleListener` | Commit/rollback, executor, publication state |
| Persistence integration | Repositories/JPA and migrations | Post-commit side effects, schema, transaction isolation |
| End-to-end integration | Real publisher + consumer | Fan-out flows, broker/external effects when needed |

Suggested ordering:

1. Run architecture verification and small publisher tests early to catch boundary mistakes and missing events fast.
2. Run consumer module tests with unique IDs, isolated fixtures, and finite wait limits.
3. Run integration tests requiring real DB commits, event registries, or transports at the appropriate tier.
4. Retain test reports and logs tagged with correlation IDs to debug timeouts.
5. When fixing an issue, re-run **the exact failing test** followed by all related gates.

Do not lump everything into one integration test where a single `Scenario` waits across many steps with unclear failure reasons. Small tests tell you immediately whether the bug sits in the publisher, consumer, transaction, or persistence.

## 17. Practice Exercises

Using the `OrderPlaced`, `NotificationPreparationListener`, and `NotificationScenarioTests` example:

1. **Happy path:** publish an `OrderPlaced`, wait for `NotificationPrepared` by `orderId`, assert customer ID/template and one `NotificationDraft`.
2. **Missing listener:** temporarily remove `@Component` from the listener in a practice environment; predict that `Scenario` will time out even though the source event still publishes. Revert.
3. **Wrong module test:** move the test into package `orders` in `STANDALONE` mode without adding the consumer module. Explain why the notifications listener is not bootstrapped by default.
4. **Wrong ID:** change the predicate to `customerId.equals(e.orderId())`. Identify whether this is a matching bug or a listener bug.
5. **Wrong event type:** wait for an event other than `NotificationPrepared`; inspect the difference between the expected contract and the event actually published.
6. **Async failure:** throw `IllegalStateException` in the listener before publishing the outcome event; inspect logs and timeout failure. Explain why the exception does not necessarily return to the publisher thread.
7. **Post-commit:** switch to `@TransactionalEventListener(AFTER_COMMIT)`. Test a stimulus with a real commit, a rollback, and publishing outside a transaction with default fallback.
8. **No outcome event:** modify the listener to only update the store. Use Awaitility or a suitable state-polling mechanism instead of waiting for a nonexistent `NotificationPrepared`.
9. **DB transaction:** replace the map with a JPA repository, observe that the outcome event can fire before DB commit, and write assertions against persisted post-commit state.
10. **Two concurrent orders:** publish two events with different `orderId`s; ensure `matching(…)` does not pick up the other order's result.
11. **Architecture:** run `ApplicationModules.verify()` and explain the static dependency of `notifications`'s listener on the public `orders.OrderPlaced` event.
12. **CI:** build a diagnostic table along publish → listener → outcome → DB commit milestones, noting how to investigate when each milestone is missing.

**Completion criteria:** the learner identifies why `Scenario` did not see the event, presents evidence for the source event and listener scope, selects wait conditions aligned with the contract, handles `AFTER_COMMIT` with real commits, and never masks bugs with sleeps or oversized timeouts.

## 18. Self-Check Questions

**Question 1.** `PublishedEvents` records an `OrderPlaced`, yet `Scenario` waiting for `NotificationPrepared` times out. Is there a contradiction?

**Answer:** No. The source event published, yet the listener may be missing, untriggered, failing, or never publishing an outcome. The two checks measure two different milestones.

**Question 2.** An `@ApplicationModuleTest` resides in `orders`. Why might the `notifications` listener be absent?

**Answer:** Module tests restrict bootstrap scope by default. A consumer module is not automatically started just because it listens to an event from the module under test; test listeners inside the consumer module or use an integration test spanning the needed modules.

**Question 3.** Does enabling `DIRECT_DEPENDENCIES` for `orders` guarantee loading `notifications`?

**Answer:** No. That mode loads dependencies of the module under test, not automatically modules **depending on** it. If `notifications → orders`, the dependency direction is opposite to the assumption.

**Question 4.** Does an `AFTER_COMMIT` listener run when an event is published outside a transaction with `fallbackExecution = false`?

**Answer:** Not under default configuration. Tests need a stimulus with a committed transaction or an explicitly designed alternative contract.

**Question 5.** An `@Async` listener throws an exception. Will `assertThatThrownBy(() -> publishEvent(...))` reliably catch it?

**Answer:** No. The exception can occur on a worker thread. Observe failure status, logs/executor exception handlers, or appropriate outcome events.

**Question 6.** `Scenario` receives `NotificationPrepared`. Does that guarantee the email reached the user and the JPA transaction committed?

**Answer:** No. Depending on when the event was published, it only proves the business milestone was emitted; external delivery and DB commits must be verified separately.

**Question 7.** A listener only updates the database and publishes no outcome event. What should the test use?

**Answer:** Wait for post-commit repository state or another genuinely existing business signal, rather than waiting for an event not in the contract.

**Question 8.** Why is `matching(e -> orderId.equals(e.orderId()))` important?

**Answer:** It binds the outcome to the exact stimulus, avoiding picking up events from other transactions under concurrency or context reuse.

## Conclusion

**“Scenario not receiving events”** is a symptom that must be traced along **source publish → listener present → dispatch → transaction/async → outcome event → side effects**. Start with `PublishedEvents` to verify the source event, confirm `@ApplicationModuleTest` scope and consumer module placement, then inspect event types, `matching`, exceptions, commits, and completion conditions. `Scenario` delivers its value when waiting for **an outcome actually defined by the contract**, not an imaginary event or a `Thread.sleep`. Pairing it with `ApplicationModules.verify()` and database integration tests helps CI catch both architectural boundary mistakes and event-handling regressions.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Asynchronous Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
- [Spring Framework Reference — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
