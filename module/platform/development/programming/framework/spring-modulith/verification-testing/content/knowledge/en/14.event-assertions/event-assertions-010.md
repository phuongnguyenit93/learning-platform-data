# Testing Multiple Listeners for the Same Event

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, an application event can be received by multiple modules or multiple listeners. For instance, when `orders` publishes `OrderConfirmed`, the notifications module prepares an email, the auditing module writes an audit trail, and the billing module generates an invoice. A test that only proves `OrderConfirmed` was published is **not enough** to confirm all three consumers processed it properly.

After this lesson, you can:

- Distinguish **a single event publication** from **multiple listener invocations** and **multiple business outcomes**.
- Write an `@ApplicationModuleTest` that publishes a public event to verify **each listener** receiving that same event.
- Simultaneously assert side effects, result events, payloads, and correlation keys for each listener, rather than only counting the input event.
- Verify the case where an event is redelivered yet each consumer still creates its outcome only once per idempotency rules.
- Avoid assuming listener order when the contract does not require it; distinguish synchronous, asynchronous, and `AFTER_COMMIT` handling.
- Understand why the record count in the **Event Publication Registry** cannot be mechanically equated with the number of `publishEvent(…)` calls.
- Place listener tests alongside `ApplicationModules.verify()` in CI quality gates to prevent functional regressions and improper inter-module dependencies.

## 1. One Event, Multiple Listeners: What Exactly Needs Verification?

Consider an application with these application modules:

- `orders` publishes the public event `OrderConfirmed(orderId, customerId)`.
- `notifications` has `EmailPreparationListener` creating a confirmation email draft.
- `notifications` also has `OrderAuditListener` creating an audit record.

The goal of this lesson is **testing multiple listeners receiving the same `OrderConfirmed`**, without requiring each listener to live in a separate module. Placing both listeners in `notifications` allows one `@ApplicationModuleTest` to bootstrap that consumer module without running the entire application. The case where listeners reside in different modules is covered later.

```mermaid
flowchart LR
    O["orders publishes OrderConfirmed"] --> P["Spring ApplicationEventPublisher"]
    P --> E["EmailPreparationListener"]
    P --> A["OrderAuditListener"]
    E --> ES["EmailStore: EmailDraft"]
    E --> ER["EmailPrepared"]
    A --> AS["AuditStore: AuditRecord"]
    A --> AR["OrderAuditRecorded"]
    ES --> T["Test verifies each side effect"]
    AS --> T
    ER --> T
    AR --> T
```

One source event leads to two independent outcomes. The questions that need verification are:

| Question | What the test must observe |
| --- | --- |
| Did the publisher emit the right `OrderConfirmed`? | Correct type, payload, and count of source events |
| Did the email listener run with the right outcome? | `EmailDraft` exists with the right `orderId`, `customerId`, and template |
| Did the audit listener run with the right outcome? | `AuditRecord` exists for the same transaction with the recorded action |
| Did each listener emit a result event? | `EmailPrepared` and `OrderAuditRecorded`, one of each per order |
| What if the event is published twice? | Each consumer obeys its own duplicate-handling rule |
| If one listener fails, does the other run? | Depends on dispatch mechanism, transactions, and error-handling policy; test separately |

> **One `publisher.publishEvent(event)` call does not mean only one listener was invoked.** Nor does it guarantee every listener completed. Never use the count of `OrderConfirmed` to infer the number of email or audit records.

## 2. Counting Concepts That Should Not Be Confused

Suppose a test calls:

```java
publisher.publishEvent(
        new OrderConfirmed(orderId, customerId));
```

With two registered listeners, there can be:

1. **One source event** `OrderConfirmed` published.
2. **Two listeners** receiving that event (each listener is a separate handler).
3. **Two meaningful business side effects**: an email draft and an audit record.
4. **Two distinct result event types**: `EmailPrepared` and `OrderAuditRecorded`.

