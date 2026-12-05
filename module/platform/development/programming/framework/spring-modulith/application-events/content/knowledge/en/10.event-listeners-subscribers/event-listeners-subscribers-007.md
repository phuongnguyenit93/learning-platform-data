# Listener Conditions in Spring Modulith

When an application publishes an application event, **not every listener matching the event type necessarily needs to process every instance**. For example, the `notifications` module only sends localized notifications for orders in the Vietnam market, while `risk` only cares about orders above a certain threshold. Spring allows placing **conditions directly on listeners** to decide whether to invoke a handler for a given event.

This lesson belongs to the **Listeners and subscribers** chapter of the `SPRING_MODULITH_APPLICATION_EVENTS` module. It focuses on declaring `condition` with Spring Expression Language (SpEL) on `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`; distinguishing message filtering from business validation; and combining transactions, the Event Publication Registry, retries, idempotency, and testing to keep module boundaries clear.

> **Core point:** A condition on a listener is **a filter for receiving events**. It does not replace business rules in the publishing module, does not guarantee the transaction has committed, and is not a data access security mechanism.

## 1. Why does a listener need a condition?

Suppose the `orders` module publishes `OrderPlaced` whenever a valid order is placed. Different modules care about different subsets of orders:

- `billing` generates invoices for orders within its handling scope.
- `notifications` sends Vietnamese email content for orders with `market = "VN"`.
- `risk` submits extra inspection requests for orders with `riskReviewRequired = true`.
- `analytics` gathers statistics on all orders regardless of market.

When a module only wants a subset of events, there are three options:

1. **Condition on the listener:** only invoke the handler when event fields match.
2. **Condition inside the handler body:** accept the call and return early if irrelevant.
3. **Separate specialized event types:** the module publishes a distinct business fact, such as `OrderFlaggedForReview`, so listeners do not have to infer the meaning of the original event.

These options serve different goals. An annotation condition fits **lightweight, stable filters based on immutable data already present on the event**. A condition inside the handler body fits when you must call domain services, read current state, or evaluate complex business rules. Separating events fits when the condition itself represents **a distinct business fact** that multiple modules need to know.

### Filtering flow illustration

```mermaid
flowchart LR
    O[orders module] -->|OrderPlaced| P[Spring event publication]
    P --> A{market == VN?}
    P --> B{riskReviewRequired?}
    P --> C[analytics listener]
    A -->|true| N[notifications VN listener]
    A -->|false| S1[Skip]
    B -->|true| R[risk review listener]
    B -->|false| S2[Skip]
```

One event may be received by two listeners or by no conditional listeners at all. The publisher does not need to know each module's filtering logic; each module owns the decision to execute its own work.

## 2. Preparing an event with sufficient data for filtering

Example public event of the `orders` module:

```java
// com.example.shop.orders.OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String market,
        boolean riskReviewRequired,
        Instant occurredAt
) {}
```

Meaningful fields:

| Field | Role | Example |
| --- | --- | --- |
| `eventId` | Event identifier for tracing/idempotency | UUID |
| `orderId` | Order identifier | UUID |
| `market` | Order market at placement time | `"VN"`, `"SG"` |
| `riskReviewRequired` | Risk classification already determined when forming the event | `true`/`false` |
| `occurredAt` | Timestamp when the business event was recorded | UTC timestamp |

**Conditions must be built on meaningful data.** Here we assume `market` was validly determined by `orders` and does not change within the event. `riskReviewRequired` should only appear if `orders` actually has the authority and data to determine it. If that decision belongs to `risk`, `risk` should evaluate it inside its handler or publish its own event; never assign risk-evaluation ownership to the wrong module just to shorten a SpEL condition.

A record event is shallowly immutable against field reassignment, ensuring listeners do not encounter a payload mutated between publish time and execution time. Avoid putting JPA entities or mutable objects into events just to evaluate conditions.

## 3. Basic syntax: `@EventListener(condition = "...")`

Spring Framework lets `@EventListener` declare a **Spring Expression Language (SpEL)** expression. If the expression evaluates to true, Spring invokes the listener method; if false, the handler is skipped for that dispatch.

Example:

```java
// com.example.shop.notifications.internal.VietnamOrderListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class VietnamOrderListener {

    private final NotificationService notifications;

    VietnamOrderListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @EventListener(condition = "#p0.market() == 'VN'")
    void on(OrderPlaced event) {
        notifications.recordVietnamOrder(event.orderId());
    }
}
```

