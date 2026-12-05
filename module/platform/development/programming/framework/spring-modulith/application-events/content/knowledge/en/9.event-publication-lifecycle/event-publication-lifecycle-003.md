# Receiving Events

In Spring Modulith, a module can publish a business event using `ApplicationEventPublisher`, but **being published does not mean it has been received and processed successfully**. Event reception depends on the listener type, the producer's transaction, synchronous vs. asynchronous invocation, and process state. When multiple modules listen to the same event, each receiving module has an independent processing outcome.

This lesson belongs to the **Event Publication Lifecycle** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**. The focus is on the **event reception step** in inter-module communication with Spring Modulith: how listeners are selected and invoked; when they run after commit; how the Event Publication Registry supports recovering incomplete deliveries; and how to test, observe, and prevent duplicate processing when an event is redelivered. These mechanisms help reduce coupling between modules while protecting business boundaries.

After studying this lesson, you should clearly distinguish **publish → eligible for delivery → listener starts → business effect committed → publication completed**. You should also recognize when a listener can be considered to have succeeded, what is missing if you only see an "event received" log, and how to prove recoverability when a consumer fails.

## 1. What does "receiving an event" mean?

Suppose the `orders` module publishes `OrderPaid` after a payment is recorded for an order. Two modules, `loyalty` and `notifications`, have corresponding listeners. The following actions are **distinct milestones**:

| Milestone | Performing party | What can be asserted |
| --- | --- | --- |
| **Event created** | `orders` | An `OrderPaid` object exists in memory; transaction may not have committed yet |
| **Event published** | `orders` calls `publishEvent` | The event is handed to the application's event distribution mechanism |
| **Eligible for delivery** | Spring selects listeners by event type and phase | The listener has an opportunity to be invoked according to configured rules |
| **Listener starts** | `loyalty` or `notifications` | A consumer execution has begun; does not prove the effect completed |
| **Business effect commits** | Consumer | Consumer data or outbound request has been written successfully in its corresponding transaction |
| **Publication marked completed** | Publication infrastructure, if configured | The registry has recorded that the corresponding listener completed |

**Receiving an event** in the narrow sense means *a listener begins being invoked with a matching payload*. In an operational sense, teams usually also want to know *whether the listener processed it successfully*. These two things cannot be equated.

A listener can receive `OrderPaid`, write a log, and then throw an exception when updating the database. In that case, the log proves **the consumer was invoked**, not that loyalty points were granted. Even after the consumer commits its effect, the process may still stop before infrastructure records publication completion, leading to potential redelivery.

~~~mermaid
flowchart TD
    A["Producer creates OrderPaid"] --> B["publishEvent(OrderPaid)"]
    B --> C{"Listener matches<br/>and phase triggers?"}
    C -->|No| X["Listener is not invoked"]
    C -->|Yes| D["Listener starts receiving"]
    D --> E{"Business processing succeeds?"}
    E -->|Yes| F["Consumer transaction commits"]
    F --> G["Publication marked completed<br/>if registry is configured"]
    E -->|No| H["Failure or incomplete publication"]
    H --> I["Recovery/resubmission when configured"]
    I --> D
~~~

The diagram illustrates **one listener branch**, not a rule that the whole application runs sequentially. Two consumers of the same event may execute concurrently and finish at different times.

## 2. Who decides which listener receives an event?

In Spring, `ApplicationEventPublisher` emits application events. The event infrastructure locates and invokes matching listeners registered in the **application context**, such as methods annotated with `@EventListener` or `@TransactionalEventListener`. Spring Modulith builds on this mechanism and adds capabilities for inter-module communication.

A listener can only receive an event if it meets these fundamental conditions:

1. The bean containing the listener has been discovered, instantiated, and managed by Spring in the application context.
2. The listener method is registered with the right annotation, signature, and event type.
3. The event is published through the same application context that holds the listener.
4. For transactional listeners, the corresponding transaction phase actually occurs.
5. No filter or condition excludes invocation for that listener.

Example of a simple synchronous listener:

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderPaidLogListener {

    @EventListener
    void on(OrderPaid event) {
        System.out.println("Received: " + event.eventId());
    }
}
~~~

