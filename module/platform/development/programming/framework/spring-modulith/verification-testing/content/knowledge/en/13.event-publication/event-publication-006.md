# Publication Targets and Completion Status

## 1. What Is a Publication Target?

In Spring Modulith, when a module publishes a business event, multiple **transactional event listeners** may be interested in that event. The Spring Modulith Event Publication Registry tracks **one publication per target listener**, rather than collapsing all event deliveries into a single shared state.

A **publication target** is the **destination recipient of an event publication**: a listener identified by Spring Modulith infrastructure via `PublicationTargetIdentifier`. Completion status belongs to the **pair of a published event and a specific target**. One target succeeding does not mean all other targets have completed.

Example where the `orders` module publishes `OrderPlaced`:

~~~text
orders.OrderService
   |
   | publishEvent(OrderPlaced(orderId = O-42))
   v
Event Publication Registry
   |
   +-- publication P1 --> inventory.OrderPlacedListener    [COMPLETED]
   |
   +-- publication P2 --> notifications.EmailListener     [FAILED]
~~~

There is **one business event** yet **two publication records** because there are two target transactional listeners. The system updated inventory successfully, while sending email still failed and must be handled separately.

This is central to the **Event publication** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module: verifying architectural boundaries with `ApplicationModules`, testing event publication and consumption with `@ApplicationModuleTest`, verifying transactions/databases, and establishing CI quality gates to catch invalid dependencies and regressions.

### After This Lesson, You Can

1. Explain the relationship between a **business event**, a **publication ID**, and a **publication target**.
2. Read the `TargetEventPublication`, `PublicationTargetIdentifier`, `EventPublicationRegistry`, and `CompletedEventPublications` APIs.
3. Understand why completion status is recorded **independently per target**.
4. Distinguish `COMPLETED`, `FAILED`, `PROCESSING`, and other statuses across Spring Modulith versions.
5. Test one target succeeding while another target fails, including database effects and retries.
6. Combine module boundary verification and publication lifecycle verification in CI.

## 2. Distinguishing Events, Publications, and Targets

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business event** | A business fact published by the source module. | `OrderPlaced("O-42")` |
| **Event payload** | The public data representing the business fact. | `orderId`, `occurredAt` |
| **Publication** | A record that the event is being delivered to one target. | `P1` and `P2` |
| **Publication ID** | Unique identifier of a **publication record**, managed by the registry. | `UUID` of `P1` |
| **Publication target** | Identifier of the listener that needs to receive the event. | Listener updating inventory |
| **Completion** | **One target** succeeding and the registry marking it complete. | `P1` completed, `P2` not yet |

Distinguish the identifiers:

- `orderId`: the order identifier, defined by the business domain.
- `eventId` (if present in the payload): identifier of the business event occurrence, useful for idempotency.
- `publication.getIdentifier()`: UUID of **one delivery to one target**. Multiple targets for the same event have different publication UUIDs.
- `publication.getTargetIdentifier()`: object representing the **target listener**, not an order ID, event ID, or automatically a module ID.

**Do not infer the target module directly from an arbitrary target string.** Spring Modulith derives targets from listeners known to its infrastructure. A target usually corresponds to listener identity, but its representation/construction depends on listener recognition mechanics and version. When grouping or displaying by module, match the listener against `ApplicationModules` boundaries instead of guessing module names from strings.

### 2.1. Which Listeners Does the Registry Track?

Under default configuration, the registry looks for listeners annotated (directly or via meta-annotation) with `@TransactionalEventListener`, including Spring Modulith's `@ApplicationModuleListener`.

~~~java
@Component
class StockListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Work for the inventory module.
    }
}

@Component
class EmailListener {

    @TransactionalEventListener
    void on(OrderPlaced event) {
        // Work for the notifications module after commit.
    }
}
~~~

`@TransactionalEventListener` defaults to the `AFTER_COMMIT` phase and `fallbackExecution=false`. A plain `@EventListener` **does not automatically have a durable publication in the registry**. You can customize the scope of tracked annotations; when doing so, certain transactional listeners may be excluded from the registry by configuration.

