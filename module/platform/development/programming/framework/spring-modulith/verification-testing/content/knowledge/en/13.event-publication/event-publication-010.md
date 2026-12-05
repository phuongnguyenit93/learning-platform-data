# Event Publication Retries and Observability

## 1. Why Are Retries and Observability Needed for Event Publications?

In a Spring Modulith application, the `orders` module can complete an order placement transaction and publish `OrderPlaced`. The `inventory`, `billing`, or `notifications` modules process this event after commit. When a listener encounters a transient failure, such as database connection exhaustion or an external service returning HTTP 503, the order data **remains committed**, yet work in the receiving module may be incomplete.

If you only log the exception without tracking incomplete event deliveries, the system ends up with divergent business state:

- `orders` has confirmed the order.
- `inventory` has not reserved stock.
- `notifications` may or may not have sent the email.
- Operators do not know which targets are pending, which failed, or whether retrying is safe.

**Event publication retry** means attempting to **redeliver/reprocess a publication not yet confirmed completed**, typically **per transactional listener target**. It **does not mean re-invoking `OrderService.place(...)`** to create a brand-new order or event.

**Observability** is the ability to answer with evidence: which publications were created, which listeners they target, when they started, whether they completed, where they failed, how many times they were retried, and what final business effect occurred.

This topic belongs to the **Event publication** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module. The goal is to combine architectural boundary verification via `ApplicationModules`, module testing via `@ApplicationModuleTest`, event/database testing, and CI quality gates to prevent regressions.

### After This Lesson, You Can

1. Explain why `publishEvent`, persisting a publication, and listener completion are three distinct steps.
2. Classify pending, processing, failed, resubmitted, and completed publications according to your Spring Modulith version's capabilities.
3. Design a safe retry policy using publication age, target, error category, attempt count, and timeouts.
4. Use Spring Modulith's observation and resubmission APIs with durable persistence.
5. Design **idempotent consumers** so retries never duplicate business data.
6. Build per-target logs, metrics, traces, and alerts instead of only counting total events.
7. Test the failure → incomplete → retry → completed path alongside module architecture and CI integration.

## 2. Distinguish the Three Stages of an Event

`ApplicationEventPublisher.publishEvent(event)` submits an event to Spring's event dispatch infrastructure. For transactional listeners, callback timing depends on the transaction phase; `@TransactionalEventListener` defaults to `AFTER_COMMIT`.

| Stage | What happens | Verification evidence |
| --- | --- | --- |
| **Publish** | Source module calls `publishEvent` with payload. | `PublishedEvents` in `@ApplicationModuleTest`. |
| **Register publication** | Registry records delivery to each transactional listener, inside the source transaction when properly configured. | Publication store and `EventPublicationRegistry` API. |
| **Process + complete** | Target listener succeeds and registry records completion. | Side effects, completion status, completion timestamp. |

One business event can produce multiple publications:

~~~text
OrderPlaced(eventId = E-101, orderId = O-42)
|
+-- Publication P-1 --> inventory.ReservationListener    COMPLETED
|
+-- Publication P-2 --> notifications.EmailListener     FAILED
|
+-- Publication P-3 --> analytics.OrderListener         PROCESSING
~~~

Here, **one publish call** does not mean three publish calls; there are three **target listeners**, so there are three publications. The inventory target completing does not automatically complete the email or analytics publications.

### 2.1. Source Transaction and Listener Transactions

~~~mermaid
sequenceDiagram
    participant API as Client
    participant Orders as orders.OrderService
    participant DB as Database
    participant Registry as Publication Registry
    participant Stock as inventory.Listener
    participant Mail as notifications.Listener

    API->>Orders: place(orderId)
    Orders->>DB: Persist order in source transaction
    Orders->>Registry: publishEvent(OrderPlaced)
    Registry->>DB: Persist publications per target
    Orders->>DB: Source COMMIT
    par Each target processes after commit
        Registry-->>Stock: Deliver event
        Stock-->>Registry: Succeed → completed
    and
        Registry-->>Mail: Deliver event
        Mail-->>Registry: Throw error → incomplete
    end
    Note over DB,Registry: Order stays committed even if email listener fails
~~~

If the source transaction **rolls back before commit**, publication records persisted in the same transaction roll back too and `AFTER_COMMIT` listeners are never triggered. If the source commits yet a post-commit listener fails, **you cannot simply roll back the already-completed source transaction**.

A plain `@EventListener` executes synchronously at publish time by default. It is **not automatically** tracked by the registry as a transactional listener and can produce side effects before the source transaction completes. Spring Modulith's `@ApplicationModuleListener` combines transactional event listening, asynchronous execution, and a fresh transaction; therefore, tests must account for asynchronous completion timing.

## 3. Event Publication Registry and What to Track

With a persistence starter and proper transactions, the Event Publication Registry tracks deliveries to transactional listeners. Key components:

| Component | Role | Notes |
| --- | --- | --- |
| `EventPublicationRegistry` | Query and update publications at the registry level. | Normal business code does not manually mark completed. |
| `TargetEventPublication` | Publication record with event, publication UUID, publication date, and target identifier. | Each target has its own record. |
| `PublicationTargetIdentifier` | Value identifying the destination listener. | Not automatically a module name. |
| `IncompleteEventPublications` | API for resubmitting incomplete publications. | Must choose appropriate age/filters; avoid blind retries. |
| `CompletedEventPublications` | Query/purge completed publications per configuration. | May retain no records when completion mode is `DELETE`. |
| `FailedEventPublications` *(supported versions)* | Work specifically with `FAILED` publications. | Check your exact version's API. |

### 3.1. Incomplete Does Not Necessarily Mean Error

`findIncompletePublications()` and `findIncompletePublicationsOlderThan(Duration)` locate publications that are not completed yet. However, an incomplete record may be:

- Newly created and **waiting for its turn**.
- Actively **`PROCESSING`** on another thread or instance.
- Failed, though not yet distinguished by status in the version in use.
- Awaiting a valid **RESUBMIT**.
- Stuck because the listener was renamed, is no longer registered, or fails deserialization.

Never infer "incomplete means retry immediately." You need a **retry eligibility policy** covering minimum age, status, attempt count, error details, and potential concurrent processing.

### 3.2. Lifecycle Statuses in Supported Versions

Spring Modulith versions with detailed lifecycles expose statuses such as:

| Status | Operational meaning | Typical handling |
| --- | --- | --- |
| `PUBLISHED` | Publication persisted, awaiting execution. | Monitor queue age; do not retry immediately. |
| `PROCESSING` | Listener began processing. | Monitor timeouts/staleness rather than redelivering concurrently. |
| `COMPLETED` | Listener recorded as successfully completed. | Measure latency, apply retention policy. |
| `FAILED` | Listener failed or publication marked stale by supported mechanism. | Classify error then retry, ignore, or escalate. |
| `RESUBMITTED` | Publication was resubmitted. | Track attempt counts and prevent overlapping retries. |
| `ABANDONED` *(supported versions)* | System decided to stop resubmitting. | Alert/intervene; **do not treat as succeeded**. |

In older Spring Modulith versions, terminology and APIs focus mainly on **incomplete/completed**; do not copy `getStatus()` code from newer versions into older projects. Verify dependencies and corresponding API documentation before implementation.

### 3.3. Completion Modes Affect Observability

The `spring.modulith.events.completion-mode` property controls how publications are stored once a listener completes:

| Mode | On completion | Impact on metrics/tests |
| --- | --- | --- |
| `UPDATE` (default) | Retains record, updates completion timestamp. | Allows analyzing retained completed records; requires history purging. |
| `DELETE` | Deletes the completed publication. | "Record not found" **does not prove** processing succeeded. |
| `ARCHIVE` | Moves/stores completed records in an archive area. | Query history via archive store/API, manage storage capacity. |

Example:

~~~properties
# Example when keeping completion records for analysis.
spring.modulith.events.completion-mode=UPDATE
~~~

If switching to `DELETE`, dashboards must record metrics **at completion time** or use another data source; you cannot query the primary table to count every publication that ever completed.

## 4. Preparing Persistence and Payloads for Retryability

The registry can only support **post-restart recovery** when publications are durably persisted with proper configuration. The application needs:

1. A Spring Modulith event registry starter matching its persistence layer, such as JDBC/JPA.
2. A database, transaction manager, and publication schema.
3. Event payloads that can serialize and deserialize across process restarts.
4. A source transaction enclosing business work and the `publishEvent` call.
5. Transactional listeners within the registry's tracking scope.

Gradle example:

~~~groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
~~~

This snippet assumes Spring Modulith versions are managed via the BOM/Spring Boot, with a JDBC datasource, driver, transaction manager, and matching schema already present. **Adding the dependency alone does not guarantee persistence is working.**

### 4.1. Events Stable Enough to Reprocess

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(occurredAt);
    }
}
~~~

`eventId` is the stable business identifier for **the event emission**, not the publication record's ID. An `OrderPlaced` redelivered to the same listener keeps the same `eventId`. Never generate a new `eventId` **inside the listener** or on each retry, as that destroys the consumer's ability to recognize already-processed events.

Do not put JPA entities, Hibernate proxies, repositories, or Spring services into the payload. If changing the record structure between deployments, verify that **existing pending publications remain deserializable** with the configured serializer.

### 4.2. Module Boundaries Stay Independent of Retry Mechanics

