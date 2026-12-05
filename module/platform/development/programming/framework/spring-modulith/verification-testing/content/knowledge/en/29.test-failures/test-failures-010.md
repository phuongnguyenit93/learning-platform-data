# Duplicate Event or Missing Event Publication Errors

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, event bugs are not limited to "event not seen". Two particularly dangerous regressions are **events published more times than the contract permits** and **events that should have been published yet were missed**. Without verifying exact **counts**, **business identifiers**, **payloads**, and **transaction boundaries**, a test can stay green while downstream processes duplicate invoices, duplicate notifications, or drop tasks.

This lesson focuses directly on those two bugs, with these objectives:

- Clearly define the contract "one event per accepted state transition", without confusing it with "one event per method call".
- Distinguish **duplicate commands**, **duplicate source publications**, **fan-out to multiple listeners**, **retries/redeliveries**, and **duplicate side effects**.
- Use `@ApplicationModuleTest` + `PublishedEvents` to assert **0/1/N events** by `orderId`, `eventId`, and payload; avoid using only `contains` when the contract demands exactly once.
- Reproduce and fix a duplicate-publication path and a missing-publication path, including errors occurring **between state persistence and event publication**.
- Test concurrent commands deterministically with synchronization barriers rather than `Thread.sleep`.
- Understand the limits of in-memory idempotency and why **unique constraints**, a **transactional outbox**, or reliable event-delivery mechanisms are needed in durable systems.
- Distinguish published events from executed `AFTER_COMMIT` listeners, arrived `Scenario` outcomes, and committed DB side effects.
- Bring event-count checks, `ApplicationModules.verify()` architecture verification, and integration tests into CI quality gates.

## 1. First Define “Missing” and “Duplicate” Against Which Contract?

Consider the **order submission** use case in the `orders` module. The event name is `OrderSubmitted`; it represents an order being **accepted for the first time**.

Conventions in this example:

1. First `submit(orderId, customerId)` with valid data → returns `true` and publishes **exactly one** `OrderSubmitted` for `orderId`.
2. Re-sending the command with **the same `orderId`** → returns `false`, **publishes no second event**.
3. Two distinct `orderId`s both accepted → **two events**, one per ID.
4. Input missing `orderId` or `customerId` → rejected **before mutating state** and **publishes no event**.
5. `OrderSubmitted.eventId` identifies **a meaningful publication/event instance**, whereas `orderId` identifies **the business order**.

This is the **specific contract of this example**, not a universal law for all domain events. In some businesses, each valid retry warrants an attempt event; in others, multiple state transitions of the same entity emit multiple events of different types. Always define the **unit of counting** before asserting.

| Scenario | Incoming command | Expected `OrderSubmitted` event | Explanation |
| --- | --- | --- | --- |
| New order A | `submit(A, C1)` | 1 for A | Initial state transition |
| Retry A | `submit(A, C1)` again | 0 new; total still 1 for A | Duplicate command blocked |
| New order B | `submit(B, C2)` | 1 for B | B is an independent entity |
| Missing customer ID | `submit(C, null)` | 0 for C | Invalid input |
| Two concurrent calls for A | Parallel `submit(A, C1)` | Total 1 for A | Must decide "who wins" atomically |

### 1.1. Do Not Count Every Event in the Context When You Only Need One Order

This assertion:

```java
assertThat(events.ofType(OrderSubmitted.class)).hasSize(1);
```

can be misleading if the same test creates multiple valid orders or unrelated stimuli. Count by **correlation key**:

```java
assertThat(events.ofType(OrderSubmitted.class)
        .matching(e -> orderId.equals(e.orderId())))
        .hasSize(1);
```

If a test exercises **a batch** and the contract expects exactly two accepted orders, assert both **total event count** and **one event per ID**. Counting only a total of 2 can still mask a bug where A published twice and B published zero times.

### 1.2. One Event Delivered to Multiple Listeners Is Not Two Publications

```text
OrderSubmissionService
  └── publish OrderSubmitted [1 time]
       ├── InventoryListener.on(...)  [1 callback]
       └── AnalyticsListener.on(...)  [1 callback]
```

This is **one publication** with **two consumers**. A publication registry may record two **target publication records** (depending on the tracking mechanism); that does not mean the publisher called `publishEvent` twice.

Conversely, a listener re-running on retry can produce two **callback attempts** for the same source event. That is a **delivery/idempotency** concern, not necessarily duplicate source publication.

## 2. Matrix Distinguishing Types of Duplicates

| Type | Typical evidence | Where to fix? |
| --- | --- | --- |
| **Duplicate command** | Same `orderId` sent twice from API/queue | Use-case idempotency; persist decision by business key |
| **Duplicate publication** | `PublishedEvents` records 2 `OrderSubmitted` for the same `orderId` when contract expects 1 | Publisher: two publish branches, retries, recursive event listeners |
| **Intentional fan-out** | One `OrderSubmitted`, two distinct listeners invoked | Do not change publisher; test each listener contract |
| **Redelivery/retry** | Same `eventId` processed multiple times | Consumer idempotency/retry policy |
| **Duplicate business transition** | Two transactions both insert order A | Unique constraint/transaction locking/atomic insert |
| **Duplicate side effect** | One invoice/email created twice from one source event | Listener and gateway idempotency, DB uniqueness |
| **Missing publication** | Order A accepted yet no `OrderSubmitted` | Missing branch, exception, state→publish gap |
| **Missing consumption** | Source event exists yet listener never finishes | Bootstrap scope, transaction commit, async/retry |

**Guidance:** if `PublishedEvents` records exactly **one** source event yet downstream creates two invoices, do not fix the publisher to "publish less". Inspect listeners, redelivery, and invoice idempotency.

## 3. Classic Bug Path: Publishing Twice from the Same Use Case

Abbreviated example:

```java
public void submit(UUID orderId, UUID customerId) {
    publisher.publishEvent(new OrderSubmitted(
            UUID.randomUUID(), orderId, customerId));

    if (auditEnabled) {
        // Bug: audit branch emits the same domain event type again.
        publisher.publishEvent(new OrderSubmitted(
                UUID.randomUUID(), orderId, customerId));
    }
}
```

