# Failures When Processing Application Events in the Spring Modulith Publication Lifecycle

## 1. The problem: an event was emitted, yet listener processing failed

In a Spring Boot application structured with **Spring Modulith**, the `orders` module may emit `OrderPlaced` after recording an order. The `inventory` module listens to reserve stock, while `notifications` sends an email. Communicating via application events lets the publishing module avoid directly calling internal services of receiving modules. However, once the order commits, a listener can hit network failures, database timeouts, sudden process termination, or incompatible event data.

Scenario to solve:

1. `OrderService` saves the order and emits `OrderPlaced`.
2. The order transaction **commits successfully**.
3. `NotificationListener` starts sending the email.
4. The email service is unresponsive or returns an error; the listener does not finish.
5. The order exists, yet the email was not sent. How do you **detect, retry, and prevent duplicate sends**?

This is the core of **"Processing Failures"** in the **"Event Publication Lifecycle"** chapter of the **SPRING_MODULITH_APPLICATION_EVENTS** module. The goal is to organize inter-module communication using application events, protect business boundaries, handle after-commit execution, persist event publication traces, retry, test, and observe for more reliable event delivery.

By the end of this lesson, you will be able to:

- Distinguish failures of the **publisher**, **transaction**, **listener**, and **event delivery infrastructure**.
- Understand what happens to the order transaction when an after-commit listener fails.
- Design listeners that surface failures properly so the event publication registry can record incomplete publications.
- Determine when to retry, when to stop, and when to route errors to controlled handling.
- Design idempotency for both database operations and external services.
- Build tests covering commit/rollback, listener errors, restart/replay, and deduplication.
- Monitor backlogged publications, processing latency, and operational recoverability.

> **Scope:** Spring Modulith provides infrastructure for tracking publications across modules. Durable storage capabilities, recovery mechanics, and retry policies depend on the version, starter, and application configuration; never assume merely calling `publishEvent(...)` yields exactly-once delivery or infinite automatic retries.

## 2. Pinpointing where failures happen in the event lifecycle

An error occurring at different milestones produces different consequences. Separate **event creation**, **business commit**, **event delivery**, and **processing completion**.

```mermaid
flowchart TD
    A["HTTP command: PlaceOrder"] --> B["orders: validate + save"]
    B --> C["ApplicationEventPublisher.publishEvent"]
    C --> D{"Originating transaction"}
    D -->|"Rollback"| X["No committed fact; AFTER_COMMIT does not run"]
    D -->|"Commit"| E["Publication can be delivered after commit"]
    E --> F["Listener begins processing"]
    F --> G{"Processing succeeded?"}
    G -->|"Yes"| H["Mark publication completed"]
    G -->|"No"| I["Publication incomplete / alert raised"]
    I --> J["Classify error + controlled resubmission/retry"]
    J --> F
```

The diagram depicts **logical states**. How publications are persisted, internal state representations, and update timing depend on Spring Modulith configuration; this is not an official database schema or enum specification.

| Milestone | Technical event | If it fails | Consequence to observe |
|---|---|---|---|
| Before `publishEvent` | Rule validation, entity persistence | Command rejected or transaction rolls back | No event claiming the fact completed should exist |
| During `publishEvent` | Spring notifies listeners of the event | Synchronous listener may throw an exception | Exception can propagate to publisher and roll back transaction |
| On commit | Database commits business changes | Transaction fails to commit | `AFTER_COMMIT` listeners do not run for a rolled-back transaction |
| After commit, before listener starts | Post-commit scheduling/execution | Executor rejects task, process stops | Publication may still need processing when durable persistence is configured |
| During listener execution | Calls database, email, external APIs | Timeout, exception, invalid data | Event not successfully processed even though originating business transaction committed |
| After side effect, before marking complete | Recording processing outcome | Process crashes or recording fails | Replay may happen and **repeat the side effect** if consumer is not idempotent |
| During replay | Reading event and re-running listener | Cannot deserialize, error persists | Publication backlogs; requires migration or controlled manual intervention |

**Key point:** "`publishEvent` returned," "database committed," and "listener processed successfully" are **three distinct conditions**. All three must be checked before concluding an event was delivered and processed properly.

## 3. Distinguishing listener types when failures occur

