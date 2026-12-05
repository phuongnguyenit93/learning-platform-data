# Tracking Status in the Spring Modulith Event Publication Lifecycle

## 1. Why track publication status?

In Spring Modulith, a module can publish an event via `ApplicationEventPublisher` and let other modules react through `@ApplicationModuleListener`. This reduces coupling between modules, yet raises a critical operational question: **has the event been processed successfully by the receiving modules?**

For example, after an order is confirmed, the `orders` module emits `OrderPlaced`. Two modules are interested:

- `notifications` sends a confirmation message.
- `loyalty` grants reward points.

The order may have committed successfully while sending the email hit a network error. If you only check the return behavior of `publishEvent(...)`, you have no way of knowing whether post-commit tasks completed. You need a place tracking **each event delivery to each listener**.

Spring Modulith provides the **Event Publication Registry** to persist publication records for eligible transactional listeners, track processing, and help recover incomplete publications. This lesson focuses on understanding, reading, and operating publication statuses: from recording, starting processing, completing, failing, through redelivery.

After this lesson, you will be able to distinguish `event` from `publication`; explain the publication lifecycle in Spring Modulith 2.x; build a basic observability view and backlog alerts; and choose safe resubmission approaches without duplicating business effects.

## 2. Events and publications are not the same object

A **business event** is a business fact that occurred, such as an `OrderPlaced` carrying `eventId` and `orderId`. An **event publication** is a record representing delivery of that event to **one target listener**.

Because a single event can be consumed by multiple listeners, one `publishEvent(...)` call can create **multiple publications**, each with its own completion state.

```mermaid
flowchart TD
    E["OrderPlaced<br/>eventId = e-100"] --> R["Event Publication Registry"]
    R --> N["Publication p-1<br/>target: notifications"]
    R --> L["Publication p-2<br/>target: loyalty"]
    N --> S["COMPLETED<br/>notification sent"]
    L --> F["FAILED<br/>points award errored"]
```

`e-100`, `p-1`, and `p-2` are merely illustrative identifiers. In real applications:

- `eventId` belongs to the **business payload** and can be used to prevent duplicate processing in consumers.
- `publicationId` belongs to the **publication record** created by the registry, distinguishing delivery paths to each listener.
- `targetIdentifier` identifies the target listener the publication is bound to. Never rely on listener ordering in code as an identifier.
- **One listener succeeding does not prove the remaining listeners succeeded.**

This exact distinction lets you re-execute only the failing listener rather than replaying the entire order-creation business flow.

## 3. What does the registry record, and when?

When an application configures persistence for the Event Publication Registry, Spring Modulith intercepts event emission and identifies eligible **transactional event listeners**. By default, listeners annotated directly or indirectly with `@TransactionalEventListener` are considered; `@ApplicationModuleListener` is a shortcut in this category.

The registry saves corresponding publications **within the originating business transaction**. When the transaction rolls back, business data and publications written in that same transaction roll back together. When commit succeeds, listeners in the after-commit phase can execute and publication status is updated.

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant Orders as orders
    participant DB as Application DB
    participant Reg as Publication Registry
    participant N as notifications
    participant L as loyalty

    Client->>Orders: placeOrder()
    Orders->>DB: Save order in transaction
    Orders->>Reg: Write publications for N and L
    Orders->>DB: Commit
    alt Commit succeeds
        Reg-->>N: Trigger after-commit listener
        Reg-->>L: Trigger after-commit listener
        N-->>Reg: Processing succeeds
        Reg->>Reg: Mark publication N completed
        L-->>Reg: Exception
        Reg->>Reg: Record publication L failed
    else Rollback
        DB-->>Orders: Roll back
        Note over Reg: Do not retain publications from rolled-back transaction
    end
