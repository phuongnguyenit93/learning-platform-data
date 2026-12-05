# Tracking Publications with EventPublicationRegistry

## 1. What Problem Does EventPublicationRegistry Solve?

In Spring Modulith, a module can publish an event via `ApplicationEventPublisher.publishEvent(...)` for other modules to process after the business transaction commits. However, **publishing successfully does not mean every listener processed it successfully**. A listener might hit a database error, time out, lose connection to an external service, or the application might shut down before an asynchronous listener even starts running.

`EventPublicationRegistry` is the Spring Modulith component used to **track event publications to specific transactional listeners**. When configured with durable persistence, the registry records each publication inside the source business transaction and tracks when the listener completes. This gives the system a foundation to detect incomplete publications and apply a reprocessing policy.

**Distinguish three concepts:**

| Concept | Question answered | Evidence |
| --- | --- | --- |
| **Event published** | Which payload did the use case pass to `publishEvent`? | Call site or `PublishedEvents` in a module test. |
| **Publication tracked** | Is there a record for the event targeted at a specific listener? | Event Publication Registry and its configured store. |
| **Listener completed** | Did the target listener succeed and update the publication state? | Registry state **combined with** business processing results. |

Suppose the `orders` module publishes `OrderPlaced`, and both `inventory` and `notifications` listen using transactional listeners. A single `publishEvent` call can create **two independent publications**: one for the inventory listener and one for the notification listener. Inventory succeeding does not automatically mark the notification publication as completed.

This is central to the **SPRING_MODULITH_VERIFICATION_TESTING** module: verifying architectural boundaries with `ApplicationModules`, testing event publication and consumption with `@ApplicationModuleTest`, integrating databases, and putting publication checks into CI quality gates to prevent regressions.

### Learning Objectives

After this lesson, you can:

1. Describe how the registry records events **per listener**, not just per event type.
2. Distinguish pending, processing, completed, failed, and resubmittable publications.
3. Set up registry persistence and understand the effects of transaction commits and rollbacks.
4. Use `EventPublicationRegistry` to observe incomplete publications; distinguish observation APIs from resubmission APIs.
5. Test publication success, failure, rollback, retries, and idempotency.
6. Combine boundary tests with integration tests in CI and operational monitoring metrics.

## 2. How Does the Registry Work?

In a typical flow:

1. `OrderService.place(...)` opens a transaction, persists the order, and publishes `OrderPlaced`.
2. The registry identifies matching transactional listeners and writes **one publication per target listener** within the source transaction.
3. If the source transaction rolls back, the publication records in that transaction also roll back; `AFTER_COMMIT` listeners are not triggered.
4. If the commit succeeds, listeners are allowed to run according to their transaction phase, potentially asynchronously.
5. When a listener succeeds, the registry marks it completed. If the listener fails, the publication retains its metadata so it can be identified and retried under the configured policy.

~~~mermaid
sequenceDiagram
    participant API as Client
    participant Orders as orders.OrderService
    participant DB as Business DB
    participant Registry as EventPublicationRegistry
    participant Inventory as inventory.Listener
    participant Notification as notifications.Listener

    API->>Orders: place(orderId)
    Orders->>DB: Save order (source transaction)
    Orders->>Registry: publishEvent(OrderPlaced)
    Registry->>DB: Persist publications for 2 listeners
    Orders->>DB: COMMIT
    par Two listeners process independently
        Registry-->>Inventory: Deliver event after commit
        Inventory-->>Registry: Success, mark completed
    and
        Registry-->>Notification: Deliver event after commit
        Notification-->>Registry: Error, publication remains pending
    end
~~~

The diagram illustrates a success path and a failure path; it does not guarantee both listeners execute concurrently in every configuration. Events are dispatched by Spring's mechanism; the registry **records and coordinates publication lifecycles**, rather than acting as a standalone message broker.

### 2.1. Each Record Is an Event-and-Target Pair

A publication is typically associated with:

