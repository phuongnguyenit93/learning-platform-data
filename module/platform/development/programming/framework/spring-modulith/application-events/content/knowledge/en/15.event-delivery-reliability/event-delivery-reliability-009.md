# Event Processing Evidence in Spring Modulith

## 1. The Problem: “Event Published” Does Not Equal “Processing Completed”

In Spring Modulith, the **Orders** module can emit `OrderConfirmed`, while **Notifications**, **Inventory**, and **Reporting** react without Orders calling each service directly. This reduces inter-module coupling and protects business boundaries. However, it raises a crucial operational question:

> When the system reports “event processed”, **what evidence** proves it, for **which consumer**, and which **step** actually completed?

Suppose Orders committed, yet Notifications timed out. Publisher logs still contain “Published OrderConfirmed”, while the customer never received an email. Treating that log as proof of email delivery conflates distinct business milestones.

In the **Event Delivery Reliability** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`, **processing evidence** is verifiable information tied to an event identity and consumer identity used to determine **which processing state has truly been reached**. Evidence may be a publication record, a receipt saved inside the consumer’s transaction, a committed notification job, or an external system acknowledgement. Each form of evidence proves only its own scope.

This lesson focuses on designing, persisting, querying, retrying, and testing processing evidence. Publisher/listener patterns, after-commit transactions, the Event Publication Registry, retries, and idempotency are brought together into one end-to-end evidence chain.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish an event being created, published, recorded, processed by a listener, and causing a side effect.
- Describe the scope of evidence provided by Spring Modulith’s Event Publication Registry.
- Design a durable **processing receipt** bound to `eventId` and `consumerId`.
- Persist the receipt and consumer state changes **in the same transaction** to avoid false evidence.
- Handle redeliveries, crashes, transaction rollbacks, duplicate processing, and unknown states.
- Distinguish evidence of email scheduling, provider acceptance, and actual email delivery.
- Build reconciliation queries, metrics, and tests verifying the entire processing chain.

## 2. Four Different Questions About One Event

For example, an `OrderConfirmed` event passes through several checkpoints:

~~~mermaid
flowchart LR
    A["Orders confirms order"] --> B["Orders transaction commits"]
    B --> C["Publication tracked"]
    C --> D["Notifications listener starts"]
    D --> E["Notification job commits"]
    E --> F["Email provider accepts"]
    F --> G["Provider reports delivered"]
~~~

Each checkpoint answers a different question:

| Verification point | What we can conclude | What we cannot yet conclude |
| --- | --- | --- |
| `publishEvent(...)` called | Publisher requested event dispatch in the Spring context | Transaction committed or listener finished |
| Orders state committed | Order is durably confirmed per Orders | Notifications received it or sent the email |
| Publication persisted by registry | A delivery record exists for a specific listener when a suitable backend is configured | Listener executed the side effect |
| Listener started | A processing attempt occurred | That attempt committed successfully |
| Receipt and notification job committed in Notifications | Consumer recorded and scheduled work inside its transaction | Email actually left the system |
| Email provider returns success ACK | Provider accepted the request per provider contract | Recipient received the email in their inbox |
| Provider confirms delivered | Provider reported delivered per its own definition | Recipient read the email or external business completed |

Therefore, **“event processed”** should be stated more concretely, such as:

- “Publication for `Notifications` is marked completed.”
- “`Notifications` committed a notification job with `sourceEventId=E1`.”
- “Provider accepted email job `J1`.”
- “Provider emitted delivery callback `delivered` for message `M1`.”

Never replace these statements with a single `processed=true` flag spanning every layer.

## 3. Distinguishing Business Evidence, Delivery Evidence, and Observability

Processing evidence comes from multiple sources with varying reliability.

| Category | Example | What is it used for? |
| --- | --- | --- |
| **Business state evidence** | Committed `orders.status=CONFIRMED` | Verify the source truth |
| **Publication evidence** | Publication record in registry | Know which listeners have pending work |
| **Processing attempt evidence** | Log with `attemptId` and start timestamp | Investigate start time, thread, exception |
| **Consumer transaction evidence** | Committed receipt + notification job | Prove internal consumer state change persisted |
| **External acknowledgement** | Provider message ID and ACK | Verify external party received the call per contract |
| **Business outcome evidence** | Shipping system confirms delivery | Verify final milestone per business rules |

**Logs, traces, and metrics are great for investigation, yet are not durable proof by default.** Logs can be lost on crashes, emitted pre-commit, sampled out, or fail to reflect final side effects. Conversely, a DB receipt does not prove a provider processed the request if it only persisted intent to call the provider.

A sound system uses **logs/traces for observability** and **durable state/receipts to prove business milestones**.

## 4. Identifiers Needed to Bind Evidence to the Right Target

One event can have many consumers; each consumer can also receive the same event repeatedly via retries. Therefore, keep identifiers separate.

| Field | Meaning | Recommended rule |
| --- | --- | --- |
| `eventId` | One occurrence of a domain event | Immutable across redeliveries of the same event |
| `eventType` | Event type, e.g., `OrderConfirmed` | Semantically stable |
| `aggregateId` | Aggregate emitting the event, e.g., `orderId` | Use for correlation/ordering where suitable |
| `aggregateVersion` | Aggregate version at emit time | Useful when detecting late events |
| `consumerId` | Logical listener/handler identifier | Never use thread names or pod names as identity |
| `publicationId` | Identifier of one publication record, if present | Can differ from `eventId` and across consumers |
| `attemptId` | Single processing attempt | Each retry may generate a new attemptId |
| `correlationId` | Links multiple activities in one workflow | Useful in tracing/logs |
| `externalMessageId` | ID returned by provider/broker | Exists only after external creation/confirmation |

Example:

~~~text
eventId       = E-101
aggregateId   = Order-42
eventType     = OrderConfirmed

consumerId    = notifications.order-confirmed
publicationId = P-901
attemptId     = A-1  -> timeout

consumerId    = notifications.order-confirmed
publicationId = P-901
attemptId     = A-2  -> completed

consumerId    = reporting.order-confirmed
publicationId = P-902
attemptId     = A-3  -> completed
~~~

One event has **two consumers** and two separate publications. Never cite “event E-101 completed” as proof that **all** subscribers succeeded without checking each consumer.

### Never Change `eventId` on Redelivery

When an incomplete publication is replayed, it still represents **the same business event**. Changing `eventId` on every retry destroys stable deduplication.

Conversely, two distinct business confirmations (if the domain allows them) must not share an event ID. Technical processing’s `attemptId` must stay distinct from the business event’s `eventId`.

## 5. Evidence Scope of the Event Publication Registry

Spring Modulith provides the **Event Publication Registry** to track publications to **transactional event listeners** when a suitable storage backend is configured. Its goal is persisting publications needing delivery and identifying incomplete ones.

Conceptually:

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Orders
    participant DB as Database
    participant R as Publication Registry
    participant N as Notifications Listener
    O->>DB: Begin TX T1, update Order
    O->>R: Record publication to process
    O->>DB: COMMIT T1
    R-->>N: Dispatch after commit
    N->>N: Perform work in T2
    alt Listener succeeds per registry semantics
        N-->>R: Mark publication completed
    else Listener fails or crashes
        Note over R: Publication incomplete
        R-->>N: Resubmit/retry if configured
    end
~~~

A publication record shows that a target listener was registered to handle an event, along with its completion state per registry mechanics.

**Crucial limitations:**

1. The registry is not an infinite historical event-sourcing log of all domain events.
2. A completed publication indicates **completion per listener/registry criteria**, not automatic proof that all external side effects occurred.
3. When a listener **writes a `PENDING` job and returns normally**, the registry marks the publication completed while the email worker still has not sent the email.
4. When a listener **catches and swallows an exception**, the registry observes the call as successful even though business work failed. Never swallow unhandled exceptions.
5. If the process crashes after the consumer commits but before the registry records completion, the same publication can be redelivered.
6. The registry does not provide exactly-once semantics for consumer databases, brokers, emails, or HTTP APIs.
7. Automatic resubmission, selection of pending/failed publications, retry schedules, and storage backends vary by **Spring Modulith version and application configuration**.

**Good evidence:** use the registry for **publication delivery**, and consumer receipts/state for **business processing**.

## 6. Illustrative Event Contract: `OrderConfirmed`

The `Orders` module defines a public event:

~~~java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

Each of the three fields has a distinct role:

- `eventId`: unique identifier of the confirmation occurrence, unchanged across replays of the same event.
- `orderId`: links to the Order aggregate.
- `occurredAt`: timestamp when the publisher recorded the occurrence, not listener completion time.

Never embed JPA entities, transaction objects, or service beans inside events. Payloads should hold necessary immutable data; if a consumer needs amount/status snapshots at event time, define explicit fields rather than reading current mutable values during late retries.

Publisher:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        if (order.isConfirmed()) {
            return;
        }

        order.confirm();
        orders.save(order);

        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(), orderId, Instant.now(clock)
        ));
    }
}
~~~

This example assumes `Order`, `OrderRepository`, and a `Clock` bean exist, and omits full concurrency handling. When two requests confirm the same order concurrently, use optimistic locking/constraints or domain mechanisms so two erroneous business events are never emitted.

**Important:** `publishEvent(...)` is called inside T1. It does not prove T1 committed; after-commit listeners react only if T1 commits successfully. Source evidence should rely on committed state and durable publication storage, not merely a log line at publish time.

## 7. Define “Consumer Processed” Before Storing a Receipt

Each consumer must define its own **completion point**. For example, `Notifications` has two steps:

1. Upon receiving `OrderConfirmed`: **persist a durable notification job**.
2. Later, a worker sends the email via a provider and updates job status.

The two milestones carry different meanings:

| Evidence | Meaning |
| --- | --- |
| `NOTIFICATION_SCHEDULED` | Consumer durably persisted the email sending job |
| `PROVIDER_ACCEPTED` | Email provider acknowledged accepting the request |
| `DELIVERY_REPORTED` | Provider emitted delivery callback/status per contract |
| `CUSTOMER_READ` | Valid only if the system genuinely has reliable signals; never infer from the states above |

Name receipts after the work the listener actually performs—e.g., `ORDER_CONFIRMATION_JOB_SCHEDULED`—instead of `EMAIL_SENT` when only scheduling a job.

For `Reporting`, completion may mean “projection updated and committed”. For `Inventory`, it may mean “reservation recorded”. **There is no universal processing-completed definition** suitable for every module.

### Evidence Is a Conditional Assertion

A receipt is trustworthy only when it:

- Is written after or within the same transaction as the state it attests to.
- Carries event/consumer identifiers for traceability.
- Enforces uniqueness against duplicate writes.
- Is never marked successful before the attested work is actually durable.
- Has operational mechanisms to detect and recover faults/drift.

## 8. Data Storage Pattern: Receipts and Processing Attempts

PostgreSQL example for a `Notifications` consumer:

~~~sql
CREATE TABLE event_processing_receipt (
    event_id          UUID NOT NULL,
    consumer_id       VARCHAR(160) NOT NULL,
    event_type        VARCHAR(160) NOT NULL,
    aggregate_id      UUID NOT NULL,
    result_code       VARCHAR(80) NOT NULL,
    applied_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (event_id, consumer_id)
);

CREATE TABLE event_processing_attempt (
    attempt_id        UUID PRIMARY KEY,
    event_id          UUID NOT NULL,
    consumer_id       VARCHAR(160) NOT NULL,
    started_at        TIMESTAMPTZ NOT NULL,
    finished_at       TIMESTAMPTZ,
    outcome           VARCHAR(32) NOT NULL,
    error_category    VARCHAR(80)
);

CREATE TABLE notification_job (
    job_id            UUID PRIMARY KEY,
    source_event_id   UUID NOT NULL UNIQUE,
    order_id          UUID NOT NULL,
    status            VARCHAR(32) NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL
);
~~~

This is an **illustrative proposed schema**, not Spring Modulith’s default table/column names. `event_processing_receipt` is consumer-owned data; the publication registry uses its own backend/version-specific storage model.

Two forms of evidence:

- **Official receipt:** unique per `(event_id, consumer_id)`, describing a durable business milestone. Duplicates do not create another equivalent receipt.
- **Attempt history:** may have multiple rows for the same event/consumer across errors, retries, and restarts. Attempt logs support diagnostics; a `STARTED` attempt is **not** proof of completion.

### Why Not Use a Single `processed` Flag?

Because it fails to capture **who processed**, **what** was processed, whether it **committed**, and whether external work is still ongoing. A semantic `result_code` such as `JOB_SCHEDULED` or `PROJECTION_APPLIED` is far easier to verify.

If a consumer needs multi-stage tracking, record receipts for **distinct business steps** with separate keys or use a job state machine. Never cram every milestone into one boolean.

## 9. Writing the Receipt and Business Change in the Same Transaction

This is a core rule.

A common mistake:

~~~text
INSERT processed(eventId) -> COMMIT
Create notification job -> fails
Retry event -> sees processed(eventId) -> skips
Result: receipt exists with no job
~~~

To avoid this, write the receipt and job inside **the same transaction T2** in `Notifications`:

~~~mermaid
flowchart LR
    A["Listener receives OrderConfirmed"] --> B["BEGIN T2"]
    B --> C["Write receipt/idempotency key"]
    C --> D["Create notification job"]
    D --> E{"T2 commits?"}
    E -->|"Yes"| F["Receipt + job both durable"]
    E -->|"No"| G["Both receipt and job roll back"]
~~~

With PostgreSQL, you can use an insert with a unique constraint as an idempotency barrier. Illustrative method using `JdbcTemplate`:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationSchedulingService {

    private static final String CONSUMER =
            "notifications.order-confirmed";

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public NotificationSchedulingService(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public void scheduleIfAbsent(OrderConfirmed event) {
        Instant now = clock.instant();

        int inserted = jdbc.update("""
                INSERT INTO event_processing_receipt
                    (event_id, consumer_id, event_type, aggregate_id,
                     result_code, applied_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (event_id, consumer_id) DO NOTHING
                """,
                event.eventId(),
                CONSUMER,
                "OrderConfirmed",
                event.orderId(),
                "JOB_SCHEDULED",
                Timestamp.from(now));

        if (inserted == 0) {
            // A receipt already committed for this event/consumer.
            // In production, cross-check event_type/aggregate_id/result.
            return;
        }

        jdbc.update("""
                INSERT INTO notification_job
                    (job_id, source_event_id, order_id, status, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                UUID.randomUUID(),
                event.eventId(),
                event.orderId(),
                "PENDING",
                Timestamp.from(now));
    }
}
~~~

**Crucial prerequisites of this example:** both SQL statements run in the same DB transaction T2; `JdbcTemplate` participates in the proper Spring transaction; schema and column types exist. `ON CONFLICT` syntax is PostgreSQL-specific and does not work verbatim on all databases.

If job creation fails, T2 rolls back **the receipt as well**. On retry, the consumer can try again instead of being skipped by a phantom receipt.

When a receipt already exists and `inserted==0`, production code should verify `eventType`, `aggregateId`, and `resultCode` match. Same `eventId` with differing payloads is a **contract conflict**, not a benign duplicate to ignore silently. Also reconcile receipts/jobs if manual edits or buggy migrations occurred.

### Why Not Just Use `existsByEventId` Before Writing?

Two concurrent workers can both read “does not exist” and both create jobs. A **unique constraint** is the ultimate barrier. On PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` handles duplicates inside the same transaction without catching a unique violation inside a rollback-marked transaction.