Spring Framework provides `@EventListener` and `@TransactionalEventListener`. Spring Modulith adds `@ApplicationModuleListener` for convenient cross-module event handling. They carry different failure semantics.

| Listener | Typical execution timing | Exception impact |
|---|---|---|
| Synchronous `@EventListener` | Invoked directly during `publishEvent` | Exception typically propagates into the publisher flow and may roll back an open transaction |
| `@TransactionalEventListener` with `AFTER_COMMIT` phase | Runs once the transaction commits | Cannot automatically undo the already-committed business transaction; requires defining how to report and record failures |
| `@ApplicationModuleListener` | Combines after-commit listener, async execution, and a separate transaction per supported version | Listener failures are handled outside the originating transaction; publication is tracked/awaited for recovery when a suitable registry is present |

### 3.1. Synchronous failures can alter the publisher's outcome

For instance, a synchronous `@EventListener` calls an email service immediately upon receiving `OrderPlaced` while `placeOrder()` still has an open transaction. If sending the email throws an exception, the order transaction can roll back. If the email **was already sent** and later code rolls back, the customer receives confirmation for an order that was never durably saved.

This is not always technically wrong: some use cases intentionally require synchronous calls, yet external non-database side effects generally cannot participate in an atomic database transaction. Design processing boundaries to match business requirements.

### 3.2. After-commit failures do not roll back saved orders

With default `AFTER_COMMIT` transactional listeners, the source transaction has already completed before the side effect runs. If the email listener fails, **the order still exists**. Recovery must rely on a separate mechanism: publication management, retries, alerting, or compensating business logic.

Do not write code assuming that throwing an exception from an after-commit listener automatically rolls back the entire order. An `@ApplicationModuleListener` typically runs in a separate transaction, so the originating transaction is no longer open to roll back.

### 3.3. Events published outside a transaction

By default, `@TransactionalEventListener` does not handle an event when no suitable transaction is active, unless `fallbackExecution` is enabled. Consequently, if refactoring accidentally drops the transaction on the publisher, the listener may silently fail to run without raising an exception on the HTTP path.

In Spring proxy-based applications, remember also that calling a `@Transactional` method via `this.someMethod()` on the same object may bypass the transaction proxy. Tests must verify that a transaction is **genuinely active**, not merely inspect annotations in source code.

## 4. Example publisher and listener capable of failing

Suppose the application consists of `orders` and `notifications` modules. Define the public event in the `orders` package so receiving modules depend on the contract without reading internal repositories.

### 4.1. Event describing an established fact

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        if (eventId == null || orderId == null || occurredAt == null) {
            throw new IllegalArgumentException("Event fields must be present");
        }
    }
}
```

`eventId` identifies a **business event occurrence**; `orderId` identifies the order. When retrying the same publication, keep the event ID stable instead of generating a fresh event ID on each reprocessing attempt.

### 4.2. Publisher establishing the fact inside a transaction

```java
// src/main/java/com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = orders.save(Order.create(command));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                clock.instant()
        ));
        return order.id();
    }
}
```

`Order`, `OrderRepository`, and `PlaceOrderCommand` are illustrative domain types not fully declared in this lesson. The application also needs appropriate `Clock`, datasource, and transaction manager configuration.

The sequence matters: `orders` validates the order before constructing the event. The `publishEvent` call itself still happens **inside the transaction**; only after-commit consumers process the event as durably recorded data.

### 4.3. Listener must not hide failures

```java
// src/main/java/com/example/shop/notifications/internal/NotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationListener {

    private final NotificationSender sender;

    NotificationListener(NotificationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Assumed contract: safe when receiving the same event again.
        sender.sendOrderReceivedOnce(event.orderId(), event.eventId());
    }
}
```

`NotificationSender` is a custom business abstraction. The example assumes `sendOrderReceivedOnce` throws an exception on processing failure and enforces appropriate idempotency. This lets infrastructure record the listener as **incomplete** when an actual error occurs.

Ensure async/transaction infrastructure is enabled and configured for your Spring Modulith version (such as `@EnableAsync`, transaction manager, and configured executor). Never rely on defaults from a different release to assume how work is scheduled, publications are persisted, or replays behave.

## 5. Dangerous mistake: swallowing exceptions and returning normally

Consider this listener:

```java
// Example of what NOT to do if errors must be retried.
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        notificationSender.send(event.orderId());
    } catch (RuntimeException ex) {
        log.warn("Email failed: {}", ex.getMessage());
        // Method finishes normally even though the side effect failed.
    }
}
```

When a listener completes without throwing, the publication management mechanism may treat the listener as successful and mark the publication completed. Sending the email **actually failed**, yet it is no longer recognized as work needing recovery.

A better approach when errors are retryable:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        notificationSender.sendOrderReceivedOnce(
                event.orderId(), event.eventId()
        );
    } catch (TransientNotificationException ex) {
        log.warn(
                "Order confirmation failed eventId={} cause=TRANSIENT",
                event.eventId()
        );
        throw ex; // Preserve the incomplete signal for infrastructure handling.
    }
}
```