- **Publication identifier**: a unique ID for the event delivery record.
- **Event/payload**: the business data to deliver to the listener.
- **Target identifier**: the identifier of the target listener.
- **Publication timestamp** and completion/status details.

For the same `OrderPlaced(orderId)`:

| Publication ID (illustrative) | Event | Target listener | Outcome |
| --- | --- | --- | --- |
| `pub-A` | `OrderPlaced(O-42)` | `inventory` | Completed |
| `pub-B` | `OrderPlaced(O-42)` | `notifications` | Failed or incomplete |

The IDs in the table are for explanation only. In the actual API, publication identifiers are `UUID`s; the displayed target name depends on how Spring Modulith identifies the listener. **A publication ID does not replace a business event ID**: the same event can have multiple publications for multiple targets.

### 2.2. Which Listeners Does the Registry Track?

Under Spring Modulith's default configuration, listeners annotated (directly or via meta-annotation) with `@TransactionalEventListener` are eligible for publication tracking. `@ApplicationModuleListener` also follows this transactional listener model. A plain `@EventListener` is **not automatically** tracked by the registry as a transactional listener.

You can customize the annotation that triggers the registry using the property:

~~~properties
spring.modulith.events.registry-trigger-annotation=org.springframework.modulith.events.ApplicationModuleListener
~~~

**Use this configuration only when you want to restrict which listeners are tracked.** If you select only `@ApplicationModuleListener`, other `@TransactionalEventListener` methods may not be recorded by the registry. Check your Spring Modulith version and application event policy before changing it.

## 3. Preparing the Application and Persistence for the Registry

To persist records durably, the application needs both Spring Modulith's event infrastructure and an appropriate persistence/serialization implementation. Spring Modulith starters for several storage technologies include:

| Technology | Starter | Notes |
| --- | --- | --- |
| JDBC | `spring-modulith-starter-jdbc` | Persists publications via JDBC; also works in applications using JPA. |
| JPA | `spring-modulith-starter-jpa` | Uses JPA-based persistence. |
| MongoDB | `spring-modulith-starter-mongodb` | Requires appropriate transaction configuration; MongoDB transactions require a replica set. |
| Neo4j | `spring-modulith-starter-neo4j` | Uses Spring Data Neo4j repositories. |

Gradle example with JDBC:

~~~groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
~~~

This example assumes dependency versions are managed via the Spring Modulith BOM / Spring Boot and that a datasource, transaction manager, and driver are already configured. Merely adding the dependency does not automatically provision a ready database.

For the JDBC starter, verify that the publication schema is created properly. The application can leave default schema initialization enabled or manage DDL with Flyway/Liquibase. For example, if migrations manage the schema manually:

~~~properties
spring.modulith.events.jdbc.schema-initialization.enabled=false
~~~

Disable schema initialization only when **migrations already create the exact required structure**; otherwise, persisting publications will fail.

### 3.1. Why Must the Registry Participate in the Source Transaction?

If saving the order succeeds yet no publication is durably persisted, the system can lose information needed for downstream processing. If the order rolls back yet the publication remains, a listener may process a business event that never committed.

In Spring Modulith's registry model, the publication record is persisted in the same business transaction when properly configured. When the transaction rolls back, the publication record rolls back as well. This is a major benefit of publishing events **inside** the transaction and using a persistent event registry.

**Limitation:** the registry does not merge all listener side effects into a single transaction. `orders`, `inventory`, and `notifications` can commit separate transactions; network or broker side effects are also subject to their own acknowledgment and retry models.

### 3.2. Payloads Must Be Serializable and Deserializable

Durable publications typically store events in serialized form. A simple data-only Java record payload:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {}
~~~

is far more suitable than placing JPA entities, Hibernate lazy proxies, Spring beans, or database connections inside an event. Test round-trip serialization using the exact `EventSerializer` used in the application. Common starters use a Jackson-based serializer per Spring Modulith documentation; if the application configures a custom serializer or complex date/time/value-object types, test that configuration explicitly.

Do not treat a Java object successfully reaching an in-JVM listener as proof that it will serialize and deserialize cleanly after a restart.