## 10. Combining Spring Modulith Listeners with Dedicated Transactions

A `Notifications` listener:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmedListener {

    private final NotificationSchedulingService service;

    public OrderConfirmedListener(NotificationSchedulingService service) {
        this.service = service;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        service.scheduleIfAbsent(event);
    }
}
~~~

`@ApplicationModuleListener` combines **after-commit**, `@Async`, and a new processing transaction via `REQUIRES_NEW`. Consequently:

- `Orders`’s T1 commits before the listener processes.
- `Notifications`’s T2 owns the receipt and job.
- `@Transactional` on `NotificationSchedulingService` with default `REQUIRED` propagation joins T2 when active per config.
- If T2 rolls back, the exception must surface properly so the publication is not marked completed.
- If T2 commits and the listener finishes, the registry can mark the publication completed per its semantics.

`service.scheduleIfAbsent` returning **does not prove the email was sent**. It only proves scheduling completed transactionally as defined by the listener.

### Error-Swallowing Trap

~~~java
@ApplicationModuleListener
public void on(OrderConfirmed event) {
    try {
        service.scheduleIfAbsent(event);
    } catch (Exception ex) {
        log.warn("Scheduling failed", ex);
        // Wrong if method exits normally and infrastructure treats it as processed.
    }
}
~~~