`NotificationService` and `recordVietnamOrder(...)` are illustrative internal services you implement. `#p0` points to **the first parameter of the listener method**, i.e., the `OrderPlaced` object. The expression calls the record accessor `market()` and compares it to `'VN'`.

Cases:

| Payload | Expression | Handler invoked? |
| --- | --- | --- |
| `market = "VN"` | `#p0.market() == 'VN'` | Yes |
| `market = "SG"` | `#p0.market() == 'VN'` | No |
| `market = null` | `#p0.market() == 'VN'` | No |
| `market = "vn"` | `#p0.market() == 'VN'` | No, because it is case-sensitive |

You can use case-insensitive comparison if the data contract requires it, though **normalizing data at the publishing module boundary** is usually better than writing increasingly complex expressions across many listeners.

### Condition is a string; SpEL evaluates the outcome

For example, `"#p0.riskReviewRequired()"` returns the event's boolean directly:

```java
@EventListener(condition = "#p0.riskReviewRequired()")
void on(OrderPlaced event) {
    // Only receives orders flagged for review.
}
```

`condition = ""` (the default) means **no filter**, so every event of matching type is handled by the listener.

Spring accepts expressions returning a boolean or certain truthy strings, yet you should write expressions with **an explicit boolean result** for readability and testability. Avoid expressions with side effects such as calling methods that mutate state.

## 4. SpEL variables available in conditions

Spring provides a dedicated evaluation context for event listener conditions.

| Symbol | Meaning | Example |
| --- | --- | --- |
| `#p0` or `#a0` | Method parameter at index 0 | `#p0.market() == 'VN'` |
| `#root.args[0]` | First element of the listener argument array | `#root.args[0].riskReviewRequired()` |
| `#root.event` | Event dispatched by Spring's event infrastructure | `#root.event` |
| `#paramName` | Parameter by name if parameter names exist in bytecode | `#event.market() == 'VN'` |
| `T(java.lang.Math)` | Java type reference in SpEL | `T(java.lang.Math).abs(-2) == 2` |
| `and`, `or`, `!` | Logical operators | `#p0.market() == 'VN' and #p0.riskReviewRequired()` |

For Java code compiled without preserving parameter names, `#event.market()` may fail to resolve `event`. Syntax using **`#p0` or `#root.args[0]` depends less on compiler settings**.

Note on `#root.event`: when publishing a plain object (such as a Java record not extending `ApplicationEvent`), Spring may wrap the object in `PayloadApplicationEvent` at the dispatch layer. Therefore, to access record data reliably, reference **the handler argument** (`#p0`) rather than assuming `#root.event` is always the record itself.

### Combining multiple conditions

```java
@EventListener(
    condition = "#p0.market() == 'VN' and #p0.riskReviewRequired()"
)
void on(OrderPlaced event) {
    // Runs when the order is in VN AND flagged for risk review.
}
```

Conditions using `and` short-circuit: the right side is skipped if the left side is already false. Still, avoid multi-line conditions that hit the database or make HTTP calls; those checks belong in application or domain services.

### Handling nullable fields

If a field may be null, avoid calling methods on null. Example:

```java
@EventListener(
    condition = "#p0.market() != null and #p0.market().startsWith('V')"
)
void on(OrderPlaced event) {
    // Use when the contract genuinely permits a nullable market.
}
```

Here, `startsWith(...)` runs only when `market` is non-null. A more durable approach is **validating the event at creation time**, giving all listeners consistent data.

## 5. Condition differs from event-type matching

Spring matches listeners by payload type first; `condition` is only a secondary filtering step.

```java
@EventListener(condition = "#p0.market() == 'VN'")
void handle(OrderPlaced event) {
    // Only receives OrderPlaced for VN.
}
```

This listener does **not** receive `OrderCancelled` just because that record also has a `market` field. When business facts differ, define **distinct event types** rather than creating one `GenericEvent` class and using dozens of `if`/SpEL checks to classify them.

A handler can configure multiple event classes in `@EventListener(classes = {...})`, yet if a parameterless method handles multiple event types, field-based conditions are hard to write safely. For domain modeling, prefer **one handler accepting one well-defined event contract**.

### Choosing type-specific vs. condition