## 4. Module Example: orders, inventory, and notifications

Assume `ShopApplication` is in `com.example.shop`, and Spring Modulith detects modules from direct sub-packages:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── events
│       ├── OrderPlaced.java
│       └── package-info.java
├── inventory
│   ├── InventoryListener.java
│   └── package-info.java
└── notifications
    ├── NotificationListener.java
    └── package-info.java
~~~

### 4.1. Exposing the Event Type via a Named Interface

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `inventory/package-info.java` (the `notifications` module can declare the same):

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.inventory;
~~~

As a result, `inventory` is permitted to import `OrderPlaced` from `orders`'s `events` API without accessing the source module's internal services or repositories. `EventPublicationRegistry` **does not replace** these module boundary rules.

### 4.2. Source Module Publishes the Event Inside a Transaction

File `orders/OrderService.java`:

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

    private final ApplicationEventPublisher publisher;
    private final OrderRepository orders;

    public OrderService(ApplicationEventPublisher publisher,
                        OrderRepository orders) {
        this.publisher = publisher;
        this.orders = orders;
    }

    @Transactional
    public void place(UUID orderId) {
        orders.save(new OrderEntity(orderId));
        publisher.publishEvent(new OrderPlaced(orderId, Instant.now()));
    }
}
~~~

`OrderEntity` and `OrderRepository` are **internal classes required in a real application**, omitted here to focus on the registry. The snippet assumes the repository persists the entity and all transaction/JPA constraints are configured.

The source module does not need to call `registry.store(...)` manually in the use case: the registry integrates with Spring Modulith's event publication mechanism and automatically identifies tracked transactional listeners.

### 4.3. Target Listeners

File `inventory/InventoryListener.java`:

~~~java
package com.example.shop.inventory;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {

    private final InventoryReservationService reservations;

    InventoryListener(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveFor(event.orderId());
    }
}
~~~

Here `InventoryReservationService` is an internal bean of `inventory` (definition omitted) that updates inventory data. `@ApplicationModuleListener` provides transactional listener, asynchronous execution, and new-transaction semantics for processing. If the service throws an exception and it is not swallowed here, the invocation is treated as failed for registry tracking.

The `notifications` listener is similar but might invoke an email service, and **requires an idempotency policy** because retries could send duplicate emails. Each listener has an independent publication for the same event.

### 4.4. Always Run Architecture Tests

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

`ApplicationModules.verify()` checks static dependencies between modules. It catches violations such as `inventory` importing an internal repository from `orders`, yet **does not prove** that the registry persisted publications or that listeners processed them successfully.

## 5. Publication Lifecycle and Observable States

Versions prior to Spring Modulith 2.0 primarily described **incomplete** and **completed** publications; state representations or APIs may vary across versions. **Starting in Spring Modulith 2.0**, `EventPublication.Status` supports a richer lifecycle:

| Status | Operational meaning | What to monitor |
| --- | --- | --- |
| `PUBLISHED` | Publication has been persisted and is waiting or about to be processed. | Records waiting too long may signal listeners are not picking up work. |
| `PROCESSING` | Listener has begun processing. | If stuck for long, an appropriate staleness detection policy is needed. |
| `COMPLETED` | Listener finished successfully and publication was marked complete. | Latency from publish to complete; data cleanup policy. |
| `FAILED` | Invocation failed or publication was marked stale. | Root cause error, attempt count, retry eligibility. |
| `RESUBMITTED` | Failed publication was resubmitted for processing. | Resubmission count, potential for duplicate side effects. |
| `ABANDONED` *(since 2.2)* | System or policy intentionally stopped further processing of a failed publication. | Requires investigation or operational intervention; **do not** treat as completed. |

~~~mermaid
stateDiagram-v2
    [*] --> PUBLISHED: Persist publication
    PUBLISHED --> PROCESSING: Listener starts
    PROCESSING --> COMPLETED: Success
    PROCESSING --> FAILED: Failure
    FAILED --> RESUBMITTED: Retry allowed
    RESUBMITTED --> PROCESSING: Reprocess
    PUBLISHED --> FAILED: Marked stale
    PROCESSING --> FAILED: Marked stale
    FAILED --> ABANDONED: Abandon policy (2.2+)