When an error occurs yet the method returns normally, infrastructure treats the callback as successful and marks completion, leaving no receipt or job. Distinguish:

- Genuine retryable errors: let infrastructure observe the failure or persist failure status per design.
- Duplicate deliveries already holding a valid receipt/job: confirm idempotency and exit normally.
- Contract errors or invalid data: classify, alert, and handle poison publications; never retry blindly forever.

## 11. Analyzing Crashes at Different Points

Suppose `Orders` committed the event and the registry saved the corresponding publication.

| Crash timing | Notifications receipt | Notification job | Publication registry | Recovery behavior |
| --- | --- | --- | --- | --- |
| Before `Orders` commits | None | None | Publication in T1 not committed if atomic | Do not treat Order as confirmed |
| After `Orders` commits, before listener runs | None | None | May remain pending | Resubmitted when recovery is enabled |
| T2 writing, not yet committed | Rolls back with T2 | Rolls back with T2 | Incomplete | Retry recreates both receipt and job |
| T2 committed, before registry marks completed | Present | Present | May remain pending | Retry sees receipt, confirms duplicate, creates no second job |
| Registry completed, email worker not yet run | Present | `PENDING` | Completed | Email worker picks up from DB job |
| Provider accepted email, app loses ACK | Present | May remain `SENDING` | Publication may be completed | Requires provider idempotency, status query, or reconciliation |