These two snippets are standalone examples inside a class with dependencies and a logger already defined; `TransientNotificationException` is an illustrative application exception type. Depending on policy, permanent errors may also need to signal failure for operator handling or transition to a **controlled, recorded business state**. The rule is **never turn a failure into false success**.

Also avoid catching every `Exception` and wrapping them all into one unclassified exception: operations will not know which errors are transient, which require data fixes, and which stem from contract mismatches.

## 6. Error categories and appropriate handling strategies

Not every failure should be retried on the same schedule.

| Error category | Example | Can retry help? | Handling approach |
|---|---|---|---|
| **Transient** | Timeouts, dropped DB connections, external service returning 503 | Yes, after confirming idempotency | Backoff, attempt limits, record metrics |
| **Overload/throttling** | HTTP 429, full executor queue | Yes, after load subsides | Honor retry-after if present; reduce concurrency |
| **Permanent data/business** | Invalid email address, missing required data, disallowed state | Usually ineffective unless data changes | Record explicit business outcome or route to error queue |
| **Contract/serialization** | Cannot deserialize old event, class moved packages | Not until compatibility is fixed | Fix code/schema, migration/upcaster, controlled replay |
| **Auth/configuration** | Wrong credentials, blocked API, missing DB migration | Only after fixing root cause | Alert and restore configuration before replay |
| **Unknown outcome** | Timeout after provider may have accepted request | Conditionally | Reconcile remote status or use idempotency keys |
| **Logic bug** | `NullPointerException` from unhandled branch | Retrying won't fix root cause | Fix code, add regression test, process backlog after deploy |

A 429 error usually requires waiting; a 400 from a bad payload usually does not. Still, do not classify solely by HTTP status code: external APIs vary in code usage. Base policies on the **receiving service's actual contract**.

### 6.1. Unknown-outcome errors are a special case

Suppose a listener calls a payment API: the request is sent, and the connection times out before a response arrives. Two possibilities exist:

- The API has not processed the transaction.
- The API **processed it successfully**, and only the response was lost.

Retrying a non-idempotent request can create a duplicate charge. Where this risk exists, use a provider-supported idempotency key or query transaction status through a reconciliation API before retrying. **At-least-once delivery does not equal desired at-least-once side effects.**

## 7. How does the event publication registry record failures?

Spring Modulith includes the **event publication registry** to track publications to transactional listeners. When a suitable durable storage backend is configured (such as JDBC or JPA for your release), each pending publication can be persisted and marked completed when the listener succeeds.

Think at the level of **publication per listener**, rather than a single shared flag per event:

| Fact | Listener | Current outcome | Required action |
|---|---|---|---|
| `OrderPlaced(event-17)` | `notifications` | Incomplete due to timeout | Classify cause, resubmit when appropriate |
| `OrderPlaced(event-17)` | `inventory` | Completed | Do not re-run succeeded work just because email failed |
| `OrderPlaced(event-17)` | `analytics` | Completed | Keep analytics outcome intact |

The statuses in this table are **logical interpretations**, not official Spring Modulith table or column names.

### 7.1. Prerequisites for durable publication tracking

Steps to verify when configuring:

1. Choose a registry persistence starter matching your release and database, such as JDBC/JPA integration.
2. Ensure datasource, transaction manager, schema/migrations, and event serializer work properly.
3. Persist publications within appropriate transaction boundaries so publications do not diverge from business commits.
4. Ensure listeners belong to types tracked by the registry infrastructure; do not assume every synchronous `@EventListener` shares transactional listener semantics.
5. Define strategies for inspecting incomplete publications, retry/resubmission, and cleanup/retention.
6. Test restarts/crashes and deserializing events persisted by earlier code versions.