With `ShopApplication` in `com.example.shop`, two modules `orders` and `inventory`:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── events
│       ├── OrderPlaced.java
│       └── package-info.java
└── inventory
    ├── StockListener.java
    └── package-info.java
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `inventory/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.inventory;
~~~

Event published from `orders`:

~~~java
@Service
class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    OrderService(OrderRepository orders,
                 ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId) {
        orders.save(new OrderEntity(orderId));
        publisher.publishEvent(
                new OrderPlaced(UUID.randomUUID(), orderId, Instant.now()));
    }
}
~~~

This is an abbreviated snippet inside `orders`: `OrderEntity`, `OrderRepository`, and imports must be implemented per project. The event uses only the public API while persistence details stay inside the source module.

Listener in the `inventory` module:

~~~java
@Component
class StockListener {

    private final StockReservationService reservations;

    StockListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveOnce(event);
    }
}
~~~

`StockReservationService` is an internal bean responsible for updating inventory idempotently. `@ApplicationModuleListener` combines transactional handling, async execution, and a fresh transaction. When the listener throws an exception, the publication is not marked completed; if resubmitted, the same event passes through the listener again.

**Never call `OrderService.place(orderId)` again to retry `StockListener`**: doing so risks creating a new event or duplicating the order action. Retrying at the right layer reprocesses the existing publication for the appropriate target.

## 5. Designing a Retry Policy Instead of Blind Retries

A safe retry policy must answer five questions:

1. **What to retry?** The publication by `eventId` and **target**, not the entire source use case.
2. **When to retry?** After a minimum wait; account for `PROCESSING` state and staleness rules.
3. **How many times?** Bounded limits or operational escalation when failures persist.
4. **How to retry?** Use resubmission APIs matching your Spring Modulith version; monitor outcomes.
5. **What if retries duplicate side effects?** Consumers must be idempotent or use external provider idempotency keys.

### 5.1. Error Classification

| Error | Example | Handling strategy |
| --- | --- | --- |
| **Transient** | Database connection reset, HTTP 503, timeout. | Retry with backoff and cap; track recovery rate. |
| **Overload** | Downstream rate limit / HTTP 429. | Respect wait windows, limit concurrency. |
| **Invalid payload** | Legacy record fails deserialization, missing required field. | Fix serializer/migration; do not infinitely retry broken payloads. |
| **Business rule error** | Nonexistent SKU, state forbids reservation. | Manual intervention or compensation workflow; classify recoverability. |
| **Unknown side-effect outcome** | Timeout after calling email provider or payment gateway. | Query partner status / idempotency key before retrying. |
| **Target no longer exists** | Listener renamed or removed after deploy. | Check target identifier/version and migration plan. |

An illustrative policy (not a Spring Modulith built-in default) for transient errors:

~~~text
Attempt 1: wait 1 minute
Attempt 2: wait 2 minutes
Attempt 3: wait 4 minutes
Attempt 4: wait 8 minutes
Subsequent attempts: cap at 30 minutes and add jitter
Beyond cap / unrecoverable: alert and route to operational handling
~~~

This is an **application-designed policy**, not an implication that `IncompleteEventPublications` provides exponential backoff out of the box. In versions exposing status and attempt counts, use lifecycle fields to determine resubmission eligibility.

### 5.2. Querying Old Publications Before Acting

~~~java
package com.example.shop.operations;

import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.modulith.events.core.TargetEventPublication;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

@Service
class PublicationDiagnostics {

    private final EventPublicationRegistry registry;

    PublicationDiagnostics(EventPublicationRegistry registry) {
        this.registry = registry;
    }

    List<PendingPublication> olderThanTenMinutes() {
        return registry.findIncompletePublicationsOlderThan(
                        Duration.ofMinutes(10))
                .stream()
                .map(this::toView)
                .toList();
    }

    private PendingPublication toView(TargetEventPublication p) {
        return new PendingPublication(
                p.getIdentifier(),
                p.getTargetIdentifier().getValue(),
                p.getEvent().getClass().getSimpleName(),
                p.getPublicationDate());
    }

    record PendingPublication(
            UUID publicationId,
            String target,
            String eventType,
            Instant publishedAt) {}
}
~~~

This is a **read-only API**, useful for diagnostics and dashboards. Do not return the full `p.getEvent()` on public admin APIs, as payloads may contain sensitive data. When grouping by module, map **target listeners** to modules using architectural knowledge instead of assuming the target string is a module name.

### 5.3. Resubmitting via Spring Modulith APIs

Example of an **intentional** recovery service:

~~~java
package com.example.shop.operations;

import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.stereotype.Service;

import java.time.Duration;

@Service
class PublicationRecovery {

    private final IncompleteEventPublications incomplete;

    PublicationRecovery(IncompleteEventPublications incomplete) {
        this.incomplete = incomplete;
    }

    public void resubmitOldPublications() {
        incomplete.resubmitIncompletePublicationsOlderThan(
                Duration.ofMinutes(15));
    }
}
~~~

This call illustrates the API for incomplete publications **older than an age threshold**. It is not by itself a complete retry engine:

- Verify your Spring Modulith version and available resubmission/selection APIs.
- An "old" publication might still be running in a long job; define a staleness policy.
- In multi-instance deployments, prevent multiple schedulers from resubmitting the same publication uncontrollably.
- Bound batch sizes, concurrency, attempt counts, and monitor downstream errors.
- In versions providing `FailedEventPublications` and resubmission options, target `FAILED` publications specifically with supported filter options.

**Never call this method directly after every order request.** Recovery belongs in supervised operational jobs running periodically or via authorized admin actions.

### 5.4. Republishing on Restart

Spring Modulith offers the option:

~~~properties
spring.modulith.events.republish-outstanding-events-on-restart=true
~~~

It can reprocess outstanding publications when the application starts. Never enable this blindly in multi-replica deployments: a newly started instance can observe publications still actively running on another instance, causing duplicate side effects. Review recovery policies, status lifecycles, and idempotency design before enabling it.

**Restart is not the only path:** a failed publication in a continuously running system still needs detection, alerting, and recovery without requiring an application restart.

## 6. Idempotency Is Mandatory for Safe Retries

A dangerous scenario:

1. The listener sends the email successfully.
2. The process stops before the registry marks the publication completed.
3. The registry still sees an incomplete publication.
4. Recovery redelivers the event; the listener sends another email.

Thus, the registry provides **at-least-once style recovery** for remaining publications, yet **does not guarantee exactly-once side effects**. Consumers must be designed to handle redelivery safely.

### 6.1. Using a Stable Event ID

`OrderPlaced` needs a stable `eventId` assigned at publication time. Publication retries must not generate a new `eventId`. If every retry used a new ID, ID-based deduplication would fail.

### 6.2. Persisting Data and Markers in the Same Transaction

Example handler in `inventory`:

~~~java
@Service
class StockReservationService {

    private final ProcessedEventRepository processed;
    private final StockReservationRepository reservations;

    StockReservationService(ProcessedEventRepository processed,
                            StockReservationRepository reservations) {
        this.processed = processed;
        this.reservations = reservations;
    }

    @Transactional
    public void reserveOnce(OrderPlaced event) {
        if (processed.existsById(event.eventId())) {
            return;
        }

        reservations.save(new StockReservation(event.orderId()));
        processed.save(new ProcessedEvent(event.eventId()));
    }
}
~~~

This is an abbreviated pattern: `ProcessedEvent` has `eventId` as primary key, and `StockReservation` plus repositories must be defined. Both writes must share **the same transaction** so if either fails, no partial state remains.

**Concurrency:** checking `existsById` alone does not prevent two concurrent transactions from both seeing `false`. Require a unique constraint (the `eventId` primary key), handle constraint errors, and ensure clean rollback; conditional updates or locks may also be used as needed.

For non-database side effects such as emails, HTTP calls, or payment charges, a JPA transaction **cannot roll back external calls**. Prefer partner-supported idempotency keys or an outbox/dispatcher model suited to your consistency requirements.

### 6.3. Never Swallow Listener Exceptions

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        reservations.reserveOnce(event);
    } catch (Exception ex) {
        log.warn("Reservation failed", ex);
        // Wrong if returning normally while expecting the registry to retry.
    }
}
~~~

If a listener catches an error and returns normally, infrastructure may consider the invocation successful and mark the publication completed. Let retryable errors surface per policy; permanent errors should be classified and escalated deliberately rather than hidden inside a `catch` block.

## 7. Observability: From an Exception to Operational Answers

A well-observed system can answer:

1. Which events and targets are currently backlogged?
2. How old is the backlog relative to business SLAs?
3. How many publications are `PROCESSING`, `FAILED`, or `RESUBMITTED`?
4. Which publications were retried, how many times, and with what outcome?
5. Did side effects in the database or external services succeed?
6. Did failures spike unexpectedly after a new deployment?

### 7.1. Metrics/SLIs Worth Measuring

| Metric or SLI | Interpretation | Notes |
| --- | --- | --- |
| **Incomplete publication count per target** | Backlog per consumer. | Sudden growth can indicate downstream failure or event spikes. |
| **Oldest incomplete age** | Oldest lingering publication. | Compare against SLAs; avoid treating every incomplete item as an error. |
| **Completion latency** | Duration from `publicationDate` to `completionDate`. | Under `DELETE` mode, record metrics at completion time. |
| **Retry attempts / resubmission rate** | Retry frequency per target. | Rising retries without completions signals a retry storm. |
| **Failure rate by error type** | Network/database/payload/business errors. | Categorize to choose backoff vs. permanent handling. |
| **Recovery success rate** | Share of failed publications succeeding after retry. | Requires a clear measurement window and sample definition. |
| **Abandoned count (if supported)** | Publications stopped from automatic retries. | Needs alerts or manual intervention workflows. |
| **Business convergence** | Committed orders lacking inventory reservation beyond threshold. | Measures business impact, not just infrastructure health. |

Never rely solely on an "events published" metric to judge reliability. High publish rates can create backlogs that consumers are failing to drain.

### 7.2. Example: Exposing Gauges with Micrometer

This is a simple example for small environments or tests. It **reads all incomplete publications**, which can be expensive in large systems; production setups should limit results or use optimized aggregate queries:

~~~java
package com.example.shop.operations;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

@Component
class PublicationMetrics {

    private final EventPublicationRegistry registry;
    private final AtomicInteger incompleteCount;
    private final AtomicLong oldestAgeSeconds;

    PublicationMetrics(EventPublicationRegistry registry,
                       MeterRegistry meterRegistry) {
        this.registry = registry;
        this.incompleteCount = meterRegistry.gauge(
                "app.modulith.publications.incomplete",
                new AtomicInteger());
        this.oldestAgeSeconds = meterRegistry.gauge(
                "app.modulith.publications.oldest.age.seconds",
                new AtomicLong());
    }

    @Scheduled(fixedDelay = 60_000)
    void sample() {
        var incomplete = registry.findIncompletePublications();
        incompleteCount.set(incomplete.size());

        var oldest = incomplete.stream()
                .map(publication -> publication.getPublicationDate())
                .min(Instant::compareTo);

        long age = oldest.map(value ->
                Math.max(0, Duration.between(value, Instant.now())
                        .getSeconds())).orElse(0L);
        oldestAgeSeconds.set(age);
    }
}
~~~

Requires Micrometer dependencies and scheduling enabled (e.g., `@EnableScheduling`). Gauges reflect only the **latest snapshot**, not publication history. In large systems, do not load full payloads every minute: query `COUNT` and `MIN(publication_date)` directly via the store or use lightweight instrumentation.

If dashboards need **per-target** breakdowns, aggregate by target group. Never put `eventId`, `orderId`, or publication IDs as **metric labels** because cardinality grows unboundedly; those belong in authorized logs and traces.

### 7.3. Structured Logging: Enough Detail to Debug Without Leaking Payloads

When logging an incomplete publication, include at least:

- `publicationId`, `eventType`, `targetIdentifier`.
- `eventId` or correlation ID if supplied by the payload.
- `publishedAt`, publication age, status, attempt count (if available).
- Error category and error code, **without printing the full event payload** or personal data.

Example log entry:

~~~text
WARN publication_incomplete
     publicationId=...
     eventType=OrderPlaced
     target=inventory.StockListener
     ageSeconds=902
     attempts=3
     errorCategory=DATABASE_TIMEOUT
~~~

These numbers are purely illustrative, not output from a live system. Before emitting logs, enforce access controls, sanitize sensitive data, and align retention policies. Target/listener names can change across deployments, so include version context for correlation.

### 7.4. Distributed Tracing for Async Listeners

An event may be processed on another thread or after an application restart. MDC/thread-local context from the originating request **is not guaranteed to survive** into async listeners or resubmissions. To preserve linked traces:

1. Include necessary correlation IDs/tracing metadata in metadata or the event contract per security policy.
2. Configure context propagation on executors when appropriate.
3. Create dedicated observations/spans for each listener execution, tagging target, outcome, duration, and attempt count.
4. For replays after restart, start a new span and link via event/correlation ID; do not assume the original span is still open.
5. Avoid attaching sensitive business data as trace attributes.

A useful trace shows not only that `orders` called the publisher, but also that `inventory` failed attempt 1, the publication was resubmitted, and attempt 2 succeeded.

### 7.5. Alert on SLAs, Not Every Incomplete Record

Example operational policy (must be tuned per application):

| Condition | Severity | Action |
| --- | --- | --- |
| `inventory` publication incomplete > 5 minutes | Warning | Inspect queue/backlog and downstream dependencies. |
| `DATABASE_TIMEOUT` error spike | Warning/Critical by threshold | Inspect database health, throttle retries. |
| Backlog growing continuously for 15 minutes | Critical if SLA impacted | Pause bulk retries, investigate bottleneck. |
| Single event retried repeatedly with no progress | Critical | Stop infinite retries, intervene/migrate. |
| Deserialization errors after deploy | Critical | Check payload compatibility, perform controlled rollback/migration. |

These thresholds are **design examples**, not defaults provided by Spring Modulith.

## 8. Multiple Instances: Retries Can Create Contention

In multi-replica deployments, instance A might be processing `P-42` while instance B reads `P-42` as incomplete. If B resubmits immediately, two listener invocations can execute concurrently.

~~~mermaid
flowchart TD
    A["Publication P-42 incomplete"] --> B{"Invocation currently running?"}
    B -->|"Yes / uncertain"| C["Do not resubmit blindly; check staleness/age"]
    B -->|"No, eligible"| D["Select publication for recovery"]
    D --> E["Cap batch size / concurrency"]
    E --> F["Idempotent consumer processing"]
    F --> G{"Succeeded?"}
    G -->|"Yes"| H["Registry marks completed"]
    G -->|"No"| I["Record error, backoff, or escalate"]
~~~

Core principles to preserve:

- Do not run retry schedulers on every replica without proper coordination/claiming strategies.
- Understand how your Spring Modulith version and storage mark `PROCESSING`, `FAILED`, staleness, and selection criteria.
- Cap the number of publications resubmitted per batch to prevent a "thundering herd."
- Consumers must still be idempotent: distributed locks do not replace crash-recovery deduplication.
- Never rename listeners/target identifiers casually while legacy publications remain; test deployments/upgrades with pending backlogs.

**Retries carry zero exactly-once guarantee** for emails, payment gateways, or HTTP calls. When partner outcomes are ambiguous, query partner status or idempotency keys before retrying.

## 9. Testing the Source Module with @ApplicationModuleTest

Place publisher tests in `com.example.shop.orders`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderService orders;

    @Test
    void publishesOrderPlacedWithStableEventIdentity(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        orders.place(orderId);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.eventId()).isNotNull();
                    assertThat(event.occurredAt()).isNotNull();
                });
    }
}
~~~

This test protects **that the source module publishes the right event/payload**. It **does not prove**:

- That the registry recorded publications for all listeners in other modules.
- That the `inventory` listener can process the event successfully.
- That failed publications are resubmitted to the right target.
- That the listener's final side effect happens once.

Under default `STANDALONE` bootstrap, module tests may not load listeners from other modules. That is why **integration tests with the real registry and listeners** must remain separate from `PublishedEvents` tests.

## 10. Integration Test: Fail Once, Resubmit, Then Complete

A rigorous test verifies the **full lifecycle**:

~~~text
publish in source transaction
   -> source commits
   -> target listener attempt 1 throws error
   -> publication remains incomplete
   -> recovery resubmits that publication
   -> target listener attempt 2 succeeds
   -> publication is no longer incomplete
   -> business side effect persisted exactly once
~~~

### 10.1. Test Prerequisites

- `@SpringBootTest` loading the application, registry persistence, and test listener.
- Working datasource/transaction manager and matching schema.
- Test event serializable with the configured serializer.
- Do not annotate the test with `@Transactional` causing default rollback at test end; a **real commit** is required.
- This example uses a synchronous `@TransactionalEventListener` to isolate from async races; if production uses `@ApplicationModuleListener`, add dedicated async tests.
- Run recovery retries on an **isolated test database** to avoid resubmitting leftover publications from other tests.

### 10.2. Test Harness Failing on First Attempt

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Duration;
import java.util.UUID;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest
@Import(PublicationRetryTests.TestListeners.class)
class PublicationRetryTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired EventPublicationRegistry registry;
    @Autowired IncompleteEventPublications incomplete;
    @Autowired FlakyListener listener;

    // Event type solely for recovery testing.
    public record RetryProbe(UUID eventId) {}

    @Test
    void failedPublicationCanBeResubmittedAndCompleted() {
        UUID eventId = UUID.randomUUID();
        var transaction = new TransactionTemplate(transactionManager);

        try {
            transaction.executeWithoutResult(status ->
                    publisher.publishEvent(new RetryProbe(eventId)));
        } catch (SimulatedListenerFailure expected) {
            // Synchronous AFTER_COMMIT listener intentionally fails on attempt 1.
        }

        assertThat(listener.attemptsFor(eventId)).isEqualTo(1);
        assertThat(registry.findIncompletePublications())
                .anyMatch(publication ->
                        publication.getEvent() instanceof RetryProbe e
                                && e.eventId().equals(eventId));

        // Only safe on an isolated test DB with no unrelated
        // pending publications to preserve.
        incomplete.resubmitIncompletePublicationsOlderThan(Duration.ZERO);

        await().atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> {
                    assertThat(listener.hasProcessed(eventId)).isTrue();
                    assertThat(listener.attemptsFor(eventId))
                            .isEqualTo(2);
                    assertThat(registry.findIncompletePublications())
                            .noneMatch(publication ->
                                    publication.getEvent()
                                            instanceof RetryProbe e
                                    && e.eventId().equals(eventId));
                });
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestListeners {
        @Bean
        FlakyListener flakyListener() {
            return new FlakyListener();
        }
    }

    static class SimulatedListenerFailure extends RuntimeException {}

    static class FlakyListener {

        private final ConcurrentHashMap<UUID, AtomicInteger> attempts =
                new ConcurrentHashMap<>();
        private final Set<UUID> processed =
                ConcurrentHashMap.newKeySet();

        int attemptsFor(UUID eventId) {
            return attempts.getOrDefault(
                    eventId, new AtomicInteger()).get();
        }

        boolean hasProcessed(UUID eventId) {
            return processed.contains(eventId);
        }

        @TransactionalEventListener
        public void on(RetryProbe event) {
            int invocation = attempts.computeIfAbsent(
                    event.eventId(), id -> new AtomicInteger())
                    .incrementAndGet();

            if (invocation == 1) {
                throw new SimulatedListenerFailure();
            }

            processed.add(event.eventId());
        }
    }
}
~~~

**How to read this test:** on attempt 1 the listener throws after commit, leaving the publication incomplete. Recovery redelivers the same `RetryProbe(eventId)`, the listener succeeds, and the registry marks it completed. The `Set` is merely an in-memory test probe; it is **not** a durable idempotency design for production.

**Example limitations:** exception propagation behavior, status transitions, and resubmission APIs vary across Spring Modulith versions; check your exact version before running. Using `Duration.ZERO` is **safe only in isolated environments**; in shared CI databases or production, filter/select publications by policy and avoid retrying all incomplete records. If resubmission executes asynchronously, Awaitility waits for completion rather than assuming immediate completion.

### 10.3. Adding Database Side-Effect Verification

A stronger test checks not only how many times the listener entered the method, but also the receiving module's durable database state:

~~~java
// Assertion snippet after resubmission and successful handling.
assertThat(reservationRepository.countByOrderId(orderId))
        .isEqualTo(1);
assertThat(processedEventRepository.existsById(eventId))
        .isTrue();
~~~

This is an **assertion snippet**; add `reservationRepository`, `processedEventRepository`, entities, and listener logic. Try redelivering **the same event** one more time in an integration test and assert the business record count stays one. Never rely solely on an invocation counter to prove single-execution side effects.

### 10.4. Source Rollback and Commit Control Tests

Another integration test should check:

~~~java
var tx = new TransactionTemplate(transactionManager);

tx.executeWithoutResult(status -> {
    publisher.publishEvent(new RetryProbe(eventId));
    status.setRollbackOnly();
});

assertThat(registry.findIncompletePublications())
        .noneMatch(publication ->
                publication.getEvent() instanceof RetryProbe e
                        && e.eventId().equals(eventId));
~~~

With the registry sharing the source transaction, rollback leaves no durable publication. However, a "no publication found" test **can pass falsely** if the registry is unconfigured or the listener does not exist. Always pair it with a **commit + failing listener** control branch (like Section 10.2) to prove the registry actually records publications.

### 10.5. Restart and Legacy Payload Tests

If the goal is recovery **across restarts**, in-memory tests are insufficient. Write an advanced integration test:

1. Start the application with real registry persistence.
2. Create an incomplete publication and stop the process.
3. Restart against the **same database** with matching listeners.
4. Trigger the configured recovery/republication policy.
5. Assert the publication is deserialized and the side effect succeeds once.

This scenario also catches **serializer compatibility** bugs and target listener renames during upgrades. It can run in a separate CI integration stage given its higher cost compared to unit/module tests.

## 11. Verifying Architectural Boundaries

Retries do not replace module dependency rules. The `inventory` module should only use `OrderPlaced` from the `orders :: events` named interface, without importing internal repositories or services from `orders`.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` prevents cyclic dependencies and access to unexposed module APIs per Spring Modulith rules. It **does not execute listeners**, resubmit publications, or measure backlogs. Conversely, passing retry integration tests do not prove architecture boundaries are clean. Both test groups must run side-by-side in CI.