If the contract is **one event when the order is accepted**, the audit branch above produces an extra publication; both may carry different `eventId`s yet **the same `orderId`**. An assertion checking only "there is some `OrderSubmitted`" will not catch this bug.

A similar bug occurs when:

- Both controller and service publish an event for the same state transition.
- A service calls publish inside `try` and publishes again inside `finally`.
- Two decorator/audit layers both invoke `publisher.publishEvent(…)`.
- Retry code wraps the publish call even though the business transaction already succeeded.
- Two concurrent requests both check `exists == false` before writing without a unique constraint.

**Fix rule:** designate **one owner for emitting the domain event** and bind it to **one accepted state transition**, rather than every pass through an execution branch.

## 4. Java 17 Example: Publisher Controlling Duplicate Commands

The example's goal is observing the **publication contract in a small `ApplicationContext`**, without simulating a database or broker yet. Directory structure:

```text
src/main/java/com/example/shop/
├── ShopApplication.java                # @SpringBootApplication
└── orders/
    ├── OrderSubmitted.java
    ├── AcceptedOrderRegistry.java
    └── OrderSubmissionService.java

src/test/java/com/example/shop/orders/
    ├── OrderSubmissionModuleTests.java
    └── OrderSubmissionConcurrencyTests.java
```

The application assumes Spring Modulith detects `orders` as an application module beneath root package `com.example.shop`. `@ApplicationModuleTest` resides in the same module package.

Maven test dependency (using a Spring Modulith BOM compatible with Spring Boot):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 4.1. Event Containing Both eventId and Business Key

File `src/main/java/com/example/shop/orders/OrderSubmitted.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderSubmitted(
        UUID eventId,
        UUID orderId,
        UUID customerId) {
}
```

For bug analysis:

- `eventId` identifies **the same event redelivered**.
- `orderId` identifies **distinct events referring to the same order**.
- `customerId` is part of the payload to verify, not a substitute for `orderId` when filtering.

Two events with different `eventId`s yet the same `orderId` **are still duplicate publications under this lesson's contract**. Two callbacks with the same `eventId` are likely **redelivery**, not two source publications.

### 4.2. Registry Accepting Each orderId Once Within One JVM

File `src/main/java/com/example/shop/orders/AcceptedOrderRegistry.java`:

```java
package com.example.shop.orders;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public class AcceptedOrderRegistry {

    private final Set<UUID> accepted =
            ConcurrentHashMap.newKeySet();

    public boolean acceptIfNew(UUID orderId) {
        return accepted.add(orderId);
    }

    public void remove(UUID orderId) {
        accepted.remove(orderId);
    }
}
```

`ConcurrentHashMap.newKeySet().add(…)` is atomic within **one JVM**: if two threads concurrently add the same `orderId`, only one receives `true`. This is a fixture illustrating in-memory idempotency and **does not replace** unique constraints or database transactions across multiple instances.

### 4.3. Service Publishing Exactly Once per Acceptance

File `src/main/java/com/example/shop/orders/OrderSubmissionService.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderSubmissionService {

    private final AcceptedOrderRegistry acceptedOrders;
    private final ApplicationEventPublisher publisher;

    public OrderSubmissionService(
            AcceptedOrderRegistry acceptedOrders,
            ApplicationEventPublisher publisher) {
        this.acceptedOrders = acceptedOrders;
        this.publisher = publisher;
    }

    public boolean submit(UUID orderId, UUID customerId) {
        // Validate BEFORE mutating state or publishing.
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");

        if (!acceptedOrders.acceptIfNew(orderId)) {
            return false; // Duplicate command: do not emit another event.
        }

        publisher.publishEvent(new OrderSubmitted(
                UUID.randomUUID(), orderId, customerId));

        return true;
    }
}
```

In this example, the **only branch calling `publishEvent(…)`** is the one just accepted by the registry. No other controller/decorator publishes. For concurrent calls within **one JVM**, the registry limits duplicate source publications per `orderId`.

**Very important warning:** `acceptIfNew` happens **before** `publishEvent`. If the JVM crashes or the publisher throws in between, the registry already marked the order accepted while the event is missing; retrying the same `orderId` will be rejected without compensating the event. This example demonstrates **at-most-once attempt**, **not guaranteed exactly-once or zero event loss**. Section 9 addresses this gap with transactions/outbox.

## 5. JUnit @ApplicationModuleTest: Catching Duplicate/Missing Errors by ID

File `src/test/java/com/example/shop/orders/OrderSubmissionModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderSubmissionModuleTests {

    @Autowired
    OrderSubmissionService submissions;

    @Autowired
    AcceptedOrderRegistry acceptedOrders;

    @Test
    void firstSubmissionPublishesExactlyOneEvent(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        try {
            assertThat(submissions.submit(orderId, customerId))
                    .isTrue();

            var published = events.ofType(OrderSubmitted.class)
                    .matching(event ->
                            orderId.equals(event.orderId()));

            assertThat(published)
                    .hasSize(1)
                    .allSatisfy(event -> {
                        assertThat(event.eventId()).isNotNull();
                        assertThat(event.orderId()).isEqualTo(orderId);
                        assertThat(event.customerId()).isEqualTo(customerId);
                    });
        } finally {
            acceptedOrders.remove(orderId);
        }
    }

    @Test
    void repeatedCommandDoesNotPublishAgain(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        try {
            assertThat(submissions.submit(orderId, customerId))
                    .isTrue();
            assertThat(submissions.submit(orderId, customerId))
                    .isFalse();
            assertThat(submissions.submit(orderId, customerId))
                    .isFalse();

            assertThat(events.ofType(OrderSubmitted.class)
                    .matching(event ->
                            orderId.equals(event.orderId())))
                    .hasSize(1); // 3 commands, 1 accepted transition.
        } finally {
            acceptedOrders.remove(orderId);
        }
    }

    @Test
    void distinctOrdersEachHaveOneEvent(
            PublishedEvents events) {

        UUID orderA = UUID.randomUUID();
        UUID orderB = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        try {
            assertThat(submissions.submit(orderA, customerId))
                    .isTrue();
            assertThat(submissions.submit(orderB, customerId))
                    .isTrue();

            var all = events.ofType(OrderSubmitted.class);
            var forA = all.matching(event ->
                    orderA.equals(event.orderId()));
            var forB = all.matching(event ->
                    orderB.equals(event.orderId()));

            assertThat(forA).hasSize(1);
            assertThat(forB).hasSize(1);

            // With exactly two stimuli in an isolated test:
            assertThat(all).hasSize(2);
        } finally {
            acceptedOrders.remove(orderA);
            acceptedOrders.remove(orderB);
        }
    }

    @Test
    void invalidCommandPublishesNothing(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();

        assertThatThrownBy(() ->
                submissions.submit(orderId, null))
                .isInstanceOf(NullPointerException.class)
                .hasMessage("customerId");

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .isEmpty();
    }
}
```