How publications/completions are stored depends on the backend and Spring Modulith version; this table describes boundaries and desired behavior, **not a promise that auto-retry is enabled in every configuration**.

### Two Transactions Are Not Atomic With Each Other

`Orders`’s T1 and `Notifications`’s T2 are separate transactions. A T2 rollback cannot undo a committed T1. When a consumer fails, cross-module state can be temporarily inconsistent; you need **observable, recoverable eventual consistency**.

## 12. Registry Completion Evidence Differs from Consumer Receipts

Consider two states:

~~~text
Registry:
  OrderConfirmed(E1) -> notifications.order-confirmed = COMPLETED

Notifications DB:
  event_processing_receipt(E1, notifications.order-confirmed) = JOB_SCHEDULED
  notification_job(source_event_id=E1) = PENDING
~~~

All three facts can be true simultaneously. Yet the customer **has not necessarily received the email**.

If a dashboard checks only `Registry = COMPLETED` and displays “Email sent”, the dashboard is reporting a falsehood.

Conversely, this can happen:

~~~text
Registry:
  OrderConfirmed(E1) -> notifications.order-confirmed = INCOMPLETE

Notifications DB:
  receipt(E1) = JOB_SCHEDULED
  notification_job(E1) = PENDING
~~~

This occurs if T2 committed and the process died before the publication was marked completed. **The two evidence sources are not contradicting each other**: they speak about two different checkpoints. A retry can use the receipt to recognize work already done and let the registry transition the publication to completed.