## 12. CI Quality Gate Matrix for Retries and Observability

| Quality gate | What does it protect? | Typical assertion / output |
| --- | --- | --- |
| **Architecture test** | No cyclic dependencies or invalid internal access. | `ApplicationModules.of(...).verify()` passes. |
| **Publisher module test** | Use case emits expected event type and payload. | `@ApplicationModuleTest` + `PublishedEvents`. |
| **Commit/rollback test** | Durable publications exist strictly per source transaction outcome. | Registry retains publication on commit + listener error; none on rollback. |
| **Fail-once / retry test** | Listener fails first attempt and succeeds on retry. | Incomplete → resubmit → completed. |
| **Per-target test** | One target failing does not falsely mark others complete. | Check each target for the same event ID. |
| **Idempotency test** | Redeliveries do not create duplicate side effects. | DB unique marker and business record count. |
| **Serialization test** | Stored events deserialize cleanly during retry/restart. | Round-trip through active serializer. |
| **Observability contract test** | Metrics/logs include target, age, retries, without leaking PII. | Assert structure/tags and alert thresholds. |
| **Recovery after restart** | Registry persists durably across app lifecycles. | Two restarts sharing the same test database. |

Place tests in appropriate CI jobs; architecture/module tests run fast, while DB or restart integration tests may run in dedicated stages yet **must act as quality gates** before deploying publication changes. For async listeners, use condition-based waits and explicit timeouts instead of fixed `Thread.sleep`.