If the system has not enabled a persistence starter, do not assume events have durable records just because code calls `publishEvent`.

## 3. API Model: TargetEventPublication

Key abstractions in Spring Modulith:

| Type | Package | Responsibility |
| --- | --- | --- |
| `EventPublication` | `org.springframework.modulith.events` | General info: event, ID, publication date, completion date, status in supported versions. |
| `TargetEventPublication` | `org.springframework.modulith.events.core` | Extends `EventPublication`, adding `getTargetIdentifier()`. |
| `PublicationTargetIdentifier` | `org.springframework.modulith.events.core` | Target identifier value object; provides `of(String)` and `getValue()`. |
| `EventPublicationRegistry` | `org.springframework.modulith.events.core` | Persists, marks complete, and queries incomplete publications. |
| `CompletedEventPublications` | `org.springframework.modulith.events` | Queries and cleans up completed publications. |

A `TargetEventPublication` exposes the following core data:

~~~java
UUID publicationId = publication.getIdentifier();
Object payload = publication.getEvent();
Instant publishedAt = publication.getPublicationDate();
PublicationTargetIdentifier target = publication.getTargetIdentifier();
String targetValue = target.getValue();
Optional<Instant> completedAt = publication.getCompletionDate();
boolean done = publication.isCompleted();
~~~

This snippet assumes `publication` has type `TargetEventPublication` and the corresponding Java types are imported. `getCompletionDate()` returns `Optional<Instant>`: when a publication is incomplete, there is normally no completion date. `isCompleted()` expresses completion at the API level.

In Spring Modulith 2.0 and later, you also have:

~~~java
EventPublication.Status status = publication.getStatus();
int attempts = publication.getCompletionAttempts();
Instant lastResubmission = publication.getLastResubmissionDate();
~~~

`getLastResubmissionDate()` can return `null` if never resubmitted. These newer methods and lifecycle properties must be checked against your **actual Spring Modulith version**; do not copy 2.x code into a 1.x project expecting every API to exist.

### 3.1. Is a Target ID a Module Name?

No. In the example, the two listeners belong to `inventory` and `notifications`, yet the target is the **specific listener**. One module can contain **multiple listeners handling the same event**, leading to multiple target publications within the **same module**.

For example, the `notifications` module has:

~~~java
@Component
class CustomerEmailListener {
    @TransactionalEventListener
    void on(OrderPlaced event) { /* send email */ }
}

@Component
class SalesAlertListener {
    @TransactionalEventListener
    void on(OrderPlaced event) { /* alert the sales team */ }
}
~~~

Both belong to `notifications`, yet they are two distinct targets with independent completion states. Therefore, **counting listening modules is not enough to predict the number of publications**. You must inspect all registered transactional listeners matching the event.

### 3.2. Completion Criteria Are Tied to Each Target

The framework marks a publication completed when the corresponding listener execution **finishes successfully**. If the listener throws an exception, the infrastructure does not treat that execution as successfully completed; how the failure state is stored depends on the version/lifecycle.

If a listener **catches and swallows exceptions** and returns normally, the registry may treat the publication as completed even though downstream business logic actually failed. That is why you should not catch and ignore errors when relying on the registry for recovery.

**Technical completion does not prove business correctness.** For instance, a listener that writes incorrect inventory quantities without throwing an exception will still be marked completed. You must have integration tests verifying side effects.

## 4. Lifecycle and Completion Status

In Spring Modulith **2.0+**, each `EventPublication` has an `EventPublication.Status`:

| Status | Meaning | Can it be treated as successfully completed? |
| --- | --- | --- |
| `PUBLISHED` | Record created; target has not started or is awaiting execution. | No |
| `PROCESSING` | Listener picked up the work and is currently processing. | No |
| `COMPLETED` | Listener executed successfully. | **Yes** |
| `FAILED` | Listener failed or publication was marked stale. | No |
| `RESUBMITTED` | Previously failed publication was resubmitted, awaiting execution. | No |
| `ABANDONED` (**2.2+**) | Policy decided to stop attempting to process the failed publication. | **No** |