| Question | Type-specific listener | Condition listener |
| --- | --- | --- |
| Two distinct business facts | Prefer two separate event types | Blurs semantics if forced together |
| Same fact, only a subset of data needs handling | One event type | Short condition fits well |
| Filter requires querying the consumer database | Not solved by type | Check inside the service/handler |
| Condition depends on changeable configuration | Can place policy in service | Static annotation expression can be hard to manage |
| Multiple subscribers share the same business condition | Consider a specialized event from the source owner | Duplicating SpEL across listeners causes drift |

## 6. `@TransactionalEventListener(condition = "...")`: filtering with transaction constraints

For tasks that must run after source business changes commit, Spring supports `@TransactionalEventListener` with both `phase` and `condition`.

```java
// com.example.shop.notifications.internal.VietnamConfirmationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class VietnamConfirmationListener {

    private final NotificationService notifications;

    VietnamConfirmationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        condition = "#p0.market() == 'VN'"
    )
    void on(OrderPlaced event) {
        notifications.enqueueVietnamConfirmation(event.orderId());
    }
}
```

There are two **independent** filters:

1. **Content condition:** the event's market must be `"VN"`.
2. **Transaction condition:** the event must belong to a transaction whose `AFTER_COMMIT` phase succeeds.

If an event has `market = "VN"` yet the source transaction rolls back, the `AFTER_COMMIT` handler **does not run**. If the transaction commits yet `market = "SG"`, the handler also **does not run**. If published outside a transaction, transactional listeners **skip it by default** unless `fallbackExecution = true` is configured.

| market | Source transaction | `AFTER_COMMIT` handler? |
| --- | --- | --- |
| VN | Commit | Yes |
| SG | Commit | No |
| VN | Rollback | No |
| VN | No transaction | No by default |

**A condition is not a commit check.** Never write `condition = "true"` expecting transaction guarantees; the transactional listener's phase defines that rule.

### Writing data after commit

A plain `@TransactionalEventListener(AFTER_COMMIT)` does not automatically start a new transaction. If the handler writes to a database, invoke a service through a Spring proxy that opens a new transaction when needed, such as `@Transactional(propagation = REQUIRES_NEW)` on the service method.

Avoid placing critical side effects inside synchronous listeners if a listener failure could unintentionally roll back the main business operation.

## 7. `@ApplicationModuleListener(condition = "...")` in Spring Modulith

Spring Modulith offers `@ApplicationModuleListener` as a concise setup for **post-commit, asynchronous listeners executing in a dedicated transaction**. The `condition` attribute is supported **starting in Spring Modulith 1.2**; projects on older versions must check the API and upgrade carefully.

Example where the `risk` module handles only events flagged for review:

```java
// com.example.shop.risk.internal.ReviewOrderListener.java
package com.example.shop.risk.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReviewOrderListener {

    private final RiskReviewService reviews;

    ReviewOrderListener(RiskReviewService reviews) {
        this.reviews = reviews;
    }

    @ApplicationModuleListener(
        condition = "#p0.riskReviewRequired()"
    )
    void on(OrderPlaced event) {
        reviews.openReviewIfAbsent(event.orderId(), event.eventId());
    }
}
```

In this example, `RiskReviewService` is an internal service of the `risk` module that must implement idempotency. The `risk` listener only imports the public event `OrderPlaced` from `orders`. The `orders` module does not need to import `RiskReviewService`.

The benefit of an annotation condition is that **the handler does not have to run just to discard out-of-scope events**; combined with the Event Publication Registry, filtering upfront can also avoid unnecessary publication tracking work. Specific registry behavior, target listener selection, and condition evaluation timing must be tested against **the Spring Modulith version in use**.

### When should you NOT put a condition in the annotation?

Suppose `risk` needs real-time evaluation based on payment history, a rule engine, or daily-changing data. Never stuff all that logic into SpEL:

```java
// Avoid: a long condition querying external systems with side effects.
// @ApplicationModuleListener(condition = "@riskEngine.fetchAndUpdate(...)")
```