These numbers **do not always have an equal relationship**. A listener can be disabled, skip the event conditionally, fail before producing a result, or receive repeated events. In applications using transactional listeners, registration and completion of each publication also have their own lifecycles.

The example below intentionally verifies **one outcome of each kind for the same `orderId`**. The conclusion is valid only when the test activates the exact listeners belonging to the running application context scope.

## 3. Preparing the Sample Application

The example uses **Java 17+**, Spring Boot, JUnit Jupiter, AssertJ, and Spring Modulith. Tests reside in `com.example.shop.notifications`. You can add the following Maven dependency in test scope; the Spring Modulith version is managed via a BOM compatible with your project's Spring Boot version:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Assume the Spring Boot application class sits at `com.example.shop`, and packages `orders` and `notifications` are recognized as two application modules. Code structure:

```text
com.example.shop
├── orders
│   └── OrderConfirmed.java
└── notifications
    ├── EmailDraft.java
    ├── EmailPrepared.java
    ├── EmailStore.java
    ├── EmailPreparationListener.java
    ├── AuditRecord.java
    ├── OrderAuditRecorded.java
    ├── AuditStore.java
    ├── OrderAuditListener.java
    └── [test] OrderConfirmedFanoutTests.java
```

In the sample, both listeners use `@EventListener` and the default synchronous `ApplicationEventMulticaster`. Side effects are stored in two **in-memory** stores for easy observation; they do not represent a committed database or actually sending email. Testing post-commit listeners and durable data is covered in sections 7–8.

### 3.1. Public Event from the orders Module

File `src/main/java/com/example/shop/orders/OrderConfirmed.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(
        UUID orderId,
        UUID customerId) {
}
```

`notifications` is allowed to import `OrderConfirmed` from the `orders` module's public API. Listeners must not import `orders.internal.OrderRepository` or internal JPA entities: that is part of the boundary Spring Modulith can check with `ApplicationModules.verify()`.

### 3.2. Outcome of the Email Preparation Listener

File `EmailDraft.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record EmailDraft(
        UUID orderId,
        UUID customerId,
        String templateCode) {
}
```

File `EmailPrepared.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record EmailPrepared(
        UUID orderId,
        String templateCode) {
}
```

Outcome store, file `EmailStore.java`:

```java
package com.example.shop.notifications;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class EmailStore {

    private final ConcurrentMap<UUID, EmailDraft> drafts =
            new ConcurrentHashMap<>();

    public boolean insertIfAbsent(EmailDraft draft) {
        return drafts.putIfAbsent(
                draft.orderId(), draft) == null;
    }

    public Optional<EmailDraft> findByOrderId(UUID orderId) {
        return Optional.ofNullable(drafts.get(orderId));
    }

    public void remove(UUID orderId) {
        drafts.remove(orderId);
    }
}
```