### 5.1. Which Test Catches Which Bug?

| Test | Contract | Regressions detected |
| --- | --- | --- |
| `firstSubmissionPublishesExactlyOneEvent` | One new order → exactly one event with right payload | Missing event, published twice, wrong order/customer ID |
| `repeatedCommandDoesNotPublishAgain` | Retry same order → total remains one event | Re-publishing on duplicate command |
| `distinctOrdersEachHaveOneEvent` | Two distinct orders → one event per order | A emitted twice/B missing, or total missing/duplicated |
| `invalidCommandPublishesNothing` | Invalid input → zero events | Publishing before validation or wrong error branch |

Assertions like `isNotEmpty()` or `anySatisfy(…)` **do not substitute** for `hasSize(1)` when business logic requires an exact count. They can pass when two identical events exist.

### 5.2. Why Use Both eventId and orderId?

Count by `orderId` to enforce the "one event per order" contract. Verify `eventId` is non-null so downstream receives an event identifier. In retry/redelivery tests, compare **matching `eventId`**; when checking duplicate business publications, specifically watch for **two different `eventId`s with the same `orderId`**.

Do not use `eventId` as the sole uniqueness key for every contract. For instance, if a bug publishes `OrderSubmitted(eventId1, orderA, ...)` and `OrderSubmitted(eventId2, orderA, ...)`, an assertion checking "each eventId is unique" stays green while the business contract is violated.

### 5.3. Why Not Assert All Context Events in Every Test?

`PublishedEvents` is scoped by Spring Modulith to observe published events per test. When async callbacks or cached test contexts exist, background events from other tests can cause noise if the suite is not properly isolated. **Filtering by ID** is an essential guardrail, alongside cleanup and worker lifecycle management.

In `distinctOrdersEachHaveOneEvent`, checking `hasSize(2)` across all `OrderSubmitted` makes sense because the test **triggers only two synchronous stimuli** and no consumer emits extra `OrderSubmitted` events. In integration suites with multiple sources of the same event type, assert per key set and clarify when all relevant publishers have finished.

## 6. Concurrency Test: Two Commands with the Same ID, Only One Publisher Wins

A duplicate bug often hides under sequential calls yet appears when two requests execute concurrently:

```java
if (!repository.existsByOrderId(orderId)) {
    repository.save(newOrder);
    publisher.publishEvent(event);
}
```

This is **racy code**, not a recommended implementation. Both threads can observe `exists == false` and both save/publish. Even with a DB unique constraint, one transaction fails yet publish timing must be controlled: the event may have been published before the losing transaction rolled back.

With `AcceptedOrderRegistry` using atomic insertion in the JVM, we can write a JUnit test coordinating threads to start together without `Thread.sleep`.

File `src/test/java/com/example/shop/orders/OrderSubmissionConcurrencyTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;

class OrderSubmissionConcurrencyTests {

    @Test
    void concurrentCommandsForSameOrderPublishOnce()
            throws Exception {

        var accepted = new AcceptedOrderRegistry();
        var observed = new CopyOnWriteArrayList<Object>();
        ApplicationEventPublisher publisher = observed::add;
        var submissions =
                new OrderSubmissionService(accepted, publisher);

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        int callers = 8;
        var start = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(callers);

        try {
            List<Future<Boolean>> results = new ArrayList<>();

            for (int i = 0; i < callers; i++) {
                results.add(pool.submit(() -> {
                    start.await();
                    return submissions.submit(orderId, customerId);
                }));
            }

            start.countDown();

            int acceptedCount = 0;

            for (Future<Boolean> result : results) {
                if (result.get(5, TimeUnit.SECONDS)) {
                    acceptedCount++;
                }
            }

            assertThat(acceptedCount).isEqualTo(1);
            assertThat(observed)
                    .hasSize(1)
                    .allSatisfy(event -> {
                        assertThat(event)
                                .isInstanceOf(OrderSubmitted.class);
                        var submitted = (OrderSubmitted) event;
                        assertThat(submitted.orderId())
                                .isEqualTo(orderId);
                    });
        } finally {
            start.countDown(); // Ensure no thread hangs if assertion fails.
            pool.shutdownNow();
        }
    }
}
```

**What this proves:** with one `OrderSubmissionService` instance and a shared in-memory registry, eight calls with the same `orderId` yield **one acceptance** and **one publisher call** absent abnormal failures.

**What this does not prove:** that two separate application instances with distinct maps, database transactions, or message brokers achieve "exactly once". For durable uniqueness across instances, the acceptance decision must be guarded by a database unique constraint/transaction or an appropriate distributed synchronization mechanism.

### 6.1. Avoid “Parallel” Tests Using Sleep

Two spawned threads called sequentially may not reliably create contention. `CountDownLatch` gives them a shared starting gate and `Future.get(…, TimeUnit.SECONDS)` provides a finite timeout. Still, this is a **test for an in-memory synchronization strategy**, not a substitute for stress tests or integration tests with real unique constraints.