Instead, let the listener receive an event with a **clean contract** and call a service:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    if (!reviews.shouldOpenReview(event.orderId())) {
        return;
    }
    reviews.openReviewIfAbsent(event.orderId(), event.eventId());
}
```

Understand the difference: when the handler actually runs and returns normally after an early skip, the registry can record the invocation as completed. When avoiding publications for irrelevant events is desirable, annotation conditions help in supported versions. When the logic is a business decision, correctness and auditability matter more than reducing record counts.

## 8. How does the Event Publication Registry interact with conditions?

The Event Publication Registry in Spring Modulith tracks event delivery to **transactional listeners** when appropriate persistence is configured (JDBC, JPA, MongoDB, or a version-supported backend). For each tracked publication, the registry records pending, in-progress, completed, or failed status depending on version.

Listener conditions help determine whether an event **genuinely falls within a listener's scope**. For systems wanting to avoid backlogging irrelevant publications, prefer `@ApplicationModuleListener(condition=...)` when simple payload filtering suffices and the framework version supports it.

**Do not infer from an annotation alone that the entire registry lifecycle is verified.** Confirm:

- Events **matching the condition** produce a publication for the listener and complete when the handler succeeds.
- Events **not matching the condition** do not create processing work or unintended incomplete publications.
- When the handler throws an exception, matching events remain recorded per failure policy and can be resubmitted if configured.
- When an event is reprocessed, the condition evaluates on intact event data and the handler remains idempotent.
- Across Spring Modulith versions, table/status names and recovery APIs may change; tests must validate against your actual version.

### Conditions do not replace idempotency

If two events share the same `orderId` and both satisfy the condition, Spring may invoke the listener twice. Or the same event may be redelivered after a crash/recovery. **A true condition does not mean run-once.**

For an operation like "create review ticket", the `risk` module should enforce a **unique constraint on an appropriate business key** (e.g., one open review per order per rule), handle race conditions, and persist completion state in an independent transaction. Never rely solely on `if (exists(...))` followed by insert without database constraints.

## 9. Conditions that change over time and retries

A good condition depends on an **immutable snapshot inside the event**. If the expression reads an external bean or configuration property, its outcome can change between the initial publish and a retry.

Example:

```java
@ApplicationModuleListener(
    condition = "@notificationPolicy.enabledFor(#p0.market())"
)
void on(OrderPlaced event) {
    // Only processes if current policy permits.
}
```

Here `@notificationPolicy` is an application-defined Spring bean whose `enabledFor(String)` method must be **purely read-only** with no side effects. Even though SpEL can reference beans, consider:

- Today's toggle policy may differ from when the event was published yesterday.
- Retrying an older publication may evaluate the filter differently and skip expected side effects.
- If the bean touches a database or network, condition evaluation becomes slow and introduces new failure paths.
- History is hard to reconstruct if policy versions or decision snapshots are not stored.

For facts with lasting meaning, put the **confirmed business decision** into the event produced by the owning module, or persist explicit workflow state. For experience-tuning features that legitimately vary over time, dynamic policies can fit as long as operational intent is explicit.

## 10. Conditions across multiple listeners and business ownership

Suppose two listeners subscribe to the same event:

```java
@Component
class OrderSubscriptions {

    @EventListener(condition = "#p0.market() == 'VN'")
    void onVietnam(OrderPlaced event) {
        // Logic for VN market
    }

    @EventListener(condition = "#p0.market() == 'SG'")
    void onSingapore(OrderPlaced event) {
        // Logic for SG market
    }
}
```

Each listener is evaluated **independently**. An event with `market = "VN"` matches the first listener and not the second. Because both live in the same class, ask whether they share the same business responsibility or should be separated into appropriate modules/services.

If `analytics` needs statistics on **every order**, do not add a condition to its listener. `notifications` filtering for VN must never cause the publisher to stop emitting `OrderPlaced` for other markets.

### Conditions are not access control

Never treat a SpEL condition as the sole place enforcing authorization. For instance, `condition = "#p0.market() == 'VN'"` does not guarantee the caller was allowed to create a VN order. The owning module must validate permissions and state before committing; consuming listeners must also enforce their own data access rules.

## 11. Common condition mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Using `#event.field` when compiler drops parameter name `event` | SpEL fails to resolve variable | Use `#p0` or `#root.args[0]`, or enable compiler parameter names |
| Using `#root.event.market` on a plain record payload | May reference `PayloadApplicationEvent` wrapper | Reference method argument `#p0` |
| Comparing `"vn"` against `'VN'` | Handler is skipped | Normalize data and write case-sensitive tests |
| Calling a method on a null field | SpEL evaluation error | Validate payload or write null-safe conditions |
| Expression returns unclear value | Hard to debug and test | Write concise boolean expressions |
| Condition hits database/network | Wastes resources during dispatch, complex error paths | Move logic to a service or proper event snapshot |
| Using conditions for publisher-side business validation | Invalid events are still published | Validate/transition state in owning module before publishing |
| Treating a condition as `AFTER_COMMIT` handling | Side effects may run before commit | Choose `@TransactionalEventListener` or `@ApplicationModuleListener` |
| Writing `if (...) return` in handler while expecting no publication | Registry may still track the handler invocation | Use annotation conditions when appropriate and test the registry |
| Condition depends on mutable current state during retries | Retries can yield different outcomes | Use immutable event snapshots or persisted policy versions |
| Skipping idempotency because events are filtered | Duplicate errors on redelivery | Use unique constraints, transactions, and replay tests |
| Never testing `condition=false` | Refactoring causes handler to pick up wrong events | Write both positive and negative expression tests |