Listener, file `EmailPreparationListener.java`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class EmailPreparationListener {

    private final EmailStore store;
    private final ApplicationEventPublisher publisher;

    public EmailPreparationListener(
            EmailStore store,
            ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @EventListener
    public void on(OrderConfirmed event) {
        var draft = new EmailDraft(
                event.orderId(),
                event.customerId(),
                "ORDER_CONFIRMED");

        if (store.insertIfAbsent(draft)) {
            publisher.publishEvent(
                    new EmailPrepared(
                            event.orderId(),
                            draft.templateCode()));
        }
    }
}
```

The email listener only publishes `EmailPrepared` **when creating the draft for the first time**. If the source event is republished with the same `orderId`, `insertIfAbsent` returns `false` and does not publish the result event again.

### 3.3. Outcome of the Audit Listener

File `AuditRecord.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record AuditRecord(
        UUID orderId,
        UUID customerId,
        String actionCode) {
}
```

File `OrderAuditRecorded.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record OrderAuditRecorded(
        UUID orderId,
        String actionCode) {
}
```

Audit store, file `AuditStore.java`:

```java
package com.example.shop.notifications;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class AuditStore {

    private final ConcurrentMap<UUID, AuditRecord> records =
            new ConcurrentHashMap<>();

    public boolean insertIfAbsent(AuditRecord record) {
        return records.putIfAbsent(
                record.orderId(), record) == null;
    }

    public Optional<AuditRecord> findByOrderId(UUID orderId) {
        return Optional.ofNullable(records.get(orderId));
    }

    public void remove(UUID orderId) {
        records.remove(orderId);
    }
}
```

Audit listener, file `OrderAuditListener.java`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderAuditListener {

    private final AuditStore store;
    private final ApplicationEventPublisher publisher;

    public OrderAuditListener(
            AuditStore store,
            ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @EventListener
    public void on(OrderConfirmed event) {
        var record = new AuditRecord(
                event.orderId(),
                event.customerId(),
                "ORDER_CONFIRMED");

        if (store.insertIfAbsent(record)) {
            publisher.publishEvent(
                    new OrderAuditRecorded(
                            event.orderId(),
                            record.actionCode()));
        }
    }
}
```

Both listeners receive the same `OrderConfirmed` yet **do not call each other** and **do not share an outcome store**. Each listener decides independently whether it has already processed `orderId`. This is an example of *fan-out*: one input event triggers multiple independent reactions.

> `ConcurrentHashMap.putIfAbsent` only prevents duplicate writes in the demo within **one JVM**. It is not durable across restarts, does not replace database unique constraints, and does not guarantee real emails are sent once in a distributed system.

## 4. Test Where One Event Triggers Both Listeners

Create `src/test/java/com/example/shop/notifications/OrderConfirmedFanoutTests.java`:

```java
package com.example.shop.notifications;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderConfirmed;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderConfirmedFanoutTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    EmailStore emailStore;

    @Autowired
    AuditStore auditStore;

    private final List<UUID> usedOrderIds = new ArrayList<>();

    private UUID newOrderId() {
        UUID orderId = UUID.randomUUID();
        usedOrderIds.add(orderId);
        return orderId;
    }

    @AfterEach
    void cleanup() {
        for (UUID orderId : usedOrderIds) {
            emailStore.remove(orderId);
            auditStore.remove(orderId);
        }
    }

    @Test
    void oneInputProducesBothIndependentResults(
            PublishedEvents publishedEvents) {

        UUID orderId = newOrderId();
        UUID customerId = UUID.randomUUID();

        // When: publish only one public event.
        publisher.publishEvent(
                new OrderConfirmed(orderId, customerId));

        // Then: exactly one source event was captured.
        assertThat(publishedEvents.ofType(OrderConfirmed.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1);

        // Then: email listener executed its side effect.
        assertThat(emailStore.findByOrderId(orderId))
                .contains(new EmailDraft(
                        orderId, customerId, "ORDER_CONFIRMED"));

        // Then: audit listener also executed its side effect.
        assertThat(auditStore.findByOrderId(orderId))
                .contains(new AuditRecord(
                        orderId, customerId, "ORDER_CONFIRMED"));

        // Then: exactly one result event from each listener.
        assertThat(publishedEvents.ofType(EmailPrepared.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1)
                .allSatisfy(e ->
                        assertThat(e.templateCode())
                                .isEqualTo("ORDER_CONFIRMED"));

        assertThat(publishedEvents.ofType(OrderAuditRecorded.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1)
                .allSatisfy(e ->
                        assertThat(e.actionCode())
                                .isEqualTo("ORDER_CONFIRMED"));
    }

    @Test
    void repeatedInputDoesNotDuplicateEitherResult(
            PublishedEvents publishedEvents) {

        UUID orderId = newOrderId();
        UUID customerId = UUID.randomUUID();
        var input = new OrderConfirmed(orderId, customerId);

        publisher.publishEvent(input);
        publisher.publishEvent(input);

        // Two publishes of the source event are intentional.
        assertThat(publishedEvents.ofType(OrderConfirmed.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(2);

        // Each listener still creates only one business result.
        assertThat(emailStore.findByOrderId(orderId))
                .contains(new EmailDraft(
                        orderId, customerId, "ORDER_CONFIRMED"));
        assertThat(auditStore.findByOrderId(orderId))
                .contains(new AuditRecord(
                        orderId, customerId, "ORDER_CONFIRMED"));

        assertThat(publishedEvents.ofType(EmailPrepared.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1);
        assertThat(publishedEvents.ofType(OrderAuditRecorded.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1);
    }

    @Test
    void listenersDoNotMixResultsForDifferentOrders(
            PublishedEvents publishedEvents) {

        UUID orderA = newOrderId();
        UUID orderB = newOrderId();
        UUID customerA = UUID.randomUUID();
        UUID customerB = UUID.randomUUID();

        publisher.publishEvent(
                new OrderConfirmed(orderA, customerA));
        publisher.publishEvent(
                new OrderConfirmed(orderB, customerB));

        assertThat(emailStore.findByOrderId(orderA))
                .hasValueSatisfying(draft ->
                        assertThat(draft.customerId())
                                .isEqualTo(customerA));
        assertThat(emailStore.findByOrderId(orderB))
                .hasValueSatisfying(draft ->
                        assertThat(draft.customerId())
                                .isEqualTo(customerB));

        assertThat(auditStore.findByOrderId(orderA))
                .hasValueSatisfying(record ->
                        assertThat(record.customerId())
                                .isEqualTo(customerA));
        assertThat(auditStore.findByOrderId(orderB))
                .hasValueSatisfying(record ->
                        assertThat(record.customerId())
                                .isEqualTo(customerB));

        assertThat(publishedEvents.ofType(EmailPrepared.class)
                .matching(e -> orderA.equals(e.orderId())))
                .hasSize(1);
        assertThat(publishedEvents.ofType(EmailPrepared.class)
                .matching(e -> orderB.equals(e.orderId())))
                .hasSize(1);
        assertThat(publishedEvents.ofType(OrderAuditRecorded.class)
                .matching(e -> orderA.equals(e.orderId())))
                .hasSize(1);
        assertThat(publishedEvents.ofType(OrderAuditRecorded.class)
                .matching(e -> orderB.equals(e.orderId())))
                .hasSize(1);
    }
}
```

### 4.1. Why Must Assertions Be Separated per Listener?

If you only assert:

```java
assertThat(publishedEvents.ofType(OrderConfirmed.class))
        .hasSize(1);
```

the test still passes even if the email listener **never ran at all** or the audit listener wrote wrong data. Conversely, `oneInputProducesBothIndependentResults` checks **two separate stores** and **two result event types** for the same `orderId`.

In the duplicate-event test, the source has two `OrderConfirmed` events, yet each listener produces one outcome. Therefore, count assertions must explicitly specify **whether you are counting the source event or each consumer's result event**. If two result events match only in total count because both were emitted by one listener, checking by type and ID catches that imbalance.

### 4.2. Verify Outcomes, Not Just Listener Invocations

`Mockito.verify(emailListener).on(event)` can verify a method call, yet it does not prove an email draft was created properly or a result event was published. Module behavior tests should prioritize:

1. **Controllable input:** a public event with fixture `orderId` and `customerId`.
2. **Observable side effects:** `EmailDraft` and `AuditRecord` exist with expected values.
3. **Public outcomes:** `EmailPrepared` and `OrderAuditRecorded` have accurate payloads.

When moving from fake stores to real repositories, add data reads across appropriate transaction boundaries; `PublishedEvents` alone does not prove commits.

### 4.3. Why Doesn't the Test Assert Email Before Audit?

Both listeners handle independent responsibilities. Spring offers listener ordering in certain synchronous setups, yet the example **does not specify** that email must run before audit. Thus the test checks **both outcomes** rather than writing:

```text
EmailPrepared must always appear before OrderAuditRecorded
```

An ordering assertion like that breaks easily when dispatch order changes without violating any business contract. If ordering is genuinely mandatory, clearly define the coordination mechanism, transactions, and where ordering is verified; never infer it simply because two listeners receive the same event.

## 5. Testing Errors When One Listener Throws an Exception

An important question: **If the audit listener throws an exception, does the email listener still run?**

There is no "always yes" answer for every configuration:

- With a **synchronous** multicaster and default error handling, an exception from one listener can propagate back through `publishEvent(…)` and prevent remaining listeners from being invoked. Which listener runs first also depends on ordering configuration.
- With **asynchronous** listeners, consumers can run on different executors and one listener's error does not propagate directly to the publishing thread, yet state and retry mechanisms still need verification.
- With `@TransactionalEventListener` or `@ApplicationModuleListener`, transaction phases and error-handling strategies determine callback timing, publication state, and retryability.

Therefore, **do not write a test assuming listener B always succeeds after listener A fails** unless the application has an explicit fault-isolation contract.

### 5.1. Three Recommended Test Groups

| Group | Stimulus | Assertion |
| --- | --- | --- |
| Fan-out happy path | One valid `OrderConfirmed` | Both email and audit produce the right outcomes |
| Isolated email failure | Simulate email dependency failing | Verify email error policy, retry state, or failure event |
| Isolated audit failure | Simulate audit dependency failing | Verify audit error policy, audit state, and impact on other consumers per design |

If the business requires **one listener failing not to lose another listener's task**, structure the listeners with appropriate execution/recovery mechanisms and write integration tests covering real failure scenarios. Never swallow exceptions in a `try/catch` without recording failure state; that only hides incidents.

### 5.2. Separate Tests for Two Complex Listeners

When two listeners have high complexity, maintain dedicated tests per listener (unit or module integration) alongside a fan-out test:

- Email tests: check data mapping, template selection, deduplication, email preparation failures.
- Audit tests: check audit actions, source details, retention, and duplicate-write policies.
- Fan-out test: check that both beans are registered by Spring, can receive the same public event, and produce the right outcomes.

This organization quickly pinpoints which consumer failed instead of seeing one large assertion fail.

## 6. @ApplicationModuleTest Scope When Listeners Span Multiple Modules

The main example has both listeners inside `notifications`. Because the test lives in `com.example.shop.notifications`, `@ApplicationModuleTest` can bootstrap that module in module test scope. The `OrderConfirmed` event is a **public type** of `orders`; the test publishes this object directly without starting the order-processing service.

If the design changes to:

```text
orders → OrderConfirmed
          ├─ notifications.EmailPreparationListener
          ├─ auditing.OrderAuditListener
          └─ billing.InvoiceListener
```

then an `@ApplicationModuleTest` focused on `notifications` **does not by default start** listeners located in `auditing` and `billing`. Seeing only email created in that test **does not mean** the other two listeners are missing in production; they are simply outside the bootstrap scope.

Split testing into:

1. **Consumer module tests:** publish `OrderConfirmed` and verify the listener outcomes in each respective module.
2. **Multi-module or full-application integration tests:** bootstrap the required modules (e.g., `@SpringBootTest`) to verify one source event reaches all expected consumers.
3. **Architecture verification:** `ApplicationModules.verify()` to ensure consumers only depend on `orders`'s public API and create no invalid dependency cycles.

Do not widen bootstrap scope just to make individual tests pass; a suite combining small module tests with a few key integration tests is usually easier to maintain.

## 7. When Both Listeners Run After Commit or Asynchronously

In real Spring Modulith applications, many consumers are structured with `@ApplicationModuleListener`, or with `@TransactionalEventListener(phase = AFTER_COMMIT)` and `@Async`. In that case:

- `publishEvent(new OrderConfirmed(…))` may be called **inside the `orders` module's transaction**.
- Post-commit listeners are triggered only if the source transaction **commits successfully**.
- Asynchronous listeners can finish at different times.
- Both listeners having received the source event does **not** mean both side effects committed.

```mermaid
sequenceDiagram
    participant Orders as orders transaction
    participant Spring as Spring event infrastructure
    participant Email as Email listener
    participant Audit as Audit listener
    participant Db as Database
    Orders->>Spring: publish OrderConfirmed
    Orders->>Db: COMMIT
    par Two consumers may process independently
        Spring-->>Email: triggered after commit
        Email->>Db: saves email result
    and
        Spring-->>Audit: triggered after commit
        Audit->>Db: saves audit result
    end
    Note over Email,Audit: Do not assume completion order
```

### 7.1. Scenario Waiting for One Listener's Result

`Scenario` fits when a test needs to wait for an asynchronous listener's result event. With a real workflow whose transaction commits and an email listener publishing `EmailPrepared`:

```java
@Test
void waitsForEmailListener(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.stimulate(() -> orderWorkflow.confirm(orderId))
            .andWaitForEventOfType(EmailPrepared.class)
            .matching(e -> orderId.equals(e.orderId()))
            .toArriveAndVerify(e ->
                    assertThat(e.templateCode())
                            .isEqualTo("ORDER_CONFIRMED"));
}
```

This is a **test-body template**, assuming `orderWorkflow` is a bean from the publishing module, `Scenario` is injected into the test, and the email listener is within bootstrap scope. Typical imports are `org.springframework.modulith.test.Scenario`, `java.util.UUID`, and static AssertJ `assertThat`. If the stimulus calls a `@Transactional` service, ensure the transaction commits per the semantics of `Scenario` and your Spring Modulith version.

**Important:** This test only waits for **`EmailPrepared`**. It **does not prove** the audit listener finished. Never infer from one consumer emitting an event that other consumers succeeded.

### 7.2. Waiting for Both Outcomes via Business Conditions

When you must verify that both email and audit persisted durable data, wait for **two independent conditions** rather than waiting for one event and checking the other database too early.

Example snippet of an integration test using Awaitility, after the stimulus has actually committed:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            assertThat(emailRepository.findByOrderId(orderId))
                    .isPresent();
            assertThat(auditRepository.findByOrderId(orderId))
                    .isPresent();
        });