## 7. Why Can an Event Still Be Missing Even with Duplicate Prevention?

Look back at the service:

```java
if (!acceptedOrders.acceptIfNew(orderId)) {
    return false;
}

publisher.publishEvent(new OrderSubmitted(
        UUID.randomUUID(), orderId, customerId));
```

There is a **gap** between the two operations:

```mermaid
sequenceDiagram
    participant C as Caller
    participant R as Registry
    participant P as Publisher

    C->>R: acceptIfNew(orderA)
    R-->>C: true, orderA accepted
    C->>P: publish OrderSubmitted
    Note over C,P: Exception/process crash before publish succeeds
    C-->>C: Command fails
    C->>R: retry acceptIfNew(orderA)
    R-->>C: false
    Note over C,P: Does not publish again => missing event
```

This is a critical failure pattern: **business state was recorded, yet the required event was not durably saved/sent**. In-memory idempotency alone cannot solve this.

### 7.1. JUnit Deterministically Reproducing the Failure Window

The unit test below **deliberately demonstrates the flaw** in the demo service; it is not a test expected to pass as production-grade delivery:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.ArrayList;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;

class OrderPublicationGapTests {

    @Test
    void acceptedOrderCanLoseItsEventWhenPublishThrows() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        var accepted = new AcceptedOrderRegistry();

        ApplicationEventPublisher failingPublisher = event -> {
            throw new IllegalStateException("Publishing failed");
        };
        var firstAttempt =
                new OrderSubmissionService(accepted, failingPublisher);

        assertThatThrownBy(() ->
                firstAttempt.submit(orderId, customerId))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Publishing failed");

        var observed = new ArrayList<Object>();
        ApplicationEventPublisher recoveredPublisher = observed::add;
        var retry =
                new OrderSubmissionService(accepted, recoveredPublisher);

        // Order is still treated as accepted by the registry.
        assertThat(retry.submit(orderId, customerId)).isFalse();

        // No event reached the recovered publisher.
        assertThat(observed).isEmpty();
    }
}
```

The test is valuable because it makes the **failure window observable and reproducible** without relying on random timing. It also reminds us that `PublishedEvents` in a module test typically verifies **in-process publication attempts** rather than proving a publication was durably saved or delivered outside the process.

**The right fix is not** deleting idempotency or publishing on every duplicate command. The right fix for durable systems is putting the **state transition** and the **outbox event record** inside the same database transaction, then letting a relay deliver events with retries.

## 8. When Events Are Missing Due to Code Branches Rather Than Transactions

Beyond failure windows, common logic bugs causing missing events include:

- An early `return` after already accepting the business transition.
- Swallowing a caught exception without publishing an event after mutating state.
- An inverted `if` condition that publishes only for rejected commands.
- Publishing the event only in one endpoint while batch/import flows update the same entity without emitting the event.
- Test using a different customer ID, causing `matching` to miss and look like a missing event.
- Event type renamed while consumers/tests still wait for the old type.
- `@TransactionalEventListener(AFTER_COMMIT)` never running because the transaction rolled back, even though the source event was published.

### 8.1. Buggy Code Path: Returning Before Publishing

```java
public boolean submit(UUID orderId, UUID customerId) {
    Objects.requireNonNull(orderId);
    Objects.requireNonNull(customerId);

    if (acceptedOrders.acceptIfNew(orderId)) {
        return true; // Bug: accepted yet never published OrderSubmitted.
    }

    return false;
}
```

The snippet above is an **illustrative buggy version** and must not be kept alongside the working service in a project. `firstSubmissionPublishesExactlyOneEvent` in section 5 will fail because `PublishedEvents` sees **0 events** for `orderId`.

### 8.2. Faulty Predicate Causing a “False Missing” Error

```java
// Wrong: comparing customerId against the orderId field.
events.ofType(OrderSubmitted.class)
        .matching(event ->
                customerId.equals(event.orderId()));
```

If the event published properly yet `customerId != orderId`, the query returns empty. First verify:

1. Is the **event type** right?
2. Is the **correlation key** checking the right field?
3. Is the test looking for the **source** event or a **listener outcome** event?
4. Is there an overly narrow extra timestamp/payload filter?

Do not edit the publisher when the actual bug is inside the assertion.

## 9. Transactional Outbox: Preventing Missing Events Between DB and Publication

For durable business systems, a stronger contract than the in-memory example is required:

> An order submission transaction is considered accepted only when **both the order record and the `OrderSubmitted` outbox record commit together cleanly**, or both roll back together.

Diagram:

```mermaid
flowchart TD
    A["submit orderA"] --> B["BEGIN DB transaction"]
    B --> C{"insert orderA if absent?"}
    C -->|"Already exists"| D["Do not create new outbox event"]
    C -->|"New"| E["INSERT orders(orderA)"]
    E --> F["INSERT outbox(eventId, orderA, type, payload)"]
    F --> G{"COMMIT succeeded?"}
    G -->|"No"| H["ROLLBACK both orders and outbox"]
    G -->|"Yes"| I["State and intent-to-publish durable together"]
    I --> J["Outbox relay reads pending records"]
    J --> K["Publish / retry per protocol"]
    K --> L["Consumer idempotent by event/business key"]
```

### 9.1. Service Pattern Using Database Transactions

The snippet below **illustrates the adapter/repository contract**; `insertIfAbsent` must be implemented atomically **in the database**, backed by a unique constraint on `orderId` (such as vendor-specific insert-on-conflict or transactional insert properly catching unique violations). Do not rely on `existsById` followed by `save` as two separate operations under concurrency.

```java
@Service
public class TransactionalOrderSubmissionService {

    private final OrderWritePort orders;
    private final OutboxWritePort outbox;