If `orders` publishes an `OrderPaid` object, the listener above is a matching candidate by parameter type. With Spring's default multicaster configuration, a plain `@EventListener` runs **synchronously on the publisher's thread**. If a synchronous listener throws an exception, the error can propagate back to the producer and affect the active transaction.

Do not use `System.out.println` from the example above as evidence of reliable event delivery: it only shows that the listener was entered, whereas committed data and completed publications must be verified separately.

### What if multiple consumers receive the same event?

Suppose there are three listeners:

~~~text
orders publishes OrderPaid
    |
    +--> loyalty.on(OrderPaid)
    |
    +--> notifications.on(OrderPaid)
    |
    +--> reporting.on(OrderPaid)
~~~

This is a **fan-out** pattern: three consumers are interested in the same event, and each owns its own reaction. Unlike **competing consumers** on a work-sharing queue, `loyalty` receiving the event does not deprive `notifications` of receiving it.

| Scenario | Outcome to understand |
| --- | --- |
| Three listeners match `OrderPaid` | All three can be invoked according to the configured listener mechanism |
| Only `loyalty` fails | Do not assume `notifications` also failed; actual state depends on the processing mode |
| Add a `fraud-monitoring` listener | Producer can keep publishing the same contract without importing the new implementation |
| No matching listener exists | Publish may finish with no consumer effect |
| Listener is outside the application context or bean is not scanned | An annotation in source code is not enough to register reception |

With plain synchronous listeners, an exception can interrupt dispatching; do not promise that every subsequent listener was definitely called. With asynchronous after-commit listeners, each consumer's execution schedule and state are more isolated; even then, rely on concrete evidence when claiming completion.

## 3. Receive during publish or after commit?

This decision directly affects the correctness of an event flow. An event may be created and published **inside the source transaction**, but whether a listener runs before or after commit depends on its annotation.

| Mechanism | Typical reception timing | Guaranteed after commit? | Automatically opens a new transaction? |
| --- | --- | --- | --- |
| `@EventListener` | Immediately on publish, synchronously with default multicaster | **No** | **No** |
| Default `@TransactionalEventListener` | `AFTER_COMMIT` of the source transaction | **Yes**, if a transaction exists and commits | **No** |
| `@TransactionalEventListener(phase = BEFORE_COMMIT)` | Before commit | **No** | **No** |
| `@TransactionalEventListener(phase = AFTER_ROLLBACK)` | After rollback | For the rollback branch | **No** |
| `@ApplicationModuleListener` | After commit, asynchronously, in its own transaction | **Yes** under standard configuration | **Yes**, with `REQUIRES_NEW` |

`@ApplicationModuleListener` is a Spring Modulith convenience annotation combining transactional event handling, asynchronous execution, and a fresh transaction for the consumer. It fits independent cross-module reactions, such as awarding points after an order commits.

### When the source transaction rolls back

~~~mermaid
sequenceDiagram
    participant P as orders / Producer
    participant Spring as Application events
    participant Sync as @EventListener
    participant Tx as @ApplicationModuleListener
    participant DB as Database

    P->>DB: Start T1, save PAID status
    P->>Spring: publishEvent(OrderPaid)
    Spring->>Sync: Invoke synchronous listener
    Sync-->>Spring: Ran before commit
    P->>DB: Roll back T1
    Note over Spring,Tx: No AFTER_COMMIT phase occurs
    Note over Tx: After-commit listener does not run
~~~

If an email is sent immediately inside `@EventListener`, the sent email cannot be rolled back along with the database. If the email is sent only from `@ApplicationModuleListener` after commit, the rollback path will not trigger that reaction.

### When the source transaction commits

~~~mermaid
sequenceDiagram
    participant P as orders / Producer
    participant DB as Database
    participant Spring as Spring event infrastructure
    participant L as loyalty / Consumer

    P->>DB: Update order in T1
    P->>Spring: publishEvent(OrderPaid)
    P->>DB: Commit T1
    Spring-->>L: Invoke after-commit listener
    L->>DB: Write ledger in transaction T2
    DB-->>L: Commit T2
    L-->>Spring: Listener returns successfully
~~~

The point when **the listener returns** is not necessarily the same moment **the registry records publication completion**. If registry infrastructure is present, updating completion is a separate step; without a registry, the application needs another mechanism to track after-commit effects.