```

The diagram depicts **logical relationships**. In practice, listeners executing asynchronously have no fixed completion order. In Spring Modulith 2.x, status updates are managed by interceptors and registry mechanics; in 1.x, visibility models typically relied on incomplete publications and completion dates.

**Prerequisite:** a publication storage backend must be configured (JDBC, JPA, MongoDB, Neo4j, or a backend matching your version) along with proper transaction and persistence configuration. Using `ApplicationEventPublisher` alone without configuring a durable registry provides no basis to expect publication data survives application shutdown.

## 4. State lifecycle in Spring Modulith 2.x

Starting with **Spring Modulith 2.0**, `EventPublication.Status` explicitly models states. In **2.2**, the `ABANDONED` status was added. Projects on 1.x should review the compatibility notes in Section 13 since they do not share the same status enum.

| Status | Meaning | How to monitor |
|---|---|---|
| `PUBLISHED` | Publication has been persisted, waiting or about to be picked up by listener | Track wait time; if excessive, check dispatcher and staleness |
| `PROCESSING` | Listener received the publication and is actively processing | Monitor runtime, hung tasks, and concurrency levels |
| `COMPLETED` | Listener finished successfully | Track throughput/latency and retention policy |
| `FAILED` | Listener threw an exception or publication was marked failed on timeout | Classify failures, run controlled retries |
| `RESUBMITTED` | Failed publication was re-queued, awaiting a new processing pass | Track wait time and attempt counts |
| `ABANDONED` *(since 2.2)* | Publication given up by policy after failures; no longer resubmitted normally | Needs dedicated operational/reconciliation workflow; never treat as success |

High-level state transition diagram:

```mermaid
flowchart LR
    P["PUBLISHED"] --> X["PROCESSING"]
    X -->|"success"| C["COMPLETED"]
    X -->|"exception"| F["FAILED"]
    F -->|"resubmit"| R["RESUBMITTED"]
    R --> X
    P -.->|"overdue / stale"| F
    X -.->|"overdue / stale"| F
    R -.->|"overdue / stale"| F
    F -->|"abandon policy<br/>since 2.2"| A["ABANDONED"]
```

Dashed arrows only operate when the **Staleness Monitor** is enabled with appropriate thresholds configured. `ABANDONED` exists only from supported versions and only when a policy decides to abandon; not every failure automatically becomes `ABANDONED`.

A `COMPLETED` publication proves **that specific listener returned normally** per tracking mechanics; it does not necessarily prove non-transactional side effects (such as an external email service) definitely happened strictly once.

## 5. Practical example: two listeners, two outcomes

Business payload from the `orders` module:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Two modules register listeners:

```java
// Illustrative: each class resides in its respective module package.
@Component
class NotificationListener {

    private final NotificationService notifications;

    NotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.sendOrderConfirmation(
                event.eventId(), event.orderId());
    }
}

@Component
class LoyaltyListener {

    private final LoyaltyService loyalty;

    LoyaltyListener(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        loyalty.creditOnce(event.eventId(), event.orderId());
    }
}
```

Both listeners use `org.springframework.modulith.events.ApplicationModuleListener`; `NotificationService` and `LoyaltyService` are assumed business services of the receiving modules. `@ApplicationModuleListener` combines **after-commit**, **asynchronous** execution, and a **fresh transaction** for the listener.

Suppose sending the email succeeds while the loyalty store is temporarily unreachable:

| Publication | Attempt 1 | After recovery |
|---|---|---|
| `OrderPlaced → notifications` | `COMPLETED` | Stays completed |
| `OrderPlaced → loyalty` | `FAILED` | `RESUBMITTED → PROCESSING → COMPLETED` if retry succeeds |

`notifications`' publication record does not need re-invocation simply because `loyalty`'s listener failed. When resubmitting `loyalty`'s publication, the consumer must ensure `creditOnce(...)` does not grant points twice if the side effect occurred before the registry marked completion.

## 6. Metadata to observe per publication

Spring Modulith provides the `EventPublication` interface holding tracking data, with status and attempt-count getters introduced in 2.0.

| Data | Typical API | Usage |
|---|---|---|
| Publication ID | `getIdentifier()` | Look up a single record, correlate operational logs |
| Original event | `getEvent()` | Identify event type and business ID when permitted to read |
| Target listener | `TargetEventPublication.getTargetIdentifier()` | Isolate the failing module/listener |
| Publication timestamp | `getPublicationDate()` | Calculate publication age |
| Completion timestamp | `getCompletionDate()` | Analyze time from emission to completion |
| Completed flag | `isCompleted()` | Quick check on supporting APIs |
| 2.x status | `getStatus()` | Group backlog by state |
| Last resubmission time (2.x) | `getLastResubmissionDate()` | Observe recent retries |
| Execution attempts (2.x) | `getCompletionAttempts()` | Classify repeat failures, cap retries |

**Publication timestamp is not processing start time.** Similarly, execution attempt count is not how many times the business event was emitted: a publication resubmitted multiple times still corresponds to the same original event and target listener.

Include a stable `eventId` in the payload to join registry records with application logs. `publicationId` identifies **one delivery of an event to one listener**, while `eventId` helps prevent re-applying **business effects** when a listener is invoked multiple times.

## 7. Reading pending publications in Java

In Spring Modulith **2.0+**, you can use `EventPublicationRegistry` to fetch incomplete publications. The example below lives in an **internal operations module**, not inside `orders`, to avoid pulling observability concerns into order creation logic.

```java
package com.example.shop.monitoring;