    public TransactionalOrderSubmissionService(
            OrderWritePort orders,
            OutboxWritePort outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public boolean submit(UUID orderId, UUID customerId) {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);

        if (!orders.insertIfAbsent(orderId, customerId)) {
            return false;
        }

        outbox.append(new OutboxRecord(
                UUID.randomUUID(),
                orderId,
                "OrderSubmitted",
                customerId));

        return true;
    }
}
```

This snippet **cannot be treated as a standalone runnable class** without your project's `OrderWritePort`, `OutboxWritePort`, `OutboxRecord`, imports, and transaction manager. When implementing, verify **both ports share the same datasource and real transaction**, an outbox insert exception rolls back the whole transaction, and no `@Transactional` self-invocation bypasses the proxy.

With this approach, the event may not appear in `PublishedEvents` immediately when calling `submit`: the service only persists the **outbox intent**, while a relay publishes post-commit. Hence contract tests must adapt:

- Assert one order row and **one outbox row** sharing `orderId` after commit.
- Retrying the same `orderId` creates no second outbox row.
- An outbox write failure rolls back the order insert.
- Relay retries/redeliveries preserve a stable `eventId` across attempts.
- Consumers handle events idempotently because external delivery may be **at-least-once**.

**Do not refactor to an outbox while still asserting `PublishedEvents` always captures `OrderSubmitted` inside the transaction** if the code no longer calls Spring's `publishEvent` at that moment.

### 9.2. Outbox Does Not Mean Exactly-Once Delivery

A relay can:

1. Successfully publish a message to the broker.
2. Crash before marking the outbox record as sent.
3. Restart and re-publish **the exact same message/eventId**.

This is **redelivery**. A transactional outbox closes the event-loss gap between DB writes and message dispatch, yet you still generally need **consumer idempotency** and can only claim "at-least-once / zero duplicate side effects" verified for your chosen infrastructure. Never claim end-to-end exactly-once solely because the publisher uses an outbox.

## 10. Consumer Idempotency: One Event Can Be Received Multiple Times

Suppose the `billing` module creates one invoice per `orderId`. The consumer might receive the same `OrderSubmitted` again due to retries, or receive **two different `eventId`s with the same `orderId`** due to a publisher bug. If the contract is **one invoice per order**, deduplication for side effects must key on **`orderId`**, not solely `eventId`.

### 10.1. Unit Test Example with an In-Memory Projection

```java
package com.example.shop.billing;

import com.example.shop.orders.OrderSubmitted;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class InvoiceProjection {

    private final ConcurrentMap<UUID, String> invoiceNumbers =
            new ConcurrentHashMap<>();

    public String process(OrderSubmitted event) {
        return invoiceNumbers.computeIfAbsent(
                event.orderId(), id -> "INV-" + id);
    }

    public int invoiceCount() {
        return invoiceNumbers.size();
    }
}
```

JUnit test:

```java
package com.example.shop.billing;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class InvoiceProjectionTests {

    @Test
    void duplicateDeliveryAndDuplicatePublicationCreateOneInvoice() {
        var projection = new InvoiceProjection();
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        var source = new OrderSubmitted(
                UUID.randomUUID(), orderId, customerId);

        // Redeliver the same eventId.
        projection.process(source);
        projection.process(source);

        // Publication with different eventId yet same business orderId.
        var accidentallyPublishedAgain = new OrderSubmitted(
                UUID.randomUUID(), orderId, customerId);
        projection.process(accidentallyPublishedAgain);

        assertThat(projection.invoiceCount()).isEqualTo(1);
    }
}
```

**Limitations:** `ConcurrentHashMap` covers only one JVM and invoice-number generation here is pure with no external gateway calls. In production:

- Databases need a unique constraint on the invoice's `orderId` business key.
- If deduplicating **per-event processing**, add a `processed_events(eventId, consumerName)` table.
- For external side effects like emails or charges, use gateway idempotency keys and/or durable outcome tracking.
- Never use an in-memory `Set<eventId>` alone and call it exactly-once.

### 10.2. Why Is “Received Event” Different from “Created One Invoice”?

One source event can go to two listeners; one listener can be re-invoked after a crash; a callback can fail after inserting an invoice yet before ACKing. Therefore:

- **Source publication count** → check at publisher via `PublishedEvents` or outbox.
- **Invocation attempts** → observe via listener/registry/tracing.
- **Business side-effect count** → check at DB/gateway by `orderId` and unique constraints.

Do not use a number from one layer to infer all other layers.

## 11. Transactions and Rollbacks Complicate What “Published” Means

If a use case has:

```java
@Transactional
public void placeOrder(...) {
    orders.save(entity);
    publisher.publishEvent(new OrderSubmitted(...));
    // Later, the transaction might roll back.
}
```

then the event was dispatched into Spring's event infrastructure **before the source transaction committed**. `PublishedEvents` can observe the publish call, yet that does not guarantee business state in the DB committed.

### 11.1. AFTER_COMMIT Does Not Make Source Events “Disappear”

Listener:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderSubmitted event) {
    // Process after the source transaction commits.
}
```

Requires importing Spring Framework's `TransactionalEventListener` and `TransactionPhase`. Possibilities:

| Transaction at publish time | Source event called `publishEvent`? | `AFTER_COMMIT` listener |
| --- | --- | --- |
| Transaction uncommitted | Yes | Has not run yet |
| Transaction rolled back | May be recorded in publisher tests | Does not run |
| Transaction committed cleanly | Yes | Triggered post-commit |
| Outside transaction, `fallbackExecution = false` | Yes | Does not run |

If `PublishedEvents` has exactly one `OrderSubmitted` while `Scenario` waiting for `InvoicePrepared` times out, inspect **commit and listener scope** rather than concluding the publisher dropped the event.

### 11.2. Test-Managed @Transactional Can Keep Callbacks Unrun Forever

```java
@Test
@Transactional
void problematic(Scenario scenario) {
    // Publish inside the test's transaction, then immediately
    // wait for an AFTER_COMMIT listener inside the same method.
}
```

Spring Test typically rolls back test-managed transactions **after the method exits**. If the test waits for post-commit inside the method, the callback never fires; increasing timeouts will not break this deadlock.

When testing post-commit callbacks, use a transaction that **actually commits before the wait step**, such as `TransactionTemplate` inside a test method without an outer transaction holding it open.