~~~mermaid
stateDiagram-v2
    [*] --> PUBLISHED: Registry creates publication
    PUBLISHED --> PROCESSING: Target starts
    PROCESSING --> COMPLETED: Listener succeeds
    PROCESSING --> FAILED: Listener errors
    FAILED --> RESUBMITTED: Retry policy
    RESUBMITTED --> PROCESSING: Target retries
    PUBLISHED --> FAILED: Marked stale
    PROCESSING --> FAILED: Marked stale
    FAILED --> ABANDONED: Abandon policy (2.2+)
~~~

The diagram depicts primary transitions; staleness marking, retries, abandonment, and multi-instance optimizations also depend on configuration.

In **1.x** versions, you primarily work with **incomplete/completed** concepts based on completion date or query APIs, without the full 2.x status enum. When writing documentation or compatible tests, specify the version clearly.

### 4.1. Incomplete Does Not Mean FAILED

`EventPublicationRegistry.findIncompletePublications()` returns publications that are not completed. That set can include newly published, actively processing, or errored publications. Never write code that blindly "retries everything incomplete immediately," especially when listeners may run long or multiple instances are active.

`findIncompletePublicationsOlderThan(Duration)` lets you inspect publications older than a threshold; this is an observation signal of **backlog age**, not proof of the underlying error cause.

### 4.2. When Is Status Recorded as COMPLETED?

Imagine two publications for the same event:

| Point in time | Publication `P1` to inventory | Publication `P2` to email |
| --- | --- | --- |
| After source transaction commits | `PUBLISHED` | `PUBLISHED` |
| Listener starts | `PROCESSING` | `PROCESSING` |
| After listener returns | `COMPLETED` | `FAILED` |
| After retry | Remains completed | `RESUBMITTED` then `PROCESSING` |
| Email succeeds on retry | Remains completed | `COMPLETED` |

**Each target can progress independently.** Never mark an entire event completed just because one target succeeded. If only one matching target listener exists, that event may produce only one publication.

## 5. Completion Modes Change How Records Are Stored

A successfully processed publication does not necessarily remain as a row in the active table. The `spring.modulith.events.completion-mode` property supports these modes since Spring Modulith 1.3:

| Mode | When a target completes | Can completed history be queried? |
| --- | --- | --- |
| `UPDATE` (default) | Updates the record, storing completion date/status accordingly. | Yes, via `CompletedEventPublications`. |
| `DELETE` | Deletes the record for the completed target. | Cannot retrieve deleted records from the registry. |
| `ARCHIVE` | Moves completed publications to an archive store. | Yes, via the corresponding completed API. |

Example:

~~~properties
# Keep completion history in the active store (default).
spring.modulith.events.completion-mode=UPDATE
~~~

Choose `DELETE` when you want to minimize retained data:

~~~properties
spring.modulith.events.completion-mode=DELETE
~~~

**Do not equate "no publication found" with "the listener succeeded."** A record might be absent because the target was not tracked, the source transaction rolled back, configuration failed, or it completed and was deleted under `DELETE` mode.

With `UPDATE` and `ARCHIVE`, plan old-data purging or archive management. If tests rely on `CompletedEventPublications.findAll()`, choose a matching completion mode; such tests are invalid under `DELETE`.

## 6. Architecture Example: orders, inventory, notifications

Assume a Spring Boot application with `ShopApplication` in `com.example.shop`, using Spring Modulith's default sub-package module detection:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── internal
│   │   └── OrderEntity.java
│   └── events
│       ├── OrderPlaced.java
│       └── package-info.java
├── inventory
│   ├── StockListener.java
│   └── package-info.java
└── notifications
    ├── EmailListener.java
    └── package-info.java
~~~

### 6.1. Event Payload and Exposed API

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

The record carries stable business facts. Do not put `OrderEntity` or internal `OrderRepository` in the payload, because other modules only need to know the event API.

### 6.2. Source Module Publishes the Event

File `orders/OrderService.java` (persistence logic omitted):

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.UUID;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void place(UUID id) {
        // In a real application: validate conditions and persist the order.
        events.publishEvent(new OrderPlaced(id, Instant.now()));
    }
}
~~~

