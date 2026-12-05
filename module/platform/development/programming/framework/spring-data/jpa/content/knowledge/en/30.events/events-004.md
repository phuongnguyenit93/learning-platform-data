# Using AbstractAggregateRoot when appropriate for the domain model

`AbstractAggregateRoot` is a Spring Data utility class that lets an aggregate record domain events and lets the repository infrastructure publish those events. It fits when an event is the outcome of a meaningful business behavior, such as an enrollment transitioning from pending to confirmed.

This class does not automatically turn every entity into a well-designed aggregate. Nor does it store events into a table, emit them to a message broker, or guarantee consumers processed them successfully.

This lesson uses Java 17, Spring Boot 3, Spring Data JPA 3.5, and standard imperative transactions. The focus is choosing the right place to use this utility, understanding event-publication timing, and avoiding confusion with commit or durable delivery mechanisms.

## 1. Starting from business behavior

An aggregate root is the entry point for executing changes that must preserve invariants within the aggregate's boundary. The root decides whether an action is permitted and coordinates related state inside that boundary.

For example, a course enrollment has states:

```text
PENDING -> CONFIRMED
PENDING -> CANCELLED
```

The `confirm` behavior differs from setting a field to an arbitrary value:

- It knows which states are allowed to be confirmed.
- It knows how repeated calls must be handled.
- It can record an `EnrollmentConfirmed` event when the transition occurs.

An event in this model expresses a business fact that happened in the current unit of work. Whether the transaction commits and whether external effects are executed are steps to design next.

If an entity only performs simple CRUD and has no behavior needing to emit domain events, there is no automatic reason for it to extend `AbstractAggregateRoot`.

## 2. What does this utility class actually do?

Commonly used API:

| Method | Role |
| --- | --- |
| `registerEvent(event)` | Adds an event to the pending list and returns that event |
| `andEvent(event)` | Adds an event and returns the aggregate to support chaining |
| `domainEvents()` | Exposes the held events |
| `clearDomainEvents()` | Clears the held event list |
| `andEventsFrom(aggregate)` | Adds events from an aggregate of the same type per API |