```

This snippet illustrates **the wait and assertion step**, not an entire test class. It assumes `emailRepository` and `auditRepository` are real repositories, `findByOrderId` returns `Optional`, `orderId` is assigned, the source transaction committed, and Awaitility is on the test classpath. Static import `org.awaitility.Awaitility.await`, `java.time.Duration`, and AssertJ `assertThat` are required. In a real application, once both records appear, also verify **content** and, if needed, **count** via queries/unique constraints.

`Scenario` may support state-waiting via your version's API; pick the tool matching your goal while keeping the same principle: **wait for both side effects before concluding both listeners finished**. Never use `Thread.sleep(500)` because executor/database latency varies between developer machines and CI.

### 7.3. Transaction Rollback

With `AFTER_COMMIT` listeners, a rolled-back transaction must not trigger post-commit handling. Tests must distinguish:

| Situation | Source event `OrderConfirmed` | Post-commit email/audit outcomes |
| --- | --- | --- |
| `publishEvent` called inside an open transaction | May already be observed | Should not exist yet |
| Transaction committed, listeners completed | Present | Present per contract |
| Transaction rolled back | May still be captured in test | Not created by `AFTER_COMMIT` listeners |

If a JUnit test is wrapped in an auto-rollback transaction, post-commit listeners may never run and waiting for both outcomes will time out. Establish clear commit boundaries with `Scenario` or `TransactionTemplate`; avoid treating source event appearance as proof the database committed.

## 8. Event Publication Registry and Multiple Listeners

Spring Modulith provides the **Event Publication Registry** to track application event delivery/processing for qualifying transactional event listeners. When one event has multiple target listeners, the registry can track **publications to each target listener**; completion lifecycles can differ as one listener succeeds while another fails or awaits retry.

Therefore, do not draw this inference:

```text
publishEvent() called 1 time
=> registry must always have 1 row
=> all listeners processed successfully
```

These statements are not equivalent. Record counts and registry states depend on storage configuration, target listener lists, transactions, completion statuses, and publication retention/deletion policies per version. `PublishedEvents` verifies **events published in the test**, not the entire registry lifecycle.

To verify retry mechanics and durability, write integration tests against the project's actual registry implementation under controlled failure conditions. Happy-path tests with `PublishedEvents` remain useful, yet they do not replace recovery testing when a consumer fails.

## 9. Idempotency Must Be Evaluated per Listener

If `OrderConfirmed` is redelivered twice, the email listener may need to ensure only one email is prepared; the audit listener may have a different requirement, such as recording **every receipt** of the event for investigation. Do not assume all consumers apply the same deduplication policy.

In the main example, the chosen contract is:

| Consumer | Idempotency key | Expected outcome on 2 identical events |
| --- | --- | --- |
| Email | `orderId` | One `EmailDraft` and one `EmailPrepared` |
| Audit | `orderId` | One `AuditRecord` and one `OrderAuditRecorded` |

If audit business rules require a history of every processing attempt, adjust the contract and tests accordingly—for example, adding a `deliveryId` or source event identifier and storing every receipt. **Do not force audit to record only once** merely because email has that contract.

In production with a database, a `findById → if absent then save` pattern risks race conditions across multiple workers. You need unique constraints, transactions, and proper conflict handling. For external effects like sending emails, issuing invoices, or pushing messages, consider outbox/retry strategies and consumer-side idempotency; a `hasSize(1)` in a test does not prove *distributed exactly-once*.

## 10. Common Pitfalls and Diagnostics

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| `OrderConfirmed` in `PublishedEvents` yet email missing | Email listener unregistered, threw error, or not finished | Check bean, bootstrap, side effects, and wait mechanism |
| Email exists, audit missing | Audit listener outside test scope or failed | Test audit module separately and add multi-module integration test |
| Test passes when only one listener runs | Only asserted source event or one outcome | Assert outcomes of **each** listener |
| Total of two result events yet wrong transaction | Only counted total without filtering `orderId` | Assert each type and each correlation key |
| Test fails intermittently | Two async listeners, assertion ran too early | Use `Scenario` or wait on both conditions with timeout |
| Test checks Email before Audit and flakes | Order between listeners is not part of contract | Remove unnecessary ordering assertion |
| Two listeners called again cause duplicates | Missing idempotency/unique constraint | Test redelivery, add keys and transactions |
| `AFTER_COMMIT` listener never runs | Source transaction rolled back, test did not commit | Check transaction phase and commit boundaries |
| One listener failure stops the other | Synchronous exception propagated through multicaster | Design error policy and test matching configuration |
| Registry count differs from source event count | Registry tracks publications per target listener | Distinguish counting units, statuses, and configuration |

## 11. CI Quality Gates and Spring Modulith Boundaries

The **Spring Modulith Verification & Testing** module focuses on both **architectural correctness** and **runtime behavior**. A fan-out flow's test suite should include complementary layers:

**Architecture:** run `ApplicationModules.verify()` to detect dependency cycles and consumers accessing unexposed packages of the publishing module:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative name for the actual Spring Boot application class. This test does not prove the email or audit listener ran; it only protects architectural rules.

**Module behavior:** use `@ApplicationModuleTest` to test each listener with public events and observable side effects.

**Multi-module integration:** add broader-scope tests only when needed to confirm `orders` publishes real events and all expected consumers are bootstrapped, especially with post-commit, async, or database-backed processing.

In CI, include these tests in the JUnit run step (e.g., `mvn test` or `./gradlew test`). The quality gate should fail if a listener is removed, moved to the wrong package, produces a wrong payload, duplicates processing, or violates dependency rules. For async tests, set finite timeouts and prepare fixtures/cleanup for committed data to minimize flakiness.

## 12. Hands-on Exercise

Try the following experiments with `OrderConfirmedFanoutTests`:

1. **Happy path:** publish one `OrderConfirmed` and verify one `EmailDraft`, one `AuditRecord`, one `EmailPrepared`, and one `OrderAuditRecorded` with the same `orderId`.
2. **Remove one listener:** temporarily remove `@EventListener` on `OrderAuditListener.on(…)`. Confirm the fan-out test fails on the audit assertion even though email assertions may still pass.
3. **Wrong payload:** change `event.customerId()` in `EmailPreparationListener` to `UUID.randomUUID()`. The fixture test must detect the wrong customer on the email.
4. **Duplicate event:** publish the same event twice. Verify two source events yet only one outcome per listener per the demo contract.
5. **Two orders:** send events for two different IDs. Verify each outcome by ID rather than counting only totals.
6. **Ordering:** observe callback order in a synchronous setup and explain why you should not turn that incidental observation into a contract unless required by business rules.
7. **Asynchronous:** convert one listener to `@Async` with `@EnableAsync` or structure with `@ApplicationModuleListener`. Replace immediate assertions with waiting for outcome conditions; distinguish published events from committed data.
8. **Multiple modules:** move the audit listener to an `auditing` module. Write a dedicated module test for auditing and an integration test bootstrapping all consumers, while running `ApplicationModules.verify()`.

**Completion criteria:** tests fail when a listener is missing, payload is wrong, duplicate processing violates the contract, or IDs are mixed up; learners can explain why one source event and two listeners do not automatically imply ordering, shared transaction, or completion guarantees.

## 13. Knowledge Check

**Question 1.** Does `assertThat(events.ofType(OrderConfirmed.class)).hasSize(1)` prove both email and audit listeners ran?

**Answer:** Not yet. That assertion only verifies the source event; you must verify side effects and result events of **each listener**.

**Question 2.** Why shouldn't you assert that `EmailPrepared` always precedes `OrderAuditRecorded`?

**Answer:** Two independent listeners have no ordering requirement. Callback or completion order can change with configuration and scheduling; such an assertion is appropriate only when the contract explicitly specifies order.

**Question 3.** A test running in `notifications` does not see a listener in `auditing`. Is that listener definitely broken?

**Answer:** No. `@ApplicationModuleTest` scopes bootstrap per module; listeners in other modules may not have started. Test the right module or write a multi-module integration test.

**Question 4.** If the source event is published twice yet each consumer produces only one outcome, what does the test prove?

**Answer:** Within test scope, each consumer obeys its defined idempotency rule. It does not yet prove exactly-once handling across multiple JVMs, process crashes, or broker redeliveries.

**Question 5.** One `AFTER_COMMIT` listener emits a result event; can you conclude the other consumer also committed its data?

**Answer:** No. Each listener can have its own transaction or completion timing. To assert all consumers finished, check each consumer's own state.

## Conclusion

To **test multiple listeners for the same event**, distinguish one source event from each consumer's business reaction. In Spring Modulith, `@ApplicationModuleTest` can publish a public event via `ApplicationEventPublisher`, then use `PublishedEvents` paired with store/repository checks to verify each listener's individual outcome. Filter by `orderId`, assert counts and payloads, test duplicate events, and avoid enforcing order unless required by the contract. For consumers across multiple modules, post-commit listeners, or async listeners, widen bootstrap scope and wait for bounded completion conditions. Combining these behavior tests with `ApplicationModules.verify()` lets CI protect both architectural boundaries and fan-out event correctness.

## References

- [Spring Modulith Reference — Testing application modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with application events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Application module fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Framework Reference — Application events and listeners](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events-annotation)
- [Spring Framework Reference — Transaction-bound events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