~~~

The diagram illustrates major transitions and does not represent every optimization or completion mode option. Newer statuses and error/staleness marking depend on the **Spring Modulith version** in use.

### 5.1. Incomplete Does Not Mean Failed

An incomplete publication might be queued, actively processing, or in error. If you publish an event and immediately call `findIncompletePublications()`, the result can include listeners that are **still running normally**. Never blindly retry all incomplete publications immediately, as doing so can trigger concurrent or duplicate execution.

Starting with Spring Modulith 2.0, details such as `getStatus()`, `getCompletionAttempts()`, and `getLastResubmissionDate()` help distinguish these cases. Apply age thresholds, status filters, and resubmission policies rather than looking solely at the incomplete count.

### 5.2. How Are Completed Publications Stored?

Spring Modulith provides completion modes:

| Mode | Behavior upon completion | Impact on monitoring |
| --- | --- | --- |
| `UPDATE` (default) | Sets completion timestamp on the record. | Allows querying completed history; requires purge/archive policy to prevent unbounded table growth. |
| `DELETE` | Deletes the publication record upon completion. | Cannot infer "there was never a publication" just because no completed record is found. |
| `ARCHIVE` | Moves/copies completed records to an archive store. | Retains data for analysis but requires capacity and query management. |

Example choosing less history retention:

~~~properties
spring.modulith.events.completion-mode=delete
~~~

This is an operational decision that must align with audit/monitoring requirements. With `DELETE`, you cannot test "completed" by searching for a completed record in the main table.

## 6. Direct Observation with EventPublicationRegistry

The `org.springframework.modulith.events.core.EventPublicationRegistry` interface provides observation methods such as:

- `findIncompletePublications()`: retrieves incomplete publications.
- `findIncompletePublicationsOlderThan(Duration)`: filters incomplete publications older than a given duration threshold.
- `markCompleted(event, targetIdentifier)`: API to mark completion by event/target.
- `deleteCompletedPublicationsOlderThan(Duration)`: mechanism to purge completed records.

Lower-level APIs such as `store(...)`, `markCompleted(...)`, or state transitions are mainly used by the **registry infrastructure** during normal event flows. Business code should not manually mark publications completed without actually performing the side effect, as that hides publications that need reprocessing.

Example of a **read-only** diagnostic component:

~~~java
package com.example.shop.diagnostics;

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

    private PendingPublication toView(TargetEventPublication publication) {
        return new PendingPublication(
                publication.getIdentifier(),
                publication.getTargetIdentifier().toString(),
                publication.getEvent().getClass().getSimpleName(),
                publication.getPublicationDate());
    }

    record PendingPublication(
            UUID publicationId,
            String target,
            String eventType,
            Instant publishedAt
    ) {}
}
~~~

This snippet demonstrates querying **old incomplete publications**, without retrying them automatically. `PendingPublication` intentionally avoids returning the full payload, because events may contain business data unsuitable for monitoring APIs. If you expose a dashboard or endpoint, add authorization and restrict exposed information.

### 6.1. Monitoring Detailed Status in Spring Modulith 2.0+

In versions supporting `EventPublication.Status`, you can inspect:

~~~java
registry.findIncompletePublications().forEach(publication -> {
    var status = publication.getStatus();
    var attempts = publication.getCompletionAttempts();
    var target = publication.getTargetIdentifier();

    // Forward aggregated metrics to an authorized metrics/logging system.
    System.out.printf("%s attempts=%d target=%s%n",
            status, attempts, target);
});
~~~

This snippet sits inside a service/bean that already has a `registry` field, not a complete Java file. `getStatus()` and newer lifecycle properties must be checked against your project's Spring Modulith version; do not apply 2.x code blindly to 1.x projects.

### 6.2. What the Registry Does Not Tell You Automatically