### Reconciliation Rules

Never delete a receipt just because the registry still shows pending. Never force-mark the registry completed solely from reading a log line. Follow a reconciliation procedure:

1. Identify event ID and consumer ID.
2. Inspect the publication record and status.
3. Inspect the DB receipt, business rows, and commit timestamp.
4. If the receipt/side effect already persisted, let reprocessing finish idempotently.
5. If no receipt exists, diagnose the error and retry with bounds.
6. If data conflicts, isolate and investigate rather than treating as a normal duplicate.

## 13. Handling Events with Multiple Consumers

One event can fan out to three modules:

~~~mermaid
flowchart TD
    E["OrderConfirmed E1"] --> N["Notifications"]
    E --> R["Reporting"]
    E --> F["Fulfillment"]
    N --> N1["Receipt: JOB_SCHEDULED"]
    R --> R1["Receipt: PROJECTION_APPLIED"]
    F --> F1["Pending: Inventory service unavailable"]
~~~

If `Notifications` and `Reporting` finish while `Fulfillment` fails, never declare broadly “the event completed”.

A reconciliation view:

| Event | Consumer | Publication | Business receipt | Conclusion |
| --- | --- | --- | --- | --- |
| E1 | Notifications | COMPLETED | JOB_SCHEDULED | Notification scheduled |
| E1 | Reporting | COMPLETED | PROJECTION_APPLIED | Projection updated |
| E1 | Fulfillment | INCOMPLETE | None | Needs processing recovery |
| E1 | Email worker | Not the same listener publication | Provider ACK missing | No proof provider accepted |

A system can define a separate **overall workflow status**: complete only when all required consumers satisfy conditions; however, that is a business aggregation, not a single built-in state generated by Spring’s event infrastructure.

### Stable Listener Identifiers

When renaming listener methods, classes, packages, or logic, verify how the current registry identifies publication targets. Never rename arbitrarily while incomplete publications exist. For custom receipts, `consumerId` should be a stable logical name such as `notifications.order-confirmed`, independent of pod counts or executor thread names.

## 14. Evidence for Side Effects Outside the Database

After the notification job commits, a worker sends the email:

~~~text
notification_job: PENDING
         |
         v
Worker sends email with idempotency key
         |
         +--> Provider ACK -> ACCEPTED + providerMessageId
         |
         +--> Timeout / unclear outcome -> UNKNOWN
                                        -> reconcile / retry per policy
~~~

### Distinguishing Four States

| State | Minimum evidence |
| --- | --- |
| `PENDING` | Job persisted in DB, no external call recorded yet |
| `SENDING` | Worker claimed job; does not prove provider received it |
| `ACCEPTED` | Provider returned valid ACK with request/provider message ID |
| `DELIVERED` | Provider reported delivered via specific contract/callback |
| `UNKNOWN` | Request sent, unknown whether provider received it |
| `FAILED` | Evidence of policy failure (never equate timeout with final rejection) |

If the email API times out, **no response does not guarantee the email wasn’t sent**. Unconditional retries can produce duplicate emails. You need:

- Pass an **idempotency key** when supported by the provider.
- Save provider request IDs and correlation IDs.
- Use status-query APIs or reconciliation when supported by the provider.
- Define deadlines and policies for `UNKNOWN` states.
- When external deduplication is unavailable, accept documented risk or design appropriate compensation.

### Broker ACKs Are Not Business Consumer ACKs Either

For integration events, a producer may receive a broker ACK. That only confirms the broker accepted the message under its quorum/durability configuration—**it does not prove the CRM updated its database**. Consumer completion evidence still requires consumer receipts/state or explicit contract acknowledgements.

## 15. Recording Processing Attempts and Retry Reasons

Receipts prove a committed outcome. Attempt logs explain **how many times it was tried, why it failed, and when it will retry**.

An attempt can take these states:

~~~text
STARTED
  |
  +--> SUCCEEDED
  |
  +--> FAILED_RETRYABLE
  |
  +--> FAILED_PERMANENT
  |
  +--> UNKNOWN
~~~

Never record an attempt as `SUCCEEDED` **before** the consumer business transaction commits. If the app crashes before commit, a “success” log becomes false evidence.

To persist failed attempts when the processing transaction rolls back, use a separate audit transaction or logging/tracing with clear guarantee limits. Writing a failed attempt inside T2 and rolling back T2 erases the attempt row itself. Using `REQUIRES_NEW` for attempt auditing also requires weighing connection pool pressure and crash reconciliation strategies.

### Illustrative Retry Policy