Example Maven declaration **solely illustrating the dependency type** when choosing JDBC:

```xml
<!-- Exact version is managed by the Boot-compatible Spring Modulith BOM. -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jdbc</artifactId>
</dependency>
```

Never assume adding the dependency alone is enough for full operation. Consult documentation for your exact version to configure schemas, transactions, serializers, resubmission mechanisms, and publication cleanup options.

### 7.2. A registry does not mean automatic retries

The registry helps **identify what remains incomplete** and provides the foundation for recovery. Automatic retries on startup, scheduled retries, administrative triggers, or equivalent mechanisms must be configured according to the actual version and service requirements.

Distinguish these operations:

- **Record publication:** persist the intent to deliver an event to a listener.
- **Mark completed:** record that the listener succeeded according to infrastructure.
- **Retry/resubmission:** re-invoke listeners for incomplete publications.
- **Cleanup/retention:** decide how long completed and incomplete records are kept.

Without an explicit retry mechanism, a publication can remain stuck indefinitely even when durably stored. Conversely, uncontrolled retries can trigger request storms against an already degraded service.

### 7.3. Consistency when the publisher rolls back

Ideally, in a system sharing a single database and proper transactions, **business changes and recoverable publications** share the same commit boundary. If the business transaction rolls back, no publication claiming "the order was successfully placed" should remain eligible to run as a valid fact.

This must be verified through **integration tests against real persistence configuration**, not by reading annotations alone. If using an external broker or multiple databases, design appropriate outbox/transaction boundaries; in-process Spring application events do not create cross-system atomic transactions.

## 8. The "work done, not yet marked completed" failure window

This is the single biggest reason listeners must be idempotent.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as Publication registry
    participant L as Notification listener
    participant E as Email provider
    P->>R: Record publication per transaction config
    Note over P,R: Business transaction commits
    R-->>L: Deliver OrderPlaced
    L->>E: Send email with idempotency key
    E-->>L: Email accepted/sent
    Note over L,R: Process dies or errors before completion
    R-->>L: Resubmit incomplete publication
    L->>E: May redeliver the same event
    Note over L,E: Deduplication/reconciliation needed to avoid duplicate send