## 12. Testing listener conditions

For SpEL conditions, test **both matching and non-matching cases**, rather than only verifying the producer published an event.

### 12.1. Unit testing expression semantics

When a condition is simple, construct events with different payloads:

| Test case | market | riskReviewRequired | `condition = "#p0.market() == 'VN'"` | `condition = "#p0.riskReviewRequired()"` |
| --- | --- | --- | --- | --- |
| A | VN | false | true | false |
| B | SG | true | false | true |
| C | VN | true | true | true |
| D | null | false | false | false |

Let **Spring evaluate the actual expression** in an integration test; a unit test calling `listener.on(event)` directly **bypasses the annotation condition mechanism** and therefore does not prove SpEL works.

### 12.2. Integration testing with synchronous `@EventListener`

Create a simple test observer and use `ApplicationEventPublisher` to verify handler invocation counts:

```java
// Test support example: OrderEventCounter.java
package com.example.shop.testing;

import com.example.shop.orders.OrderPlaced;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventCounter {

    private final AtomicInteger vnCount = new AtomicInteger();

    @EventListener(condition = "#p0.market() == 'VN'")
    void count(OrderPlaced event) {
        vnCount.incrementAndGet();
    }

    int count() {
        return vnCount.get();
    }

    void reset() {
        vnCount.set(0);
    }
}
```

```java
// Test example using a Spring context with the OrderEventCounter bean.
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ListenerConditionTest {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired OrderEventCounter counter;

    @Test
    void onlyVietnamOrdersTriggerListener() {
        counter.reset();

        publisher.publishEvent(event("SG"));
        publisher.publishEvent(event("VN"));
        publisher.publishEvent(event("VN"));

        assertThat(counter.count()).isEqualTo(2);
    }

    private static OrderPlaced event(String market) {
        return new OrderPlaced(
            UUID.randomUUID(), UUID.randomUUID(),
            market, false, Instant.now()
        );
    }
}
```

This test assumes only one test touches the counter at a time and uses the default synchronous dispatcher. When running tests in parallel, isolate the counter with an appropriate context or test fixture to avoid interference. For asynchronous listeners, never assert count immediately after publishing; wait on a condition with a clear timeout.

### 12.3. Testing `@TransactionalEventListener` and `@ApplicationModuleListener`

For post-commit listeners, explicitly ensure a transaction **truly commits**. A test automatically rolled back by Spring at the end can prevent `AFTER_COMMIT` handlers from running. You can use `TransactionTemplate` in integration tests:

```java
// Test idea; runner needs real bean and persistence configuration.
transactionTemplate.executeWithoutResult(status -> {
    publisher.publishEvent(vietnamOrderPlaced);
});

// After executeWithoutResult returns and the transaction commits,
// wait for the async listener to finish using an assertion with timeout.
// Assert against notifications/risk DB rather than only the publisher.
```

Minimum scenarios:

1. `market="VN"` and transaction commits → post-commit listener executes.
2. `market="SG"` and transaction commits → listener produces no side effects.
3. `market="VN"` yet transaction rolls back → `AFTER_COMMIT` listener does not run.
4. Event published outside a transaction → transactional listener does not run by default.
5. Handler throws exception for matching event → publication is recorded incomplete/failed per registry version if configured.
6. Non-matching event → verify no unnecessary pending publication remains.
7. Retry/resubmit of matching event → listener remains idempotent.
8. Changing dynamic rule/policy → outcome matches timing and snapshot contracts.