| Error category | Retryable? | Handling direction |
| --- | --- | --- |
| DB connection timeout | Usually yes, with backoff and limits | Monitor pending/failed publications |
| Transient concurrency lock error | Yes | Idempotent retry |
| Valid duplicate with receipt & job | Not an error; already processed | Finish listener normally |
| Unsupported event schema | Do not retry infinitely | Block, alert, upgrade consumer or migrate |
| Conflicting `eventId` with different payload | Do not treat as duplicate | Report contract violation, investigate |
| Email provider timeout, unknown outcome | Do not assert success/failure | Query status / idempotency / reconciliation |
| Business invariant no longer satisfied | Policy-dependent | Check aggregate version and handle late events |

Never create a new domain event like `OrderConfirmedRetry` merely because the Publication Registry redelivered `OrderConfirmed`. Attempt history belongs to processing infrastructure and does not alter original business facts.

## 16. Late Events, Out-of-Order Events, and Current State Evidence

A system can publish:

~~~text
E1, version 7: OrderConfirmed
E2, version 8: OrderCancelled
~~~

Due to retries, a consumer may receive E2 before E1. Both events describe historical facts; however, late processing of E1 must not flip the projection back from `CANCELLED` to `CONFIRMED` if current policy forbids it.

Processing evidence can record:

- Event E1 was **evaluated and ignored per version rules**.
- Event E2 was **applied to the projection**.
- Current projection is `CANCELLED` at version 8.

When a consumer skips E1 as stale, use a meaningful result code like `STALE_EVENT_IGNORED` and record why. **Do not equate “event processed” with “state updated by every event”.** A late event can be validly processed by **not applying** it.

State guard example:

~~~java
if (event.orderVersion() <= projection.lastAppliedVersion()) {
    receiptStore.recordIfAbsent(
            event.eventId(), "STALE_EVENT_IGNORED"
    );
    return;
}
~~~

This is pseudocode: in practice, update projection and receipt under proper transactions/constraints, and handle version gaps and multi-event types when domain ordering is complex.

## 17. Reconciliation: When Evidence Diverges Across Layers

An operational dashboard should provide at least three perspectives:

1. **Source truth:** count of `Orders` that committed events requiring processing.
2. **Delivery ledger:** which publications are still incomplete or failed per listener.
3. **Consumer truth:** which receipts exist and what the consumer’s business state looks like.

When sources disagree, classify before fixing:

| Observation | Likely explanation | Check direction |
| --- | --- | --- |
| Order committed, no publication found | Registry unconfigured, event unmatched, or publication write failed | Check wiring/transactions and event contracts |
| Publication incomplete, no receipt | Listener hasn’t run yet or consumer transaction rolled back | Inspect attempts/errors and retry |
| Publication incomplete, receipt exists | Consumer committed before completion marker was written | Idempotent replay and reconciliation |
| Publication completed, no receipt | Listener didn’t write receipt, swallowed error, or checked wrong consumer | Inspect contract and actual evidence level |
| Receipt `JOB_SCHEDULED`, no job | Data integrity bug or wrong transaction boundary | Investigate and repair data per runbook |
| Receipt has job `PENDING` too long | Email worker failing / queue backlog | Inspect worker, provider, and SLA |
| Provider ACKed, DB not updated | Crash between external call and DB update | Reconcile via provider ID and idempotency key |

### Illustrative Reconciliation SQL

~~~sql
-- Notifications receipts missing a corresponding persisted job.
SELECT r.event_id, r.consumer_id, r.applied_at
FROM event_processing_receipt r
LEFT JOIN notification_job j
  ON j.source_event_id = r.event_id
WHERE r.consumer_id = 'notifications.order-confirmed'
  AND r.result_code = 'JOB_SCHEDULED'
  AND j.source_event_id IS NULL;
~~~

This query only inspects consumer data modeled in this lesson. To reconcile against the publication registry, query the backend schema/API matching your Spring Modulith version; **never assume registry table names match these illustrative tables**.

Never manually mark receipts or publications completed just to “clean up the dashboard” without reconciling actual state.

## 18. Logging, Metrics, and Tracing Supporting Evidence

Durable evidence and telemetry serve two complementary goals.

### Structured Logs

~~~text
eventId=E1 eventType=OrderConfirmed consumer=notifications.order-confirmed
publication=P1 attempt=A1 phase=STARTED

eventId=E1 consumer=notifications.order-confirmed
receipt=JOB_SCHEDULED jobId=J1 phase=CONSUMER_COMMITTED

eventId=E1 consumer=notifications.order-confirmed
publication=P1 phase=PUBLICATION_COMPLETED

jobId=J1 providerMessageId=M1 phase=PROVIDER_ACCEPTED
~~~

Logs should separate `phase` from `businessStatus`. Logging “SENT” too early misleads operators.

### Metrics Worth Tracking