- **It does not identify the "source module" from the event package**: you must inspect where `publishEvent` is called.
- **It does not prove downstream data is business-correct** just because a callback finished; a listener can technically succeed while miscalculating inventory quantities.
- **It does not prove emails or broker messages were delivered exactly once**; an external side effect can occur right before the process crashes prior to marking completion.
- **It does not replace distributed tracing**: the registry tracks publications to listeners, not the end-to-end trace of every request.
- **It does not automatically cover every `@EventListener`**: registration scope depends on listener type and trigger annotation configuration.

## 7. Handling Incomplete Publications and Retries

Spring Modulith provides application-level abstractions for managing publications:

| API | Role |
| --- | --- |
| `EventPublicationRegistry` | Manipulate and query publication records at the registry level. |
| `IncompleteEventPublications` | Resubmit incomplete publications by criteria/age. |
| `CompletedEventPublications` | Inspect and clean up completed publications. |
| `FailedEventPublications` *(since 2.0)* | Specifically resubmit publications in failed status. |
| `AbandonedEventPublications` *(since 2.2)* | Inspect and manage abandoned publications. |

Example of conditional resubmission, meant for a **controlled operational job**, not invoked automatically on every business API call:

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

    void resubmitOldPublications() {
        incomplete.resubmitIncompletePublicationsOlderThan(
                Duration.ofMinutes(15));
    }
}
~~~

**Note:** the example above shows the API, not a recommendation to run it unconditionally in every environment. Consider publications currently still processing, load, instance count, duplicate-delivery risk, and downstream tolerance for retries.

Starting in Spring Modulith 2.0, you can selectively resubmit `FAILED` publications via `FailedEventPublications` with `ResubmissionOptions` to cap batch sizes, minimum age, and filter predicates. Starting in 2.2, `ABANDONED` status covers failures that the system decides not to keep resubmitting. **Never equate `ABANDONED` with `COMPLETED`**.

### 7.1. Should You Enable Republish on Restart?

The property:

~~~properties
spring.modulith.events.republish-outstanding-events-on-restart=true
~~~

enables automatic republishing of outstanding publications on application startup via Spring Modulith's mechanism. Its default is `false`. In multi-instance deployments, a newly started instance may see publications currently being processed by another instance, so enabling this unconditionally can cause duplicates. Design recovery policies around your deployment topology and ensure idempotent consumers.

### 7.2. Stale Publications and Error States

Starting in Spring Modulith 2.0, a Staleness Monitor can transition publications stuck too long in `PUBLISHED`, `PROCESSING`, or `RESUBMITTED` to `FAILED` based on configured thresholds. Default staleness thresholds are not automatically active if their duration is zero. Enable the monitor only after defining sensible processing durations and handling false positives.

Examples worth tracking in production: count of `FAILED` publications, age of the oldest incomplete publication, retry counts, completed publications over time, and completion duration per listener. These metrics are far more informative than a bare "incomplete" count.

## 8. Why Is Idempotency Needed?

Consider an email-sending listener:

1. The listener receives `OrderPlaced` and calls the email provider; the email is sent.
2. The process crashes **before** the registry marks the publication completed.
3. Recovery resubmits the publication. The listener sends the email a second time.

The registry records publications and supports reprocessing, yet **cannot by itself guarantee external side effects happen exactly once**. Whenever a side effect is not atomic with marking completion, an "acknowledgment gap" exists.

Ways to reduce risk:

- Give events a unique `eventId` that stays stable across resubmissions; do not generate a fresh event ID inside the listener.
- Have the listener store a `processed_event` table or unique business key within the same transaction as its database updates.
- For external APIs, pass an idempotency key if supported by the partner.
- Mark processing complete only after the side effect and corresponding acknowledgment occur as designed.
- Configure bounded/monitored retries; unrecoverable failures must enter operational workflows.

Conceptual example for database-backed logic:

~~~java
@Transactional
public void reserveOnce(OrderPlaced event) {
    if (processedEventIds.existsById(event.eventId())) {
        return;
    }

    // Update inventory and store processing marker in the same transaction.
    reservations.reserve(event.orderId());
    processedEventIds.save(new ProcessedEvent(event.eventId()));
}
~~~

This snippet is **illustrative code**: to use it, `OrderPlaced` must add an `eventId`, and the corresponding repository/entity must be implemented. Checking `existsById` before `save` alone does not fully prevent races under concurrent consumers; use a unique constraint with appropriate conflict handling.

## 9. Testing the Publisher: @ApplicationModuleTest + PublishedEvents

Place the test in package `com.example.shop.orders` to verify the publishing module's use case:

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
class OrderEventTests {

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

This test proves that `orders.place(id)` published the expected event type and payload; it **does not prove** that the registry persisted a publication for `inventory`, because a module test under the default scope may not bootstrap listeners in other modules.

`@ApplicationModuleTest` is ideal for testing individual module behavior. To test the registry interacting with **all target listeners, databases, and transactions**, you generally need an integration test containing those listeners in the application context.

## 10. Integration Test: Verifying the Registry Actually Tracks Publications

To verify persistence and lifecycle behavior, prepare:

- Registry starter and test database with transaction semantics matching production.
- Target listeners loaded into the test context.
- Isolated fixtures between tests so old publication rows do not cause false duplicates.
- Tests **without** an outer `@Transactional` annotation that automatically rolls back if you want to verify committed publications.

### 10.1. Testing That a Failed Publication Remains Persisted

The example below intentionally registers a transactional listener that **always throws an exception** for a test-only event. This tests the registry's ability to retain an incomplete delivery record. The snippet assumes a database and registry starter configuration; if `ShopApplication` is present in the codebase, `@SpringBootTest` will locate the application configuration class.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Import(PublicationRegistryIntegrationTests.TestListeners.class)
class PublicationRegistryIntegrationTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired EventPublicationRegistry registry;

    record ProbeEvent(UUID id) {}

    @Test
    void committedEventCanLeaveAnIncompletePublication() {
        UUID id = UUID.randomUUID();
        var transaction = new TransactionTemplate(transactionManager);

        try {
            transaction.executeWithoutResult(
                    status -> publisher.publishEvent(new ProbeEvent(id)));
        } catch (IllegalStateException expected) {
            // Listener intentionally fails in AFTER_COMMIT; the business
            // transaction already committed before the callback ran.
        }

        assertThat(registry.findIncompletePublications())
                .anyMatch(publication ->
                        publication.getEvent() instanceof ProbeEvent event
                                && event.id().equals(id));
    }

    @Test
    void rollbackDoesNotPersistPublication() {
        UUID id = UUID.randomUUID();
        var transaction = new TransactionTemplate(transactionManager);

        transaction.executeWithoutResult(status -> {
            publisher.publishEvent(new ProbeEvent(id));
            status.setRollbackOnly();
        });

        assertThat(registry.findIncompletePublications())
                .noneMatch(publication ->
                        publication.getEvent() instanceof ProbeEvent event
                                && event.id().equals(id));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestListeners {

        @Bean
        FailingListener failingListener() {
            return new FailingListener();
        }
    }

    static class FailingListener {

        @TransactionalEventListener
        public void on(ProbeEvent event) {
            throw new IllegalStateException("Simulated downstream failure");
        }
    }
}
~~~

This integration test pattern focuses on mechanics and should be adapted to your project's Spring Modulith version, event serialization, and transaction manager exception propagation behavior. Do not annotate the test class with `@Transactional`, as Spring Test may roll back the transaction. A listener intentionally throwing an exception may be logged or propagated to the caller depending on configuration; observing the remaining publication is the primary assertion.

If using asynchronous `@ApplicationModuleListener`, **wait on conditions** before asserting, since callbacks may not have run yet. On timeouts, distinguish "listener has not started" from "listener failed" to avoid flaky tests.

### 10.2. Testing Completion and Side Effects

A passing test should verify **both**:

1. The listener's side effect exists in the receiving module's database.
2. The corresponding publication is no longer in the incomplete set, or has completed status under the configured completion mode.

Example assertion snippet for an async listener, assuming the event was published and `reservations`, `registry`, and `orderId` are available:

~~~java
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(reservations.existsByOrderId(orderId)).isTrue());