### 11.3. Example of Stimulus Committed Before Waiting for Result

```java
TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

scenario.stimulate(() ->
                tx.executeWithoutResult(status ->
                        publisher.publishEvent(orderSubmitted)))
        .andWaitForEventOfType(InvoicePrepared.class)
        .matching(e -> orderId.equals(e.orderId()))
        .toArriveAndVerify(e ->
                assertThat(e.orderId()).isEqualTo(orderId));
```

This is an **illustrative test body**, not a standalone source file. `transactionManager` must match your infrastructure, `InvoicePrepared` must be an event **actually published by the listener**, and `TransactionTemplate` must own the transaction or configure propagation properly. If `TransactionTemplate(REQUIRED)` merely joins an open test transaction, the callback still will not run.

## 12. Async and Scenario: Waiting for One Event Does Not Prove No Later Duplicates

`Scenario` helps wait for **one outcome** from an asynchronous listener:

```java
scenario.stimulate(() -> orderService.submit(orderId, customerId))
        .andWaitForEventOfType(InvoicePrepared.class)
        .matching(e -> orderId.equals(e.orderId()))
        .toArriveAndVerify(e ->
                assertThat(e.orderId()).isEqualTo(orderId));
```

However, `Scenario` observing **one** matching `InvoicePrepared` only proves **at least one outcome arrived**. If a second callback arrives later, the test may have already exited and missed the duplicate.

### 12.1. Two Assertion Layers for Async

1. **Publisher contract:** synchronous `PublishedEvents` test for source events by `orderId`, asserting count 1 when accepted.
2. **Consumer contract:** wait for the listener to reach a confirmed completion milestone, then check the **business side effect** has a unique key (`orderId`) in the repository/gateway.

If you must assert **exact callback counts**, establish a synchronization point proving **all related work finished** (e.g., all `Future`s joined, queue drained per test fixture, or a barrier collecting all acks). Waiting only for the first callback is insufficient.

### 12.2. Why Are Negative Assertions Right After Publish Flaky?

```java
publisher.publishEvent(source);
assertThat(events.ofType(InvoicePrepared.class)).isEmpty();
```

With an `@Async` listener, an immediate `isEmpty()` can pass **before the listener even runs**. It does not prove the outcome event will **never** be emitted.

Negative event assertions are valid when contracts and scope let you know **no event-emitting work remains** (e.g., a synchronous service publishing nothing on invalid input, or workers already synchronized to completion). Without quiescence evidence, test **state invariants** or use a controlled callback harness rather than inferring from immediate absence.

### 12.3. Multiple Listeners Do Not Increase Source Event Count

One `OrderSubmitted` can trigger both `InventoryListener` and `BillingListener`. If both publish outcome events `InventoryReserved` and `InvoicePrepared`, the total events **across all types** is 3, yet `PublishedEvents.ofType(OrderSubmitted.class)` still records **one source publication**.

Do not use "total Spring events in context" as the publication count of a domain event. Count the **exact type** and **exact correlation key**.

## 13. Diagnostic Tree When Tests Report Missing or Extra Events

```mermaid
flowchart TD
    A["PublishedEvents assertion fails"] --> B{"Expected count vs actual count?"}
    B -->|"Actual = 0"| C["Missing publication or faulty matching"]
    B -->|"Actual > expected"| D["Duplicate publication"]
    B -->|"Count right, payload wrong"| E["Event mapping/business state bug"]
    C --> F{"Did service accept transition?"}
    F -->|"No"| G["Validation, condition, return branch"]
    F -->|"Yes"| H["Publish path, exception, tx/outbox gap"]
    D --> I{"Same orderId yet different eventId?"}
    I -->|"Yes"| J["Two publish attempts for one business transition"]
    I -->|"No, same eventId"| K["Check redelivery / where events are observed"]
    J --> L["Check controller, service, retries, concurrent requests"]
    K --> M["Check listener attempts, registry, broker"]
    E --> N["Check event construction and correlation"]
    H --> O["Test event/outbox per exact contract"]
    L --> O
    M --> O
    N --> O
```

### 13.1. Symptom → Cause → Evidence Matrix

| Observation | Priority cause | Evidence to gather |
| --- | --- | --- |
| 0 `OrderSubmitted`, service returns `true` | Publish branch skipped, error after accept, outbox not relayed | Source branch, outbox row, exceptions |
| 0 `OrderSubmitted`, service rejects duplicate | May match contract | Check whether prior acceptance already happened |
| 0 events after rollback | Depends whether test measures publish attempt or post-commit event | Transaction/outbox/phase semantics |
| 2 `OrderSubmitted` same `orderId` different `eventId` | Duplicate source publication | Two publish sites, retries, concurrent accepts |
| 1 `OrderSubmitted` yet two invoices | Duplicate consumer side effect | DB unique key, listener redelivery, gateway |
| 2 callbacks yet 1 source event | Multiple listeners or retries | Target listener identities and eventId |
| `PublishedEvents` has source, `Scenario` times out | Missing/wrong-scope listener, uncommitted, bad predicate | Bean registration, transactions, async logs |
| Event exists yet matching returns empty | Comparing wrong ID/type/payload | Print/inspect event contract, correlation |
| Event count passes once, intermittently fails in CI | Async race, shared data, timeouts, test pollution | Quiescence, per-test IDs, context isolation |
| Two requests with same ID create two order rows | DB race condition | Unique constraint, transaction tests |
| Event resent from outbox | At-least-once relay, mark-sent after publish | Same eventId, retry/ACK logs |

## 14. Repeatable Debugging Workflow

### Step 1 — State the Contract in Terms of “Business Key + Transition”

For example: "Each `orderId` accepted for the first time emits exactly one `OrderSubmitted`." Document invalid branches, duplicate commands, and states allowed to retry.

### Step 2 — Identify Event Type and Correlation Key

`OrderSubmitted` or `InvoicePrepared`? `orderId` or `customerId`? Is `eventId` a publication identifier or a business identifier? This dictates the exact predicate.