`AbstractAggregateRoot` uses the `@DomainEvents` and `@AfterDomainEventPublication` mechanisms. It holds an event list in memory; the repository reads this list and invokes the cleanup callback in the standard publication flow. [AbstractAggregateRoot API](https://docs.spring.io/spring-data/data-commons/docs/current/api/org/springframework/data/domain/AbstractAggregateRoot.html).

You do not need to redeclare those two annotations yourself when using the base class in the standard way.

More importantly, this class does not provide:

- IDs or ID generation.
- New-entity detection in place of JPA.
- Transactions for domain behavior.
- An event-store table.
- Durable retries or consumer acknowledgments.
- Exactly-once delivery.

## 3. Three points in time that must be distinguished

```mermaid
sequenceDiagram
    participant S as Service
    participant A as Enrollment
    participant R as Repository proxy
    participant L as Spring listener
    participant T as Transaction

    S->>A: confirm(time)
    A->>A: đổi trạng thái và registerEvent
    S->>R: save(aggregate)
    R->>L: phát application event
    R->>A: dọn danh sách sau publication
    S->>T: hoàn tất đơn vị công việc
    T->>T: commit hoặc rollback
```

The diagram assumes the service already has an encompassing outer transaction.

### Recording

`registerEvent` only adds the event to the object's list. It does not invoke listeners immediately on that line.

### Publication

When calling a supported repository method, Spring Data retrieves events from the aggregate and feeds them into Spring's application event mechanism.

### Transaction completion

An event having been pushed into the application event system does not mean the transaction has committed. Listeners may execute immediately or wait for a phase, depending on annotations and configuration.

If you need to react only after data commits, choose a listener with corresponding semantics.

## 4. Events should be compact snapshots

Illustrative event:

```java
package com.example.learning;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentConfirmed(
    UUID eventId,
    UUID enrollmentId,
    Long learnerId,
    Long courseId,
    Instant occurredAt
) {
}
```

Fields carry enough data for receivers to understand what happened without holding onto the entity itself.

Do not put into events:

- Entities with lazy collections that listeners would access after the transaction.
- EntityManager or repositories.
- HTTP requests/sessions.
- Mutable objects that will keep changing after recording.
- The entire aggregate graph just so listeners can dig out a few fields.

A record is immutable at the level of its component references; the types used here also suit snapshots. If a record contains a mutable List, defensive copying is still required.

`eventId` aids event identification. Having this field alone does not make consumers idempotent; receivers still need a recording and deduplication mechanism if retries occur.

## 5. Aggregate root for course enrollment

Status:

```java
package com.example.learning;

public enum EnrollmentStatus {
    PENDING,
    CONFIRMED,
    CANCELLED
}
```

Aggregate:

```java
package com.example.learning;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import org.springframework.data.domain.AbstractAggregateRoot;

@Entity
@Table(name = "enrollments")
public class Enrollment
        extends AbstractAggregateRoot<Enrollment> {

    @Id
    private UUID id;

    @Version
    private Long version;

    @Column(nullable = false)
    private Long learnerId;

    @Column(nullable = false)
    private Long courseId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private EnrollmentStatus status;

    protected Enrollment() {
    }

    private Enrollment(
            UUID id,
            Long learnerId,
            Long courseId) {

        this.id = Objects.requireNonNull(id);
        this.learnerId =
            Objects.requireNonNull(learnerId);
        this.courseId =
            Objects.requireNonNull(courseId);
        this.status = EnrollmentStatus.PENDING;
    }

    public static Enrollment request(
            Long learnerId,
            Long courseId) {

        return new Enrollment(
            UUID.randomUUID(),
            learnerId,
            courseId
        );
    }

    public void confirm(Instant occurredAt) {
        Objects.requireNonNull(occurredAt);

        if (status == EnrollmentStatus.CONFIRMED) {
            return;
        }

        if (status != EnrollmentStatus.PENDING) {
            throw new IllegalStateException(
                "Chỉ đăng ký đang chờ mới được xác nhận"
            );
        }

        status = EnrollmentStatus.CONFIRMED;

        registerEvent(
            new EnrollmentConfirmed(
                UUID.randomUUID(),
                id,
                learnerId,
                courseId,
                occurredAt
            )
        );
    }

    public UUID getId() {
        return id;
    }

    public Long getLearnerId() {
        return learnerId;
    }

    public Long getCourseId() {
        return courseId;
    }

    public EnrollmentStatus getStatus() {
        return status;
    }
}
```

Place each public type in its own file and ensure the entity sits inside the application's scan scope.

### Behavior records events only on transition

When already CONFIRMED, `confirm` returns without adding a new event. That is the contract for handling repeated calls in this illustrative model.

It does not prove a distributed system will avoid duplicate processing: two competing transactions, retries after timeout, and delivery errors still require separate mechanisms.

### Do not inject a publisher into the entity

The aggregate uses only `registerEvent`. It does not need to know which listeners exist, how emails are sent, or which broker is used.

Inheritance still introduces a dependency on Spring Data Commons. That is an architectural trade-off to accept deliberately, not a completely framework-independent model.

## 6. Why use pre-assigned UUIDs?

The event is constructed inside `confirm`, so `enrollmentId` is needed at that moment. A UUID assigned when creating the aggregate gives the snapshot a stable ID before the first save.

If using Long IDENTITY, the ID may not exist before persist/INSERT. In that case, do not construct an event with a null ID expecting the payload to update itself after save.

Other options can include a pre-assigned business ID or a more suitable point in time to create events. The decision must be explicit per the model.

### Non-null UUID and new-entity detection

The example has `@Version Long version`. Under Spring Data JPA's default strategy, a null object-typed version lets the new entity be recognized as new even when its ID is already assigned.

If you drop version and keep only a non-null ID, review new-state detection; do not assume every pre-assigned-ID entity is handled by persist. You can use `Persistable` or an appropriate mechanism if the model requires it. [Persisting Entities: State-detection Strategies](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/entity-persistence.html).

`AbstractAggregateRoot` does not implement this decision for you.

## 7. Repository and service using the aggregate

Repository:

```java
package com.example.learning;

import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface EnrollmentRepository
        extends JpaRepository<Enrollment, UUID> {
}
```

Clock for controllable time:

```java
package com.example.learning;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfig {

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }
}
```

Service:

```java
package com.example.learning;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentService {

    private final EnrollmentRepository repository;
    private final Clock clock;

    public EnrollmentService(
            EnrollmentRepository repository,
            Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    @Transactional
    public UUID request(
            Long learnerId,
            Long courseId) {

        Enrollment enrollment =
            Enrollment.request(learnerId, courseId);

        return repository.save(enrollment).getId();
    }

    @Transactional
    public void confirm(UUID enrollmentId) {
        Enrollment enrollment =
            repository.findById(enrollmentId)
                .orElseThrow();

        enrollment.confirm(Instant.now(clock));

        repository.save(enrollment);
    }
}
```

The service coordinates transactions and repositories. The aggregate decides transitions and creates domain events.

The illustrative model has not implemented all enrollment rules such as learner eligibility, seat limits, or duplicate learner/course prevention. Those invariants require constraints and concurrency controls before becoming a complete production use case.

## 8. Why still call save when the entity is managed?

In JPA, mutating a managed entity inside a transaction can be persisted by dirty checking without calling save.

However, Spring Data's domain-event publication mechanism is triggered through supported repository methods, not by watching every field change.

Compare:

```java
@Transactional
public void confirmWithoutSave(UUID id) {
    Enrollment enrollment =
        repository.findById(id).orElseThrow();

    enrollment.confirm(Instant.now(clock));

    // Dirty checking có thể lưu status.
    // Không có lời gọi repository save để phát event.
}
```

with:

```java
@Transactional
public void confirmWithSave(UUID id) {
    Enrollment enrollment =
        repository.findById(id).orElseThrow();

    enrollment.confirm(Instant.now(clock));

    repository.save(enrollment);
}
```

The first case can commit the CONFIRMED status without publishing `EnrollmentConfirmed` through this mechanism. The pending events list remains only on the object and will not be replayed automatically when the entity is reloaded.

Therefore, the save call here plays a real role in the domain event lifecycle, even though JPA does not need it solely for dirty checking.

Do not replace it with an `entityManager.flush()` call and assume it triggered the same repository interceptor.

## 9. Which repository methods trigger publication?

Spring Data documentation lists methods such as `save`, `saveAll`, and delete operations that accept aggregate instances as arguments.

The key point is that the infrastructure needs access to the object holding the events. `deleteById` is not treated as the same event-publication path, because implementations may simply execute a query by ID without having the aggregate instance.

Bulk JPQL/SQL also does not automatically create domain events for each modified row. It does not invoke the `confirm` behavior on each aggregate.

| Write method | Can rely on events registered on the object? |
| --- | --- |
| Call save with aggregate | Yes, per repository mechanism |
| Call saveAll with aggregates | Yes, per supported mechanism |
| Dirty checking only then commit | Does not trigger publication via save |
| Call EntityManager directly | Does not go through repository interceptor |
| Bulk UPDATE | No domain behavior on individual objects |
| deleteById | Do not use as a way to publish events from aggregate instances |

If a deletion behavior needs an event, design loading the aggregate, executing the behavior, and calling the appropriate method rather than assuming all delete APIs are equivalent. [Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/core-domain-events.html).

## 10. Regular listeners vs transaction-bound listeners

A listener logging after commit:

```java
package com.example.learning;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event
    .TransactionPhase;
import org.springframework.transaction.event
    .TransactionalEventListener;

@Component
public class EnrollmentConfirmationLog {

    private static final Logger log =
        LoggerFactory.getLogger(
            EnrollmentConfirmationLog.class
        );

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void on(EnrollmentConfirmed event) {
        log.info(
            "Enrollment confirmed: eventId={}, enrollmentId={}",
            event.eventId(),
            event.enrollmentId()
        );
    }
}
```

The example logs only snapshot data; no lazy-entity access is needed.

### Distinguishing timing

| Listener | Timing under standard configuration |
| --- | --- |
| `@EventListener` | When the application event is published |
| `@TransactionalEventListener(BEFORE_COMMIT)` | Before the transaction commits |
| `@TransactionalEventListener(AFTER_COMMIT)` | After the transaction commits successfully |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | After rollback |

With the default application event multicaster, regular listener execution is synchronous. A custom/async multicaster configuration can change the thread and how errors propagate.

AFTER_COMMIT is the default phase of TransactionalEventListener. If no compatible transaction exists when the event is published, this listener skips processing by default; `fallbackExecution` is an option that alters that contract, not an arbitrary toggle to mask missing-transaction bugs. [Transaction-bound Events](https://docs.spring.io/spring/reference/data-access/transaction/event.html).

## 11. Publication is neither commit nor durable delivery

Suppose a service does:

```text
confirm
save -> phát application event
thực hiện bước tiếp theo
bước tiếp theo lỗi
rollback
```

A regular listener may already have executed even though data eventually rolls back. If it sends an email immediately, the JPA transaction does not automatically recall that email.

An AFTER_COMMIT listener avoids executing when the transaction rolls back. However:

```text
Database commit
    |
Process dừng trước khi listener/tác động ngoài hoàn tất
```

is still a gap where effects can be lost if relying solely on in-memory events.

`AbstractAggregateRoot` does not provide a durable queue. For "once committed, it must eventually be sent" to have stronger guarantees, you need a mechanism persisting processing intent, such as an outbox/event publication store and a retrying dispatcher.

Consumers still need deduplication because retries can happen. An event ID is a useful input to that mechanism, not the entire mechanism.

## 12. Clearing the event list does not mean consumers have finished

In AbstractAggregateRoot, `domainEvents` is temporary in-memory data; the cleanup method is annotated with `@AfterDomainEventPublication`.

In a normal successful publication flow, the repository publishes events and then invokes the cleanup callback. This keeps saving the same object again from re-publishing old events.

However, this callback does not wait for broker acknowledgment or an external consumer to finish. With transactional listeners, it also does not mean events are cleared only after commit.

If the transaction rolls back later, the event list is not restored automatically like a durable record. The Java object also does not automatically revert to its state before the domain behavior.

The utility class's source code clearly shows this transient event list and these two callbacks. [AbstractAggregateRoot 3.5 source](https://github.com/spring-projects/spring-data-commons/blob/3.5.x/src/main/java/org/springframework/data/domain/AbstractAggregateRoot.java).

After a transaction failure, retries should start from a fresh unit of work and reload the aggregate, rather than holding the stale object and assuming its state/event list still reflects the database.

## 13. Database writes inside AFTER_COMMIT require separate design

After commit, resources from the old transaction may still be reachable during the callback. That does not mean new changes will commit into the already-completed transaction.

If a post-commit listener needs to write data, call another bean opening a new transaction with appropriate propagation. That becomes an independent transaction: a new write error will not roll back the already-committed enrollment.

This limitation is documented in the TransactionalEventListener API. [TransactionalEventListener: phases and post-completion resources](https://docs.spring.io/spring-framework/docs/6.2.6/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html).

If an audit/outbox row must exist atomically with the status change, write it inside the original transaction. You can use a synchronous listener or BEFORE_COMMIT as appropriate, provided you verify the write truly joins the transaction and test rollback.

Do not turn an atomic requirement into AFTER_COMMIT merely to make the service look shorter.

## 14. When it fits and when to choose differently

| Scenario | Assessment |
| --- | --- |
| Aggregate with clear behavior and invariants | Fits recording events from behavior |
| Repository save is a publication boundary respected by the team | Mechanically fits |
| Need internal reactions inside the same application | Can be useful with clear listeners and transaction semantics |
| Entity is just a CRUD structure | No need to inherit just to "follow DDD" |
| Many native/bulk write paths do not construct aggregates | Needs a different event policy or explicit integration |
| Domain model must avoid framework inheritance | Consider direct annotations or a custom app mechanism |
| Need durable delivery to external systems | AbstractAggregateRoot covers recording only; add durable mechanism |
| Already has an unchangeable superclass | Java forbids multiple class inheritance; need another option |

Aggregate root is a modeling decision. The base class only reduces event-management boilerplate for a model that already fits.

Do not inject business services into entities just for convenient event publishing. Also do not turn every field change into an event if receivers have no clear business meaning.

## 15. Direct annotations can be used instead of inheritance

If you prefer not to extend AbstractAggregateRoot, you can implement the equivalent inside the aggregate:

```java
@jakarta.persistence.Transient
private final java.util.List<Object> pendingEvents =
    new java.util.ArrayList<>();

@org.springframework.data.domain.DomainEvents
java.util.Collection<Object> eventsToPublish() {
    return java.util.List.copyOf(pendingEvents);
}

@org.springframework.data.domain.AfterDomainEventPublication
void clearPublishedEvents() {
    pendingEvents.clear();
}
```

Domain behavior appends snapshots directly to `pendingEvents`. This is an alternative, not something to implement alongside the base class creating two inconsistent lists.

Direct annotations still couple to Spring Data. If the domain must stay completely framework-independent, design a domain-owned event-recording contract and let the application layer relay them; you then manage the full lifecycle and publication yourself.

Choose AbstractAggregateRoot only when the simplified boilerplate matches your project's trade-offs.

## 16. Mistakes to recognize

### Using public setters instead of behavior

If a controller calls `setStatus(CONFIRMED)` bypassing `confirm`, invariants and events can be skipped. Aggregate APIs should guide callers through guarded behaviors.

### Creating events inside the no-arg JPA constructor

The ORM constructor may be invoked when loading entities. Do not emit an "enrollment created" event simply because the ORM hydrated an object from an existing row.

### Holding only the entity as payload

Post-transaction listeners may hit lazy-loading errors or observe an object mutated further later. Use IDs and snapshots suited to the event's needs.

### Saving repeatedly and assuming automatic exactly-once

Clearing the list prevents one kind of duplicate within the same instance on normal flows. It does not solve duplicate requests, concurrent transactions, or delivery retries.

### Calling save from a listener to add events to the exact object currently publishing

Mutating the event list during publication can cause errors or confusing recursive flows. Do not turn a listener into a callback loop calling save on the same aggregate being published.

If a reaction requires follow-up domain behavior, design an explicit command and processing boundary, load an appropriate instance, and avoid uncontrolled re-entrant publication.

## 17. Testing three distinct behavioral layers

### Domain behavior

Verify:

- PENDING transitions to CONFIRMED.
- CANCELLED cannot be confirmed.
- Repeated confirm calls obey the contract.
- Event timestamps come from controlled input/Clock.
- Payloads do not depend on mutable entities.

No database is needed to test pure aggregate invariants. Yet domain tests do not prove the repository published events.

### Publication through the repository

Use an application event listener probe in an integration test and call the real repository/service bean.

A simple probe for tests:

```java
package com.example.learning;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.context.event.EventListener;
import org.springframework.transaction.event
    .TransactionalEventListener;

public class EnrollmentEventProbe {

    private final List<EnrollmentConfirmed> published =
        new CopyOnWriteArrayList<>();

    private final List<EnrollmentConfirmed> committed =
        new CopyOnWriteArrayList<>();

    @EventListener
    public void onPublished(EnrollmentConfirmed event) {
        published.add(event);
    }

    @TransactionalEventListener
    public void onCommitted(EnrollmentConfirmed event) {
        committed.add(event);
    }

    public List<EnrollmentConfirmed> published() {
        return List.copyOf(published);
    }

    public List<EnrollmentConfirmed> committed() {
        return List.copyOf(committed);
    }

    public void clear() {
        published.clear();
        committed.clear();
    }
}
```

Register the probe via test configuration or `@Import`. The probe is in-memory observation data, not an outbox.

### Transaction outcomes

Test both real commits and rollbacks. When using DataJpaTest, the default test transaction normally rolls back at the end, so AFTER_COMMIT listeners do not fire as a typical test expects.

You can use TransactionTemplate to drive individual transactions or disable the test's outer transaction and call a transactional service. Re-read entities in a fresh context to verify the database.

Never use a mock repository to prove repository interceptors, event cleanup, or the AFTER_COMMIT phase worked.

## 18. Observable verification matrix

Assuming the default event multicaster, synchronous probe, and no other publications:

| Scenario | Database state | Probe published | Probe committed |
| --- | --- | --- | --- |
| confirm, save, commit | CONFIRMED | Has event | Has event |
| confirm, save, then roll back | Initial PENDING | May have received event | Does not receive commit event |
| confirm, dirty checking only, commit | CONFIRMED | Not received via save mechanism | Not received via save mechanism |
| confirm again after already CONFIRMED | CONFIRMED | No new event | No new event |
| Save aggregate with no pending events | No new transition | No new event | No new event |

In the rollback row, the regular listener may already have received the event before the failure occurred. The committed probe reacts only to successful commits.

Additional important cases:

- Re-saving the same instance after normal publication does not re-emit already-cleared events.
- Bulk UPDATE does not automatically generate EnrollmentConfirmed.
- Retrying after failure reloads the aggregate from the database.
- Two competing transactions are handled by version and use-case policy.
- Event ID stays stable when a delivery mechanism retries the same persisted event.

If async listeners exist, assertions must wait conditionally with timeouts; never use arbitrary sleeps as proof of delivery.

## 19. A boundary with an outbox

You can combine:

```text
Hành vi aggregate
    -> ghi nhận domain event
Repository save
    -> publication trong ứng dụng
Ghi outbox trong cùng transaction
    -> commit trạng thái + outbox
Dispatcher
    -> gửi ra ngoài, retry theo chính sách
Consumer
    -> xử lý idempotent
```

In this model, AbstractAggregateRoot does not replace the outbox. It lets events originate where domain behavior happens; the outbox provides durable storage and commit coordination.

Define clearly where domain events translate into integration events. The two kinds can have different payloads, versioning, and stability requirements.

Do not serialize raw JPA entities as external message contracts merely for convenience in fetching data.

## 20. Adoption decision workflow

1. Identify real aggregate roots and invariants.
2. Select behaviors that should produce domain events.
3. Design event snapshots and IDs available at the right time.
4. Choose AbstractAggregateRoot or an alternative recording mechanism.
5. Specify save/publication paths, including dirty checking and bulk cases.
6. Place transactions at use-case boundaries.
7. Pick regular or phase-bound listeners per required effects.
8. Determine durability, retry, and idempotency requirements.
9. Test invariants, publication, and commit/rollback separately.
10. Evaluate framework dependencies and operability before scaling up.

## 21. Practice exercises

1. Create Enrollment, the event, repository, and service from the example.
2. Register EnrollmentEventProbe and confirm a PENDING enrollment.
3. Compare pending events, application publication, and post-commit callbacks.
4. Omit save in a separate variant and verify status still changes while the probe receives no event.
5. Trigger a failure after save and inspect the difference between a regular listener and AFTER_COMMIT.
6. Re-save the same instance in a normal publication flow and confirm no old events are re-emitted.
7. Use a bulk UPDATE to change status and explain why no event comes from confirm behavior.
8. Design the outbox piece if confirmation must result in a durable notification.

The goal is knowing when AbstractAggregateRoot simplifies a model, when it merely adds a dependency, and which guarantees must still be engineered outside this utility class.