await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(registry.findIncompletePublications())
                        .noneMatch(publication ->
                                publication.getEvent() instanceof OrderPlaced e
                                        && e.orderId().equals(orderId)));
~~~

This is an **assertion snippet** requiring Awaitility and the corresponding variables/beans. The second assertion alone **does not prove** the registry ever had the publication: a thorough test suite should verify persistence configuration and publication creation timing, e.g., by holding a test listener at a latch to capture an incomplete snapshot before letting it proceed.

### 10.3. Testing Retries and Idempotency

A high-value test scenario:

1. Configure the listener to fail cleanly on the first delivery.
2. Assert the registry retains an incomplete publication (or `FAILED` in versions that support it).
3. Re-enable listener success and invoke the resubmission API for that publication or group.
4. Wait for the publication to complete and assert accurate downstream data.
5. Replay the event via the retry mechanism once more to verify side effects are not duplicated.

Retain the event long enough that the registry can still deserialize it; if the payload schema evolves, tests should cover deserializing prior versions after deployment. This verification is far more meaningful than merely asserting `resubmit...` throws no exception.

## 11. Monitoring Publications in Operations

The registry is a rich source for metrics/alerts, provided measurements are clearly defined:

| Metric / view | Meaning | Alert to consider |
| --- | --- | --- |
| Incomplete publications per listener | Backlog per consumer. | Steady growth on one listener while publishing rate is normal. |
| Age of oldest incomplete publication | Potential stuck publication. | Exceeding business SLA threshold. |
| Success / failure rate | Downstream listener stability. | Error spike after a deployment. |
| Resubmissions / completion attempts | Retry pressure and recurring errors. | Repeated attempts making no progress. |
| Time from publish to complete | Event processing latency. | Prolonged delay causing cross-module state drift. |
| Unpurged completed records | Storage footprint. | Registry table growing unbounded under `UPDATE` mode. |

When configured with `completion-mode=DELETE`, measure success counts through metrics/logs because completed records are deleted. Avoid logging full payloads containing personal data, tokens, or sensitive fields.

### 11.1. Special Considerations in Multi-Instance Deployments

One instance may be actively processing a publication while another instance also sees the incomplete record. Do not automatically resubmit all incomplete records from every instance or enable republish on restart without accounting for concurrency. In versions with detailed lifecycles, `PROCESSING` status and staleness policies help distinguish active work from stuck work, yet duplicate processing must still be guarded with idempotency.

### 11.2. Registry vs. Brokers / Outbox

The registry tracks publications to transactional listeners inside the application. When externalizing events to Kafka/AMQP/JMS via Spring Modulith mechanisms, broker dispatch can be implemented through transactional listeners tracked by the registry. However, **the registry is not a broker**, does not provide global ordering, and does not guarantee an external consumer processed a message simply because a broker publish call succeeded.

If requirements demand advanced outbox guarantees, evaluate the specific outbox mechanism and test it against your deployment architecture; do not treat all event publication patterns as equivalent.

## 12. CI Quality Gates: Checking Both Architecture and Publications

CI checks for the `SPRING_MODULITH_VERIFICATION_TESTING` module should combine:

| Test group | Goal | Failure signal |
| --- | --- | --- |
| **Architecture test** | `ApplicationModules.verify()` prevents internal access and cycles. | `inventory` imports an internal repository from `orders`. |
| **Module publication test** | `@ApplicationModuleTest` + `PublishedEvents` verifies source event/payload. | Service forgets to publish `OrderPlaced`. |
| **Transaction integration test** | Registry records publications on commit and does not retain records on rollback. | Rollback still leaves a pending publication. |
| **Listener completion test** | Successful listener creates side effect and registry records completion. | Listener processes event while publication stays incomplete, or vice versa. |
| **Failure/recovery test** | Downstream error leaves publication retryable; resubmission and idempotency work. | Event lost after error or duplicated side effects. |
| **Serialization test** | Payload can be persisted, deserialized, and re-delivered. | Deserialization fails after payload changes. |