Measuring "logged the exception" or "invoked the resubmit method" is not enough: the required outcome is **publication completed and business data converged after retry**, while telemetry accurately reflects every step.

## 13. Anti-Patterns to Avoid

1. **Retrying by re-invoking the source use case.** Risks creating duplicate orders or new events; resubmit the existing publication for the target instead.
2. **Retrying every incomplete publication immediately.** Can redeliver work actively `PROCESSING`; check age, status, and coordination.
3. **Unbounded batch sizes or concurrency.** A struggling downstream dependency can be overwhelmed by a retry storm.
4. **Using a plain `@EventListener` expecting default registry tracking.** The registry focuses on transactional listeners per configuration.
5. **Swallowing exceptions and returning normally.** Publications get marked completed even though side effects failed.
6. **Storing idempotency state in an in-memory `HashSet`.** Fails across restarts and multiple instances.
7. **Blindly substituting publication ID for business event ID.** One event can have multiple publications across targets; deduplication keys must fit business semantics.
8. **Monitoring only a global incomplete count.** Hides which target is failing, how old it is, and how many retries occurred.
9. **Using event IDs or order IDs as metric labels.** Causes unbounded cardinality explosion; put those in authorized logs/traces.
10. **Assuming missing completed rows mean failure.** `DELETE` completion mode removes completed records.
11. **Assuming restarts fix all errors.** Incompatible payloads/targets or broken dependencies remain broken after restart.
12. **Assuming the registry guarantees exactly-once calls to external APIs.** Side effects can succeed before the registry marks completion; consumers need idempotency.