| Metric | Explanation |
| --- | --- |
| `event_publications_incomplete` | Incomplete publications per registry backend |
| `event_publication_oldest_age_seconds` | Age of oldest unprocessed publication |
| `event_processing_attempts_total{consumer,outcome}` | Attempt counts grouped by outcome category |
| `event_processing_receipts_total{consumer,result}` | Committed receipt counts by result code |
| `event_processing_latency_seconds` | Latency from emit/commit to receipt |
| `notification_jobs_pending` | Scheduled jobs not yet completed |
| `external_provider_unknown_total` | Requests with unknown outcome |

These names are **suggestions**, not built-in metrics automatically provided by Spring Modulith. Instrument and verify them on your application’s Micrometer/Actuator version.

Never use `eventId` or `orderId` as metric labels due to extreme cardinality. Keep those IDs in access-controlled logs/traces with proper retention.

### Tracing Across Transactions

An event can run on a different executor thread and across restarts, so `ThreadLocal` context does not automatically survive retries. Critical identifiers must live inside durable events/records. Trace IDs help debugging, yet never replace the `eventId` key used for idempotency and receipt queries.

## 19. Limits of Evidence: Trustworthiness, Auditing, and Security

A DB receipt lets internal systems ask “which module did what”. Its trustworthiness depends on write permissions, transactions, backups, and operational governance.

If the use case has audit or legal requirements, establish stronger guarantees:

- Who is allowed to create, modify, or delete receipts?
- Can an operator edit receipts without leaving an audit trail?
- When schemas change, how is history migrated?
- Are immutable audit logs, append-only stores, digital signatures, hash chains, or WORM storage needed?
- Which fields contain PII requiring deletion/anonymization per policy?
- How long must evidence be retained, and can it be exported for reconciliation?

**An ordinary database row is not tamper-proof proof on its own.** If independent verification is required, design audit/security controls, key protection, and governance processes accordingly.

Similarly, “provider reported delivered” is evidence under the provider’s contract—it does not prove the user opened or read the email.

### Avoiding Data Leaks

Never store access tokens, passwords, or sensitive personal payloads merely to have “complete evidence”. A receipt usually only needs IDs, event type, consumer, outcome, timestamp, and minimized correlation metadata.

## 20. Testing Processing Evidence

Testing must verify **committed outcomes**, not just whether a mock listener was invoked.

### 20.1. Testing Publisher and Module Boundaries

Spring Modulith supports module boundary verification:

~~~java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void verifyBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This catches certain dependency violations; it does not prove `Notifications` committed a receipt. Write separate tests verifying the publisher emits the right event and the listener processes after commit.

### 20.2. Testing Commit and Rollback

With after-commit `@ApplicationModuleListener`:

- When `Orders` commits successfully, matching events are dispatched.
- When `Orders` rolls back, the listener does not act as if a committed business fact occurred.
- Tests must have a **real committed transaction**—do not let the test framework roll back everything and expect `AFTER_COMMIT` to fire.
- For async execution, await output conditions within a bounded timeout instead of fixed `Thread.sleep(1000)`.

Sketch using `TransactionTemplate`:

~~~java
@SpringBootTest
class NotificationEvidenceTest {

    @Autowired TransactionTemplate transactions;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired NotificationJobRepository jobs;
    @Autowired ReceiptRepository receipts;

    @Test
    void committedEventCreatesReceiptAndJob() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        transactions.executeWithoutResult(tx ->
                publisher.publishEvent(
                        new OrderConfirmed(eventId, orderId, Instant.now())
                )
        );

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() -> {
            assertThat(receipts.existsByEventIdAndConsumerId(
                    eventId, "notifications.order-confirmed"
            )).isTrue();
            assertThat(jobs.existsBySourceEventId(eventId)).isTrue();
        });
    }
}
~~~

This is an illustrative integration example with hypothetical classes/repositories/imports, not a standalone runnable test. `await()` illustrates Awaitility-style condition waiting. In real tests, use a matching database backend and transaction manager.

### 20.3. Mandatory Test Matrix

| Scenario | Evidence expectation |
| --- | --- |
| `Orders` rolls back | No `JOB_SCHEDULED` receipt for uncommitted event |
| T2 creates receipt then fails creating job | Both receipt and job roll back |
| T2 commits both receipt + job | Both records exist together |
| Two concurrent invocations for same `eventId` | Unique constraint permits only one valid receipt/job |
| Crash after T2 commit but before publication completion | Registry may stay incomplete, yet retry creates no second job |
| Listener receives duplicate with identical payload | Handled idempotently and completes cleanly |
| Duplicate `eventId` with differing payload | Conflict detected, never silently ignored |
| Older version event arrives late | Receipt records `STALE_EVENT_IGNORED` if policy allows |
| Provider times out after accepting request | Never mark `DELIVERED` while outcome is `UNKNOWN` |
| Registry completed while job still `PENDING` | Dashboard displays both states separately |
| New consumer added after event occurred | Never assume registry replays history to new subscribers |