### 12.4. Verifying publisher correctness

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify events emitted from an `orders` module use case:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventContractTest {

    @Autowired Orders orders;

    @Test
    void emitsCorrectMarket(PublishedEvents events) {
        UUID orderId = orders.place(
            new PlaceOrder(UUID.randomUUID(), "BOOK-001", 2, "VN")
        );

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId)
                .matching(OrderPlaced::market, "VN"))
            .hasSize(1);
    }
}
```

`Orders` and `PlaceOrder` in this test are **illustrative** public APIs; you must implement them and configure matching persistence. This test verifies **the event carries the right filter data**, though `PublishedEvents` alone does not prove listeners were invoked or publications completed. To test conditions, run a test that actually dispatches events through the Spring context as shown above.

## 13. Conditions, retries, and observability in production

When a user reports "VN orders are not sending emails", follow a structured diagnostic path:

1. Did `orders` actually create and commit the order?
2. Was `OrderPlaced` published with `market="VN"`?
3. Does the listener exist in the Spring context, and is the annotation condition syntax valid?
4. Did the source transaction exist and commit in the right phase?
5. Was the event skipped by the condition, or did the handler run and fail?
6. Does the registry have a corresponding publication, and what is its status?
7. Did the side effect happen while the publication stayed incomplete, leading to retries?

If logging is needed to explain why a condition dropped an event, never put side-effecting logs **inside SpEL**. Safely log in the publisher, in instrumentation/test adapters, or inside the handler when an event is actually received.

Example application-defined structured log:

```json
{
  "eventType": "OrderPlaced",
  "eventId": "e5836f70-b123-43a5-9cb3-dae469ac25df",
  "sourceModule": "orders",
  "listener": "notifications.VietnamConfirmationListener",
  "market": "VN",
  "filter": "market == VN",
  "processingStatus": "COMPLETED"
}
```

Do not claim Spring Modulith generates this JSON automatically. When logging completion status, distinguish **handler succeeded** from **event just published** or **condition matched**. Avoid logging sensitive payloads and unnecessary personal values.

## 14. Exercises and self-assessment questions

### Exercise A — Writing a condition

Given the event:

```java
public record StockReserved(
        UUID reservationId,
        String warehouse,
        int quantity,
        boolean priority
) {}
```

Write a listener that only processes events when the warehouse is `"HN"` and `priority=true`.

**Hint:**

```java
@EventListener(
    condition = "#p0.warehouse() == 'HN' and #p0.priority()"
)
void on(StockReserved event) {
    // Task suited for priority warehouse.
}
```

### Exercise B — Transactions and conditions

A `@TransactionalEventListener(phase = AFTER_COMMIT, condition = "#p0.market() == 'VN'")` listener receives:

1. A VN event published inside a committed transaction.
2. A VN event published inside a rolled-back transaction.
3. An SG event published inside a committed transaction.
4. A VN event published outside a transaction.

<details>
<summary>Answer</summary>

- Case **1**: the listener is invoked after commit.
- Case **2**: the listener does not run in the AFTER_COMMIT phase.
- Case **3**: condition evaluates to false, so the listener does not run.
- Case **4**: does not run by default due to no transaction; changes only if `fallbackExecution` is intentionally configured.

</details>

### Exercise C — Condition or business rule?

The `billing` module issues an invoice only when an order is paid and the customer meets local tax invoicing rules. Should all of that logic be placed into `@ApplicationModuleListener(condition = "...")`?

**Hint:** No. Separate the business fact to publish (e.g., `PaymentCaptured` or `InvoiceRequested`), state owned by `billing`, and legal rules checked inside domain/application services. Conditions should quickly filter clear, immutable attributes; business rules must be evaluated in the owning module with proper tests and transactions.

## 15. Key takeaways

- Both `@EventListener` and `@TransactionalEventListener` support SpEL `condition`; `@ApplicationModuleListener(condition = ...)` is available starting in **Spring Modulith 1.2**.
- Use `#p0` or `#root.args[0]` to reliably reference the listener method payload; avoid depending on parameter names missing from bytecode.
- **Conditions filter events by content; phase/transaction controls execution timing.** A matching condition does not prove source data committed.
- Prefer short, pure, side-effect-free expressions reading an **immutable event snapshot**. Put complex business logic in the owning module's services.
- With the Event Publication Registry, verify that matching and non-matching events produce the expected target publications and statuses; retry/recovery support requires configuration and testing.
- Conditions do not prevent redelivery, guarantee exactly-once execution, or replace idempotency and access control.
- Tests should cover true/false cases, nulls, transaction commit/rollback, listener failures, resubmission, and policy changes over time.

**Official references:**

- [Spring Framework — `EventListener` API and `condition` expression](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/event/EventListener.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — `TransactionalEventListener` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html)
- [Spring Modulith — `ApplicationModuleListener` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
- [Spring Modulith — Working with Application Events and Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html)