import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.modulith.events.EventPublication;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.stereotype.Service;

@Service
public class PublicationStatusService {

    private final EventPublicationRegistry registry;

    public PublicationStatusService(EventPublicationRegistry registry) {
        this.registry = registry;
    }

    public List<PendingPublication> snapshot() {
        return registry.findIncompletePublications().stream()
                .map(publication -> new PendingPublication(
                        publication.getIdentifier(),
                        publication.getTargetIdentifier().toString(),
                        publication.getEvent().getClass().getSimpleName(),
                        publication.getStatus(),
                        publication.getPublicationDate(),
                        publication.getCompletionAttempts()
                ))
                .toList();
    }

    public record PendingPublication(
            UUID publicationId,
            String target,
            String eventType,
            EventPublication.Status status,
            Instant publishedAt,
            int attempts
    ) {}
}
```

Purpose: read incomplete publications and build a summary **without exposing the entire payload**. The code uses APIs from `spring-modulith-events-core` and 2.x types; actual dependencies depend on the project starter. `findIncompletePublications()` may **load the entire backlog**: suitable for small-scale diagnostics/demos, not for continuous polling over tables with millions of publications.

In production, prefer counts or queries optimized in the data store matching your schema; `EventPublicationRepository.countByStatus(...)` exists since 2.0 but belongs to the repository SPI layer. If building a monitoring endpoint, restrict access, omit event payloads, and enforce pagination or age filtering.

Never treat `snapshot()` as a real-time dashboard: statuses can change while the query runs. The result is a **point-in-time read snapshot**, not a distributed transactional snapshot of the whole system.

## 8. Observing completed publications

A `COMPLETED` publication means something different from an incomplete one: it reflects that the listener finished according to the tracker. To report throughput or audit post-commit work, you must know which **completion mode** the system uses.

Spring Modulith supports configuring:

```properties
spring.modulith.events.completion-mode=update
```

| Mode | Data after success | Monitoring implication |
|---|---|---|
| `UPDATE` (default) | Retains publication and updates completion date | Completed publications remain queryable; old records need purging |
| `DELETE` | Deletes publication upon completion | Reduces storage; deleted history cannot be queried from `CompletedEventPublications` |
| `ARCHIVE` | Moves publication to archive storage | Can preserve history in archive, depending on backend/version |

In `UPDATE` or supported `ARCHIVE` modes, `CompletedEventPublications.findAll()` returns retained completed publications. `deletePublicationsOlderThan(Duration)` helps purge old completed records per retention policies.

Example purging completed records **older than 30 days**, executed only when retention policy permits:

```java
package com.example.shop.monitoring;

import java.time.Duration;
import org.springframework.modulith.events.CompletedEventPublications;
import org.springframework.stereotype.Service;

@Service
public class PublicationRetentionService {

    private final CompletedEventPublications completed;

    public PublicationRetentionService(
            CompletedEventPublications completed) {
        this.completed = completed;
    }