## 14. Practice Scenario

A system has `checkout` publishing `PaymentAccepted` inside a transaction. Three transactional listeners exist:

- `ledger`: updates accounting ledger successfully.
- `inventory`: calls stock database, hits a timeout on attempt 1.
- `email`: provider times out even though the email may already have been sent.

The application runs two replicas and persists publications in JDBC. The dashboard currently displays only the total count of incomplete publications.

**Questions:**

1. For one `PaymentAccepted`, how many publications can exist and why?
2. If `ledger` completes, does that mark `inventory`'s publication completed too?
3. Why can `inventory` safely retry while `email` must check an idempotency key/provider status first?
4. Why should you not schedule a job on both replicas to resubmit every incomplete record every second?
5. Which metrics and log fields should be added so the dashboard speeds up troubleshooting?
6. Is a `PublishedEvents` test in `checkout` enough to prove post-restart recovery?
7. If an upgrade renames a listener, what risk do pending publications face?

**Suggested Answers:**

1. There can be **three publications**, one per transactional listener target, even though only one event was published.
2. No. Completion is **per target**; `inventory` can remain incomplete or failed.
3. Database timeouts can normally retry once the DB recovers (with idempotency). For email, the external side effect may already have occurred, requiring deduplication.
4. Both instances could process an active publication concurrently, causing extra load and duplicate effects. Enforce age/status checks, coordination, and rate limits.
5. Track incomplete/failed counts per target, oldest age, retry attempts, and completion latency; log publication ID, target, event type, correlation ID, and error category without logging PII.
6. No. It only proves the event was published; real DB, registry, serializer, listener, and restart tests are required.
7. Legacy target identifiers may no longer map to current listeners; plan compatibility/migration strategies and test recovery.