### When published outside a transaction

`@TransactionalEventListener` does not execute by default when there is no active transaction. Depending on requirements, `fallbackExecution` can be enabled to run without a transaction; however, understand that the fallback branch is **not protected by the guarantee that "the source transaction committed."**

Therefore, before investigating why a listener "is not receiving events," verify that **the producer call path truly runs inside a transaction**. For example, an internal self-invocation of a `@Transactional` method bypassing the transaction proxy can invalidate assumptions about an active transaction.

## 4. Preparing the event contract so consumers receive the right data

Every consumer needs a clear contract. In the e-commerce example, `orders` owns `OrderPaid`; receiving modules should not depend on `orders`' internal JPA entities or repositories.

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        Instant occurredAt
) {}
~~~

You can expose the event package via a named interface:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

For the `loyalty` module, you can restrict allowed dependencies:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.loyalty;
~~~

`orders::events` is an illustrative identifier when the module has the default name `orders`. If a project customizes module names, use the exact identifier recognized by Spring Modulith. `@NamedInterface` and `allowedDependencies` **enforce source-code dependency rules**; they do not choose the transaction phase, turn events into out-of-JVM messages, or guarantee delivery.

### What the contract should provide

| Field | Meaning | Used by consumers to |
| --- | --- | --- |
| `eventId` | A single event occurrence | Correlate, prevent duplicate reception, link publications |
| `orderId` | Source aggregate | Connect business context and trace |
| `customerId` | Associated customer | Identify loyalty ledger or notification recipient |
| `paymentId` | Verified transaction | Cross-check business key; help prevent duplicate payment recording |
| `occurredAt` | When the producer created the event for an accepted transition | Measure latency and explain business timing |

Do not pass managed JPA entities, sessions, or internal objects inside an event. An asynchronous after-commit listener must not rely on lazy loading through the producer's persistence context, which may already be closed.

**`occurredAt` is not `receivedAt` or `processedAt`.** A retry creates a new reception timestamp, yet it remains the same business occurrence with the same `eventId`.

## 5. Producer emits an event for after-commit consumer reception

An example producer:

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderPaid;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void recordVerifiedPayment(UUID orderId, UUID paymentId) {
        Order order = orders.findById(orderId).orElseThrow();

        // Illustrative domain method: returns false if paymentId was already recorded.
        if (!order.markPaidIfNew(paymentId)) {
            return;
        }

        orders.save(order);

        publisher.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                paymentId,
                clock.instant()
        ));
    }
}
~~~

`Order`, `OrderRepository`, and `markPaidIfNew` are illustrative business components that must be implemented; the snippet assumes payment has been verified from a trusted source. `@Transactional` must actually be applied by Spring, and both persistence and publication must participate in the intended transaction.

**Key point:** the producer publishes the event **after confirming a valid transition** and **before the transaction commits**. If the transaction rolls back, after-commit listeners do not run. If the application event is stored by the publication registry in the same transaction, the publication record does not commit either when T1 rolls back.

Do not wait until "email has been sent" before considering the payment transition valid if the email is purely an ancillary reaction. Conversely, if a step is a mandatory invariant before confirming payment, execute that step synchronously or use an explicitly orchestrated state workflow.

## 6. Consumer receives and processes the event with `@ApplicationModuleListener`