    public void purgeCompletedOlderThan30Days() {
        completed.deletePublicationsOlderThan(Duration.ofDays(30));
    }
}
```

The example above **only defines the method**; scheduling, authorization, and retention policies belong to the application. Never purge records unconditionally or apply the same retention rule to `FAILED` publications: incomplete publications must be handled/reconciled first.

If `DELETE` is chosen, the count of `COMPLETED` rows in the registry may be 0 after processing, which **does not mean** no listeners succeeded. Record completion metrics at execution time rather than relying solely on remaining stored rows.

## 9. Designing metrics and alerts around real conditions

A single metric like "how many incomplete publications exist" helps, yet is insufficient. Combine **count, age, rate, status, and target listener**.

| Recommended metric | Meaning | When to alert |
|---|---|---|
| `publications_incomplete_total` | Incomplete backlog by module/target | Rises continuously without matching throughput growth |
| `publications_failed_total` | Publications currently failed | Rapid spike or prolonged failure on a target |
| `oldest_incomplete_age_seconds` | Age of the oldest pending publication | Exceeds business-acceptable window |
| `publication_completion_latency_seconds` | Time from publish to complete | Latency drifts above baseline/SLO |
| `publication_attempts` | Processing attempts made by listeners | High repeat attempts for an event type |
| `publication_resubmitted_total` | Resubmissions triggered by retry mechanics | Sudden spike requiring root-cause check |
| `publication_abandoned_total` (2.2+) | Publications abandoned | Must be investigated and reconciled |

These are **suggested application-defined metric names**, not a claim that Spring Modulith registers these exact names out of the box. You can export them via Micrometer/Prometheus or other observability tools with low-cardinality labels like `eventType`, `target`, and `status`.

Avoid using `eventId`, `orderId`, or `publicationId` as **metric labels**: cardinality explodes unboundedly. Keep those IDs in controlled **logs or traces**.

Base thresholds on real SLAs. An email listener normally finishes in under a minute, whereas a nightly batch reporting consumer may take much longer. Never apply a blanket "over 60 seconds is an error" threshold to every publication.

## 10. Failures and stuck publications: staleness

Not every incomplete publication is failing. A publication in `PROCESSING` may be legitimately running; one in `PUBLISHED` may be waiting for a thread. Conversely, a killed process can strand records in those states.

Since **2.0**, Spring Modulith provides a **Staleness Monitor** capable of marking overdue publications as `FAILED`. Check intervals and thresholds can be configured per status:

```properties
# Example; use only after selecting thresholds based on real SLAs and load.
spring.modulith.events.staleness.check-interval=1m
spring.modulith.events.staleness.published=10m
spring.modulith.events.staleness.processing=15m
spring.modulith.events.staleness.resubmitted=10m
```

Per Spring Modulith 2.2 documentation defaults, `published`, `processing`, and `resubmitted` thresholds default to `0`, so the monitor **does not register automatic stale-marking tasks**. Non-zero settings are required to activate this mechanism.

**Do not set thresholds too short:** a listener legitimately running for 20 minutes could be marked failed after 2 minutes and re-run concurrently while the first run is still executing. To minimize risk, understand max runtimes, concurrency, locking, timeouts, and idempotency design.

Especially in multi-instance deployments, a worker on instance A may still be running while instance B inspects the publication. Status `PROCESSING` alone is **not enough** to conclude the job died. Distinguish staleness using timestamps and appropriate policies.

## 11. Controlled resubmission of failed publications

Spring Modulith provides recovery APIs:

| API | Scope | Notes |
|---|---|---|
| `IncompleteEventPublications` | Incomplete publications in general | Supports filtering by predicate, age; overloads accepting `ResubmissionOptions` since 2.0 |
| `FailedEventPublications` (2.0+) | Only publications in `FAILED` | Avoids replaying publications still in `PROCESSING` |
| `ResubmissionOptions` (2.0+) | Batch size, min age, max in-flight, filters | Controls load and publication selection |
| `AbandonedEventPublications` (2.2+) | Abandoned publications | For operations/cleanup; never treat as completed |

Example recovery action after fixing a downstream outage, applicable to **Spring Modulith 2.0+**:

```java
package com.example.shop.monitoring;

import java.time.Duration;
import org.springframework.modulith.events.FailedEventPublications;
import org.springframework.modulith.events.ResubmissionOptions;
import org.springframework.stereotype.Service;

@Service
public class PublicationRecoveryService {

    private final FailedEventPublications failedPublications;

    public PublicationRecoveryService(
            FailedEventPublications failedPublications) {
        this.failedPublications = failedPublications;
    }

