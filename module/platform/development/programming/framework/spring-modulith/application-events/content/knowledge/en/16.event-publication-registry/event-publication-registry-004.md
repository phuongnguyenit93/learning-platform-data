# Failed Publications in the Spring Modulith Event Publication Registry

## 1. The Problem: Publisher Committed but Listener Has Not Completed

In a **Spring Modulith** application, application modules coordinate via application events to reduce direct coupling and protect business boundaries. For example, the `ordering` module records that an order has been paid and emits `OrderPaid`; the `notification` module receives the event to create a receipt request; the `loyalty` module awards membership points. These post-payment activities can run asynchronously and independently of the main transaction.

What happens if `ordering` commits successfully, yet `notification` throws an exception, the executor is overloaded, or the application process stops before the work finishes? If you merely assume calling `publishEvent(...)` means every listener has processed the event, the system can lose business tasks without anyone noticing.

Spring Modulith's **Event Publication Registry** helps track **event publications to transactional event listeners**. In a setup with an appropriate persistent store, the registry can record intended publications, mark those that complete processing, and allow detecting **incomplete** publications for operations or reprocessing.

In the **Publication Registry** chapter, a "failed publication" refers to a situation where a publication does not complete as expected. It is necessary to distinguish **listener failure**, **incomplete publication**, **failure when writing the publication**, and **business failure**: these are not always the same state or a class of error that can be retried unconditionally.

Within **SPRING_MODULITH_APPLICATION_EVENTS**, this topic connects publishers, post-commit listeners, the Event Publication Registry, retries, testing, and observability of reliable event delivery. The goal is not "never have errors," but **knowing what committed, which publications still have work remaining, and reprocessing without corrupting business data**.

## 2. How Is an Event Different from a Publication?

Suppose `ordering` publishes **one** `OrderPaid` event, observed by **two** listeners in two different modules:

```text
OrderPaid(eventId=E-100, orderId=O-99)
    |
    +-- notification.on(OrderPaid) --> publication P-1
    |
    +-- loyalty.on(OrderPaid)      --> publication P-2
```

- **Event:** a business fact, such as "order O-99 has been paid." `eventId` is assigned by the application to identify that occurrence.
- **Publication:** a unit of tracking event delivery/processing for **one target listener**. The same event can produce multiple publications.
- **Listener completion:** the infrastructure recognizes that the listener succeeded and records the corresponding publication as completed.
- **Incomplete publication:** the infrastructure has no completion evidence for the publication yet, though that **does not necessarily** prove the business task was never executed.

| Attribute | Business Event | Publication in Registry |
| --- | --- | --- |
| Identity | `eventId` defined by the application contract | Publication record identifier managed by infrastructure |
| Scope | One fact that occurred | That event for one specific listener |
| Count | One `OrderPaid` | Potentially multiple publications for multiple listeners |
| Creation time | Publisher establishes the event | Registry records event delivery under the appropriate transaction |
| Completion criteria | Business fact established/committed | Listener recorded as having succeeded |
| On retry | Same event keeps the **same `eventId`** | Unfinished publication is processed according to policy |

**Do not use the publication ID as a replacement for `eventId` in the business contract.** Registry schemas, statuses, and internal identifiers depend on the storage mechanism and Spring Modulith version. If a consumer needs event-based idempotency, design the key from the business payload rather than relying on an internal column not exposed as an API.

## 3. Conceptual Lifecycle of a Publication

When properly configured with transactional event listeners and an appropriate storage adapter, the high-level lifecycle is:

```mermaid
flowchart TD
    A["TX-A: publisher modifies data and publishes event"] --> B["Registry records publications"]
    B --> C{"TX-A outcome"}
    C -->|Rollback| D["Changes and publications in the same transaction are not committed"]
    C -->|Commit| E["Listeners are allowed to process after commit"]
    E --> F{"Listener recorded as completed?"}
    F -->|Yes| G["Publication completed"]
    F -->|Not yet| H["Publication incomplete"]
    H --> I["Investigate, decide on retry/resubmit"]
    I --> E
```