Now implement the `loyalty` module. A well-structured listener has a focused job: accept the contract, invoke its module's business service, and signal success to infrastructure **only when the effect has genuinely completed according to the consumer's definition**.

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AwardPointsOnOrderPaid {

    private final LoyaltyLedger ledger;

    AwardPointsOnOrderPaid(LoyaltyLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        ledger.grantOnce(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`LoyaltyLedger.grantOnce` is an **illustrative method of the `loyalty` module**, not a built-in Spring Modulith API. It requires transactions and data constraints to prevent granting points twice when the same event is received again.

A listener in the `notifications` module can do different work independently of `loyalty`:

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentNotificationOnOrderPaid {

    private final NotificationRequests requests;

    PaymentNotificationOnOrderPaid(NotificationRequests requests) {
        this.requests = requests;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        requests.enqueueOnce(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`enqueueOnce` should create a notification request with an identifier and status in `notifications`' storage. If actual email sending runs in a subsequent step, **distinguish listener completion ("delivery request recorded") from the email provider having finished sending**. Setting the right completion criterion prevents reporting that the user already received an email when the application has only persisted an outbound request.

### The consumer receives the event, but does not necessarily process it immediately

Because `@ApplicationModuleListener` runs asynchronously, the API invoking the producer may return before `loyalty` has updated points. This is **eventual consistency**.

At the moment `orders` commits, you might observe:

~~~text
orders: PAID
loyalty: points not added yet
notifications: delivery request recorded
reporting: waiting to process
~~~

This can be a completely valid state for a brief window if business requirements tolerate the delay. The user interface should reflect the status clearly, such as "reward points are being updated." Do not query the loyalty table right after the HTTP response and conclude the event "was not received" if the listener is designed to run asynchronously.

## 7. Event Publication Registry: delivered, pending, and completed

The **Event Publication Registry** helps track publications destined for matching transactional listeners. When configured with a durable repository (such as an appropriate JDBC or JPA integration), the registry can record the intent to deliver an event to each listener inside the publisher's transaction and mark it completed once the listener succeeds.

Important: **the "received" status described below is a logical milestone**, not a claim that every Spring Modulith version or repository has a `RECEIVED` column or enum. Exact schemas and status APIs depend on the chosen version and integration.

| Logical milestone | Meaning for a publication | What can happen next? |
| --- | --- | --- |
| **Scheduled for delivery** | Registry records intent to deliver to a listener when the publisher emits the event inside a transaction | Source transaction may commit or roll back |
| **Committed and pending** | Publication record exists durably after commit | Listener is triggered or process stops |
| **Processing started** | Listener is invoked with the payload | May succeed, fail, or be interrupted midway |
| **Completed** | Listener returns successfully per tracking mechanism and registry records completion | Work for that publication is considered done |
| **Incomplete after failure/crash** | No completion recorded | Needs investigation and can be resubmitted per recovery strategy |

One event with **multiple transactional listeners** can produce **multiple corresponding publications**. When `loyalty` succeeds while `notifications` fails, `loyalty`'s completed status cannot be used to assume `notifications` also processed it.

~~~mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant R as Publication Registry
    participant L as loyalty listener
    participant N as notifications listener

    O->>DB: Update Order (T1)
    O->>R: publishEvent(OrderPaid)
    R->>DB: Write publications for L and N in T1
    O->>DB: Commit T1
    par After commit
        R-->>L: Deliver OrderPaid
        L->>DB: Record points (T2)
        L-->>R: Complete successfully
        R->>DB: Mark publication L completed
    and
        R-->>N: Deliver OrderPaid
        N-->>R: Failure before completion
        Note over R,N: Publication N remains incomplete
    end
~~~

The diagram shows the model with a durable registry **properly configured**. After-commit listener invocations do not necessarily occur in a fixed order before or after the HTTP response.

**Do not equate the registry with a broker:** the registry tracks delivery within Spring Modulith's mechanism; it is not a Kafka topic, does not carry offset/partition/consumer-group semantics, and does not automatically forward `OrderPaid` to another application running outside the JVM.

### Critical gap: listener finishes, but the registry has not recorded it yet

Suppose `loyalty` committed the reward points, but the JVM stops **before the publication record is marked completed**. Upon restart, the registry may still view that publication as pending. A resubmission will deliver **the same event** to the listener again.

Therefore:

- Completing the business side effect and recording completion in the registry **can be non-atomic operations with respect to each other**.
- **At-least-once** is the safe design model when a redelivery mechanism exists.
- Consumers must be designed to be **idempotent** so redelivery causes no duplicate effect.
- If the side effect is an external email or HTTP call, evaluate the case where it succeeded externally without being recorded internally.

## 8. Why does receiving events require idempotency?

The same `OrderPaid(eventId = E1)` can reach a consumer twice. A flawed implementation increments points directly on every invocation:

~~~java
void on(OrderPaid event) {
    balance.addPoints(10); // Receiving E1 again adds 10 more points.
}
~~~

A safer consumer requires a **durably persisted** processed marker. For example, a ledger table:

~~~sql
CREATE TABLE loyalty_awards (
    award_id BIGINT PRIMARY KEY,
    source_event_id VARCHAR(36) NOT NULL,
    customer_id VARCHAR(36) NOT NULL,
    points INTEGER NOT NULL,
    CONSTRAINT uq_loyalty_awards_event UNIQUE (source_event_id)
);
~~~

Within **a single consumer transaction**, processing must ensure that only one ledger insert for `source_event_id` can lead to a points update. You can use a database conflict-handling insert or a unique constraint with an "already exists, ignore" path while keeping the points update inside the same transaction.

~~~text
on(OrderPaid E1):
    BEGIN TRANSACTION
    attempt to insert ledger row with source_event_id = E1.eventId
    if already present:
        finish safely (effect was already processed)
    if new insert succeeded:
        apply reward points per rules
    COMMIT
~~~

This is **pseudocode**, not a Spring Modulith API. Operations must be implemented atomically according to the actual database. Performing only `SELECT exists` followed by `INSERT` without a unique constraint still leaves a race condition when two workers process duplicates concurrently.

### Two types of duplication to distinguish

| Duplication type | Example | Primary place to handle |
| --- | --- | --- |
| **Same event redelivered** | `eventId = E1` arrives a second time after resubmission | Consumer deduplicates by `eventId`/handler or effect key |
| **Two different events for the same business action** | Duplicate payment webhook causes producer to emit `E1`, `E2` for the same `paymentId` | Producer prevents duplicate transitions; consumer can add a business key if appropriate |

Deduplicating by `eventId` does not protect against a producer generating two distinct `eventId` values for the same payment. Therefore, the producer must also guard against duplicate inputs and transitions using a payment reference or an appropriate business key.

For `notifications`, if the listener only records a **delivery request**, deduplication can live in its own database. When actually sending emails, the provider may accept the email right before the process crashes prior to saving status; use an idempotency key if the provider supports one, or a reconciliation strategy while clearly documenting duplicate-delivery boundaries.

## 9. Errors during reception and processing: who is responsible?

Common failures are not all alike, so classify them before retrying.

| Situation | Symptom | Mitigation |
| --- | --- | --- |
| **Listener not registered** | Receiving method never called; no matching publication exists | Check bean scanning, annotations, parameter types, and application context |
| **No active transaction** | `@TransactionalEventListener` never runs | Verify producer actually runs in a transaction, phase, and `fallbackExecution` |
| **Producer rolled back** | No after-commit reaction | Expected behavior; investigate why the source rolled back |
| **Consumer missing data / contract mismatch** | Deserialization or business logic failure, if events are persisted/read | Fix contract, data, or interpretation; avoid infinite retries on permanent errors |
| **Consumer database temporarily unreachable** | Listener throws exception after commit | Keep publication incomplete and retry after recovery |
| **Side effect succeeded, completion failed** | Event may be redelivered | Idempotency; verify actual state of the effect |
| **Consumer processes very slowly** | Publications stay open long, latency climbs | Investigate bottlenecks, concurrency limits, and alerts |
| **Events delivered out of order** | Projection receives newer state before older state | Add version/transition guards or explicit ordering orchestration |
| **Exception caught and swallowed** | Registry may mark success despite business failure | Return normally only when completion criteria are met; propagate errors needing retry |

Example of **what not to do**:

~~~java
@ApplicationModuleListener
void on(OrderPaid event) {
    try {
        ledger.grantOnce(event.eventId(), event.orderId(), event.customerId());
    } catch (Exception failure) {
        log.warn("Cannot award points", failure);
        // Swallowing the error: infrastructure may consider the listener completed.
    }
}
~~~

When an error prevents reward points from being recorded, let the exception be recorded as a failed processing attempt, or route the work to a durable consumer-owned queue/request according to a defined workflow. Never swallow the exception and hope the registry still knows to retry.

### Retry does not mean automatic, infinite, and safe

Spring Modulith supports tracking incomplete publications, yet **requires appropriate persistence and recovery/resubmission policies**. How resubmission is triggered, operational APIs, startup behavior, and defaults can vary across versions, so check the dependency version in use.

An operational policy should answer:

1. Where are failed publications detected, and after how long?
2. Which errors can be retried immediately, which should wait with backoff, and which require data repair?
3. Who enforces retry limits to avoid overload?
4. When do alerts fire or publications move to manual handling?
5. How are side effects verified before redelivery if completion state is uncertain?
6. What signal proves resubmission finished without creating duplicate effects?

**Never manually change a publication's status to "completed" just to clear an alert** without verifying the business outcome.

## 10. Receiving events does not guarantee ordering by default

Suppose `orders` emits `OrderPaid` followed by `OrderRefunded`. The `reporting` consumer may receive these events with differing delays due to async execution, failures, or retries. An older publication can be redelivered after a newer publication has already been processed.

~~~mermaid
sequenceDiagram
    participant O as orders
    participant R as reporting listener
    O-->>R: OrderPaid (version 2)
    Note over R: Temporary failure; incomplete
    O-->>R: OrderRefunded (version 3)
    R->>R: Update status to REFUNDED
    O-->>R: Resubmit OrderPaid (version 2)
    R->>R: Ignore invalid stale state update
~~~

This scenario illustrates the risk of **out-of-order delivery**, not a guarantee that Spring Modulith always reorders events. If consumer data requires linear progression, use monotonically increasing per-aggregate versions, transition guards, optimistic locking, or an explicitly orchestrated workflow. `occurredAt` helps analysis, but **timestamps alone cannot guarantee ordering** when clocks skew, resolution is coarse, or transactions commit in a different order.

Do not implicitly rely on listener execution order, method names, or thread scheduling speed to enforce a business invariant.

## 11. Observing reception: which logs actually matter?

A log line like `Received event E1` helps confirm the listener started, but is not enough to diagnose why a customer did not receive points afterward. Observe across milestones.

| Signal | Where to record | Question it answers |
| --- | --- | --- |
| `eventId`, `eventType`, `orderId` | Producer and each consumer | Which event is under inspection? |
| `publishedAt` or publication timestamp | Infrastructure/event log | When did publication happen? |
| `listenerName`, `receivedAt`, `attempt` | Consumer | Who received it, and on which attempt? |
| `processedAt`, `outcome` | Consumer/ledger | Did the effect complete? |
| Incomplete publications | Registry/storage | Which listeners still have pending work? |
| Oldest incomplete publication age | Monitoring | Is any work stuck for too long? |
| Retry/error count per listener | Logs and metrics | Which errors repeat and where? |
| Duplicate suppressed | Consumer | Is idempotency blocking duplicate reception? |
| Correlation/trace ID | Delivery and reception points | Can a single request be traced to each consumer? |

Avoid logging full payloads containing personal or payment data. `eventId` and properly access-controlled business identifiers are usually sufficient for lookups, especially with structured logging and tracing.

### Three confirmation levels to distinguish in dashboards

- **Published**: the producer handed the event to the publish mechanism; does not prove source commit or consumer success.
- **Received/started**: the listener began a processing attempt; does not prove the effect.
- **Completed**: the listener's success criteria were satisfied and, if using a registry, the corresponding publication was marked completed.

If the application needs to distinguish **email send request persisted** from **email provider accepted** and **recipient received email**, name those states precisely. Listener completion alone does not prove an email reached the inbox.

## 12. Testing event reception

Tests must prove that **you emitted the right event**, **listeners run in the right phase**, and **consumer effects are correct even under redelivery**. You can use Spring Modulith tools such as `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and `ApplicationModules.verify()` according to your project's version and dependencies.

### Minimum test matrix

| Test case | Setup | Expectation |
| --- | --- | --- |
| Listener registration | Start Spring context containing consumer | Matching listener is discovered |
| Producer emits event | First valid payment | One `OrderPaid` with expected ID/contract |
| Duplicate input | Resend same `paymentId` | No new transition or spurious new business `eventId` |
| Synchronous `@EventListener` | Publish before T1 commits | Listener is invoked synchronously per configuration |
| Rollback | Publish then intentionally roll back T1 | `AFTER_COMMIT` listener produces no side effects |
| Commit | Let T1 commit for real | `@ApplicationModuleListener` processes in its appropriate transaction |
| Consumer failure | Throw exception when writing ledger | T1 still commits; publication remains incomplete when registry is configured |
| Redelivery of same event | Resubmit same `eventId` twice | Only one points-award effect |
| Crash before completion | Commit side effect then lose connection before completion | Recovery does not award points a second time |
| Multiple listeners | Let `notifications` succeed and `loyalty` fail | Both consumers' states are observed independently |
| Module boundaries | Consumer tries importing producer internal type | `ApplicationModules.verify()` flags violation |

Example architecture verification test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ShopArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ShopApplication` is an illustrative application class in the appropriate root package. Structural checks confirm consumers only use public APIs, though they do not prove after-commit event delivery or registry behavior.

### Two common testing traps

**Trap 1 — Test transactions auto-roll back.** Tests annotated with `@Transactional` at the method or class level usually roll back on completion. `AFTER_COMMIT` listeners may never be invoked. To verify after-commit behavior, design scenarios where the source transaction **genuinely commits** and assert the effects afterward.

**Trap 2 — Using fixed sleep durations.** Because `@ApplicationModuleListener` is asynchronous, `Thread.sleep(100)` makes tests flaky. Wait on **business conditions with a timeout**, such as Spring Modulith's scenario testing support where appropriate, or bounded polling.

To prove a durable Event Publication Registry works, write integration tests with real or equivalent storage: a publication is stored on commit; not stored on rollback; a failing listener leaves an incomplete publication; resubmitting after fixing the error completes without duplicating effects. Mocking `ApplicationEventPublisher` alone cannot prove these properties.

## 13. When a listener does not receive an event: diagnostic workflow

A "published but not received" incident should be diagnosed in layers, starting from the closest observable fact.

~~~mermaid
flowchart TD
    A["Evidence producer published the right type?"] -->|No| B["Check transition, conditions, and producer call path"]
    A -->|Yes| C{"Listener bean registered?"}
    C -->|No| D["Check component scan, annotation, parameter type"]
    C -->|Yes| E{"Transactional listener?"}
    E -->|No| F["Check multicaster and synchronous exceptions"]
    E -->|Yes| G{"Source transaction actually committed?"}
    G -->|No| H["Check rollback / publishing outside transaction"]
    G -->|Yes| I{"Listener started?"}
    I -->|No| J["Check async config, executor, and publications"]
    I -->|Yes| K{"Consumer committed effect?"}
    K -->|No| L["Inspect business/DB errors, incomplete publication"]
    K -->|Yes| M["Inspect registry completion and idempotency"]
~~~

Practical check order:

1. Identify **`eventId`**, event type, `orderId`, and the producer call path. Ensure the producer actually constructed the event for a valid transition.
2. Verify the listener is a **Spring bean** with the right annotation and signature, and its package is component-scanned.
3. Distinguish `@EventListener` from transactional listeners; verify whether a source transaction exists and commits.
4. Check async/executor infrastructure if the listener runs asynchronously, along with bean initialization or event configuration errors.
5. With a registry, check whether the corresponding publication exists, completed, or is still pending. Do not treat a missing publication as proof Spring did not publish if the registry is not configured.
6. If logs show the listener started but produced no effect, focus on the consumer's transaction, exceptions, idempotency, and consumer storage.
7. If the listener produced its side effect while completion remains pending, avoid blind replay: verify idempotency first, then resubmit per operational policy.

**Do not "fix" this by switching all listeners to synchronous `@EventListener`** just to see logs immediately. Doing so alters execution timing, propagates errors back to the producer, and causes pre-commit side effects.

## 14. Hands-on exercise: proving event reception and failure recovery

### Problem statement

A ticketing application has modules `payments`, `tickets`, and `notifications`. When a payment is confirmed and the source transaction commits, `payments` emits `PaymentCompleted`. `tickets` issues the ticket, and `notifications` creates an email delivery request.

Requirements: do not issue tickets for rolled-back transactions; do not issue a ticket twice if the same event is redelivered; when `tickets` fails after commit, the system knows a publication is incomplete and can reprocess it.

### Implementation steps

1. **Design the contract:** create `PaymentCompleted(eventId, paymentId, reservationId, occurredAt)` in `payments`' public API. Document that the event is valid only once payment is confirmed.
2. **Build the producer:** use `ApplicationEventPublisher` inside a transactional method after genuinely transitioning payment state. Guard against duplicate callbacks by `paymentId`.
3. **Create two listeners:** `@ApplicationModuleListener` in `tickets` and `notifications`. Each listener imports only the public contract from `payments`.
4. **Define separate "completion" criteria:** `tickets` completes when the ticket and processing key commit; `notifications` completes when the delivery request is validly persisted.
5. **Test rollback:** throw an exception before commit in the producer; verify no ticket and no email request come from after-commit listeners.
6. **Enable publication persistence:** configure a durable registry integration supported by your Spring Modulith version.
7. **Induce consumer failure:** make `tickets` throw an exception after commit; verify `payments` remains committed, `notifications` can succeed, and `tickets`' publication remains incomplete.
8. **Recover:** fix the error and resubmit using the configured mechanism; verify the ticket is issued and the publication completes.
9. **Test duplicate reception:** feed the same `eventId` into the consumer twice; verify the idempotency constraint does not create a second ticket.
10. **Observe:** record `eventId`, listener name, reception timestamp, processing status, incomplete publication age, and attempt count.

### Reasoning scenario

Suppose `PaymentCompleted(E42)` is published inside transaction T1. T1 commits at 10:00:01. `tickets` receives E42 at 10:00:02 and commits the ticket at 10:00:03, but the JVM stops before the publication is marked completed. After restart, E42 is redelivered at 10:01:00.

**Question 1: Was the event "received" the first time?** Yes, the listener was invoked and already produced its business effect. However, the registry may not have recorded completion yet.

**Question 2: Should a new ticket be created when E42 arrives again?** No. `tickets` must detect that the effect already exists via a durable key such as `paymentId`, `reservationId`, or `eventId` per issuance rules, and finish safely.

**Question 3: Since `notifications` already completed at the same time, should the notification be redone?** No, that does not follow. Each listener is tracked via its own publication; already-completed work should remain untouched.

**Question 4: If T1 rolls back, why does the after-commit listener not issue a ticket?** Because the `AFTER_COMMIT` phase never occurs; publications written inside the source transaction roll back alongside it when storage is properly configured.

**Question 5: If the application does not enable a durable registry, is E42 guaranteed to be recovered after a crash?** No. In-memory events and listener annotations alone do not guarantee recovery across restarts.

## 15. Checklist for designing and verifying event reception

- [ ] Producer emits an event only for a meaningful business fact and valid transition.
- [ ] Event contract is exposed through the module API; consumers do not import producer internals.
- [ ] Listener is a scanned Spring bean registered for the right event type.
- [ ] You know clearly whether the listener runs synchronously, after commit, or asynchronously.
- [ ] `publishEvent()` returning is not treated as proof every consumer finished.
- [ ] A genuine source transaction exists when using transactional listeners.
- [ ] Rollback tests prove after-commit consumers create no side effects.
- [ ] Consumers use appropriate transactions and define clear completion criteria.
- [ ] Listener start, side-effect commit, and publication completion are distinguished.
- [ ] Durable Event Publication Registry storage is configured when post-crash recovery is required.
- [ ] Policy exists to detect/resubmit incomplete publications; infinite automatic retries are not assumed.
- [ ] Idempotency handles redelivery of the same event, and producers guard against duplicate business transitions.
- [ ] Logic does not depend on async listener ordering when strict ordering is required by business rules.
- [ ] Logs/metrics capture `eventId`, listener, status, retries, and latency.
- [ ] Multiple consumers are tested in partial-failure scenarios where one succeeds and one fails.
- [ ] Internal event reception is not confused with an inter-process message broker.

## Key takeaways

In Spring Modulith's **publication lifecycle**, the **event reception** step begins when a matching listener is invoked with a published event. `@EventListener` typically receives synchronously at publish time; `@TransactionalEventListener` can wait for a transaction phase; `@ApplicationModuleListener` supports after-commit, asynchronous execution in its own transaction. Therefore, you must know **when a listener receives** before deciding whether a side effect is safe.

Reliability also depends on what happens **after the listener starts**. The Event Publication Registry, when backed by durable storage and an appropriate recovery mechanism, helps track incomplete publications; retries can redeliver events; idempotency prevents consumers from duplicating effects. Testing commit/rollback, post-commit failures, and recovery—alongside per-consumer observability—is the foundation for asserting that inter-module communication is reliable.