    // Method invoked deliberately by an authorized administrator/job.
    public void retryFailures() {
        ResubmissionOptions options = ResubmissionOptions.defaults()
                .withBatchSize(100)
                .withMaxInFlight(10)
                .withMinAge(Duration.ofMinutes(5));

        failedPublications.resubmit(options);
    }
}
```

This snippet **does not schedule itself**. If wired into a scheduled job, configure the schedule, prevent concurrent execution across multiple instances, and cap retry rates. Before resubmitting, confirm the root cause is resolved; if the error stems from undeserializable messages or permanently invalid business rules, blind retries only inflate backlog.

Spring Modulith also offers this option:

```properties
spring.modulith.events.republish-outstanding-events-on-restart=true
```

This setting allows automatically republishing outstanding publications on application startup. **It defaults to `false`**, and the documentation advises caution in multi-instance deployments because another instance might still be processing. Prefer selective recovery and 2.x APIs over unconditionally republishing everything at startup.

### Does `ABANDONED` mean processing finished?

No. In **Spring Modulith 2.2+**, `ABANDONED` means an `AbandonPolicy` decided to **stop retrying** the publication, perhaps due to permanent errors or exceeding allowed attempts. It is not equivalent to `COMPLETED`.

If you enforce attempt limits, pair them with alerting, investigation, and business reconciliation workflows. By default, `spring.modulith.events.resubmission.abandon-after-attempts=-1` disables the built-in attempt-count abandon policy when no other policy is configured.

## 12. Why `COMPLETED` status still isn't enough to claim exactly-once

A listener can apply a side effect and then the app can die **before the registry records completion**. For example:

1. `loyalty` receives `OrderPlaced`.
2. The call to the external reward points system succeeds.
3. The application is killed before writing `COMPLETED`.
4. The registry keeps the publication incomplete.
5. After recovery, the event is redelivered and the points-granting task risks running a second time.

Thus, publication tracking **helps detect incomplete work** without guaranteeing once-only side effects by itself. Consumers should implement **idempotency**:

- Use a stable `eventId` across every resubmission; never generate a new ID for an old event.
- Persist a deduplication key by `consumer + eventId` (or an exact business key) with a uniqueness constraint.
- Persist local effects and processed markers within the same transaction when possible.
- For external APIs, pass a provider-supported idempotency key or use reconciliation.
- Handle concurrency with unique constraints/locking, since naive `exists(...)` followed by `insert(...)` suffers from race conditions.

For `@ApplicationModuleListener`, Spring Modulith opens a new transaction for processing. Depending on version and configuration, the timing of registry completion marking may align with the listener's transaction; still verify every side effect occurring outside that transaction.

## 13. Compatibility across Spring Modulith versions

Teams apply this curriculum across different versions. Therefore, **do not copy 2.x APIs into a 1.x application** without verifying your actual dependency version.

| Capability | Spring Modulith 1.x | Spring Modulith 2.0–2.1 | Spring Modulith 2.2+ |
|---|---|---|---|
| Registry persisting publications for transactional listeners | Yes, when persistence configured | Yes | Yes |
| Tracking incomplete and completed via completion date | Yes | Yes | Yes |
| Explicit `EventPublication.Status` | Does not have the 2.0 API | `PUBLISHED, PROCESSING, COMPLETED, FAILED, RESUBMITTED` | Adds `ABANDONED` |
| `getCompletionAttempts()`, `getLastResubmissionDate()` | Not the same API | Yes | Yes |
| `FailedEventPublications`, `ResubmissionOptions` | Not in 1.x | Yes | Yes |
| Status-based Staleness Monitor | Not the 2.0 mechanism | Yes | Yes |
| `AbandonPolicy` and `AbandonedEventPublications` | No | No | Yes |
| `UPDATE/DELETE/ARCHIVE` completion modes | Check specific 1.x version | Supported per version config | Supported per version config |

In 1.x, observation logic typically focuses on **uncompleted publications** and **completion date**. Those do not explicitly distinguish "in progress" from "failed" like the newer lifecycle, requiring extra care operationally to avoid resubmitting actively running jobs.

In 2.x, statuses express clearer semantics, yet you must still read configuration: a publication staying `PUBLISHED` for long is not necessarily an error if the staleness monitor is disabled, and `ABANDONED` exists only in supporting versions.

## 14. Testing state flows and recovery procedures

To verify the Registry genuinely works, test **after-commit behavior**, persistence, and the effects of retries.

### Scenario A: Successful delivery

Place an order inside a transaction; after commit, the listener succeeds. Expectations:

- A publication exists for each eligible transactional listener.
- The succeeding listener's publication is marked `COMPLETED` (or deleted if completion mode = `DELETE`).
- `orderId` and `eventId` appear in business logs without leaking sensitive payloads.

### Scenario B: Source transaction rolls back

Publish an event, then induce an error causing the business transaction to roll back. Expectations:

- The order does not commit.
- No durable publication remains from the rolled-back transaction.
- `AFTER_COMMIT` listeners execute no business side effects.

### Scenario C: Listener fails then is re-invoked

Have `loyalty` throw an exception on its first run. Expectations on 2.x:

- `loyalty`'s publication transitions to `FAILED`, while `notifications` can remain `COMPLETED`.
- After fixing the downstream issue, invoke selective resubmission.
- The publication moves through `RESUBMITTED → PROCESSING → COMPLETED` when reprocessing succeeds.
- Attempt count increments; the points-award effect is recorded strictly once thanks to idempotency.

### Scenario D: Crash or hung job

Simulate unfinished processing and restart the application. Expectations:

- Publication records remain in durable storage.
- If the staleness monitor is configured, overdue publications are classified accordingly.
- Work recovers via the designed retry policy without infinite loops or load spikes.

For asynchronous listeners, write integration tests waiting on an observable condition with a timeout instead of fixed `Thread.sleep`. If you need to verify step-by-step enum transitions, testing the publication infrastructure directly is far more reliable than hoping for specific thread timing.

## 15. Quick diagnostics when publications pile up

| Symptom | Likely cause | Where to check |
|---|---|---|
| No publication records | Missing persistence starter, event emitted outside transaction, listener not among registry-tracked types | Check dependencies, annotations, transactions, and `registry-trigger-annotation` |
| `PUBLISHED` climbing steadily | Busy executor, listener not triggered, or post-commit error | Check thread pools, startup logs, publication ages |
| `PROCESSING` for too long | Slow listener, deadlock, timeout, or killed process | Correlate logs by target/time and staleness configuration |
| `FAILED` climbing | Downstream outage, invalid data, deserialization/serialization error | Break down by event type, target, exception, and attempt counts |
| `RESUBMITTED` lingering | Many tasks queued or reprocessing bottleneck | Check executor load, max in-flight, retry metrics |
| `COMPLETED` absent despite listener success | `DELETE` completion mode or records purged | Check completion settings and metrics captured prior to purge |
| Publication is `ABANDONED` | Abandon policy triggered (2.2+) | Inspect `AbandonPolicy` and attempt threshold |

Note: in multi-instance environments, never claim a publication is "lost" or "failed" from a single table read. Combine transaction logs, active workers/threads, and timing metrics.

## 16. Operational status-tracking checklist

- The registry uses a suitable persistence backend and writes publications inside the business transaction.
- Tracked listeners are clearly identified; synchronous `@EventListener` is not confused with transactional listeners.
- `eventId` is present in payloads and `publicationId`/target listener in registry data for correlation.
- Counts by status, backlog age, completion latency, and attempt counts are monitored.
- Staleness thresholds match real processing times; `PROCESSING` is not timed out prematurely.
- Resubmission uses filtering, batch caps, and coordination across multiple instances.
- Consumers enforce idempotency; external side-effect failures have reconciliation.
- Completion mode and retention policy align with audit needs.
- Dedicated alerts exist for `FAILED`, aged incomplete backlog, and `ABANDONED` (if on 2.2+).
- Tests cover commit, rollback, listener failure, crash/restart, and reprocessing of the same event.
- Dashboards and logs never expose full payloads or sensitive data.

**Summary:** In Spring Modulith, tracking status means managing **each publication per listener**, not merely knowing the publisher called `publishEvent(...)`. The Event Publication Registry reveals pending, active, completed, or failed work; management APIs and resubmission mechanisms support recovery. A reliable flow also demands proper transactions, sensible staleness thresholds, consumer idempotency, observability, and backlog-handling procedures suited to your Spring Modulith version.

### References

- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): Event Publication Registry, lifecycle, staleness, management, and resubmission.
- [Spring Modulith – Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): completion mode, retry on restart, staleness, and version options.
- [Spring Modulith – EventPublication API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventPublication.html): getters and publication metadata.