This is an **architectural model**, not a claim of fixed table names, status enums, or resubmission APIs across all Spring Modulith versions. Some implementations may further distinguish "failed," "in progress," attempt counts, or completion timestamps. **"Incomplete"** is a safe phrasing for a publication lacking a completion mark, not an exact conclusion about how far the business effect got.

### 3.1. Which Transaction Boundary Matters?

If the publisher writes the `PAID` status and emits `OrderPaid` inside **TX-A**, the system must ensure tracked publications align properly with the source transaction's commit. With a supported durable adapter and proper transaction configuration, the registry is designed to support this boundary.

If TX-A **rolls back**, `AFTER_COMMIT` listeners are not executed. That case differs from TX-A committing and then a listener receiving the event and failing. Never lump both together as "publication failed, just retry" without checking whether the underlying data actually committed.

## 4. Classifying Failures That Require Different Handling

| Situation | Publisher Data | Listener Status | Primary Handling Direction |
| --- | --- | --- | --- |
| **A. Publisher TX rolls back** | Not committed | Post-commit listener not executed | Fix source command/transaction; do **not** resubmit an event that never actually happened |
| **B. Listener throws exception** | Committed | Not recorded as completed | Classify error, retry safely, and observe publication |
| **C. Process stops before listener runs** | May have committed | Not yet executed | Verify publication persisted durably; recover via supported mechanism |
| **D. Process stops after listener finishes, before completion is saved** | Committed | **May already be done** while registry remains pending | Idempotency/reconciliation, then safe resubmit |
| **E. External system accepted request, response lost** | Committed | Unknown whether external effect succeeded | Query via idempotency key; do not blindly call again |
| **F. Payload cannot deserialize after upgrade** | Committed | Cannot reconstruct event to process | Handle schema compatibility/migration; do not hot-retry continuously |
| **G. Missing/misconfigured registry adapter** | System-dependent | No durable pending data as expected | Fix configuration and assess data gaps; do not promise automatic recovery |

**Groups B–F are not equivalent.** If the failure is a transient database disconnect, retrying may help. If the payload contains an event type the new application version cannot read, retrying forever on the old payload changes nothing. If an external service already sent an email, retrying without a deduplication key makes matters worse.

## 5. End-to-End Example: OrderPaid and Two Independent Listeners

The application has three application modules:

- `ordering` owns order payment state and emits `OrderPaid`.
- `notification` persists receipt requests and manages actual sending.
- `loyalty` writes the reward-points ledger for paid orders.

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderPaid.java                    # Public API of ordering
│   └── internal
│       ├── PaymentService.java
│       └── OrderRepository.java
├── notification
│   └── internal
│       ├── PaidReceiptListener.java
│       └── ReceiptRequests.java
└── loyalty
    └── internal
        ├── PaidOrderPointsListener.java
        └── RewardLedger.java