### 20.4. Failure Injection and Crash Tests

A unit test cannot prove recovery across a JVM crash. For durability, write integration tests backed by a real registry store:

1. Ensure the source event and publication are committed.
2. Simulate failure/stop before the consumer processes.
3. Restart and trigger configured resubmission.
4. Verify the receipt/job is created exactly once.
5. Simulate crashing **after T2 commit but before registry completion**.
6. Verify redelivery recognizes the existing receipt and creates no duplicate side effects.
7. Verify the publication eventually transitions to completed per framework mechanics.

Never run destructive tests against production databases. Use isolated integration environments, isolated test data, and prepared cleanup.

## 21. Hands-On Exercises

### Exercise 1 — Build an Evidence Chain

For an `OrderConfirmed(E1)` event, build an evidence table covering Orders commit, publication to Notifications, T2 job write, email provider ACK, and delivery callback. For each row, state clearly **what is proven and what is not yet proven**.

### Exercise 2 — Fix the Pre-Commit Receipt Anti-Pattern

A developer inserts `processed_events(E1)` and commits, then calls a shipment-creation API. If shipment creation fails, retries see the event marked processed and skip it. Fix the transaction boundary or design a durable job/outbox so the receipt never overclaims the outcome.

### Exercise 3 — Two Consumers, One Event

`OrderPaid` is processed by `Loyalty` and `Reporting`. `Loyalty` commits cleanly while `Reporting` times out. Build a table keyed by `(eventId, consumerId)` and explain why `eventId` alone cannot express the entire processing outcome.

### Exercise 4 — Redelivery and Idempotency

T2 committed the notification job, then crashed before Registry completion. Draw a sequence diagram and write pseudocode for reprocessing by `eventId` so only one job exists.

### Exercise 5 — Provider Returns UNKNOWN

The email worker calls the provider and times out. Design job statuses and evidence to persist. State when `ACCEPTED` may be marked, when the provider must be queried, and why `DELIVERED` must never be assumed automatically.

### Exercise 6 — Reconciliation and SLAs

Given 5,000 incomplete publications—some already holding receipts while registry completion is missing, others lacking receipts—propose an inspection order, retryable vs. permanent classification, age-based alerts, and criteria to declare recovery complete.

## 22. Pre-Production Checklist for Processing Evidence

- [ ] Clearly defined “processed” at publication, consumer transaction, and external side-effect levels.
- [ ] Every event carries a stable `eventId` across retries.
- [ ] Separated `consumerId`, `publicationId`, `attemptId`, and `aggregateId`.
- [ ] Receipts store semantic result codes, not just a `processed=true` boolean.
- [ ] Receipts and business state are written **in the same transaction** when attesting to the same milestone.
- [ ] Unique constraints/idempotency exist on `(eventId, consumerId)` or suitable business keys.
- [ ] Identical-payload duplicates handle safely; identical IDs with different payloads are detected.
- [ ] Listeners never swallow exceptions causing false publication completion.
- [ ] Event Publication Registry has backend storage, recovery/resubmission, and observability matching its version.
- [ ] Registry state is never conflated with email/provider state or non-DB tasks.
- [ ] Explicit policies exist for retries, poison events, `UNKNOWN`, timeouts, and reconciliation.
- [ ] Late event handling uses version guards or explicit business rules.
- [ ] Metrics, ID-tagged logs/tracing, publication age alerts, and drift checks exist.
- [ ] Tests cover commits, rollbacks, concurrent duplicates, pre/post-commit crashes, and unknown provider outcomes.
- [ ] Receipts are protected with write permissions, retention, backups, and PII minimization.
- [ ] Manual/automated reconciliation workflows exist rather than “clearing errors” by force-marking completed.

## 23. Summary

**Processing evidence** is much more than a “published” log line. It is a verifiable chain of assertions: source business state committed, publication tracked, listener executed, consumer state committed, and external side effects reached a clearly defined milestone.

In Spring Modulith, the **Event Publication Registry** manages publications to transactional listeners with a proper backend, helping identify unfinished work and drive recovery. It does not prove on its own that an email was delivered or an external API completed. To prove consumer work, persist **receipts and business state atomically inside the consumer transaction**, paired with idempotency, unique constraints, and duplicate-safe handling.

When retries, crashes, or late events strike, this evidence chain answers precisely **which step is missing** instead of hiding errors behind a generic success flag. Designing sound evidence—alongside observability and reconciliation—forms the bedrock for reliable event delivery in Spring Modulith applications.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, Event Publication Registry, and recovery.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): transaction phases and after-commit processing.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): transaction boundaries and `REQUIRES_NEW`.

> Receipt tables, PostgreSQL SQL, and Java classes in this lesson are illustrative design patterns, **not default schemas** of Spring Modulith. In real deployments, adapt them to your transaction manager, registry backend, framework version, and business requirements. Deep Content QA follows in the next step.