### Step 3 — Reproduce with a Small Publisher Test

Run `orders`'s `@ApplicationModuleTest` with one valid command, a same-ID retry, two distinct IDs, and invalid input. Use `hasSize(1)`/`isEmpty()` on the exact type/ID.

### Step 4 — If Too Many Events, Audit Publish Ownership

Find every call to `publisher.publishEvent(new OrderSubmitted(…))` in the flow under test, retry paths, and concurrent duplicate requests. Distinguish two source publishes from two listeners receiving one event.

### Step 5 — If Missing Events, Inspect State and Failure Windows

Did the service really accept? Was there an early return before publishing? Was an exception swallowed? If DB state was written, is there an outbox row in the same transaction? Did it commit or roll back? Did the relay process pending records?

### Step 6 — If Listener Does Not Complete, Isolate from Publish Source

Verify the listener bean exists in `@ApplicationModuleTest` context; whether `@TransactionalEventListener(AFTER_COMMIT)` received a commit; whether `@Async` threw; whether `Scenario.matching` checks the right ID.

### Step 7 — Verify Concurrency and Idempotency on the Right Infrastructure

In-memory registry → unit/concurrency tests. Database → unique constraints and multi-connection transaction tests. Outbox → atomic write, relay retry, and consumer idempotency tests. Never use a single-JVM test to claim distributed delivery correctness.

### Step 8 — Re-run Related Gates

When allowed to run in the project, example commands:

```bash
./mvnw -Dtest=OrderSubmissionModuleTests test
```

Or:

```bash
./gradlew test --tests "com.example.shop.orders.OrderSubmissionModuleTests" --stacktrace
```

These are **illustrative commands**, not executed for this article. After fixing, expand to concurrency, DB/outbox integration, consumer tests, and the architecture gate.

## 15. What Role Does Spring Modulith Architecture Verification Play?

`ApplicationModules.verify()` protects the **dependency graph between modules**; it does not count how many times events are published.

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative root application class. `billing` can import the public event `orders.OrderSubmitted` to generate invoices; Spring Modulith checks whether that dependency obeys API/named-interface/`allowedDependencies` rules and stays acyclic.

**Role distinction:**

| Gate | Verifies |
| --- | --- |
| `ApplicationModules.verify()` | Module boundaries, dependency rules, cycles |
| `@ApplicationModuleTest` + `PublishedEvents` | Source publishes right type, payload, and count per business key |
| `Scenario` | Listener asynchronous outcome arrived |
| Repository integration tests | DB state/unique constraints/commits are valid |
| Outbox integration tests | State and intent-to-publish atomically persisted, retries |
| Consumer idempotency tests | Redelivery produces zero extra business side effects |

A passing architecture gate does not prove a publisher publishes only once; conversely, green event assertions do not prove consumers access only public APIs of other modules. Both are required across quality scopes.

## 16. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Replacement |
| --- | --- | --- |
| `contains(OrderSubmitted)` as sole assertion | Misses double publishing | `hasSize(1)` per `orderId` |
| Only `hasSize(2)` for two orders | A duplicated twice, B missing still passes | Assert each business key individually |
| Counting all `PublishedEvents` regardless of type | Fan-out/outcome events skew count | Filter by type and ID |
| Treating two listener callbacks as two source events | Misdiagnoses publisher | Separate publication from delivery |
| Using only eventId to guard one invoice per order | Two eventIds for one order still duplicate invoices | Unique business key `orderId` |
| `existsById` then `save` without unique constraint | Race under concurrent requests | Atomic insert and DB constraints |
| Marking accepted before publish and assuming zero loss | Crash window drops events | Transactional outbox |
| Outbox relay changing eventId on each retry | Consumers fail to recognize same event | Keep eventId stable across redeliveries |
| Immediate negative assertion after async stimulus | Passes before callback executes | Synchronization/quiescence or state invariants |
| Increasing `Thread.sleep` to check duplicates | Flaky, fails to prove no late event | Join workers/barriers, durable uniqueness |
| Inferring DB commit from `PublishedEvents` | Publication attempt differs from tx commit | Post-commit repository assertions |
| Switching `AFTER_COMMIT` to `@EventListener` to pass tests | Side effects run even if source rolls back | Test transactions properly and keep contract |
| Disabling `ApplicationModules.verify()` when event tests fail | Loses architecture gate without fixing runtime | Diagnose both layers independently |

## 17. CI Quality Gates for Duplicate/Missing Errors

The **SPRING_MODULITH_VERIFICATION_TESTING** module aims to detect architectural and behavioral regressions through module, event, database, and integration tests. A pipeline can partition checks directly supporting event contracts:

| CI tier | Recommended tests | Red condition |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(…).verify()` | Wrong public API dependency/cycle |
| **Publisher contract** | `OrderSubmissionModuleTests` | New order fails to emit exactly 1 event |
| **Duplicate command** | Submit same ID multiple times | Second event or second state transition |
| **Concurrent acceptance** | Concurrent submits with same ID | Accepted >1 or events >1 in fixture scope |
| **Validation/negative** | Invalid inputs | Event emitted despite rejected command |
| **Transaction/outbox** | Commit, rollback, outbox row count | Order committed without outbox; retry adds extra row |
| **Consumer idempotency** | Same eventId and same orderId redelivery | Invoice/email/side effects duplicated |
| **Async/integration** | `Scenario` waiting for outcome by ID | Consumer fails to finish, wrong payload |
| **Persistence** | Unique constraints and post-commit queries | Wrong, duplicated, or non-durable data |

### 17.1. Using Test Results as Diagnostic Telemetry

Logs or test reports should record:

```text
Contract: one OrderSubmitted per accepted orderId
OrderId: <uuid>
Expected count: 1
Actual source event count: 2
EventIds seen: [<uuid1>, <uuid2>]
Accepted transitions: 1
Consumer invocations: <if observed>
Business side-effect count: <if checked>
Transaction committed: yes/no/unknown
Outbox rows for orderId: <if using outbox>
Root cause: <verified>
```

Never log payloads containing secrets or personal data to CI logs. Use correlation IDs and technical counts sufficient to distinguish duplicate source publishing, duplicate consumer delivery, or missing events.

### 17.2. Watch Context Caching and Test Isolation

`@ApplicationModuleTest` can use the Spring Test context cache. Singleton fixtures like `AcceptedOrderRegistry` must be cleaned up by **test ID**, and each test should generate fresh IDs. Leaving async workers running after a test exits can let cleanup happen before the worker writes, polluting the next test.

For large integration suites, consider isolated data/transactions, explicit worker completion criteria, and avoiding parallel execution of tests sharing unsafe mutable state.

## 18. Practice Exercises

1. **One valid order:** use `PublishedEvents` to assert exactly one `OrderSubmitted`, matching `orderId/customerId`, and a non-null `eventId`.
2. **Retry same ID:** call `submit` three times; only the first returns `true` and total events for that ID remain 1.
3. **Two IDs:** create orders A and B; assert each ID has 1 event and the type total is 2.
4. **Invalid input:** pass `customerId = null`; assert zero events and state is not accepted.
5. **Double-publish bug:** add a second `publishEvent` in an audit branch. Explain which tests in section 5 turn red.
6. **Early-return bug:** place `return true` before `publishEvent`; explain why the single-order test sees 0 events.
7. **Concurrency:** run multiple submits with the same `orderId` via `CountDownLatch`; measure accepted count and publisher invocation count.
8. **Crash window:** use a publisher throwing after `acceptIfNew`; retry the same `orderId` and explain why the event is lost.
9. **Outbox:** replace the in-memory registry with a DB transaction saving both order and outbox; use a unique constraint to prevent duplicate acceptance.
10. **Outbox rollback:** force outbox append to fail and verify the transaction rolls back the order row as well.
11. **Relay retry:** publish the same `eventId` twice from the outbox and verify the consumer creates no second side effect.
12. **Two eventIds, same business ID:** emit two `OrderSubmitted` events with different `eventId`s yet the same `orderId`; verify only one invoice is created.
13. **Post-commit:** write an `@TransactionalEventListener(AFTER_COMMIT)` and test stimuli with real commits/rollbacks; separate source publication count from listener invocations.
14. **Async:** use `Scenario` to wait for one outcome, then explain why another checkpoint is needed to prove no late duplicate arrives.
15. **Architecture:** use `ApplicationModules.verify()` to ensure consumers never import producer internal implementation details.
16. **CI:** design a report separating source counts, delivery attempts, outbox rows, and business side effects.

**Completion criteria:** the learner identifies the right **unit of counting** per contract, writes exact 0/1/N assertions, explains how duplicate commands differ from duplicate publications, and designs durable event-loss prevention via transactions/outbox.

## 19. Self-Check Questions

**Question 1.** One `OrderSubmitted` is delivered to three listeners. Should `PublishedEvents.ofType(OrderSubmitted.class)` count 3?

**Answer:** No. That is one source publication with multiple consumers; callback/target publication count does not equal source event count.

**Question 2.** Are two events with the same `orderId` yet different `eventId`s duplicates?

**Answer:** Under the contract "one `OrderSubmitted` per accepted order", yes. Count by the business key `orderId` to detect them.

**Question 3.** Why is asserting only `hasSize(2)` when creating two orders insufficient?

**Answer:** Order A might have published twice while B emitted nothing. Assert individually for each `orderId` as well as totals when appropriate.

**Question 4.** `PublishedEvents` shows one source event. Does that prove the event crossed the broker once and the invoice was created once?

**Answer:** Not yet. Separate transport/outbox and consumer idempotency tests are needed; `PublishedEvents` alone proves neither DB commits nor external delivery.

**Question 5.** Why does `acceptIfNew` before `publishEvent` still risk losing events?

**Answer:** If the process or publisher fails after the registry accepts yet before the event finishes publishing, retries get rejected. State and publication intent must be persisted atomically to close that gap.

**Question 6.** Does a transactional outbox guarantee the broker never redelivers an event?

**Answer:** Not automatically. A relay can publish cleanly and crash before marking sent; consumers still need idempotency and stable event identifiers across retries.

**Question 7.** `Scenario` observed the first `InvoicePrepared`. Can we conclude no second event will follow?

**Answer:** No. Observing the first outcome does not prove every callback finished; you need worker synchronization or durable side-effect invariants per business logic.

**Question 8.** An `@TransactionalEventListener(AFTER_COMMIT)` listener does not run when the test transaction rolls back. Must the publisher have missed publishing the event?

**Answer:** No. The source event may have published while the post-commit callback simply never triggered; inspect transactions and listeners separately.

**Question 9.** Can an in-memory `Set<eventId>` guarantee unique invoices across multiple application instances?

**Answer:** No. Per-instance sets/maps share no state and vanish on restarts; DB unique business keys or idempotent gateways are required.

**Question 10.** When is `ApplicationModules.verify()` still necessary if event count assertions are green?

**Answer:** Whenever you want to protect module dependency rules, exposed APIs, and cycle freedom. Event assertions protect behavior; the architecture gate verifies structure.

## Conclusion

**Duplicate event or missing event publication errors** are diagnosed accurately only by specifying **which business transition**, **which event type**, **which correlation key**, and **how many publications are expected**. With Spring Modulith, `@ApplicationModuleTest` paired with `PublishedEvents` immediately catches regressions like emitting two `OrderSubmitted` events for one `orderId`, skipping events on accepted branches, or emitting events on invalid input. Always distinguish **source publications**, **listener retries/fan-out**, and **business side effects**. In-memory idempotency curbs duplicates yet leaves an event-loss gap between state mutation and publish; durable systems need transactions, outboxes, unique constraints, and contract-aligned consumer idempotency. Combine `Scenario`, post-commit tests, and `ApplicationModules.verify()` in CI to preserve module boundaries while preventing duplicate or missing events on critical paths.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events)
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework Reference — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