```

### 5.1. Event Contract with a Stable ID

```java
// com/example/shop/ordering/OrderPaid.java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID correlationId,
        Instant occurredAt) {

    public OrderPaid {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

An immutable record reduces coupling to publisher JPA entities and persistence contexts. `eventId` must be **kept identical when the same event is reprocessed**; `orderId` identifies the order, and `correlationId` links multiple workflow steps. Never generate a new `eventId` inside a listener each time an old event is redelivered.

### 5.2. Publisher Writes Changes and Emits Event in Transaction

```java
// com/example/shop/ordering/internal/PaymentService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderPaid;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    PaymentService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void recordPaid(UUID orderId, UUID correlationId) {
        PaymentResult result = orders.markPaidIfEligible(orderId);

        if (result == PaymentResult.ALREADY_PAID) {
            return; // Same business action already completed; emit no new event.
        }
        if (result != PaymentResult.CHANGED_TO_PAID) {
            throw new IllegalStateException("Cannot record paid order");
        }

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                orderId,
                orders.customerIdOf(orderId),
                correlationId,
                Instant.now()));
    }
}
```

`OrderRepository` and `PaymentResult` are **illustrative internal types that must be implemented**. The update method must be conditional and race-protected via transactions/data constraints. Confirming real payment must rely on valid evidence from the payment gateway, not just an HTTP request. The example focuses on the relationship between transactions, events, and publications.

### 5.3. Two Listeners with Independent Completion Outcomes

```java
// com/example/shop/notification/internal/PaidReceiptListener.java
package com.example.shop.notification.internal;

import com.example.shop.ordering.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaidReceiptListener {

    private final ReceiptRequests requests;

    PaidReceiptListener(ReceiptRequests requests) {
        this.requests = requests;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        requests.scheduleOnce(event.orderId(), event.eventId());
    }
}
```

```java
// com/example/shop/loyalty/internal/PaidOrderPointsListener.java
package com.example.shop.loyalty.internal;

import com.example.shop.ordering.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaidOrderPointsListener {

    private final RewardLedger ledger;

    PaidOrderPointsListener(RewardLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        ledger.awardForOrderOnce(
                event.orderId(), event.customerId(), event.eventId());
    }
}
```

`ReceiptRequests` and `RewardLedger` are internal components **to be implemented** with deduplication rules and an appropriate database. `@ApplicationModuleListener` is a shortcut for an asynchronous, post-commit transactional listener executing in its own transaction under Spring Modulith's design. Do not infer that data will be sent via a broker or that the registry already has a durable adapter simply because this annotation is present.

**Scenario:** `loyalty` awards points successfully, while `notification` throws an exception. The right outcome:

1. The order in `ordering` remains `PAID` because the originating transaction committed.
2. The publication for `loyalty` can be recorded as completed.
3. The publication for `notification` remains incomplete and requires investigation/recovery.
4. Do not replay the payment command or force points to be awarded again just to "retry the whole flow."

## 6. Listener Throws Exception: Do Not Turn Failure into False Success

A listener can hit an error in a repository, HTTP integration, or validation. When the error has not been resolved, **returning normally** lets the infrastructure consider the listener successful:

```java
// Anti-pattern: swallowing error and returning from the method.
@ApplicationModuleListener
public void on(OrderPaid event) {
    try {
        receiptRequests.scheduleOnce(event.orderId(), event.eventId());
    } catch (Exception ex) {
        log.warn("Cannot schedule receipt", ex);
        // Not rethrown: infrastructure may mark the publication completed!
    }
}
```

If the "schedule receipt" task is the listener's primary responsibility and there is no other durable error-recording mechanism, **let unhandled technical exceptions propagate** so the consumer transaction rolls back and the publication is not treated as completed.

```java
// Recommended approach: let unhandled errors propagate.
@ApplicationModuleListener
public void on(OrderPaid event) {
    receiptRequests.scheduleOnce(event.orderId(), event.eventId());
}
```

However, not every "no data created" case is an error to retry. If the receipt was already created in an earlier run, an idempotent operation returning normally is **a successful handling of a duplicate delivery**. If business rules disallow sending a receipt for an order category, explicitly model the domain outcome or rejection policy rather than turning it into a transient exception for infinite retries.

## 7. Crash Window: Effect Succeeds but Completion Fails

This is the most important scenario for understanding why the registry **is not enough for exactly-once**:

```mermaid
sequenceDiagram
    autonumber
    participant O as ordering
    participant R as Event Publication Registry
    participant N as notification
    participant D as Notification database
    O->>O: TX-A commits OrderPaid
    O->>R: Publication P-1 is tracked
    R-->>N: Deliver OrderPaid(eventId=E1)
    N->>D: TX-B inserts receipt_request
    D-->>N: TX-B commits
    Note over N,R: Process dies before completion is saved
    R-->>N: Resubmit P-1 during recovery
    N->>D: scheduleOnce(orderId, E1)
    D-->>N: No duplicate record created
    N-->>R: Listener completes
```

The crux: **an "incomplete" publication does not prove the side effect never happened**. When the process dies after TX-B commits but before the completion step is saved, a retry can repeat the side effect. Therefore:

- The listener must handle receiving the **same event ID** again.
- The business database must enforce a **unique constraint or conditional update** for non-duplicable effects.
- If calling an external system, use a **provider-side idempotency key** or a reconciliation workflow.
- Registry completion is only an infrastructure processing marker; it does not replace business invariants.

### 7.1. Two Complementary Layers of Idempotency

| Key | Identifies | Prevents |
| --- | --- | --- |
| `(consumerName, eventId)` | A consumer has processed one occurrence of an event | Same event redelivered |
| `(orderId, receiptType)` | Same business effect | Two events with **different IDs** requesting the same receipt |
| `(orderId, rewardType)` | One point award per policy | Two events or two threads causing duplicate point awards |

Using only `eventId` does not prevent two different events sharing the same `orderId` from causing the same effect. Conversely, a business key alone may not suffice to trace whether a specific event was processed by which consumer. The two layers answer different questions.

## 8. Implementing Local Idempotency with a Unique Constraint

PostgreSQL example for the `notification` module:

```sql
CREATE TABLE receipt_request (
    request_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    receipt_type VARCHAR(40) NOT NULL,
    source_event_id UUID NOT NULL,
    status VARCHAR(24) NOT NULL,
    UNIQUE (order_id, receipt_type)
);
```

The repository can use JDBC with an atomic insert:

```java
// com/example/shop/notification/internal/ReceiptRequests.java
package com.example.shop.notification.internal;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ReceiptRequests {

    private final JdbcTemplate jdbc;

    ReceiptRequests(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void scheduleOnce(UUID orderId, UUID eventId) {
        jdbc.update("""
            INSERT INTO receipt_request (
                request_id, order_id, receipt_type, source_event_id, status
            )
            VALUES (?, ?, 'PAID_RECEIPT', ?, 'PENDING')
            ON CONFLICT (order_id, receipt_type) DO NOTHING
            """, UUID.randomUUID(), orderId, eventId);
    }
}
```

`ON CONFLICT ... DO NOTHING` is PostgreSQL syntax; other databases require an equivalent construct. `UNIQUE (order_id, receipt_type)` prevents creating an extra receipt for the same business action even when two listeners run concurrently. This exemplifies a **"one paid receipt per order"** policy; if business rules allow multiple issuances or receipt types, adjust the key.

With `@ApplicationModuleListener`, the listener has its own transaction to write local data; if the write succeeds and the transaction commits, reprocessing can skip the mutation thanks to the unique constraint. **No real email is sent** in this step: a separate worker can poll `receipt_request` to perform external I/O, since an email cannot roll back with SQL.

### 8.1. Inbox by Event ID

If you need to know which specific events a consumer has processed, you can add:

```sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

When the consumer begins processing, it can attempt to record a marker under this key atomically. **The processed marker must be inside the same transaction as the business update.** If the transaction fails, both the marker and business data must roll back so subsequent retries do not skip an effect that never committed.

Never mark an event "processed" in an independent transaction before executing the core business logic. If the business logic fails, the registry may retry while the inbox falsely blocks it.

## 9. Failure Types: Retryable, Non-Retryable, and Requiring Intervention

**Not every incomplete publication should be automatically re-sent right away.** Classify failures by recoverability:

| Error Type | Example | Handling Direction |
| --- | --- | --- |
| Transient, retryable | Database timeout, HTTP 503, retryable deadlock | Retry with backoff, jitter, and limit |
| System overload | Full executor, downstream rate limiting | Slow down, wait for capacity, tune concurrency |
| Invalid but fixable data | Payload missing a field due to publisher bug | Fix source/migrate data, resubmit once validated |
| Incompatible schema/serializer | Event saved before deploy cannot deserialize | Handle backward compatibility and versioning |
| Business rejection outcome | Order ineligible for reward points | Record domain outcome; do not retry like a network error |
| External error with uncertain outcome | Provider timed out after accepting request | Reconcile via external idempotency key |
| Prolonged failure | Downstream down long-term or poison data | Alert, pause/manual intervention, root-cause analysis |

**Unlimited continuous retries** on a permanent failure can cause a request storm, exhaust connection pools, or bloat backlogs. For transient errors, an illustrative plan might use exponential backoff with jitter and an attempt limit, but exact values must be tuned to SLAs and downstream traits; there are no universal defaults across all systems.

In some systems, a mechanism is needed to quarantine "poison" publications so they do not affect valid ones. Concepts such as **dead-letter**, quarantine, last error, next retry time, or manual dashboard actions are **additional policies or infrastructure**; do not assume the Event Publication Registry provides all of these out of the box in every version.

## 10. Recovering Incomplete Publications

With a durable registry adapter and configured resubmission mechanism, recovery can flow like this:

```mermaid
flowchart TD
    A["Detect incomplete publication"] --> B["Inspect event, listener, age, and error"]
    B --> C{"Safe to retry?"}
    C -->|Transient error, idempotent| D["Reprocess per policy"]
    C -->|Bad schema or unclear external effect| E["Fix/migrate/reconcile first"]
    E --> F{"Confirmed safe to process?"}
    F -->|Yes| D
    F -->|No| G["Keep pending, alert, and investigate"]
    D --> H{"Listener completed?"}
    H -->|Yes| I["Publication recorded completed"]
    H -->|No| J["Record error, backoff/limit"]
    J --> B
```

### 10.1. An Applicable Operational Procedure

1. **Scope the incident:** event type, target listener, failure time window, incomplete publication count, records exceeding SLA.
2. **Reconcile source transaction:** did the publisher genuinely commit? Is source data valid? If the source rolled back, never turn the publication into a business fact.
3. **Analyze latest attempt:** stack trace, exception type, connectivity loss, or schema-changing deploy?
4. **Verify consumer effects:** was the invoice record, loyalty ledger, receipt outbox, or external transaction already created?
5. **Ensure idempotency:** are unique business keys, event IDs, external states, or provider keys sufficient to retry?
6. **Decide on resubmission:** act via the API/tool supported by your Spring Modulith version or your project's operational runbook, at a rate-limited pace.
7. **Observe after retry:** which publications completed, which still failed, were any duplicate records or abnormal external effects created?
8. **Postmortem record:** root cause, fix, regression tests, and alerts to add.

**Do not run ad-hoc SQL queries to bulk-delete or force-complete rows in internal registry tables.** Doing so can make unfinished tasks vanish from the recovery stream. If manual intervention is unavoidable, understand the exact adapter, schema, and operational policy of the running version.

### 10.2. Does the Registry Automatically Retry After Restart?

Do not say "always." Recoverability requires **two independent layers**:

- **Durable publication storage:** does the adapter actually persist tracked publications and preserve them across process crashes?
- **Reprocessing orchestration:** has the system enabled/used a startup resubmission mechanism, scheduled job, or supported manual operation?

Having incomplete publications in the database **does not mean** a job is automatically retrying them on schedule. API names, configuration properties, state storage, and behavior change across versions; always check documentation matching your project's actual dependency version before writing production code.

## 11. Weaknesses When Enabling Only the Registry Without Effect Design

The registry tracks **publications**; it does not know every invariant of each receiving module.

### 11.1. Two Consumers Processing Independently

If `notification` fails while `loyalty` succeeds, you should not replay the entire payment command to trigger both. Find **the unfinished listener's publication** and handle it individually per policy, while each consumer still guards against duplicates in case infrastructure redelivers multiple times.

### 11.2. Calling External Systems Does Not Automatically Roll Back

This snippet carries risk:

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    emailGateway.sendReceipt(event.orderId());  // External I/O
    localDatabase.markReceiptSent(event.orderId());
}
```

If the email was sent yet `markReceiptSent(...)` fails, the local transaction rolls back while the email cannot be recalled. Resubmission may send the email a second time. One way to reduce risk is for the listener to **persist a durable request** and let a separate worker send with an idempotency key / provider semantics or reconciliation.

Even an outbox does not conjure an exactly-once miracle for email: if the provider supports neither idempotency nor status queries, the application still needs a business policy for cases where it is unknown whether the email was received.

### 11.3. Latency and Ordering

A late resubmitted publication can arrive after newer events. Consumers maintaining latest-state projections should use `aggregateVersion` or ordering rules and never overwrite newer state with older data. Audit consumers may instead need to store late events after deduplication rather than dropping them.

## 12. Distinguishing Failures in Publisher, Listener, and Registry Infrastructure

A combined diagram helps avoid misdiagnosis:

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher ordering
    participant DB as Business DB
    participant R as Registry
    participant N as Listener notification
    P->>DB: TX-A updates status PAID
    P->>P: publish(OrderPaid)
    P->>R: Track intended publications
    alt TX-A rolls back
        P->>DB: Rollback
        Note over N: AFTER_COMMIT does not execute
    else TX-A commits
        P->>DB: Commit
        R-->>N: Deliver event after commit
        alt Listener succeeds
            N-->>R: Complete publication
        else Listener fails or process stops
            Note over R: Publication remains incomplete
        end
    end
```

The diagram does not aim to depict internal SQL statement ordering for every adapter. Its purpose is to separate the publisher's commit boundary from the consumer's separate transaction and completion-recording infrastructure. Actual execution may involve async listeners, executors, and a specific JDBC/JPA adapter.

**Three essential investigation questions:** did the publisher's data commit? what effects might the consumer already have created? is the registry holding an incomplete publication and is there a suitable retry mechanism?

## 13. Controlled Testing of Failed Publications

Unit testing a single handler alone does not prove the registry will recover correctly. You must test **transactions**, a **real storage adapter** (or equivalent environment), **listener failures**, and **resubmission**.

| Scenario | Expectation |
| --- | --- |
| Publisher commits, listener succeeds | Publication is recorded as completed |
| Publisher rolls back | `AFTER_COMMIT` listener does not run; uncommitted event is not processed |
| Listener throws exception | Corresponding publication remains incomplete |
| Two listeners, one succeeds and one fails | Completion status is tracked **independently per listener** |
| Retry same `eventId` | Consumer applies the business effect only once |
| Two events with different IDs, same `orderId` | Unique business key still prevents duplicate effects |
| Failure after consumer commits, before completion | Resubmit creates no duplicate records |
| Process restarts while pending | Publication persists when using a durable adapter |
| Old-version event payload | Deserializes cleanly or follows a clear migration path |
| Downstream returns permanent business error | No infinite retries; appropriate status/alert raised |

### 13.1. Testing with Spring Modulith

Spring Modulith provides `@ApplicationModuleTest` to bootstrap module scope, along with event-testing/`Scenario` utilities depending on version. Example test skeleton:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class NotificationModuleTests {

    @Test
    void retriesOrderPaidWithoutDuplicateReceipt() {
        // Arrange: OrderPaid event and configured listener exist.
        // First attempt: simulate failure before or after a defined milestone.
        // Assert: corresponding publication is incomplete when listener fails.
        // Replay: trigger via the resubmission API supported by your version.
        // Assert: exactly one receipt_request per (orderId, receiptType).
    }
}
```

This is a **skeleton**, not a runnable test: it still needs fixtures, a database, real beans, a way to create the source transaction, assertions, and the version-appropriate registry API. Do not invent recovery method names in documentation without confirming the dependency version.

### 13.2. Testing Commit and Rollback Boundaries

A post-commit listener will **not** run if the publisher transaction rolls back. In Spring Test, `@Transactional` on a test method typically causes the test transaction to roll back at the end; that can prevent `AFTER_COMMIT` listeners from ever being called. Never alter a production listener to "fix" a non-committing test.

You can let the application service open and commit its own transaction outside any wrapping test transaction, or manage the test transaction with the proper utilities. When testing async execution, wait on a condition with an **explicit timeout** instead of a fixed `Thread.sleep(...)`.

### 13.3. Injecting Failures at the Right Points

To demonstrate failure windows, pick these milestones:

1. Throw an exception **before** the consumer modifies the database: retry must do the work from scratch.
2. Throw an exception **inside the same transaction** before commit: local changes roll back with the exception, and retry is not falsely blocked by an inbox marker.
3. Simulate **consumer committed yet completion not recorded** via suitable tests/infrastructure: retry must pass through idempotency and create no duplicate data.
4. Simulate an error from an external provider that may have executed the action without returning a response: test reconciliation or idempotency keys.

Do not assume throwing an exception on the last line of a listener reproduces "consumer committed but completion not saved": with `@ApplicationModuleListener`, an exception can make the listener's entire transaction **roll back**. To test that crash window, identify the real commit boundary or inject faults at the completion/infrastructure layer.

## 14. Observability, Alerting, and SLAs

Because modules can process event consequences at different times, an HTTP success response only proves **the publisher step** finished, not that every listener finished.

At minimum, monitor:

| Metric / Field | Question to Answer |
| --- | --- |
| Incomplete publications per listener | Which consumer is backlogged or failing? |
| Age of oldest incomplete publication | Is post-event processing breaching SLA? |
| Latest attempt and exception type | Are retries progressing or hitting a permanent error? |
| Completion rate per listener | Which listener tends to fail? |
| Time from commit to completion | Real latency of post-commit communication |
| Idempotency skip count | Which events are redelivered, and is consumer dedup working? |
| Source business state vs consumer outcome | Are there `PAID` orders without receipts? |
| Executor queue/concurrency and DB connections | Is resource contention causing pending publications? |

Example consumer log (containing no personal info):

```json
{
  "module": "notification",
  "listener": "PaidReceiptListener",
  "eventType": "OrderPaid",
  "eventId": "5b06d1a9-9d09-4d6a-a7cc-6275e6299235",
  "orderId": "f66113b4-eb82-4cd3-a500-52c035c721a8",
  "correlationId": "ca636755-7bb4-40c9-b2db-79fc9599225c",
  "outcome": "RETRYABLE_ERROR",
  "errorType": "DatabaseTimeout"
}
```

These fields are **recommended application instrumentation**, not a claim that every Spring Modulith adapter stores `errorType`, retry count, or correlation ID by default. You can combine Spring Boot Actuator, Micrometer/Tracing, dashboards, and alerts when configured.

### 14.1. Alerting on Both Publications and Business State

A publication can already be completed because the listener only wrote a `PENDING` job to an outbox, while the actual email has not been sent yet. Conversely, a pending publication might correspond to an effect that already completed before a crash. Therefore, observe **both the registry and business data**:

- The registry tells whether **infrastructure confirmed listener completion**.
- The business database tells **what outcome the listener-owned behavior achieved**.
- External systems, if any, provide proof/reconciliation for effects that cannot roll back with local transactions.

This forms the basis for accurate SLA alerting instead of merely counting pending rows.

## 15. Common Mistakes When Handling Failed Publications

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Treating pending as "listener definitely hasn't run" | Retry can duplicate already-committed effects | Check business state, design idempotency |
| Assuming registry guarantees exactly-once | Redelivery can apply twice | Dedup by event ID and business key |
| Retrying the publisher command when one listener fails | Emits extra events or triggers other consumers | Handle only the failed listener's publication |
| Swallowing exception and returning normally | Publication may be marked completed | Let unrecoverable errors propagate, or persist work durably elsewhere |
| Deleting pending publications to "clean the table" | Loses track of unfinished work | Use controlled investigation/resubmit procedures |
| Using only unique `eventId` | Two events with different IDs cause same effect | Add unique business key |
| No shared transaction between inbox and data | Marked processed while data rolled back | Same transaction for local operations |
| Infinite retries on schema-breaking payloads | Builds backlog and spams logs | Fix version/serializer or migrate |
| Treating HTTP 503 and "insufficient points" identically | Retries fixed business outcome | Separate technical vs business errors |
| Calling email/HTTP and assuming SQL rollback undoes it | External effect may already have occurred | Outbox, provider idempotency, reconciliation |
| Expecting crash recovery without a durable registry adapter | No publications may remain to recover | Verify storage and config, test restarts |
| Assuming auto-retry without configuring resubmission | Pending backlog grows indefinitely | Explicitly configure schedule/resubmission tooling |
| Using registry API from a different version | Wrong behavior or won't compile | Verify actual API for project dependencies |

## 16. Hands-On Exercise

**Context:** `ordering` emits `OrderPaid` after commit. Two listeners `notification` and `loyalty` operate in Spring Modulith. `notification` writes `receipt_request`; `loyalty` writes the reward-points ledger. The registry is configured with a durable storage adapter appropriate for the project.

**Requirements:**

1. Create a public record `OrderPaid(eventId, orderId, customerId, correlationId, occurredAt)`; explain why replaying the same event must keep its event ID.
2. Write a `@Transactional` publisher that emits `OrderPaid` only after an actual payment state transition, without emitting a new event when a retried command already succeeded.
3. Write two `@ApplicationModuleListener` components in the two receiving modules, accessing only their own module's data.
4. Add unique constraints `(orderId, receiptType)` and `(orderId, rewardType)` to protect business effects.
5. Induce a transient error in `notification` while letting `loyalty` succeed; observe which publication completes and which remains incomplete.
6. Reprocess `notification`'s publication using the API/configuration for your **exact** Spring Modulith version; demonstrate you do not have to rerun the payment command.
7. Simulate two deliveries of the same event ID; verify only one receipt is created. Next test two events with different IDs but the same order ID.
8. Simulate crashes/disconnects before and after the consumer transaction; distinguish rolled-back operations from committed ones.
9. Simulate failure to deserialize a payload from an older version; propose a migration rather than infinite retries.
10. Write an operational checklist: pending count, SLA, last error, alerts, retry/manual-intervention decisions, and business reconciliation.
11. Run boundary verification `ApplicationModules.of(ShopApplication.class).verify()` to ensure consumers use the public event contract and never import `ordering.internal`.

**Self-Check Questions:** If `notification`'s publication is still incomplete while the receipt table already has a row, is it certain the listener never ran? If only `loyalty` failed, why must you not re-emit `OrderPaid` as a new business event? If after deploying a new version old events cannot be deserialized, does retrying 1,000 times immediately solve the problem? When should an exception be treated as a technical error to retry, and when as a business outcome that needs to be modeled?

**Completion Criteria:** Learners can distinguish events from publications, publisher rollbacks from post-commit listener failures, and incomplete status from unexecuted business effects; they practice error testing, configured resubmission, idempotent transactions, and unique keys; and they can design per-listener publication observability along with a safe recovery workflow.

## 17. Remember

**A failed publication** does not have a single cause: the publisher transaction may roll back, a listener may throw an error, the process may stop before or after a side effect, or old payloads may no longer deserialize. Spring Modulith's Event Publication Registry helps track **publications to each transactional listener** and identify unfinished work when configured with appropriate storage. However, **incomplete does not mean never executed**, and the registry does not guarantee exactly-once by itself. A reliable design requires proper transaction boundaries, stable event IDs, idempotency by event and business key, controlled retries, error classification, reconciliation capabilities, failure-window testing, and observability of both publication status and business outcomes.