`orders` is the **publishing module**, because its use-case code calls `publishEvent`. The registry identifies relevant **target listeners** and persists publications when configured with appropriate persistence. Calling `publishEvent` does not make `OrderService` responsible for marking completion across all targets.

### 6.3. Two Receiving Modules with Two Publications

File `inventory/StockListener.java`:

~~~java
package com.example.shop.inventory;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class StockListener {

    private final StockReservationService reservations;

    StockListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveFor(event.orderId());
    }
}
~~~

File `notifications/EmailListener.java`:

~~~java
package com.example.shop.notifications;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class EmailListener {

    private final ConfirmationSender sender;

    EmailListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendFor(event.orderId());
    }
}
~~~

`StockReservationService` and `ConfirmationSender` are internal business beans you implement yourself. `@ApplicationModuleListener` provides transactional, asynchronous execution running each listener in its own transaction via Spring Modulith's mechanism.

If `reservations.reserveFor(...)` succeeds while `sender.sendFor(...)` throws an exception, the publication to `StockListener` is marked completed, while the publication to `EmailListener` remains incomplete. Do not swallow exceptions in a listener if you want the registry to track failures.

### 6.4. Module Boundaries Still Need Verification

File `inventory/package-info.java` (`notifications` declares the same):

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.inventory;
~~~