CI should run the project's standard test tasks and fail whenever any required check fails. For database-backed tests, use schema and transaction semantics matching production; for async listeners, wait on conditions with timeouts and isolate fixtures. Do not rely on fixed `Thread.sleep` calls or assume `verify()` alone proves the registry works.

**What `ApplicationModules.verify()` does not prove:** that a publication was persisted, that listeners can execute after commit, that completion updates committed, or that events deserialize after restart. Those are integration/runtime concerns and must be tested separately.

## 13. Scenario Exercise

The `billing` module publishes `InvoicePaid` inside a transaction. Two independent listeners exist:

- `reporting`: updates reports successfully.
- `email`: sends notifications, fails with a timeout on the first attempt.

The application uses the database-backed registry and `@ApplicationModuleListener` listeners. Answer:

1. Why can a single `InvoicePaid` create two publications?
2. When the source transaction rolls back, do publications written in that transaction persist durably?
3. When `reporting` completes but `email` fails, how should the registry reflect the difference?
4. Why might an incomplete publication not necessarily be `FAILED`?
5. If the email was actually sent yet the process crashed before marking completed, how do you reduce the risk of duplicate emails on retry?
6. Is a `PublishedEvents` test in `billing` enough to prove `email` will retry after a restart?

**Suggested Answers:**

1. The registry tracks **each event delivery to a target listener**, so one event with multiple transactional listeners produces multiple publications.
2. No, if the registry persists within the source transaction, rollback rolls back the publication records as well.
3. `reporting`'s publication completes; `email`'s publication remains incomplete or is recorded as failed depending on version/lifecycle.
4. It may have just been created or still be processing normally. Inspect age and status rather than retrying blindly.
5. Use a stable event ID, idempotency key, processing log, or appropriate deduplication on the email provider/consumer side.
6. No. `PublishedEvents` only proves event publication; you need integration tests with durable registry persistence, serialization, listeners, recovery, and real data.

## 14. Production Readiness Checklist

- [ ] Events are published from the right source module and within the business transaction when publication must tie to commit.
- [ ] Payloads are immutable public contracts, serializable/deserializable, and free of internal entities or proxies.
- [ ] Registry starter, persistence, schema, and transaction manager are configured correctly.
- [ ] Tracked listeners fall under the configured trigger annotation scope.
- [ ] `@NamedInterface`/`allowedDependencies` architecture and `ApplicationModules.verify()` tests are in place.
- [ ] `PublishedEvents` tests exist in publishing modules and registry integration tests run in a context with listeners.
- [ ] Tests cover commit, rollback, failure, completion, resubmission, and idempotency.
- [ ] Backlog/age alerts are defined per target, without treating every incomplete record as failed.
- [ ] Completion mode and purge/archive policies match storage and audit requirements.
- [ ] For multi-instance deployments, recovery handles concurrency and duplicate execution safely.
- [ ] If using a broker/outbox, broker-send confirmation is distinguished from end-consumer acknowledgment.
- [ ] Required checks run in CI quality gates to prevent regressions.

**Key takeaway:** `EventPublicationRegistry` tracks **each event delivery to a transactional listener**, showing which publications have completed and which still require handling. It adds reliability to Spring Modulith's event mechanism, while final correctness must still be confirmed through **transactions, business data, idempotency, and integration tests**.

### Reference Documentation

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): registry mechanics, lifecycle, persistence, recovery, and completion modes.
- [EventPublicationRegistry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html): methods for querying and managing publications.
- [EventPublication API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventPublication.html): publication properties and statuses across supported versions.

> Compatibility note: Lifecycle sections involving `Status`/`FailedEventPublications` are based on Spring Modulith 2.0+; `ABANDONED` is based on 2.2+. Verify your application's version before adopting newer APIs or properties.