## 15. Implementation and Operations Checklist

- [ ] Events are published inside source transactions when publications must tie to commit.
- [ ] Registry persistence starter, schema, transaction manager, and serializer are working.
- [ ] Event payloads are immutable, carry stable business IDs, and deserialize across upgrades.
- [ ] Distinguish publish call counts from per-target publication counts.
- [ ] Do not treat every incomplete publication as an error; inspect status, age, and target.
- [ ] Retry policy defines eligibility, backoff, batching, concurrency, and stop conditions.
- [ ] Never retry by re-calling the source use case.
- [ ] Consumers are idempotent via durable keys or external provider mechanisms.
- [ ] Listeners do not swallow retryable errors or mark completed before side effects succeed.
- [ ] Observability covers backlog, oldest age, completion latency, and failure/retry rates per target.
- [ ] Logs/traces include proper correlation without leaking payloads or high-cardinality metric labels.
- [ ] For multi-replica setups, evaluate concurrent retry risks and restart recovery policies.
- [ ] Include `@ApplicationModuleTest` + `PublishedEvents` for publishing modules.
- [ ] Include fail-once → incomplete → resubmit → completed integration tests checking real side effects.
- [ ] Include rollback tests, serialization/restart tests as needed, and `ApplicationModules.verify()` in CI.

**Conclusion:** Safe retries do not mean re-invoking the operation that originally emitted the event; they mean **reprocessing an incomplete publication for the right target listener under controlled conditions**. Observability must reveal which publications are waiting, where failures occurred, how many retries ran, and whether business data converged. Combining durable registry persistence, idempotency, metrics/logs/tracing, `@ApplicationModuleTest`, integration tests, and CI quality gates enables Spring Modulith applications to recover from downstream failures without sacrificing consistency.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, registry, lifecycle, and resubmission.
- [EventPublicationRegistry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html): publication observation methods.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` phases.
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/): gauge/counter models and instrumentation principles.

> Compatibility note: Resubmission APIs, detailed statuses, and staleness mechanisms vary by Spring Modulith version. Verify code samples and properties against your project's dependencies and transaction manager before deploying to production.