In the architecture test class:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` prevents cyclic dependencies and unauthorized access to internal APIs. It does **not check** that exactly two targets were registered, that publications completed, or that listeners updated the database. Those must be tested at runtime.

## 7. Querying Incomplete Publications by Target

Example of a **read-only** service:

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
class PublicationInspector {

    private final EventPublicationRegistry registry;

    PublicationInspector(EventPublicationRegistry registry) {
        this.registry = registry;
    }

    List<PendingTarget> olderThanTenMinutes() {
        return registry.findIncompletePublicationsOlderThan(
                        Duration.ofMinutes(10))
                .stream()
                .map(this::describe)
                .toList();
    }

    private PendingTarget describe(TargetEventPublication publication) {
        return new PendingTarget(
                publication.getIdentifier(),
                publication.getTargetIdentifier().getValue(),
                publication.getEvent().getClass().getSimpleName(),
                publication.getPublicationDate());
    }

    record PendingTarget(
            UUID publicationId,
            String targetId,
            String eventType,
            Instant publishedAt) {}
}
~~~

Each returned item corresponds to a **publication for one target**. If two publications belong to the same event yet only email is incomplete, the result list will contain only the email target. Do not confuse absence from the incomplete list with proof that a target was definitely registered.

This is a diagnostic API; avoid dumping `getEvent()` (the entire payload) onto screens or logs by default because it may expose sensitive business data. Restrict operational endpoints with authorization and paginate/cap results in large systems.

### 7.1. Inspecting Status in Spring Modulith 2.0+

Inside a method on a bean holding a `registry` field:

~~~java
for (var publication : registry.findIncompletePublications()) {
    var target = publication.getTargetIdentifier().getValue();
    var status = publication.getStatus();
    var attempts = publication.getCompletionAttempts();

    System.out.printf("target=%s status=%s attempts=%d%n",
            target, status, attempts);
}
~~~

In systems with retries, observing `getLastResubmissionDate()`, attempt counts, and publication age **per target** is much more informative than merely counting total events published.

### 7.2. Inspecting Completed Publications

`CompletedEventPublications` returns completed `EventPublication` instances. Under `UPDATE` or `ARCHIVE`:

~~~java
import org.springframework.modulith.events.CompletedEventPublications;

// Inside a bean injected with CompletedEventPublications completed:
long completedCount = completed.findAll().stream()
        .filter(publication ->
                publication.getEvent() instanceof OrderPlaced)
        .count();
~~~

`CompletedEventPublications.findAll()` returns `EventPublication` elements, so **do not assume every element exposes `getTargetIdentifier()`** without checking whether it is a `TargetEventPublication`. If a dashboard needs to group completed records by target, use APIs/types that provide the target safely.

`DELETE` mode removes completed records, so `findAll()` may be empty after a completely successful run. A test that simply counts completed records will produce different results depending on completion mode.

## 8. Testing the Registry: Completing One Target Does Not Complete Another

To verify the **per-target completion** rule at the registry level, you can store two synthetic publications in an integration test and explicitly mark **one target** completed. This is a registry mechanics test, **not** how business code should call `store` or `markCompleted` in production.

Prerequisites: Spring Boot, a registry persistence starter, a test database, matching schema, and a transaction manager; the test explicitly selects `UPDATE` mode.

~~~java
package com.example.shop;

import com.example.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.events.CompletedEventPublications;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.modulith.events.core.PublicationTargetIdentifier;
import org.springframework.test.context.TestPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Instant;
import java.util.UUID;
import java.util.stream.Stream;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@TestPropertySource(properties =
        "spring.modulith.events.completion-mode=UPDATE")
class PublicationTargetRegistryTests {

    @Autowired EventPublicationRegistry registry;
    @Autowired CompletedEventPublications completed;
    @Autowired PlatformTransactionManager transactionManager;

    @Test
    void completesOnlyTheSelectedTarget() {
        var event = new OrderPlaced(UUID.randomUUID(), Instant.now());
        var stock = PublicationTargetIdentifier.of("test-stock-target");
        var email = PublicationTargetIdentifier.of("test-email-target");
        var transaction = new TransactionTemplate(transactionManager);

        // Registry-only check: does not publish onto the Spring event bus.
        transaction.executeWithoutResult(status ->
                registry.store(event, Stream.of(stock, email)));

        transaction.executeWithoutResult(status ->
                registry.markCompleted(event, stock));

        var incompleteForEvent = registry.findIncompletePublications()
                .stream()
                .filter(publication ->
                        publication.getEvent() instanceof OrderPlaced placed
                                && placed.orderId().equals(event.orderId()))
                .toList();

        assertThat(incompleteForEvent).hasSize(1);
        assertThat(incompleteForEvent.get(0).getTargetIdentifier())
                .isEqualTo(email);

        var completedForEvent = completed.findAll().stream()
                .filter(publication ->
                        publication.getEvent() instanceof OrderPlaced placed
                                && placed.orderId().equals(event.orderId()))
                .toList();

        assertThat(completedForEvent).hasSize(1);
        assertThat(completedForEvent.get(0).isCompleted()).isTrue();
    }
}
~~~

The two `PublicationTargetIdentifier` values in this test are **synthetic IDs** used to verify per-target records. In a real application, listener identifiers are supplied by Spring Modulith; never hardcode an arbitrary string assuming it is a production listener's ID. This test assumes the registry can serialize and deserialize the `OrderPlaced` payload properly.

To avoid data collisions during parallel CI runs, generate a fresh `orderId` per test and clean up test publications according to your fixture policy. If testing multiple modes, separate test contexts accordingly; never expect completed records to remain persisted under `DELETE`.

### 8.1. Testing the Source Module with PublishedEvents

Test in package `com.example.shop.orders`:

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
    void publishesOrderPlaced(PublishedEvents events) {
        UUID id = UUID.randomUUID();

        orders.place(id);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
    }
}
~~~

This test only verifies that the `orders` module publishes the event with the right payload. If `@ApplicationModuleTest` only bootstraps the source module, listeners from `inventory` and `notifications` may not be in the context; **never infer that two publications were created** from `PublishedEvents` alone.

### 8.2. Integration Testing with Real Listeners

To verify that the registry automatically creates and completes publications, build an `@SpringBootTest` with both listeners, a real datasource, and real transactions. Use a dedicated test event with two controllable listeners, then:

1. Publish the event **inside a transaction** and genuinely commit; do not annotate the test with `@Transactional` causing Spring Test to roll back.
2. Listener A succeeds and updates test data.
3. Listener B throws an intentional exception. For async listeners, wait until the outcome is recorded; avoid fixed `Thread.sleep`.
4. Query `findIncompletePublications()` filtered by the test event ID, and assert that **only target B** remains incomplete.
5. Under `UPDATE` or `ARCHIVE` mode, verify A's publication completed; assert database side effects are accurate.
6. Reprocess B using the appropriate recovery API and verify B completes without unexpectedly re-running A.

In version 2.0+, you can also assert `FAILED` and attempt counts. In version 1.x, inspect incomplete/completed using supported APIs. When outcomes arrive asynchronously, use Spring Modulith's `Scenario` or condition-based waiting such as Awaitility.

**Transaction note:** `@TransactionalEventListener` runs after commit by default. A test annotated with `@Transactional` that rolls back at the end will not trigger `AFTER_COMMIT` listeners. `@ApplicationModuleListener` also runs asynchronously, so assertions immediately after `publishEvent` do not prove callbacks have finished.

## 9. Retries, Error Handling, and What COMPLETED Means

An incomplete publication can be reprocessed according to policy. Spring Modulith provides:

- `IncompleteEventPublications`: supports resubmitting incomplete publications by filter/age.
- `FailedEventPublications` (**2.0+**): supports selecting `FAILED` publications for resubmission.
- Staleness mechanism (**2.0+**): can mark publications stuck in waiting or processing states too long as `FAILED` when configured.
- `AbandonedEventPublications` and `ABANDONED` policy (**2.2+**): tracks publications the application decides to stop resubmitting.

Never enable retries for all incomplete records without checking age/status: a target might still be processing on another instance. In multi-instance deployments, prevent duplicate claiming and ensure side effects are idempotent.

### 9.1. Does COMPLETED Prove "Exactly Once"?

No. Example:

1. The email listener sends the message successfully.
2. The process crashes before the registry records completion.
3. The publication is resubmitted, and the listener sends the email a second time.

The registry will still allow recovering incomplete publications, yet the email **may already have been sent**. `COMPLETED` only reflects that infrastructure recorded the listener finishing without error, not a guarantee of exactly-once delivery to an external system.

Therefore, idempotency is essential:

- Generate a stable `eventId` at the source if an event can be republished or reprocessed.
- Record a processing marker by event ID or unique business key within the same transaction as the listener's database changes.
- Use the external provider's idempotency key when supported.
- Never turn a transient failure into "success" by catching and swallowing exceptions.
- Establish alerting for publications stuck in `FAILED` repeatedly or marked `ABANDONED`, with operational intervention procedures.

### 9.2. Renaming Listeners and Target Mapping

Because the registry stores a **target identifier**, changing class names, method names, configurations, or how Spring identifies a listener across deployments can cause outstanding publications not to match as before. Evaluate recovery of incomplete publications before major listener refactors; test restarts/upgrades if the system requires durable delivery.

Never manually edit target identifier data in production databases without understanding the identification mechanics and compatibility of your version.

## 10. Monitoring and Quality Gates in CI

A publication dashboard should break down metrics **per target**:

| Metric | Used to detect |
| --- | --- |
| Incomplete count per target | Which listener has a growing publication backlog. |
| Age of oldest incomplete publication per target | Which events risk breaching processing SLAs. |
| `FAILED`/`ABANDONED` counts (supported versions) | Prolonged downstream outages or abandoned work. |
| Elapsed time from `getPublicationDate()` to `getCompletionDate()` | Processing latency per target. |
| Completion attempts / resubmission counts (2.0+) | Repeated failures, risk of retry storms. |
| Retained completed records under `UPDATE`/`ARCHIVE` | Purge needs and storage growth. |

Do not expose entire payloads on metrics endpoints or logs because events may contain private data. Under `DELETE`, long-term success tracking requires separate metrics since completed records are removed from the registry.

| CI Check | What it confirms | What cannot be inferred from that test alone |
| --- | --- | --- |
| `ApplicationModules.verify()` | Dependencies among `orders`, `inventory`, and `notifications` are valid. | That target publications were created. |
| `@ApplicationModuleTest` + `PublishedEvents` | The use case published `OrderPlaced` with the right payload. | Which listener completed. |
| Two-target registry contract test | Marking target A complete does not mark B complete. | That Spring automatically registered real listeners. |
| Integration test with listeners/database | Publications are created per target, handled after commit, and status updates. | That external out-of-JVM side effects happen exactly once. |
| Retry/idempotency/serialization test | Failed publications reprocess without duplicating data; payloads stay readable. | That production will never encounter incidents. |

Include critical tests in the project's test task inside the CI pipeline and treat failures as change-blocking signals. Database-backed tests must run with proper transaction managers and schemas; async tests must use condition-based waits. `ApplicationModules.verify()` is the architectural quality gate, whereas target completion is the behavioral and integration quality gate.

## 11. Practice Scenario

An e-commerce system has three modules:

- `checkout` publishes `PaymentAccepted` after saving payment in a transaction.
- `fulfillment` has two transactional listeners: `reserveStock(...)` and `createShipment(...)`.
- `loyalty` has one listener: `addPoints(...)`.

One `PaymentAccepted` is published with three matching listeners. After commit:

| Target | Outcome |
| --- | --- |
| `fulfillment.reserveStock` | Succeeded |
| `fulfillment.createShipment` | Failed because database was unavailable |
| `loyalty.addPoints` | Succeeded |

Answer:

1. Logically, how many publications exist? How many receiving modules exist?
2. Which publications completed? Which publication needs recovery?
3. When inspecting `findIncompletePublications()`, why can't you conclude every returned item is `FAILED`?
4. If `DELETE` completion mode is enabled, is failing to find a `reserveStock` record enough to prove the listener succeeded?
5. Why shouldn't `publicationId` completely replace `eventId` for deduplication inside a business consumer?
6. Which tests are needed to prove both module boundaries and event processing states?

**Suggested Answers:**

1. **Three publications**, corresponding to three target listeners; there are only **two receiving modules**, `fulfillment` and `loyalty`.
2. The two publications for `reserveStock` and `addPoints` completed; `createShipment` is incomplete and needs retry evaluation.
3. Because incomplete publications can include newly created or actively processing records. Detailed status depends on version.
4. No. A record may have been deleted after success, or it may be absent due to configuration, registration, or rollback reasons.
5. One event has multiple publication IDs, whereas `eventId` can represent the same business event across redeliveries; deduplication policies must match business semantics.
6. Include `ApplicationModules.verify()` architecture tests, `PublishedEvents` publication tests, integration tests with real listeners and the registry, and failure/rollback/retry/idempotency tests.

## 12. Checklist When Verifying Publication Targets

- [ ] Identify the source event and **all transactional listeners** matching it.
- [ ] Distinguish the number of receiving modules from the number of target listeners.
- [ ] Use `getTargetIdentifier()` to identify the **target** of a `TargetEventPublication`; do not guess from payload names.
- [ ] Distinguish `orderId`, `eventId`, `publicationId`, and `PublicationTargetIdentifier`.
- [ ] Verify your Spring Modulith version before using `Status`, attempts, staleness, or `ABANDONED`.
- [ ] Understand `UPDATE`, `DELETE`, and `ARCHIVE` completion modes before writing assertions.
- [ ] Test that completing a selected target leaves other unprocessed targets incomplete.
- [ ] Test events published in genuinely committed transactions; rollbacks must not leave invalid durable publications.
- [ ] Test listener side effects in the database, not just publication status.
- [ ] Ensure idempotency and a retry workflow; do not automatically resubmit work still in progress.
- [ ] Ensure event types belong to exposed APIs; run `ApplicationModules.verify()` in CI.
- [ ] Run module tests, registry integration tests, and retry tests through CI quality gates.

**Key takeaway:** A publication target is a **destination listener**, and `COMPLETED` status is the outcome **specific to delivering the event to that listener**. A single successfully published event can still leave multiple publications in different states. Verify targets, completion modes, side effects, and module boundaries before concluding an event flow is complete.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication registry, completion modes, and lifecycle.
- [EventPublication API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventPublication.html): publication ID, event, completion date, status.
- [TargetEventPublication API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/TargetEventPublication.html): `getTargetIdentifier()`.
- [PublicationTargetIdentifier API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/PublicationTargetIdentifier.html): `of(String)`, `getValue()`.
- [EventPublicationRegistry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html): querying incomplete, storing, and completing publications.

> Compatibility note: Detailed `EventPublication.Status` states were introduced in Spring Modulith 2.0; `ABANDONED` in 2.2. Check your application's version before applying API examples.