```

Consider three scenarios:

| Failure timing | Business data | External side effect | Risk |
|---|---|---|---|
| Before listener calls external system | Committed | Not yet executed | Retry is usually safe if consumer has no other side effects |
| After external system **executed**, before completion is recorded | Committed | Already occurred | Retry may duplicate execution |
| After publication is recorded completed | Committed | Succeeded | Should not replay completed publications except under controlled processes |

Because an email provider and a registry database cannot be wrapped in a single standard ACID transaction, **do not claim exactly-once** across all side effects. A practical design accepts possible redelivery and uses **idempotency and reconciliation** to maintain correct business outcomes.

## 9. Designing idempotent consumers

**Idempotency** means re-running the same request per a defined contract does not produce unintended additional business effects. Distinguish "once per event" from "once per business operation."

### 9.1. Choosing semantically accurate deduplication keys

| Business operation | Reference key | Why |
|---|---|---|
| Record processing a fact once | `(consumerName, eventId)` | Redelivering the same event does not repeat work for the same consumer |
| One "order received" email per order | `(orderId, notificationType)` | Duplicate or distinct events might otherwise trigger the same notification type |
| Each independent reservation request | `reservationRequestId` | Avoids mistaking multiple valid reservations on one order for duplicates |
| Each payment request | Provider-recognized idempotency key | Reconciles per payment system contract |

Do not use `orderId` to deduplicate all events if a single order legitimately emits `OrderPlaced`, `OrderConfirmed`, and `OrderCancelled`. Likewise, do not assume a new event ID authorizes repeating a side effect meant to happen only once per business rule.

### 9.2. Atomic constraints at the persistence layer

Example table storing stock reservation state:

```sql
CREATE TABLE stock_reservations (
    reservation_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    item_id UUID NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT uq_reservation_order_item UNIQUE (order_id, item_id)
);
```

This schema is **only suitable** if the domain confirms an order has at most one reservation per item. If multiple reservation batches are valid for the same `orderId`/`itemId`, use a distinct key per reservation request and different uniqueness rules.

An event-processing transaction can use unique-constrained writes or database-appropriate UPSERTs. Never implement it naively:

```java
// Unsafe if two consumers run concurrently without a DB constraint.
if (!repository.existsByOrderId(orderId)) {
    repository.save(new Reservation(orderId));
}
```

Two threads can both observe "does not exist" and both insert. Only a database unique constraint or equivalent atomic operation protects against concurrency races.

### 9.3. Idempotency with external systems

For email, payment APIs, or brokers:

- Prefer **idempotency keys** on the receiving system if supported, and understand key expiration windows.
- Persist business state and used keys sufficiently to reconcile after timeouts.
- Avoid marking "sent" before obtaining an outcome defined in the contract.
- Avoid automatically resending when the prior attempt's outcome is unknown without checking first.
- When the downstream offers no deduplication support, document guarantee limits and define handling for duplicate sends.

A `processed_events` table prevents duplicates in the consumer's database, yet by itself **does not make calls to an email provider atomic**. Account for failure points before and after external side effects.

## 10. Designing controlled retries and backoff

Retries suit transient errors when operations are idempotent. A sound policy defines **conditions**, **limits**, **delays**, and **fallback paths when automated recovery is exhausted**.

Example application-defined policy:

| Retry after failure | Reference delay | Condition |
|---|---|---|
| 1 | 5 seconds | Timeout/503, within limits |
| 2 | 30 seconds | Error remains transient |
| 3 | 2 minutes | Within max attempts and deadline |
| 4 | 10 minutes | Retry only if business value still holds |
| After limit | Controlled escalation | Log clearly, alert, consider reconciliation/manual recovery |

This is an **example policy**, not Spring Modulith's default retry schedule. In production, use exponential backoff with jitter to avoid synchronized retry storms across listeners. Store `attempt count`, last error, and next retry timestamp if orchestration and auditing are needed; persistence details depend on the chosen retry mechanism.

### 10.1. Do not confuse immediate retries with durable replay

Two scopes commonly appear:

- **In-execution retry**: a few quick retries before the listener exits, suited for very brief glitches; still does not survive a process crash without persistence.
- **Resubmission of incomplete publications**: retrying after a listener failed or the process restarted; requires a durable registry/outbox and corresponding scheduling/orchestration.

If you wrap retries inside the listener and ultimately rethrow the exception, the registry still recognizes incomplete processing. If code swallows the exception once retries exhaust, infrastructure may falsely mark the publication successful.

### 10.2. Concurrency limits, circuit breakers, and backpressure

If the email system is down, firing 10,000 incomplete publications simultaneously worsens the outage. Consider:

- Bounding concurrent listener executions and queue capacities.
- Pausing or slowing retries when downstream fails en masse.
- Setting explicit timeouts for HTTP/database calls and controlling thread resources.
- Handling queue rejections and alerting; never silently drop tasks because an executor queue is full with no recovery path.
- Prioritizing events if different SLAs apply.

Integrating Spring Retry or Resilience4j is an optional architectural choice; never assume Spring Modulith annotations enable them automatically.

## 11. Handling unrecoverable publications automatically

Some "poison events" fail repeatedly even when services are healthy—for example, legacy payloads that no longer deserialize, missing required fields, or current business state disallowing the side effect.

For such publications:

1. **Isolate the failure:** record event type, listener, identifiers, and cause; curb aggressive retries.
2. **Protect data safety:** never dump sensitive payloads to logs or expose them to unauthorized personnel.
3. **Evaluate repair options:** serializer migration, controlled data repair, or consumer adaptation.
4. **Make a business decision:** retry, skip safely, create a compensating task, or escalate to an operator.
5. **Record completion/cancellation rationale** per operational contracts and the release's API capabilities.
6. **Track downstream impact:** are any orders or tasks stuck waiting?

Never arbitrarily mark a publication "completed" just to make the publication table look clean. A failed stock reservation may require setting order status to `WAITING_FOR_STOCK` or `CANCELLED`, rather than erasing traces and letting the UI falsely show success.

### 11.1. Retries must not resurrect expired data

If a listener reprocesses days later, the email address may have changed, data consent may have been revoked, or the order may be canceled. Contracts must specify whether to use **point-in-time snapshots** or **current state**, applying data governance policies accordingly.

For example, `OrderPlaced` does not mean sending an email at all costs after an account has been deleted and the notification is no longer valid. Consumers need controlled termination logic rather than treating every old publication as an immutable mandate.

## 12. Monitoring failures and backlogs in production

An application with a registry that ignores backlogged publications can still silently lose business functionality for hours. Observability signals should clearly distinguish **event emission**, **publication recording**, **listener start**, **processing success**, and **processing failure**.

| Signal | Meaning | Action when abnormal |
|---|---|---|
| Incomplete publication count | Work waiting or failed | Compare against baseline; find backlog-causing consumer |
| Oldest incomplete publication age | Whether tasks are stuck too long | Prioritize overdue events; check SLAs |
| Failure rate per listener | Which module is failing | Identify root cause and concentrated errors |
| Commit-to-completion latency | Whether near-real-time targets are met | Inspect executors, DB, external services |
| Retry/resubmission count | Idle loops or blocked replay mechanism | Tune retry/backoff and error classification |
| Executor queue / rejected tasks | Async resource saturation | Reduce concurrency or scale capacity safely |
| Business-overdue task count | Technical errors affecting users | Escalate to business owner; run compensation |

Depending on version and setup, some metrics may be provided by instrumentation while others must be built. Never assume Spring Boot Actuator exposes full per-publication status without checking actual observability tooling.

### 12.1. Structured logs and correlation IDs

Example at the listener:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    log.info(
            "event-consume-start type={} eventId={} listener={}",
            "OrderPlaced", event.eventId(), "NotificationListener"
    );

    try {
        sender.sendOrderReceivedOnce(event.orderId(), event.eventId());
        log.info("event-consume-success eventId={}", event.eventId());
    } catch (RuntimeException ex) {
        log.error(
                "event-consume-failure eventId={} listener={}",
                event.eventId(), "NotificationListener", ex
        );
        throw ex;
    }
}
```

The snippet assumes dependencies and logger are declared. If exceptions contain responses or sensitive data, apply log redaction policies or log safe error codes only. `eventId`/`orderId` can also correlate to personal data and require access controls per policy.

Under async processing, trace context/MDC does not automatically propagate across threads. Configure proper propagation if tracing HTTP → publisher → listener, and never put tokens, addresses, or sensitive payloads in trace baggage.

### 12.2. Alert thresholds should align with business needs

Depending on the system, notification emails might tolerate a few minutes of delay while reserving stock for expiring orders needs rapid response. Base alerts on **backlog age and business impact**, not just raw total publication counts.

For example, "Stock reservation publication incomplete for over 2 minutes during business hours" is more actionable than "100 incomplete events" when traffic fluctuates seasonally. Exact numbers are illustrative and must be calibrated to real SLAs.

## 13. Testing failures in the publication lifecycle

A test that only asserts `publishEvent(...)` was called does not prove recoverability. Add tests at each boundary at the appropriate test level.

### 13.1. Testing that the publisher emits the right fact

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to test modules and inspect emitted events:

```java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderService service;
    @Autowired PublishedEvents publishedEvents;

    @Test
    void publishesOrderPlaced() {
        // Illustrative fixture; real project must define its own.
        PlaceOrderCommand command = OrderFixtures.validCommand();

        var id = service.placeOrder(command);

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
```

This test verifies **the publisher emitted the right event type**; it does not yet test after-commit execution, persistence, retries, or actual notification delivery. `OrderFixtures` and the domain model are placeholder code to implement in the real project.

### 13.2. Testing real transactions and rollbacks

Two essential cases:

- **Commit:** once the order transaction commits, `AFTER_COMMIT` listeners are allowed to run side effects.
- **Rollback:** the event was published in code, yet the transaction failed; after-commit listeners **must not** run side effects.

A test method annotated with `@Transactional` in Spring Test typically rolls back after the test ends. Thus, to observe after-commit listeners, **explicitly commit a real transaction** via appropriate test utilities or `TransactionTemplate`, then wait for async processing with a timeout.

Example checking timing with a **synchronous** test `@TransactionalEventListener`:

```java
// Illustrative snippet inside @SpringBootTest with injected:
// TransactionTemplate transactions;
// ApplicationEventPublisher publisher;
// AfterCommitProbe probe; // Synchronous listener in test context

@Test
void afterCommitListenerDoesNotObserveRollback() {
    var event = new OrderPlaced(
            UUID.randomUUID(), UUID.randomUUID(), Instant.now()
    );

    transactions.executeWithoutResult(status -> {
        publisher.publishEvent(event);
        status.setRollbackOnly();
    });

    assertThat(probe.events()).isEmpty();
}
```

`AfterCommitProbe` and the imports/beans are test-defined helpers. This illustrates transaction boundaries, **not registry testing or async listener completion testing**.

### 13.3. Testing listener failures and incomplete publications

When the application has registry persistence properly configured, integration tests should:

1. Initialize DB/transactions/registry matching production.
2. Put `NotificationSender` in a mode that throws a **controlled** exception.
3. Place an order and commit the real publisher transaction.
4. Wait until the listener attempts processing and fails (with timeout).
5. Inspect **incomplete publications** using the API/query appropriate for your version.
6. Restore the sender and trigger the configured resubmission mechanism.
7. Verify processing succeeds, the publication is marked completed, and side effects yield only the valid business outcome.

Do not hardcode an assumed registry API in test code; method names and publication representations can vary across versions. Tests must exercise **the exact API/behavior integrated in the application**.

### 13.4. Testing idempotency and the post-side-effect failure window

Set up two independent scenarios:

| Test scenario | Expectation |
|---|---|
| Same event processed twice | Does not create two reservations/notification jobs when contract specifies once |
| External side effect succeeded, completion recording failed | Replay creates no unintended side effects; reconciliation exists |

Example test for job persistence:

```java
@Test
void processingSameEventTwiceCreatesSingleJob() {
    var event = new OrderPlaced(
            UUID.randomUUID(), UUID.randomUUID(), Instant.now()
    );

    listener.on(event);
    listener.on(event); // Simulate duplicate delivery.

    assertThat(notificationJobs.countByOrderId(event.orderId()))
            .isEqualTo(1);
}
```

This is an **illustrative test skeleton** that requires adding the listener, test repository, and `enqueueOnce` with a unique constraint. Never use this test to claim an external email provider also sends strictly once. Proving that requires idempotency keys, a fake provider, or matching contract integration tests.

### 13.5. Testing old publications after deploying a new version

A registry persisting publications for recovery may encounter events from previous versions. Test deserializing legacy payloads with the current serializer/version. If you rename classes, packages, record structures, or timestamp formats, supply corresponding migrations/upcasters.

Cases to examine:

- Old event missing a newly added field.
- Old event containing a renamed or removed enum value.
- New listener no longer understanding an old event's business meaning.
- Replay after referenced data was deleted or permissions changed.
- Old event arriving after a newer event, affecting processing order for the same aggregate.

## 14. Distinguishing bugs from missing architectural reliability

Not every "listener didn't run" issue is a runtime outage. Some are design bugs:

| Issue | Symptom | Where to check |
|---|---|---|
| Wrong module boundary | Consumer imports publisher's internal repository | Run `ApplicationModules.verify()` and fix public events/APIs |
| Wrong event meaning | `OrderPlaced` emitted when only a pending request exists | Redefine business fact and state |
| Listener bean not scanned | No listener-start logs appear | Check component scan and packages |
| Missing publisher transaction | Transactional listener never fires as expected | Check `@Transactional` proxy and `fallbackExecution` |
| Misconfigured async/executor | Tasks do not run or queues reject work | Check `@EnableAsync`, executor, and error handler |
| Registry not durable | No publications remain to process after restart | Check starter, schema, datasource, and serializer |
| Unconditional retries | One poison event triggers an error loop | Classify errors, cap retries, add alerts |
| Missing idempotency | Duplicate side effects after resubmission | Add unique keys and external reconciliation |

To verify Modulith dependency architecture:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Architecture tests protect module boundaries, yet do not measure **delivery success rates**. Passing `verify()` and achieving runtime reliability are two separate aspects requiring independent verification.

## 15. Incident runbook for failed publications

When an alert fires for "`OrderPlaced` incomplete in `notifications`," investigate in order to avoid uncontrolled replay:

1. **Identify the publication:** check event type, event ID, listener, and creation time; avoid inspecting sensitive payloads unnecessarily.
2. **Verify originating transaction:** did the order genuinely commit, and is its state still valid to process?
3. **Check consumer state:** has a notification job, email receipt, or side effect already been recorded?
4. **Classify root cause:** transient timeout, rate limit, contract/schema mismatch, missing permissions, bug, or stale data?
5. **Check idempotency:** upon resubmission, which key prevents duplicate side effects? Can we reconcile with the provider?
6. **Resolve root cause:** fix configuration/bug/data, throttle load, or wait for downstream recovery.
7. **Bounded resubmission:** use the official recovery mechanism for your running registry version; avoid uncoordinated concurrent replays.
8. **Verify outcome:** did the publication complete? Is business state accurate? Were other publications affected?
9. **Record operational lessons:** add tests, alerts, runbook updates, and retry caps.

**Never delete incomplete records merely to silence alerts.** Unreconciled deletion can silently drop a critical business step while erasing root-cause evidence.

## 16. Self-check questions

1. If an `@ApplicationModuleListener` throws an exception after an order committed, does `orders`' transaction automatically roll back? Why or why not?
2. Why can catching an exception and only logging cause the registry to falsely mark a publication completed?
3. Why does even a durable registry not guarantee an email is sent strictly once?
4. Distinguish in-execution retry from post-restart publication resubmission. Which mechanism recovers from a process crash?
5. When an HTTP timeout follows a payment request, why can immediate retry be dangerous?
6. How do `eventId` and `(orderId, notificationType)` differ when preventing duplicate emails?
7. Why might a test method annotated with `@Transactional` fail to trigger after-commit listeners?
8. When changing the `OrderPlaced` schema, how should unprocessed legacy publications be verified?

### Exercise 1 — Recovering a failed email

An order has committed; `NotificationListener` encounters HTTP 503. Propose a retry/backoff policy, attempt limits, alert metrics, and post-recovery verification steps. Clearly point out which boundary cannot be rolled back.

### Exercise 2 — Duplicate reservation after crash

`StockReservationListener` saved a reservation successfully, then the service crashed before marking the publication completed. After restart, the same `OrderPlaced(eventId=A, orderId=O)` is reprocessed. Design a table/unique constraint and a test proving stock is not reserved twice. Explain when uniqueness solely on `orderId` is too restrictive.

### Exercise 3 — Poison event after upgrade

An old publication stored `OrderPlaced` with `orderId` as a string, while the new release expects a different type. Listeners repeatedly fail deserialization and the backlog grows. Propose verification steps, a migration/upcaster, how to pause retries, and a procedure to process old publications after the fix.

## 17. Failure-handling design checklist

- [ ] Publisher emits events only for valid facts within appropriate transactions.
- [ ] Listeners needing after-commit timing use the proper transactional listener mechanism.
- [ ] Critical exceptions are not swallowed causing false completion recording.
- [ ] A durable registry is configured when business requirements cannot tolerate losing publications on crash.
- [ ] Publication schemas/serializers are tested, including legacy event payloads.
- [ ] Retry/resubmission mechanisms are configured and tested end to end.
- [ ] Retries have caps, backoff, and transient vs. permanent error classification.
- [ ] Every consumer has an idempotency strategy matching its business side effect.
- [ ] Reconciliation exists when external systems may have succeeded prior to a timeout.
- [ ] Backlog count, publication age, error rate metrics, and alerts are in place.
- [ ] Commit, rollback, listener-throw, replay, and duplicate tests all have explicit expectations.
- [ ] Unrecoverable publications have controlled manual/compensation paths.
- [ ] Logs and registry records are protected so sensitive payloads are never leaked.

## 18. Summary

**Failures when processing application events** do not mean the publisher's business operation failed. With after-commit listeners, an order may already be durably saved while email delivery, stock reservation, or another post-commit step remains unfinished. Therefore, the application must identify **which publication, which listener, and why** processing still needs attention.

Spring Modulith provides the foundation for managing event publications, yet end-to-end reliability requires **proper persistence, configured recovery, controlled retries, idempotency, reconciliation, and observability**. Combining those pillars with rollback, crash/replay, and contract tests keeps modules loosely coupled while preserving business boundaries and accurate post-commit state.
