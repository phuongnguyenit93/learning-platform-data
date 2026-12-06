# Managing Timestamps and Audit Trails in a Testable Way

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Lifecycle Events

Applications storing data with JPA commonly need to know **when a record was created, when it was last modified, who created it, and who modified it**. Fields like `createdAt`, `updatedAt`, `createdBy`, and `updatedBy` might appear to need nothing more than calling `Instant.now()` in `@PrePersist` or `@PreUpdate`. However, a real-world system must solve much more:

- The application's clock may differ from the database's clock; tests must not depend on wall-clock time.
- Callbacks can run at `flush()`, **not at successful commit**.
- `@PreUpdate` does not mean "every call to `repository.save()`"; it is tied to an actual UPDATE operation in the provider's lifecycle.
- JPQL bulk updates, native SQL, triggers, and external writers can **bypass JPA callbacks**.
- A security principal may be absent in scheduled jobs or asynchronous workers.
- Two transactions updating the same entity require concurrency control; `updatedAt` does not replace `@Version`.
- A pair of "last modifier / last modified time" fields **is not a full change history**, and an "after UPDATE" callback is **not after COMMIT**.
- Reliable testing requires a replaceable time source (`Clock`), an actor source with a clear contract, and real persistence tests using `flush`/`clear`.

This lesson builds a testable auditing strategy at both unit and integration levels: define semantics first, choose where to stamp audit fields, decouple time and actor from static global state, and verify behavior across transactions and the database.

---

## 1. Learning objectives

After this lesson, you will be able to:

1. Define `createdAt`, `updatedAt`, `createdBy`, and `updatedBy` accurately.
2. Distinguish **last-modified metadata**, **optimistic versions**, **audit events/history**, and **business events**.
3. Explain lifecycle callbacks `@PrePersist`, `@PreUpdate`, `@PostPersist`, `@PostUpdate`, `@PostLoad`, and their limits.
4. Recognize when `@PreUpdate` may not run because an entity has no changes leading to an UPDATE.
5. Use `java.time.Clock` instead of calling `Instant.now()` directly in logic under test.
6. Decouple the actor source behind an interface so tests do not depend on a real `SecurityContext`.
7. Implement entities and services that assign audit metadata **at a fixed point in time in tests**.
8. Write unit tests free of `Thread.sleep()` or guessed time windows.
9. Write integration tests with `EntityManager.flush()` and `clear()` to inspect persisted state.
10. Test creation, update, no-op, rollback, bulk update, and concurrency conflicts.
11. Use `@Column(updatable=false)` appropriately for write-once fields while understanding mapping limits.
12. Understand Spring Data JPA auditing's `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy`.
13. Provide testable `DateTimeProvider`/`AuditorAware` beans when using Spring Data auditing.
14. Distinguish application-generated timestamps from database default/trigger-generated timestamps.
15. Choose suitable `Instant`, `OffsetDateTime`, `LocalDateTime`, SQL column types, and precision.
16. Understand why a rolled-back transaction must not leave behind an audit event as a committed change.
17. Know when an audit history table, Hibernate Envers, CDC, or transactional outbox is required.
18. Design a test matrix sufficient to catch bugs where "the timestamp looks right on the object, yet wrong in the DB".
19. Protect tenant identity, user IDs, and sensitive metadata.
20. Document solution limits when native SQL, migrations, or external writers exist.

## 2. Start from business meaning, not from annotations

The phrase "modification time" can refer to several distinct moments:

| Field/milestone | Question | Guarantee to define |
|---|---|---|
| `createdAt` | When was the record created in the system? | Usually set once, immutable |
| `updatedAt` | When was the last business write recorded? | Changes on updates per policy |
| `createdBy` | Which actor created the record? | Auditable actor ID/source |
| `updatedBy` | Which actor performed the last modification? | Must update alongside `updatedAt` |
| `version` | How many optimistically controlled updates has the record undergone? | Use `@Version`/lock contract |
| `deletedAt` | When was the record soft-deleted? | Only when soft delete is used |
| `effectiveAt` | When does the business consider the change effective? | May differ from write time |
| `committedAt` | When did the transaction commit successfully? | Cannot be deduced accurately via `@PreUpdate` |
| Audit event timestamp | When was the change event recorded? | Depends on event/history policy |

A system may need several of these fields, yet they **do not substitute for one another**.

### 2.1. An easily confused example

A user clicks "Save" at 10:00:00.000. The service validates data for 300 ms, stamps `updatedAt` at 10:00:00.300, the transaction waits 500 ms for a lock, and commits at 10:00:00.800.

In that case:

```text
Action received:     10:00:00.000
Application stamped: 10:00:00.300
Database flush:      10:00:00.600
Commit completed:    10:00:00.800
```

If `updatedAt` is defined by contract as "when the application accepted the change", then 10:00:00.300 may be reasonable. If the contract requires the **exact commit timestamp**, calling `Clock.instant()` or `@PreUpdate` cannot satisfy it.

### 2.2. Minimal audit metadata is not full history

One row:

```text
Document#42
  createdAt = ...
  createdBy = "user-17"
  updatedAt = ...
  updatedBy = "user-93"
```

does not answer:

- Who edited it the second time?
- What was the old value of `title`?
- Why did it change?
- Which edits rolled back?
- Did an UPDATE happen outside the ORM?

Answering those requires an **audit history** recording each revision/event, not just four columns on the entity.

---

## 3. A design principle: choose the source of truth

Before writing code, decide **who is responsible for generating timestamps and actors**.

Common options:

1. **Application service:** the service reads `Clock` and current actor, stamping the entity when business state changes.
2. **JPA lifecycle callback/entity listener:** callbacks stamp before INSERT/UPDATE on lifecycle events.
3. **Spring Data JPA Auditing:** listeners provided by Spring Data, supporting time and actor providers.
4. **Database default/trigger:** the database stamps timestamps, even for non-ORM writers provided all write paths adhere to the schema/triggers.
5. **Intentional hybrid:** e.g., application sets `createdBy` while database sets `updatedAt`, or the service records both metadata and revision/outbox rows.

No single option fits every system. Each has strengths and limits.

| Criterion | Service + Clock | JPA callback | Spring Data Auditing | DB trigger |
|---|---|---|---|---|
| Testing time with fake Clock | Very convenient | Needs dedicated DI design | Possible via DateTimeProvider | Needs DB time control/test DB |
| Auto-runs on dirty entity flush | Must stamp on write path | Yes | Yes via lifecycle integration | Yes on DB UPDATE |
| Has current actor | Passed via abstraction | Not built-in portably | AuditorAware | Needs session context/app passing |
| Applies to JPQL bulk update | Not without writing explicitly | No | No | Yes if trigger fits |
| Applies to JDBC/external writers | No | No | No | Yes if same DB/trigger |
| Unit testability | High | Medium | Possible, needs setup | Lower, requires DB integration |
| Full history capability | Can be combined | Insufficient alone | Insufficient alone | Possible, adds complexity |
| Framework dependency | Plain JPA + Clock | Plain JPA | Spring Data JPA | DBMS-specific |

In this lesson, the primary example uses **service + injected Clock**, then compares it against callbacks, Spring Data, and database approaches. This illustrates **testability** most clearly without relying on magic injection into entities.

---

## 4. Relevant JPA lifecycle events

Jakarta Persistence supports callbacks on entities or entity listeners.

| Callback | Context | Use for auditing? |
|---|---|---|
| `@PrePersist` | Before INSERTing a new entity, per provider lifecycle | Can assign `createdAt`/`createdBy` |
| `@PostPersist` | After the corresponding INSERT operation | Not after commit |
| `@PreUpdate` | Before executing entity UPDATE per lifecycle | Can assign `updatedAt`/`updatedBy` |
| `@PostUpdate` | After the corresponding UPDATE | Does not prove transaction committed |
| `@PreRemove` | Before deleting entity via lifecycle | Can prepare logic, yet does not save durable history itself |
| `@PostRemove` | After the corresponding DELETE | Not after commit |
| `@PostLoad` | After entity is loaded | Typically internal logic; should not record modification audits |
| `@PrePersist` + `@PreUpdate` | Multiple callback types allowed on one valid method | Better to split logic so `createdAt` is not overwritten on update |

### 4.1. Callbacks cover only a subset of write paths

For example:

```java
entityManager.persist(document);
entityManager.flush();
```

can trigger `@PrePersist` before the SQL INSERT.

When modifying a managed entity:

```java
Document document = entityManager.find(Document.class, id);
document.rename(...);
entityManager.flush();
```

the provider can trigger `@PreUpdate` before the SQL UPDATE.

Yet this statement:

```java
entityManager.createQuery(
    "UPDATE Document d SET d.title = :title WHERE d.id = :id")
    .setParameter("title", "Bulk")
    .setParameter("id", id)
    .executeUpdate();
```

is **bulk JPQL DML**, which does not execute per-entity lifecycle callbacks as managed entity state changes do.

### 4.2. Callbacks do not mean commit

One path:

```text
Service method
   |
   v
em.persist / mutate managed entity
   |
   v
flush
   |
   +-- @PrePersist / @PreUpdate
   |
   +-- SQL INSERT / UPDATE
   |
   +-- @PostPersist / @PostUpdate
   |
   v
... transaction still open ...
   |
   +-- COMMIT succeeds
   |
   or
   +-- ROLLBACK
```

`@PostUpdate` having run **does not mean the change committed**. A later constraint violation, deadlock, or system failure can still roll back the transaction.

---

## 5. `@PrePersist`: assigning creation timestamp

A minimal implementation:

```java
@Entity
public class Note {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant updatedAt;

    @PrePersist
    void beforeInsert() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }
}
```

This snippet demonstrates the lifecycle callback mechanism, yet **is not optimal for deterministic testing**: the method calls `Instant.now()` (the system clock) directly, making it hard for tests to control exact timestamps.

### 5.1. Proper intent of `createdAt`

Normally:

- Set **once** upon creation.
- Not arbitrarily editable by API requests.
- Not updated inside `@PreUpdate`.
- Not dependent on an ID generated before `@PrePersist`; key generation timing varies by strategy/provider.

### 5.2. Why are `createdAt` and `updatedAt` usually equal at creation?

If the contract defines `updatedAt` as "time of creation or last edit", a newly created record has:

```text
createdAt = 2026-11-15T03:00:00Z
updatedAt = 2026-11-15T03:00:00Z
```

Capture **one** `now` value and assign both, instead of calling the clock twice:

```java
createdAt = clock.instant();
updatedAt = clock.instant();
```

Two calls can differ by nanoseconds, introducing meaningless discrepancies in tests or analytics. Using the **same `Instant`** on creation makes the contract clearer.

### 5.3. The `createdBy` field

If metadata requires an actor, pure JPA `@PrePersist` does not provide a username automatically. You must supply the actor where security context exists or configure a listener with environment-supported dependency injection.

Do not write:

```java
createdBy = System.getProperty("user.name");
```

to represent a business user: that is typically the OS process user, not the actor performing the operation.

---

## 6. `@PreUpdate`: assigning modification timestamp

Example:

```java
@PreUpdate
void beforeUpdate() {
    updatedAt = Instant.now();
}
```

This is a common callback, yet understand clearly:

1. It does not necessarily run at the moment a setter is called.
2. It ties to an entity UPDATE operation executed by the provider.
3. It can run when `flush()` happens automatically before a query or commit.
4. An entity unchanged per dirty checking may emit no UPDATE and not call the callback.
5. It does not run for every row affected by a bulk JPQL update.
6. If a change affects only a relationship/collection in another table, the owner entity's UPDATE callback does not inherently have to run.
7. Provider-initiated UPDATEs and callback timing must be verified via integration tests on the real stack.

### 6.1. Do not equate `save()` with `@PreUpdate`

In Spring Data JPA, `save(entity)` can result in either `persist` or `merge` depending on entity state. For managed entities, dirty checking and flush determine which SQL runs. Calling `save` is not a committed data-change event.

### 6.2. No-op tests need a clear contract

Suppose:

```java
document.rename("Draft");
document.rename("Draft");
```

If the second call does not change the data, a sensible requirement is that **`updatedAt` does not change**. Yet if an application has a policy that "every save request updates `modifiedAt`", that is a different contract. Do not apply the exact same assumption to every system.

This lesson adopts the contract: **`updatedAt` changes only when an actual business modification is accepted**.

### 6.3. Do not set `updatedAt` in `@PostUpdate`

Assigning `updatedAt` after the SQL UPDATE means the new field value would miss the UPDATE that just ran, requiring another flush or leaving inconsistent state. Thus for updating a column via callbacks, `@PreUpdate` is standard rather than `@PostUpdate`.

---

## 7. Why inject `Clock` instead of using real time?

`java.time.Clock` is the standard JDK abstraction:

```java
Clock clock = Clock.systemUTC();
Instant now = clock.instant();
```

In tests, you can use:

```java
Clock clock = Clock.fixed(
    Instant.parse("2026-11-15T09:30:00Z"),
    ZoneOffset.UTC
);
```

Every call to `clock.instant()` returns that exact instant.

### 7.1. Testing benefits

- Compare `assertEquals(expectedInstant, actualInstant)` exactly.
- No need for `Thread.sleep()` waiting for the clock to advance.
- Independent of CI machine speed or scheduling.
- Can reproduce before/after timestamp scenarios.
- Can test clock skew and leap/timezone presentation rules.
- Fast tests with no long sleeps.
- Documents the application's UTC assumptions explicitly.

### 7.2. `Clock.fixed` and `Clock.offset`

```java
Clock base = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    ZoneOffset.UTC
);

Clock fiveMinutesLater =
    Clock.offset(base, Duration.ofMinutes(5));
```

`fiveMinutesLater.instant()` yields a deterministic timestamp five minutes later.

### 7.3. Do not mutate the system clock in tests

Do not alter the CI machine's timezone/clock or mock static `Instant.now()` when an injected `Clock` works instead; those approaches create global dependencies and flaky tests, especially under parallel execution.

---

## 8. Decoupling the actor source from the security framework

The system needs to know who made a change, yet entities should not directly depend on `SecurityContextHolder`, HTTP requests, or token claims.

Define a small interface:

```java
package demo.audit;

public interface CurrentActor {

    /** Returns a stable actor identifier for auditing. */
    String requireActorId();
}
```

The production implementation can read from the application's authentication context, while tests use a stub:

```java
CurrentActor fakeActor = () -> "test-user-17";
```

### 8.1. Use stable IDs, not display names

`createdBy = "Trần Văn A"` can go stale if the user changes their display name. For traceability, store an immutable ID such as `user-17`, `service-billing`, or the corresponding subject ID.

### 8.2. Do not assume every operation has a user principal

Scheduled jobs, migrations, consumers, or batch processes may lack web authentication. The contract must decide:

- Reject missing actors on user-driven operations.
- Permit service actors such as `system:billing-job` in authenticated background flows.
- Require an explicit actor from the command context.
- Provide controlled, logged fallbacks rather than silently stamping `anonymous` on every change.

### 8.3. Do not trust actor IDs sent by the client

If an HTTP request contains JSON:

```json
{
  "title": "Plan",
  "updatedBy": "admin"
}
```

the server must never assign `updatedBy` directly from a client-supplied field. The actor must come from a trusted authentication/authorization context or verified workflow service.

---

## 9. Complete entity using service-level stamping

Let us build entity `Document` managing all four audit fields.

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "documents")
public class Document {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(name = "created_at",
            nullable = false,
            updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Column(name = "created_by",
            nullable = false,
            updatable = false,
            length = 100)
    private String createdBy;

    @Column(name = "updated_by",
            nullable = false,
            length = 100)
    private String updatedBy;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Document() {
        // JPA constructor
    }

    public Document(String title) {
        this.title = validTitle(title);
    }

    private static String validTitle(String value) {
        Objects.requireNonNull(value, "title");
        String trimmed = value.trim();

        if (trimmed.isEmpty() || trimmed.length() > 200) {
            throw new IllegalArgumentException("Invalid title");
        }

        return trimmed;
    }

    private static String validActor(String value) {
        Objects.requireNonNull(value, "actorId");
        String trimmed = value.trim();

        if (trimmed.isEmpty() || trimmed.length() > 100) {
            throw new IllegalArgumentException("Invalid actor");
        }

        return trimmed;
    }

    /** Called once before persisting a new document. */
    public void markCreated(Instant at, String actorId) {
        Objects.requireNonNull(at, "created time");

        if (createdAt != null) {
            throw new IllegalStateException(
                "Document already has creation metadata");
        }

        String actor = validActor(actorId);

        createdAt = at;
        updatedAt = at;
        createdBy = actor;
        updatedBy = actor;
    }

    /**
     * Records audit trail only when title actually changes.
     * Timestamp and actor values are provided by caller.
     */
    public boolean rename(
            String nextTitle,
            Instant at,
            String actorId) {

        if (createdAt == null) {
            throw new IllegalStateException(
                "Creation metadata is missing");
        }

        String normalized = validTitle(nextTitle);

        if (title.equals(normalized)) {
            return false;
        }

        Objects.requireNonNull(at, "update time");
        String actor = validActor(actorId);

        title = normalized;
        updatedAt = at;
        updatedBy = actor;

        return true;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getUpdatedBy() { return updatedBy; }
    public long getVersion() { return version; }
}
```

### 9.1. Why not expose a public setter for `createdAt`?

`createdAt` follows a write-once rule. Exposing `setCreatedAt(...)` publicly allows any layer to mutate creation metadata. The `markCreated` method expresses the lifecycle clearly and protects domain model invariants.

### 9.2. Why `@Column(updatable=false)` on `createdAt`/`createdBy`?

It instructs the ORM to omit these two columns from ORM-generated SQL UPDATEs. This is **supplementary mapping protection**, not an absolute database constraint:

- Native SQL can still update them.
- Triggers or external writers can still modify them.
- Migrations can alter them.
- Only database permissions/constraints provide independent enforcement if required.

### 9.3. Why include `@Version` even with `updatedAt`?

`@Version` serves optimistic locking. Two updates can share the same `Instant` if precision is rounded or the clock is fixed in tests; timestamps are not safe concurrency tokens. Versions detect stale concurrent writes along ORM paths.

### 9.4. Why not use `@PreUpdate` in this entity?

This example chose **service/domain update stamping with `Clock`** as its audit metadata source. Adding a `@PreUpdate` calling `Instant.now()` at the same time would give tests and production two competing time sources.

A system should choose a unified policy; do not stamp in both the service and a lifecycle callback without a compelling reason.

---

## 10. Service obtaining `Clock` and `CurrentActor` via dependency injection

Example with Spring transaction management:

```java
package demo.service;

import demo.audit.CurrentActor;
import demo.domain.Document;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.util.Objects;

@Service
public class DocumentService {

    @PersistenceContext
    private EntityManager em;

    private final Clock clock;
    private final CurrentActor currentActor;

    public DocumentService(
            Clock clock,
            CurrentActor currentActor) {
        this.clock = Objects.requireNonNull(clock);
        this.currentActor = Objects.requireNonNull(currentActor);
    }

    @Transactional
    public Long create(String title) {
        String actor = currentActor.requireActorId();
        var doc = new Document(title);

        doc.markCreated(clock.instant(), actor);

        em.persist(doc);

        // Flush to guarantee ID availability in the example;
        // not a commit and not mandatory in every project.
        em.flush();

        return doc.getId();
    }

    @Transactional
    public boolean rename(Long id, String nextTitle) {
        Objects.requireNonNull(id, "id");

        Document doc = em.find(Document.class, id);
        if (doc == null) {
            throw new IllegalArgumentException(
                "Document does not exist: " + id);
        }

        // Check no-op before requiring actor/time.
        // Thus retrying the same value does not update audit fields.
        if (doc.getTitle().equals(nextTitle.trim())) {
            return false;
        }

        String actor = currentActor.requireActorId();

        return doc.rename(
            nextTitle,
            clock.instant(),
            actor
        );
        // Dirty checking writes UPDATE at flush/commit.
    }
}
```

### 10.1. Note on input validation

`nextTitle.trim()` requires `nextTitle != null`. In a production API, validate requests at the boundary or call `Objects.requireNonNull(nextTitle)` before the no-op check to avoid an unhelpful `NullPointerException`. Practice exercises can add this validation. The domain method still validates thoroughly before mutating.

### 10.2. When metadata is stamped in the service

On create:

```text
actor = currentActor.requireActorId()
now   = clock.instant()

Document(...).markCreated(now, actor)
em.persist(document)
flush/commit
```

On update:

```text
load Document
check title genuinely differs
actor = currentActor.requireActorId()
now   = clock.instant()
doc.rename(newTitle, now, actor)
flush/commit
```

No static clock or static security context inside the entity.

### 10.3. Calling `repository.save()` on a managed entity is optional

After `em.find`, the entity is managed in the persistence context. If the method runs inside a transaction and mutates state, JPA dirty checking emits the UPDATE at the proper flush. An extra `save()` call is not required for audit fields to update.

### 10.4. New write paths must follow domain rules

If later you add `changeBody`, `changeStatus`, or `archive` without calling audit logic, service stamping can be missed. You can route all mutations through domain methods accepting `AuditContext`, or choose Spring Data auditing/lifecycle callbacks if automation is preferred. That is an explicit trade-off.

---

## 11. `Clock` bean in production

In a Spring application:

```java
package demo.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Clock;

@Configuration
public class TimeConfig {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

### 11.1. Why `Clock.systemUTC()`?

`Instant` represents an absolute point in time with no display timezone. `Clock.systemUTC()` provides a time source following UTC conventions, avoiding confusion between server timezone and user timezone.

### 11.2. UTC does not solve clock skew

Two applications both using UTC whose machine clocks drift by several seconds still record skewed timestamps. UTC solves timeline interpretation, not physical clock synchronization. In distributed systems, time-sync infrastructure and clock-drift policies remain necessary.

### 11.3. Business "local date" differs from audit instant

If business logic requires "expires at 23:59 Vietnam time", that is a `LocalDate` + `ZoneId`/business rule. Do not call `LocalDateTime.now()` on the server and treat it as a universal audit instant.

---

## 12. `MutableClock` for testing multiple timestamps

`Clock.fixed` suffices for single-timestamp tests; to test create and update in sequence, you can build a test-only `Clock`:

```java
package demo.testutil;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {

    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial) {
        this(new AtomicReference<>(
            Objects.requireNonNull(initial)),
            ZoneOffset.UTC);
    }

    private MutableClock(
            AtomicReference<Instant> current,
            ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    public void set(Instant next) {
        current.set(Objects.requireNonNull(next));
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new MutableClock(
            current, Objects.requireNonNull(zone));
    }
}
```

### 12.1. Controlling time without `sleep`

```java
MutableClock clock = new MutableClock(
    Instant.parse("2026-11-15T09:00:00Z")
);

Instant first = clock.instant();

clock.set(
    Instant.parse("2026-11-15T10:15:00Z")
);

Instant second = clock.instant();
```

The test has two explicit points in time without `Thread.sleep(4500)`.

### 12.2. Thread safety of the test clock

The example uses `AtomicReference` for safe timestamp reads across threads. Even so, sharing a mutable clock across tests running in parallel can cause interference. Provide a dedicated `Clock` instance per test fixture or isolate test configurations.

### 12.3. Zone handling

`withZone` returns an instance sharing the same `Instant` source with a new `ZoneId`. `Instant` does not turn into "local time" when switching zones; the zone affects calendar/date derivations from the `Clock`, not the epoch instant.

---

## 13. Unit testing the domain model without a database

Because the entity receives timestamps and actors via methods, it can be tested directly:

```java
package demo.domain;

import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

class DocumentTest {

    @Test
    void creation_uses_the_same_instant_and_actor() {
        Instant t0 = Instant.parse(
            "2026-11-15T09:00:00Z");

        Document doc = new Document("Draft");
        doc.markCreated(t0, "user-7");

        assertEquals(t0, doc.getCreatedAt());
        assertEquals(t0, doc.getUpdatedAt());
        assertEquals("user-7", doc.getCreatedBy());
        assertEquals("user-7", doc.getUpdatedBy());
    }

    @Test
    void rename_only_updates_modification_metadata() {
        Instant t0 = Instant.parse(
            "2026-11-15T09:00:00Z");
        Instant t1 = Instant.parse(
            "2026-11-16T10:30:00Z");

        Document doc = new Document("Draft");
        doc.markCreated(t0, "user-7");

        boolean changed = doc.rename(
            "Reviewed", t1, "editor-2");

        assertTrue(changed);
        assertEquals("Reviewed", doc.getTitle());
        assertEquals(t0, doc.getCreatedAt());
        assertEquals("user-7", doc.getCreatedBy());
        assertEquals(t1, doc.getUpdatedAt());
        assertEquals("editor-2", doc.getUpdatedBy());
    }

    @Test
    void no_op_does_not_modify_updated_at() {
        Instant t0 = Instant.parse(
            "2026-11-15T09:00:00Z");

        Document doc = new Document("Draft");
        doc.markCreated(t0, "user-7");

        boolean changed = doc.rename(
            "Draft",
            t0.plusSeconds(60),
            "editor-2"
        );

        assertFalse(changed);
        assertEquals(t0, doc.getUpdatedAt());
        assertEquals("user-7", doc.getUpdatedBy());
    }
}
```

### 13.1. What do unit tests prove?

They prove the domain methods store metadata accurately given **caller-supplied inputs**. They do not prove:

- JPA mappings write the right columns.
- Transactions commit successfully.
- The database retains timestamp precision.
- `@Version` increments.
- Which callbacks run.
- Native SQL/bulk updates also maintain metadata.

Those require integration tests.

### 13.2. Why is `assertEquals` better than "within 2 seconds"?

When time is injected, exact equality assertions become possible. Using "between before/after" windows when a controllable `Clock` is available weakens tests and hides buggy timestamp assignments.

---

## 14. Integration tests must cross the persistence context

A common test:

```java
Document doc = new Document("Draft");
doc.markCreated(t0, "user-7");
em.persist(doc);

assertEquals(t0, doc.getCreatedAt());
```

only checks the **Java object**. It does not prove the database holds the right value.

### 14.1. Write, then reload with a clean context

```java
em.persist(doc);
em.flush();
Long id = doc.getId();
em.clear();

Document reloaded = em.find(Document.class, id);

assertEquals(t0, reloaded.getCreatedAt());
assertEquals("user-7", reloaded.getCreatedBy());
```

`flush()` sends pending changes to the database within the transaction. `clear()` detaches managed instances so the new `find` does not simply return the object sitting in L1.

### 14.2. `flush` is not `commit`

The test above may still run inside a test transaction that rolls back afterward (e.g., Spring `@DataJpaTest`). It verifies mapping/SQL inside the transaction, **not that data committed and is visible to other transactions**.

To verify transaction outcomes, write a separate test with a real commit and read in a new transaction.

### 14.3. Re-reading in the same EM is not enough

```java
Document reloaded = em.find(Document.class, id);
```

without `clear`/detaching, while the entity remains managed, can return the exact same initial instance, letting the test pass even if SQL column mappings or database defaults are broken.

---

## 15. Spring integration test example with a test `Clock`

With suitable Spring Boot test configuration, supply a `MutableClock` bean overriding the production Clock bean:

```java
@TestConfiguration
public class FixedAuditClockConfig {

    @Bean
    @Primary
    MutableClock testClock() {
        return new MutableClock(
            Instant.parse("2026-11-15T09:00:00Z"));
    }
}
```

If the service constructor asks for `Clock`, a `MutableClock` bean is valid because it extends `Clock`. Import Spring `@TestConfiguration`, `@Bean`, `@Primary`, and JDK `Instant`.

### 15.1. Testing create and update through the service

```java
@SpringBootTest
@Import(FixedAuditClockConfig.class)
@Transactional
class DocumentServiceJpaTest {

    @Autowired
    DocumentService service;

    @Autowired
    MutableClock clock;

    @PersistenceContext
    EntityManager em;

    @Test
    void metadata_is_persisted_at_controlled_times() {
        Instant created = Instant.parse(
            "2026-11-15T09:00:00Z");

        Long id = service.create("Draft");

        em.flush();
        em.clear();

        Document first = em.find(Document.class, id);

        assertEquals(created, first.getCreatedAt());
        assertEquals(created, first.getUpdatedAt());
        assertEquals("test-user-17", first.getCreatedBy());

        clock.set(
            Instant.parse("2026-11-15T11:30:00Z"));

        service.rename(id, "Reviewed");

        em.flush();
        em.clear();

        Document second = em.find(Document.class, id);

        assertEquals(created, second.getCreatedAt());
        assertEquals("test-user-17", second.getCreatedBy());
        assertEquals(
            Instant.parse("2026-11-15T11:30:00Z"),
            second.getUpdatedAt());
        assertEquals("Reviewed", second.getTitle());
    }
}
```

In this example, the test context also needs a **stub `CurrentActor` bean** returning `"test-user-17"`, which can be declared inside `FixedAuditClockConfig`:

```java
@Bean
@Primary
CurrentActor testCurrentActor() {
    return () -> "test-user-17";
}
```

### 15.2. Test classes must import proper dependencies

When implementing, add imports for JUnit `@Test`/assertions; Spring `@SpringBootTest`, `@Import`, `@Autowired`; Spring `@Transactional`; JPA `EntityManager`/`@PersistenceContext`; and domain/service types. The test illustrates the workflow, not a full project with build/dependency files.

### 15.3. Test transactions may roll back at the end of the test

With `@Transactional` on the test, the service's `@Transactional` with default propagation normally joins the same transaction. This test focuses on persisted state **after flush within the same transaction**. To test commit, use a separate test with explicit transaction lifecycle control.

### 15.4. Can caching mask results?

Even in a fresh context, if second-level cache is enabled, data may be served from L2. For tests needing to verify DB storage after flush, use a native SQL select, bypass shared cache, or configure test caching appropriately. Do not assume "opening a new EM guarantees a SQL SELECT" while L2 cache is active.

---

## 16. Testing no-op at the persistence level

Chosen contract: calling `rename` with the same value does not update `updatedAt`.

Scenario:

```text
T0:
  create Document("Draft")
  createdAt=T0, updatedAt=T0

T1:
  rename(Document, "Draft") -> false
  updatedAt must remain T0

T2:
  rename(Document, "Reviewed") -> true
  updatedAt=T2

T3:
  rename(Document, "Reviewed") -> false
  updatedAt must remain T2
```

### 16.1. What to verify

- Java domain return value `true`/`false`.
- Persisted `updatedAt`.
- Persisted `updatedBy`.
- Entity `@Version` **remains unchanged on no-op**, unless the provider emits an UPDATE for another reason.
- No unnecessary SQL UPDATE emitted by service logic.
- Audit history (if present) records no revision for the no-op.

### 16.2. Do not depend rigidly on SQL counts under other configs

A provider might flush other updates in the same context or have different cascades/triggers. If asserting exact SQL UPDATE counts, isolate the transaction, data, and provider. The business contract remains the audit trail and persisted state.

---

## 17. Testing rollback: data flushed yet not committed

An important case:

```text
begin transaction
  create document
  set createdAt/createdBy
  flush INSERT
  throw exception
rollback transaction
```

If rollback works properly, neither the record nor the audit metadata in the same row exists as committed data.

### 17.1. Using `TransactionTemplate` to control outcome

Spring example:

```java
TransactionTemplate txTemplate =
    new TransactionTemplate(transactionManager);

assertThrows(
    IllegalStateException.class,
    () -> txTemplate.executeWithoutResult(status -> {
        Document document = new Document("Temporary");
        document.markCreated(
            fixedClock.instant(), "test-user");
        em.persist(document);
        em.flush();

        throw new IllegalStateException("Abort");
    })
);
```

Then use a separate transaction to verify the uncommitted record does not exist (look up by ID or a known test business key). If the entity uses IDENTITY, the ID sequence may **not roll back** depending on the DBMS; that is not proof the record committed.

### 17.2. Testing callbacks is not testing commit

`@PostPersist` can run before rollback. If a listener sends an email or writes a non-transactional external audit log inside `@PostPersist`, that external email/log may still go out despite database rollback. That is a common design flaw.

### 17.3. When recording history in the same transaction

If revision/audit history rows are written properly in the **same transaction**, rollback rolls back both entity and history rows. Do not write "successful" history to external systems before the transaction outcome is resolved properly.

---

## 18. Callbacks in `@MappedSuperclass` for multiple entities

A common approach uses a base class:

```java
package demo.audit;

import jakarta.persistence.Column;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;

import java.time.Instant;

@MappedSuperclass
public abstract class TimestampedEntity {

    @Column(name = "created_at",
            nullable = false,
            updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @PrePersist
    protected void onCreate() {
        Instant now = Instant.now();

        if (createdAt == null) {
            createdAt = now;
        }

        updatedAt = now;
    }

    @PreUpdate
    protected void onUpdate() {
        updatedAt = Instant.now();
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }
}
```

### 18.1. Advantages

- Concise configuration.
- Inheriting entities gain `createdAt`/`updatedAt`.
- No need for every service to remember calling touch on each managed update.
- Fits simple timestamp conventions.

### 18.2. Testability limitations

`Instant.now()` is hardcoded inside the entity superclass. Unit tests wanting exact timestamp assertions must rely on time-window assertions or static mocking. If high deterministic testability is required, switch to an injectable solution or Spring Data auditing's `DateTimeProvider`.

### 18.3. Can `Clock` be injected into `@MappedSuperclass`?

Entities are managed by JPA, not by default Spring singleton beans with service-style constructor injection. Do not add:

```java
@Autowired
private Clock clock;
```

assuming every JPA runtime will inject that field into entities. Dependency injection into entity listeners differs across Jakarta EE CDI, Spring integration, and providers. Verify your actual runtime environment.

### 18.4. Do not accidentally mix base-class callbacks with service stamping

If an entity extends `TimestampedEntity` calling `Instant.now()` while the service also stamps `updatedAt=clock.instant()`, a flush callback can overwrite the test's fake time. Choose **one primary time authority**.

---

## 19. `@EntityListeners`: separating callbacks from entities

You can write:

```java
@Entity
@EntityListeners(AuditListener.class)
public class Article {
    // ...
}
```

Listener:

```java
public class AuditListener {

    @PrePersist
    public void beforeCreate(Article entity) {
        // Assign scalar audit fields of the entity.
    }

    @PreUpdate
    public void beforeUpdate(Article entity) {
        // Assign last modification metadata.
    }
}
```

### 19.1. Listeners help reuse lifecycle logic

They decouple logic from entity classes, useful when many entities follow the same convention or when centralizing callbacks.

### 19.2. Yet listeners still need `Clock` and `CurrentActor`

If the listener calls `Instant.now()` and `SecurityContextHolder` directly, the code remains hard to unit test and environment-coupled. To inject dependencies into a listener, verify JPA provider/container support and configure lifecycle injection properly.

Do not assume Spring constructor injection automatically runs in any `@EntityListeners` class merely because it carries `@Component`.

### 19.3. Do not manipulate `EntityManager` arbitrarily inside callbacks

JPA lifecycle callbacks restrict calling EntityManager/query/relationship operations in the same persistence context. A safe, portable rule is **restricting callbacks to basic, non-relationship state of the entity being processed**, avoiding DB queries, persisting other entities, opening transactions, or modifying associations inside callbacks.

If the business requires storing audit history rows or calling another service, move that logic to a service, transaction listener, or dedicated audit framework.

---

## 20. Spring Data JPA Auditing: an injection-friendly option

If a project uses Spring Data JPA, built-in annotations exist:

- `@CreatedDate`.
- `@LastModifiedDate`.
- `@CreatedBy`.
- `@LastModifiedBy`.

And:

- `@EnableJpaAuditing`.
- `AuditingEntityListener`.
- `AuditorAware<T>`.
- `DateTimeProvider`.

These are **Spring Data annotations**, not standard Jakarta Persistence annotations. They build on JPA entity listeners alongside Spring Data integration.

### 20.1. Entity using Spring Data Auditing

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.time.Instant;

@Entity
@EntityListeners(AuditingEntityListener.class)
public class AuditedTask {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @CreatedDate
    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    @Column(nullable = false)
    private Instant updatedAt;

    @CreatedBy
    @Column(nullable = false, updatable = false)
    private String createdBy;

    @LastModifiedBy
    @Column(nullable = false)
    private String updatedBy;

    @Version
    private long version;

    protected AuditedTask() {}

    public AuditedTask(String title) {
        this.title = title;
    }
}
```

### 20.2. Remember configuration

Annotations on fields alone **are not enough**. You must enable auditing, register the listener properly, configure the actor source, and (for deterministic tests) configure the time source. Depending on Spring Data version, wiring/bytecode aspects or dependencies may be required; check your active framework.

---

## 21. Configuring `AuditorAware` and `DateTimeProvider`

A sample Spring configuration:

```java
package demo.config;

import demo.audit.CurrentActor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

@Configuration
@EnableJpaAuditing(
    auditorAwareRef = "auditorAware",
    dateTimeProviderRef = "auditDateTimeProvider"
)
public class AuditConfig {

    @Bean
    AuditorAware<String> auditorAware(CurrentActor actor) {
        return () -> Optional.of(actor.requireActorId());
    }

    @Bean
    DateTimeProvider auditDateTimeProvider(Clock clock) {
        return () -> Optional.of(Instant.now(clock));
    }
}
```

### 21.1. Why does `DateTimeProvider` help testing?

Swap the production `Clock` bean for a fixed/mutable clock in tests. `@CreatedDate` and `@LastModifiedDate` receive the exact instant from the provider, independent of the JVM's wall clock.

### 21.2. Why does `AuditorAware` help testing?

Swap `CurrentActor` for a stub returning `"test-user-17"`. The listener gets a deterministic actor even in tests without real web authentication.

### 21.3. Do not assume `Optional.empty()` is always valid

If `AuditorAware` returns `Optional.empty()` and `createdBy`/`updatedBy` have `nullable=false`, persisting may fail. Application policy must define which actor is used for scheduled jobs or unauthenticated contexts.

### 21.4. Created/modified values on INSERT

Spring Data supports a "modify on create" setting in supported versions, so `@LastModifiedDate` can be set on INSERT. If the contract requires `updatedAt=createdAt` at creation, configure and test it explicitly rather than assuming behavior across all versions.

---

## 22. Unit testing Spring Data auditing vs. integration testing the listener

If you only test `DateTimeProvider`:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2026-11-15T09:00:00Z"),
    ZoneOffset.UTC
);

DateTimeProvider provider =
    () -> Optional.of(Instant.now(fixed));

assertEquals(
    Instant.parse("2026-11-15T09:00:00Z"),
    provider.getNow().orElseThrow()
);
```

this test proves the provider returns the right time, **not that the JPA listener was invoked and persisted the fields**.

An integration test needs to:

1. Enable `@EnableJpaAuditing`.
2. Use an entity with `@EntityListeners(AuditingEntityListener.class)`.
3. Persist via EntityManager/repository.
4. Call `flush()` to trigger SQL INSERT.
5. Call `clear()` and reload persisted state.
6. Update a business field.
7. Advance `Clock` in the test fixture.
8. `flush/clear` and compare created/modified metadata.
9. Test a no-op and verify provider behavior.
10. Test rollback and bulk JPQL updates.

### 22.1. Do not use a single fixed Clock timestamp to prove time updates

If `Clock` stays at one timestamp across both create and update, `createdAt` and `updatedAt` would look identical. Tests wouldn't know whether `@PreUpdate`/auditing actually ran. To verify updates, use **two distinct timestamps**.

### 22.2. Test actor switching from A to B

Create with actor A, update with actor B, then verify:

```text
createdBy = A
updatedBy = B
```

Testing with only one fixed actor easily misses bugs that overwrite `createdBy` on update.

---

## 23. Database as time source: DEFAULT and triggers

Sometimes systems require **every writer**—JPA apps, JDBC, migrations, other services—to generate timestamps from the database.

A generic SQL table example, adaptable per DBMS:

```sql
CREATE TABLE documents (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100) NOT NULL,
    updated_by VARCHAR(100) NOT NULL,
    version BIGINT NOT NULL
);
```

### 23.1. `DEFAULT` only applies automatically on INSERT

`DEFAULT CURRENT_TIMESTAMP` usually applies when an INSERT omits the column. It **does not automatically make `updated_at` change on every UPDATE**. If the database must manage `updated_at` on updates, use a trigger or a DBMS-specific auto-updating column feature.

### 23.2. Mapping for DB-generated columns

If the application does not assign timestamps and DB defaults handle them:

```java
@Column(
    name = "created_at",
    insertable = false,
    updatable = false
)
private Instant createdAt;
```

Only when the field is omitted from INSERT can the DB default take effect. After persist/flush, the JPA object **does not automatically** have the DB-generated value unless the provider has matching generated-value fetching/mapping configured.

### 23.3. When is `refresh` needed?

```java
em.persist(document);
em.flush();
em.refresh(document);
```

can load DB-generated state if mapping and transaction allow it. Some providers offer dedicated annotations/generated-property mechanisms to read these back more efficiently. Do not assume every `DEFAULT` syncs into Java fields immediately.

### 23.4. `CURRENT_TIMESTAMP` is not the commit timestamp

Some DBMSs define `CURRENT_TIMESTAMP`/`now()` as transaction start time or statement start time, and timezone/precision vary too. For instance, PostgreSQL `now()` typically reflects the start of the transaction. Do not treat default timestamps as proof of actual commit time unless the DBMS offers a specialized mechanism matching that contract.

---

## 24. Application Clock or Database Clock?

| Factor | Application Clock | Database clock |
|---|---|---|
| Ease of unit testing | High | Lower |
| Single clock across multiple app nodes? | Must sync machines | Centralized at DB instance, though topology/replicas still exist |
| Applied to external SQL writers? | No | Yes, if defaults/triggers are right |
| Audit actor from security context | Easy to read in service | Must pass via session/statement/DB mechanism |
| Format/type control | Java time API | SQL types/DB dialects |
| Aligned with domain command time | Easy to capture at command | Depends on when SQL runs |
| Exact commit timestamp | Not automatic | Not automatic with just `CURRENT_TIMESTAMP` |
| Mock clock integration | Yes | Needs fake DB time/trigger tests or different assertions |

### 24.1. Do not create two implicit clock authorities

If Java assigns `updatedAt=clock.instant()` while a DB trigger overwrites `updated_at=CURRENT_TIMESTAMP`, an API response within the same persistence context may return the Java timestamp while the DB saved a different one.

When choosing the DB as authority, define clear mapping and refresh/re-read strategies. When choosing the application as authority, avoid silent overwriting triggers or document/handle them explicitly.

### 24.2. A system may need both timestamps

For example:

- `requestedAt`: when the service received the command.
- `recordedAt`: when the database wrote the row.
- `effectiveAt`: when the business change takes effect.

If multiple meanings are genuinely needed, use **distinct field names** rather than overloading one field with three semantics.

---

## 25. Choosing Java temporal types

Common types:

| Java type | Meaning | Best suited for |
|---|---|---|
| `Instant` | Absolute point on the UTC timeline | Audit timestamps |
| `OffsetDateTime` | Date-time with an offset | APIs needing to preserve expressed offsets |
| `ZonedDateTime` | Date-time with `ZoneId` and rules | Business schedules/recurrences by timezone |
| `LocalDateTime` | Date/time **without timezone** | Local calendars under agreed context |
| `LocalDate` | Calendar date without time | Business dates |
| `java.util.Date`/`Timestamp` | Legacy temporal types | Legacy integration; discouraged for new designs |

### 25.1. Why is `Instant` usually the right default for auditing?

With `Instant`, `2026-11-15T09:30:00Z` is an absolute instant. When displaying to users, convert to a timezone:

```java
Instant savedAt = document.getUpdatedAt();

ZonedDateTime displayed =
    savedAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
```

This does not alter the stored instant.

### 25.2. `LocalDateTime` can cause misunderstandings

`2026-11-15T09:30:00` carries neither UTC nor HCM information. If machine A assumes UTC and machine B assumes local HCM, interpretation differs by 7 hours.

If `LocalDateTime` must be used, define explicit conventions and boundary conversions.

### 25.3. Database column types

PostgreSQL has `TIMESTAMP WITH TIME ZONE` (a misleading name: it stores an instant, not the user's original timezone ID). Other DBMSs have different types and JDBC mappings. Verify `Instant` mapping against your actual provider, DBMS, and version rather than guessing from column names.

---

## 26. Precision: Java nanoseconds vs. database timestamps

`Instant` supports nanosecond precision, yet many database columns store microseconds, milliseconds, or other precisions.

Example:

```text
Java Clock:
  2026-11-15T09:30:00.123456789Z

Database column (microseconds):
  2026-11-15T09:30:00.123457Z
  or 2026-11-15T09:30:00.123456Z
  depending on DB/driver rounding-truncation semantics
```

### 26.1. Assertions can fail even when app logic is right

An integration test:

```java
assertEquals(clock.instant(), reloaded.getUpdatedAt());
```

can fail if the DB rounds or truncates fractional seconds.

Solutions:

- Use test timestamps aligned with supported DB precision, e.g., whole seconds or milliseconds.
- Or normalize expected values using **known DB truncation/rounding rules**.
- Or compare within a schema-defined tolerance, documenting the policy rather than throwing a 2-second window over every error.

### 26.2. Whole-second timestamps for integration examples

```java
Instant t0 = Instant.parse("2026-11-15T09:00:00Z");
Instant t1 = Instant.parse("2026-11-15T10:00:00Z");
```

Using whole-second values lets diverse DBs store and read values consistently. It does not replace verifying production precision if your application truly needs microseconds.

### 26.3. `updatedAt` is not a unique sort key

Two rows can share the exact same `updatedAt`, especially under fixed test clocks or low DB precision. When paginating chronologically:

```jpql
ORDER BY d.updatedAt DESC, d.id DESC
```

you need a unique ID tie-breaker and a policy for timestamps changing during pagination.

---

## 27. Backward clock jumps and monotonicity

System clock values do not always advance monotonically in real time under all conditions. NTP corrections, misconfiguration, migrations, or multiple app nodes can produce a later timestamp that is **smaller than** a previous timestamp.

### 27.1. Contracts to choose from

Requirements might specify:

- `updatedAt` is the **wall-clock timestamp at processing time**; it may move backward during clock anomalies.
- `updatedAt >= createdAt` must always hold; enforce via domain logic/database.
- Every mutation is ordered strictly by `@Version`, not by comparing timestamps for version order.
- An ordered event log has its own sequence or transaction IDs.

### 27.2. Do not silently hide clock skew by adding 1 ns

A trick like `updatedAt = max(now, old+1ns)` makes timestamps diverge from real time, and DB precision can truncate nanoseconds anyway. If strict monotonic ordering is critical, use a version or sequence.

### 27.3. Testing clock skew

```text
Create at T1
Set test Clock to T0 where T0 < T1
Attempt update
```

If the domain forbids `updatedAt` earlier than `createdAt`, tests should expect an explicit business error or documented policy. If the domain accepts actual system-clock readings, tests confirm that behavior and do not confuse it with version ordering.

---

## 28. `@Version` distinguishes change ordering

An entity:

```java
@Version
private long version;
```

The JPA provider uses version to enforce optimistic concurrency per mapping semantics. When two transactions load the same Document at version N and edit concurrently, one fails with an optimistic conflict at flush/commit.

### 28.1. Why does `updatedAt` not replace `@Version`?

With a fixed Clock:

```text
Transaction A updatedAt = T
Transaction B updatedAt = T
```

equal timestamps do not prove two transactions are identical. Using `updatedAt` as an optimistic lock token can miss lost updates, especially at coarse precision.

### 28.2. Version is not audit history

`version = 7` indicates a count of updates under versioning; it does not tell you the actors of older revisions, which fields changed, or why. An audit trail is needed if the business requires history.

### 28.3. How to test optimistic conflict

Use two independent EntityManagers/transactions:

```text
A loads Document#42(version=0)
B loads Document#42(version=0)

A modifies title + audit metadata
A commits -> version advances

B modifies title + audit metadata based on stale version
B flushes/commits -> optimistic conflict
B rolls back
```

Finally, read the document in a fresh context. Audit metadata must reflect the **winning committed transaction**, not the losing transaction's actor/timestamp.

---

## 29. Do not emit external audit events directly in `@PostUpdate`

An anti-pattern:

```java
@PostUpdate
void afterUpdate() {
    externalMessageBroker.publish("Document updated");
}
```

If the transaction subsequently rolls back, the externally published message cannot roll back. Another system may observe an "updated" event even though the DB saved nothing.

### 29.1. `@PostUpdate` is not after commit

`@PostUpdate` is a JPA lifecycle callback tied to the database UPDATE. The transaction outcome happens afterward.

### 29.2. Spring `@TransactionalEventListener(AFTER_COMMIT)`

Spring allows handling events after transaction commit via `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` in a properly configured setup.

This avoids premature publishing, yet **does not automatically guarantee durable delivery**: if the process crashes right after commit before the event handler dispatches the message, the notification can still be lost.

### 29.3. When reliability is required: transactional outbox

In the same transaction:

```text
UPDATE document metadata
INSERT outbox event row
COMMIT both
```

After commit, a worker/CDC reads the outbox, dispatches the event, and marks it processed with retries and idempotency. On rollback, both Document and outbox row roll back.

This is a different strategy from simple timestamp callbacks, used when reliable audit/event integration is needed.

---

## 30. Last-modified fields vs. audit history

An entity with four audit columns stores only the **most recent state**.

If the business requires history:

```text
Revision 1:
  action=CREATE
  actor=user-7
  at=T0
  title: null -> "Draft"

Revision 2:
  action=UPDATE
  actor=editor-2
  at=T1
  title: "Draft" -> "Reviewed"

Revision 3:
  action=UPDATE
  actor=editor-3
  at=T2
  title: "Reviewed" -> "Approved"
```

you need a revision record for every change per contract.

### 30.1. History options

1. Application service writes `document_revisions` in the same transaction.
2. Hibernate Envers or an equivalent audit provider, per version/configuration.
3. Database triggers writing a history table.
4. CDC (change data capture) from database logs.
5. Event sourcing if the domain truly treats the event log as the source of truth.

### 30.2. Choosing the right tool for the purpose

| Need | Suitable tool |
|---|---|
| Show "last modified when by whom" | created/updated metadata |
| Detect concurrent writes | `@Version` and transaction strategy |
| Know previous values of `title` | Audit revisions/history |
| Distribute events to other services after commit | Outbox/CDC |
| Query exact state at a historical point in time | Temporal/audit history and snapshot policy |
| Erase personal data per legal regulations | Retention/erasure policy covering history too |

### 30.3. Do not call `@PreUpdate` a complete audit log

`@PreUpdate` stamps last-modified fields. It does not capture reliable old/new snapshots, cover bulk/native writes, or provide commit-boundary guarantees.

---

## 31. Bulk JPQL updates skip entity callbacks

Example:

```java
int changed = em.createQuery(
    """
    UPDATE Document d
    SET d.title = :title
    WHERE d.id = :id
    """)
    .setParameter("title", "Imported")
    .setParameter("id", 42L)
    .executeUpdate();
```

This query does not invoke `Document.rename(...)`, `@PreUpdate`, or Spring Data auditing per entity.

### 31.1. Manually assign audit fields in bulk updates

If the application is the authority:

```java
Instant at = clock.instant();
String actor = currentActor.requireActorId();

int changed = em.createQuery(
    """
    UPDATE Document d
    SET d.title = :title,
        d.updatedAt = :at,
        d.updatedBy = :actor
    WHERE d.id = :id
    """)
    .setParameter("title", "Imported")
    .setParameter("at", at)
    .setParameter("actor", actor)
    .setParameter("id", 42L)
    .executeUpdate();
```

### 31.2. Do not forget `@Version` on bulk updates

Bulk JPQL does not automatically apply optimistic version checks or increments like dirty-checking updates on managed entities. When consistency demands it, the query may need to increment `version` and include a version predicate or another policy. Conceptual example:

```jpql
UPDATE Document d
SET d.title = :title,
    d.updatedAt = :at,
    d.updatedBy = :actor,
    d.version = d.version + 1
WHERE d.id = :id
  AND d.version = :expectedVersion
```

Then check `executeUpdate() == 1` before considering the update successful. Verify exact syntax and concurrency behavior on your target entity mapping, version type, JPQL provider, and DB.

### 31.3. L1 can still become stale

If Document#42 was already managed in the EM before the bulk update, the Java object still holds the old title. Design `clear()/refresh` or transaction boundaries appropriately; do not expect bulk JPQL to update managed instances automatically.

---

## 32. Native SQL, database triggers, and external writers

If a job uses JDBC:

```sql
UPDATE documents
SET title = 'Migration'
WHERE id = 42;
```

JPA callbacks and Spring Data auditing do not run because the operation bypasses the managed entity lifecycle.

### 32.1. An "all writers" contract needs a consistent strategy

If every UPDATE—even outside the ORM—must always update `updatedAt`:

- Use a schema/engine-appropriate database trigger.
- Or require every write path to set `updatedAt` explicitly and test each path.
- Or block direct writes and expose a single unified write API.
- Or combine protective triggers with application actor metadata under a clear conflict policy.

### 32.2. Triggers do not automatically know the end user

Databases typically see a connection user or service account; many end users share one DB principal. To record `updatedBy` as the business actor, pass the actor from the application via a reliable mechanism and ensure connection pooling/session context never leaks across requests.

### 32.3. Watch out when the ORM also writes timestamps

If both JPA and a DB trigger set `updatedAt`, persisted state can diverge from in-memory object state. Pick one authority or establish a refresh strategy after database-generated values.

---

## 33. Soft delete and audit trails

Instead of hard DELETEs, some domains use:

```text
deleted = true
deletedAt = T
deletedBy = user-5
```

This is a **business state transition**. A domain method can handle it:

```java
public void softDelete(Instant now, String actorId) {
    if (deleted) {
        return; // idempotency policy
    }

    deleted = true;
    deletedAt = now;
    deletedBy = actorId;
    updatedAt = now;
    updatedBy = actorId;
}
```

This pattern illustrates an **extended** entity carrying `deleted`, `deletedAt`, and `deletedBy` fields; it cannot be pasted verbatim into `Document` from Section 9 without adding those mappings.

### 33.1. When soft delete uses bulk update

If soft-deleting via a JPQL bulk UPDATE, callbacks do not run. Update `updatedAt`/`updatedBy`/`deletedAt`/`deletedBy` in the same bulk query or delegate to a DB trigger.

### 33.2. On hard delete

Deleting the row removes last-modified fields from the primary table. If you need to trace who deleted it, maintain a durable audit history, tombstone, or event. `@PreRemove` does not preserve history after the row is gone.

### 33.3. Query filters and auditing

If repositories filter `deleted=false` by default, integration tests for soft delete need a way to read deleted rows to verify metadata. Do not confuse "find returned nothing" with "row was physically deleted".

---

## 34. Separating event time from processing time

In a message-processing system:

```text
User action happened:       09:00
Message received by broker: 09:00:02
Worker processed:           09:07
DB committed:               09:07:01
```

These timestamps serve distinct purposes:

- `occurredAt`: when the event happened at the source.
- `receivedAt`: when the system received it.
- `processedAt`: when the worker processed it.
- `updatedAt`: modification metadata written by the application per contract.
- `committedAt`: commit time if measured by a dedicated mechanism.

### 34.1. Do not equate client-provided event timestamps with audit "now"

Clients can send timestamps from skewed device clocks. For trustworthy audit metadata, generate timestamps on the server/service/DB, or store `clientOccurredAt` separately alongside its trust level.

### 34.2. Retrying the same message

When a worker retries an idempotent event, decide:

- Should a retry that changes no data update `updatedAt`?
- Keep the old `occurredAt` or stamp the worker's new `processedAt`?
- Record an additional audit revision for an already-processed event?
- How will idempotency keys/versions prevent duplicate processing?

Pick one contract and test replaying the same event multiple times.

---

## 35. Actors in HTTP, batch jobs, and message consumers

A single `CurrentActor` interface can have multiple implementations.

### 35.1. HTTP requests

The actor source is the authenticated subject ID provided by the security layer. With Spring Security, a service adapter can inspect `SecurityContextHolder`, while entities remain independent of that API.

### 35.2. Scheduled jobs

The actor source can be `system:nightly-cleanup` or `service:catalog-sync`. Updating data without any identity strips auditing of meaning.

### 35.3. Message consumers

A message may carry an initiator user ID, which must be verified according to trust boundaries and service authentication. Both `initiatedBy` and `processedBy` can be stored if the business requires both.

### 35.4. Asynchronous threads

Thread-local security contexts do not automatically propagate across executors or reactive pipelines. Do not assume calling `CurrentActor` on a worker thread sees the same principal as the HTTP thread. Pass the actor explicitly in the command context or use verified context propagation.

### 35.5. Test every actor source

Verify:

- Valid user.
- Anonymous requests rejected when required.
- Admin/impersonation: store initiator or effective actor? Policy must be explicit.
- Service account.
- Background job.
- Async consumer.
- Malformed/missing actor ID.
- Tenant mismatch.

---

## 36. Multi-tenancy and auditing

If the system serves multiple tenants, a Document may need:

```text
tenantId
createdBy
updatedBy
createdAt
updatedAt
```

### 36.1. Actor IDs may collide across tenants

`user-7` might be unique only within one tenant. Audit identity should be properly scoped, e.g., `(tenantId, userId)` or a globally unique user ID matching the auth model.

### 36.2. Do not bury tenant only inside a mutable actor string

For reliable traceability, store `tenantId` in a dedicated field and ensure every write enforces tenant authorization. Audit actor fields do not replace tenant filtering.

### 36.3. Cross-tenant updates must be rejected

A request from tenant A must never update tenant B's Document merely by knowing its ID. If an update is rejected on auth, leave behind no audit metadata or history rows implying it succeeded.

### 36.4. Watch out during batch migrations

If a script migrates data from tenant A to tenant B, establish a policy on preserving old `createdAt`/`createdBy` versus stamping migration actor/time. Do not silently assume legacy metadata remains valid after migration.

---

## 37. Does "Created" always mean INSERT time?

It depends on the domain:

- Entering a contract signed yesterday into the system today: `contractSignedAt` is yesterday, while `createdAt` may be today.
- Importing legacy data with an original creation timestamp: you may want to preserve a separate `sourceCreatedAt`.
- Replaying an event log: `eventOccurredAt` is not `processedAt`.
- Duplicating a document template: the copy is a new entity with a fresh `createdAt`; do not copy source audit metadata unless explicitly required.

### 37.1. Name source timestamps explicitly

If historical timestamps must be preserved:

```text
sourceCreatedAt
importedAt
createdAt
```

may be three distinct fields. Using `createdAt` as a catch-all bucket for every kind of date makes reports and tests confusing.

### 37.2. Migration policies

When importing 1 million rows, specify explicitly:

- Preserve original `createdAt` or stamp import time?
- Is the original `createdBy` still identifiable?
- Use the import actor or the historical actor?
- Keep legacy `updatedAt`?
- How should initial `version` be set?
- Will triggers overwrite timestamps?
- Do batch JPQL/native inserts bypass JPA listeners?

This is part of data audit design, not merely entity mapping.

---

## 38. Avoid accepting time-sensitive metadata from clients

An anti-pattern:

```java
@PostMapping("/documents")
public void create(@RequestBody Document document) {
    repository.save(document);
}
```

If entities are deserialized directly, clients can supply `createdAt`, `createdBy`, or `version`. Depending on binding and mappings, untrusted input can flow deep into the persistence layer.

### 38.1. Use dedicated request DTOs

```java
public record CreateDocumentRequest(String title) {}
```

Controller calls:

```java
Long id = service.create(request.title());
```

The service supplies actor and time itself. Never use entity audit fields as writable request contracts.

### 38.2. Dedicated response DTOs

```java
public record DocumentResponse(
    Long id,
    String title,
    Instant createdAt,
    Instant updatedAt,
    String createdBy,
    String updatedBy,
    long version
) {}
```

Choose which fields to return according to authorization/privacy policies. You may omit `createdBy` or `updatedBy` for unauthorized viewers.

---

## 39. Relationship with optimistic locking and REST

An update API may accept an expected version via ETag/`If-Match` or request body per contract:

```text
Document version = 7
Client A updates -> version = 8
Client B based on version = 7 -> conflict
```

### 39.1. Version is a concurrency tool

Use optimistic locking to detect stale updates. Audit metadata records only the actor/time of the **successful transaction**.

### 39.2. Do not update audit fields before checking permissions

If a user is unauthorized to modify a Document, the service must reject without mutating `title` or `updatedAt`. A valid transaction rolls back anyway, yet checking authorization before mutations is cleaner.

### 39.3. Order of actor/time resolution in services

To prevent bad metadata sources:

```text
authenticate -> authorize
load entity
validate command
detect no-op
read trusted actor/time
mutate + stamp
flush/commit
```

Some use cases capture time earlier as `requestReceivedAt`, in which case store that timestamp in its own field.

---

## 40. `@PreUpdate` and collection modifications

Suppose:

```java
@Entity
class Order {

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;

    @PreUpdate
    void beforeUpdate() {
        updatedAt = Instant.now();
    }
}
```

If code only adds an `OrderLine` in the child table without updating a basic column on the `Order` root, the provider may not emit an UPDATE for the Order root; Order's `@PreUpdate` does not automatically run merely because the business aggregate "changed".

### 40.1. Choosing aggregate boundaries

If the business defines that "Order's `updatedAt`" must change whenever Lines change, the service must touch the Order root (or use a suitable mechanism) when modifying the child collection.

### 40.2. Mapping ownership

`mappedBy` means association ownership resides on the child side. SQL UPDATE/INSERT may affect only `order_lines`. Do not rely on parent `@PreUpdate` to cover all child modifications.

### 40.3. Integration testing with children

- Create Order and OrderLine.
- Record parent `updatedAt`.
- Add a child.
- Flush/commit.
- Reload parent `updatedAt`.
- Evaluate whether the contract requires it to change.
- If needed, update service/aggregate methods and re-test.

---

## 41. Callbacks and transaction ordering

Within one transaction, multiple changes can occur:

```text
T0: load Document
T1: rename "Draft" -> "Reviewed"
T2: JPQL query triggers AUTO flush
T3: rename "Reviewed" -> "Approved"
T4: commit triggers another flush
```

A `@PreUpdate` tied to SQL UPDATEs can run on each flush that issues an UPDATE, not necessarily once per "HTTP request". Therefore:

- If you need "time of last SQL update", callbacks align closely with flushes.
- If you need "time of business command", service stamping is clearer.
- If you need one audit revision per command, do not assume every callback corresponds to one command.
- When multiple dirty transitions occur in one transaction, callback and UPDATE statement counts may surprise you.

### 41.1. Do not use callback count as user action count

A user may edit multiple fields in one command, and a provider may issue one UPDATE or several due to flushes. A callback corresponds to a SQL UPDATE, not a single UI action.

### 41.2. Retrying an entire transaction can stamp a new time

If a transaction retries after an optimistic conflict or deadlock, the service may call `Clock` again, producing a newer `updatedAt` on the retry. If "command received time" must be preserved, pass that timestamp in the command context rather than reading it fresh on every attempt.

---

## 42. Testing callbacks with counters: use caution

You can build a test listener recording `@PrePersist` and `@PreUpdate` to verify invocation at flush. Yet implementations relying on static counters risk test interference when running in parallel.

### 42.1. Prefer persisted effects

Business tests usually care about:

- Timestamps in the DB.
- Actors in the DB.
- Version.
- Unchanged on no-op.
- Absent on rollback.

Do not merely assert a callback method ran while ignoring the final persisted state.

### 42.2. When you must test the callback count itself

Use a test-scoped fixture/provider hook or log/SQL capture; avoid global mutable singletons if tests run concurrently.

### 42.3. Do not treat inter-entity callback ordering as absolute

JPA specifies callback invocation rules, yet SQL update order across multiple entities depends on the provider, flush ordering, cascades, and batching. Do not design business logic assuming "Parent's callback always runs before Child's callback" without an actual guaranteed contract.

---

## 43. Testing database-generated timestamps

If `createdAt` is generated by a database default, a deterministic `Clock.fixed` in Java cannot control the DB clock. Options:

1. Use a test database with a supported time-injection/override feature.
2. Assert the value falls within a before/after window with an appropriate tolerance once DB semantics are understood.
3. Use a test SQL function/compatible test schema if architecture permits.
4. Assert invariants (non-NULL, unchanged on update) instead of an exact `Instant`.
5. Use a controllable trigger/time-source abstraction in dedicated integration environments.

### 43.1. Do not compare SQL `NOW()` against the system clock with arbitrary tolerance

The database may use transaction start time; statements take time; application clocks drift. Asserting "within 1 second of Java now" can flake even when the DB behaves properly. Understand the time source and control test conditions.

### 43.2. DB triggers and rollback

If a trigger writes to a history table within the **same transaction**, those writes normally roll back with the transaction. If a trigger produces side effects outside the DB transactional boundary, test that separately. Do not claim "triggers always write immutable audits even on rollback".

---

## 44. Can `createdAt` be null before flush?

It depends on the strategy.

With service stamping:

```java
Document d = new Document("Draft");
d.markCreated(t0, "user-7");
// createdAt has a value immediately, before em.persist().
```

With `@PrePersist`:

```java
Document d = new Document("Draft");
// createdAt may still be null.
em.persist(d);
// @PrePersist sets it when lifecycle callback runs per provider.
```

With DB defaults:

```java
Document d = new Document("Draft");
em.persist(d);
// Java field may still be null until DB value is fetched/refreshed.
```

### 44.1. Do not test at the wrong milestone

If the design relies on callbacks or DB defaults, a unit test checking `new Document().getCreatedAt()` does not mean "JPA auditing failed". Test at the appropriate lifecycle boundary.

### 44.2. Unpersisted data and validation

You can design constructors to require audit metadata or use factory methods so entities are complete right from instantiation. This fits domains requiring audit invariants prior to persistence.

---

## 45. Tracking "who modified" in Spring Security

A conceptual adapter:

```java
@Component
public class SpringSecurityCurrentActor
        implements CurrentActor {

    @Override
    public String requireActorId() {
        Authentication auth =
            SecurityContextHolder.getContext()
                .getAuthentication();

        if (auth == null || !auth.isAuthenticated()
                || auth instanceof AnonymousAuthenticationToken) {
            throw new IllegalStateException(
                "Authenticated actor required");
        }

        return auth.getName();
    }
}
```

Imports (Spring Security):

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
```

### 45.1. `auth.getName()` is a starting point, not always a global immutable ID

In production, many systems need a stable subject/user ID from a custom principal or verified JWT claim. Usernames and emails can change. Pick an ID matching your identity model.

### 45.2. Actor context in async tasks

`SecurityContextHolder` typically uses thread-locals in common setups. If code runs on an async executor without context propagation, the adapter may find no principal. Tests must simulate real execution paths or pass an explicit `AuditActor`.

### 45.3. Impersonation

If an admin acts "on behalf of" someone else, you may need to store both:

```text
effectiveActorId = user-123
initiatingActorId = admin-9
```

Do not store a single name blurring the source of the action. That is an audit and business security decision.

---

## 46. Are edits outside a transaction valid?

JPA managed mutations synchronize to the database per transaction semantics. If code edits an entity after the persistence context closes or while detached:

```java
Document detached = ...;
detached.rename("New", t1, "user-7");
```

metadata changes in the Java object, yet **does not persist automatically**. To save, you must run a transaction/merge or load the managed entity and apply the command properly.

### 46.1. Merging detached state and metadata

`em.merge(detached)` copies state from the detached entity onto a managed instance, including unwanted fields if uncontrolled. Never trust a detached object from a client to overwrite `createdAt`, `createdBy`, or `version`.

### 46.2. Prefer command-based updates

Prefer:

```text
load managed entity by ID
authorize
apply allowed changes
stamp audit
flush/commit
```

instead of deserializing entire entities from JSON and merging arbitrarily.

### 46.3. `@Column(updatable=false)` does not replace access control

It keeps the ORM from updating the column in SQL, yet does not replace domain validation, API DTOs, or audit data protection.

---

## 47. Precision, sorting, and boundary testing

A thorough test suite should cover:

| Case | Expectation |
|---|---|
| Created and updated in same second | Metadata may share timestamp; version is separate |
| Update across DST transition | `Instant` does not shift across DST |
| Display in `Asia/Ho_Chi_Minh` | Only presentation converts; DB instant stays untouched |
| Dec 31 -> Jan 1 boundary | Date formatting does not alter epoch |
| DB truncates microseconds | Test uses precision-aware assertions |
| Backward clock jump | Follows chosen policy |
| App nodes with differing clocks | Monitor clock skew; never use timestamps as unique IDs |
| Sort by `updatedAt` | Tie-breaker using ID |
| User changes display name | `createdBy` holds stable ID |
| User account deleted | Clear audit actor retention/privacy policy |

### 47.1. Do not use `LocalDateTime.now()` for UTC auditing

`LocalDateTime.now()` depends on the JVM default timezone. If an absolute instant is intended, use `Instant.now(clock)` and map/serialize per an agreed UTC contract.

### 47.2. Avoid asserting with local time strings

Assert `Instant` values directly. String/offset formatting belongs to the serialization layer and should be tested separately.

---

## 48. Auditing multiple changes within one transaction

A service may modify the same entity twice:

```java
document.rename("Reviewed", t1, "editor-1");
document.rename("Approved", t2, "editor-2");
em.flush();
```

Persisted result under service stamping is:

```text
title=Approved
updatedAt=t2
updatedBy=editor-2
```

This is **last-modified metadata**. It does not record two revisions "Reviewed" and "Approved". If per-command history is needed, the application must write revision events/tables explicitly and decide whether to keep unflushed intermediate states.

### 48.1. One transaction does not equal one audit event

A transaction may process multiple commands, or one command may touch multiple entities. Define the unit of audit revision:

- One entity update.
- One business command.
- One transaction.
- One field change.
- One external event.

### 48.2. Batch INSERTs

When importing 10,000 records for one command time, you may want all rows to share the same `importedAt`. Calling `Instant.now()` in a callback per entity yields slightly differing timestamps. Passing one `Clock.instant()`/`AuditContext` for the batch yields clearer semantics.

---

## 49. One `AuditContext` instead of passing many parameters

When domain methods need actor, time, `requestId`, and source, bundle them:

```java
package demo.audit;

import java.time.Instant;
import java.util.Objects;

public record AuditContext(
    Instant at,
    String actorId,
    String requestId
) {
    public AuditContext {
        Objects.requireNonNull(at);
        Objects.requireNonNull(actorId);
        Objects.requireNonNull(requestId);
    }
}
```

A service factory:

```java
public AuditContext currentAuditContext(String requestId) {
    return new AuditContext(
        clock.instant(),
        currentActor.requireActorId(),
        requestId
    );
}
```

### 49.1. Benefits

- Consistent timestamp across entities within one business command.
- Explicit actor identity.
- Correlation/`requestId` can be recorded in history/outbox.
- Easy for tests to supply a fixed context.
- Reduces risk of services forgetting one of the metadata fields.

### 49.2. Do not dump every audit field onto every entity

`requestId` can be valuable in audit history without needing to live on every business row. Choose which fields are stored per use case.

### 49.3. `AuditContext` is data, not a security token

`requestId` and `actorId` provided by the service must come through auth/trust policies. Do not use a record like this to bypass authorization checks.

---

## 50. Comprehensive test matrix

| Scenario | Check on object | Check in DB | Notes |
|---|---|---|---|
| CREATE | `createdAt=updatedAt=T0` | Both persisted | Creation/modification actor |
| Real UPDATE | `updatedAt=T1` | Update persisted | `createdAt` unchanged |
| NO-OP update | `updatedAt` unchanged | No metadata change | Per policy |
| ACTOR change | `updatedBy` is actor B | `createdBy` remains actor A | Separate identities |
| ROLLBACK create | Object stamped | No committed row | Flush is not commit |
| ROLLBACK update | Object has new stamp before rollback | DB keeps old values | Fresh EM/transaction |
| `@PrePersist` | Callback runs per lifecycle | Fields inserted properly | Test flush |
| `@PreUpdate` | Callback on actual UPDATE | Timestamp accurate | Not just calling `save` |
| Bulk JPQL UPDATE | Callbacks bypassed | Audit handled separately | Version/state |
| Native SQL UPDATE | Bypasses callbacks | Trigger/app policy | External writers |
| Parent-only field update | Parent audited | Parent row updated | ORM dirty checking |
| Child-only update | Parent callback may not run | Per aggregate policy | Touch parent if needed |
| Clock skew | Explicit domain behavior | Precision-aware | Policy |
| DB-generated timestamp | Object may lag until refresh | DB authority | Trigger/default |
| Optimistic conflict | Losing transaction errors | Winner metadata persisted | Rollback/retry |
| Soft delete | `deletedAt`/`deletedBy` | Tombstone persisted | History needed if hard-deleted |
| Concurrent node clocks | Timestamps may skew | Version/sequence | Do not replace locks |
| Batch import | Single `AuditContext` | Consistent fields across rows | Avoid global statics |
| Async worker | Explicit actor | `updatedBy` is service actor | Context propagation |
| Tenant mismatch | No mutation | No audit write | Authorization |
| Audit history | Revision row/event | Rolls back with transaction | Outbox if external |

---

## 51. Testing update rollback separately

An integration test can:

1. Create initial Document with T0, actor A, and **commit**.
2. Open a new transaction.
3. Set Clock=T1, actor B.
4. Rename Document and `flush()`.
5. Intentionally throw an exception to roll back.
6. Open a fresh EntityManager/transaction.
7. Reload Document.
8. Verify `title`, `updatedAt`, `updatedBy`, and `version` still match the committed T0/A state.

### 51.1. Do not assert only on the object after rollback

A managed Java object after rollback may retain previously mutated field values or sit in an unreliable state for continued use. Open a fresh context to verify the DB.

### 51.2. If history/outbox exists

Verify that no revision/event for the failed update **appears as committed data**. This is why history/outbox rows must be written inside the same transaction or tied to transaction outcome.

### 51.3. External notifications

Never assert "email sent successfully" before commit. With an outbox, assert the outbox row exists only after commit and the worker enforces idempotency.

---

## 52. Testing concurrency properly

A two-transaction experiment using two EntityManagers:

```text
Initial DB:
 Document#42 title="Draft", version=0
 updatedAt=T0, updatedBy=A

EM A / Transaction A:
 load Document#42 version=0

EM B / Transaction B:
 load Document#42 version=0

A:
 rename("Reviewed", T1, actor A1)
 flush + commit

B:
 rename("Approved", T2, actor B1)
 flush/commit -> expected conflict via @Version
 rollback

Final:
 title="Reviewed"
 updatedAt=T1
 updatedBy=A1
 version incremented per successful update
```

### 52.1. Different from two sequential service calls

Two sequential calls simply read the new version after the first commit. To reproduce an optimistic conflict, both transactions must **load the old state before either commits**, then update.

### 52.2. Use latches, not sleep

In automated tests, use `CountDownLatch`/barriers to coordinate "both loaded" and "A committed", rather than relying on `Thread.sleep()`.

### 52.3. Observe exceptions at flush/commit

`OptimisticLockException` may surface at flush or commit depending on the provider and transaction manager. If Spring translates exceptions, the outer exception class may differ; verify the root cause/SQL state against your integration stack.

### 52.4. Retry policy

If retrying from B, the fresh transaction must reload current state and decide how to reapply the command. Do not reuse the stale detached object and audit timestamp from the losing transaction without an explicit policy.

---

## 53. Audit metadata does not replace event sourcing

If the requirement is:

> Reconstruct the full state of a Document as of yesterday and know the order in which every command was processed.

four audit columns on the primary row **are not enough**.

Event sourcing/audit history requires:

- Event identity and ordering.
- Actor and occurred/recorded times.
- Payload/field changes.
- Schema evolution.
- Transactional integrity.
- Snapshot/replay strategy.
- Retention/privacy policies.
- Idempotency and uniqueness.
- Replay testing.
- Handling corrections/deletions.

Do not adopt event sourcing just because you need `createdAt`/`updatedAt`. Conversely, do not promise legal-grade auditing from two lifecycle callbacks alone.

---

## 54. Security and privacy of audit fields

Audit metadata can contain sensitive data:

- User IDs.
- Email addresses if mistakenly used as actor IDs.
- Device/request IPs.
- Resource ownership.
- Employee names handling records.

### 54.1. Do not expose all audit metadata to clients unnecessarily

A public response might return only `updatedAt`. A back-office admin response might be authorized to see `updatedBy`. Enforce authorization controls at the API/DTO layer.

### 54.2. Retention

When maintaining audit history, define retention durations and data-subject privacy policies. Do not log every change forever merely because the framework makes it easy.

### 54.3. Logs containing actor and request IDs

Avoid dumping access tokens, session secrets, or full request bodies into audit histories or logs. Correlation IDs and stable user IDs usually suffice.

### 54.4. Must the audit trail be tamper-evident?

For compliance requirements, evaluate database permissions, write-once policies, signed records, or external immutable storage according to your threat model. `@Column(updatable=false)` is only an ORM hint, not a legally defensible tamper-proof guarantee.

---

## 55. Performance: what is the cost of audit metadata?

Adding four audit columns is generally lightweight, yet carries implications:

- Every business update writes additional fields.
- Updating `updatedAt` on a no-op causes unnecessary DB UPDATEs.
- Updates can churn an `updated_at` index.
- Sorting/filtering by `updatedAt` requires suitable indexes.
- Audit history can multiply record volume significantly.
- Database triggers add latency and locking footprint.
- Outbox/CDC generates extra writes and replication work.
- Cache invalidation may spike if meaningless requests cause UPDATEs.

### 55.1. Do not touch metadata on every GET

A read-only GET must never modify `updatedAt` by default. If you need `lastAccessedAt`, define a separate field/collection and consider write frequency or an analytics pipeline. Using `updatedAt` for read accesses corrupts last-modified semantics.

### 55.2. Touch only when business state changes

When the contract calls for it, domain methods returning a clear boolean/dirty flag help eliminate redundant writes.

### 55.3. Indexes

Example:

```sql
CREATE INDEX idx_documents_updated_id
ON documents(updated_at DESC, id DESC);
```

An index speeds up "recently modified" lists yet increases UPDATE cost. Measure actual workload rather than adding indexes blindly just because audit fields exist.

---

## 56. Common pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| Flaky timestamp unit tests | Hardcoded `Instant.now()` | Inject `Clock`, use fixed `Instant` |
| `createdAt`/`updatedAt` off by a few ns on CREATE | Calling `now` twice | Capture one `Instant` and assign both |
| `@PreUpdate` does not run on `save` | No dirty UPDATE / different lifecycle | Test flush + real change |
| `@PreUpdate` does not run on bulk JPQL | Bulk bypasses callbacks | Stamp inside query or use trigger |
| `@PostUpdate` emits event then DB rolls back | Callback is not after commit | Transactional outbox/after-commit policy |
| `updatedAt` changes when nothing changed | Service always touches timestamp | No-op detection, clear contract |
| `createdBy` changes on UPDATE | Buggy setter/callback assignment | Keep `createdBy` immutable |
| JPA `@Column(updatable=false)` still modified by native SQL | Mapping does not block native writers | DB constraints/permissions/triggers |
| Spring auditing fields are NULL | Listener/provider not enabled | Enable auditing + `AuditorAware`/`DateTimeProvider` |
| Batch job lacks `updatedBy` | No web principal | Explicit service actor |
| Async audit records wrong actor | Thread context not propagated | Command context/propagation |
| Reloading in test still sees old object | Persistence context identity map | `flush`/`clear`, fresh transaction |
| DB timestamp differs from expected by a few µs | Precision/rounding | Precision-aware tests |
| Test reading default timestamp sees null | Java hasn't refreshed DB-generated value | Fetch generated state/refresh |
| Rollback test still sees modified field | Inspecting stale Java object | Fresh EntityManager to inspect DB |
| `updatedAt` earlier than `createdAt` | Clock skew or mixed time sources | Choose clear policy/source |
| `@Version` does not increment on bulk UPDATE | Bulk bypasses version management | Manage version explicitly |
| Parent `updatedAt` unchanged when child added | Parent row SQL did not UPDATE | Touch aggregate root when needed |
| Audit history missing events | Only last-modified columns exist | Revision table/Envers |
| `createdAt` equals last imported date | Confusing business time with system time | Separate fields by semantics |
| DB trigger overwrites Java value | Two competing authorities | Pick one authority and refresh policy |
| Spring `@Cacheable` confused with auditing | Similar annotation names unrelated | Use correct package |
| Actor spoofed from request body | Broken trust boundary | Read actor from authenticated context |
| Test passes on H2 yet fails in production | Different mapping/time precision/dialect | Integration test on target DB |
| SQL wrote `updatedAt` yet transaction uncommitted | Flush is not commit | Test transaction outcome separately |

---

## 57. Practice A — Service stamping and `Clock.fixed`

1. Create entity `Document` with `createdAt`, `updatedAt`, `createdBy`, and `updatedBy`.
2. Add a constructor taking only `title`.
3. Add `markCreated(Instant, actor)` and `rename(title, Instant, actor)`.
4. Write the `CurrentActor` interface.
5. Create a fixed Clock at T0.
6. Have the service create Document with actor A.
7. Assert all four audit fields on the Java object.
8. Advance Clock to T1 using `MutableClock`.
9. Rename using actor B.
10. Assert creation fields remain T0/A and modification fields are T1/B.
11. Try renaming to the same value and verify `updatedAt` does not change.
12. Do not use `Thread.sleep`.

## 58. Practice B — From unit test to persisted state

1. Create the `documents` schema with the four audit columns.
2. Run a test with `em.persist` and `em.flush`.
3. Save the ID.
4. Call `em.clear()`.
5. Reload with `em.find`.
6. Assert the `Instant`/actor values match.
7. Use whole-second timestamps to avoid unnecessary precision mismatches.
8. Try updating, flushing, clearing, and asserting again.
9. Make explicit whether the test rolls back at the end or truly commits.
10. Try with L2 cache enabled and read via suitable query/native strategy.

## 59. Practice C — `@PrePersist`/`@PreUpdate`

1. Create `TimestampedEntity` with callbacks.
2. Persist a subclass entity.
3. Record when callbacks run relative to SQL INSERT.
4. Modify a basic field.
5. Flush and verify `updatedAt`.
6. Call save/no-op and note whether UPDATE/callbacks run on your provider.
7. Execute a SELECT query triggering AUTO flush and observe callback timing.
8. Try two flushes inside the same transaction.
9. Explain why callback events do not equal business commands.
10. Compare exact testability against an injectable `Clock`.

## 60. Practice D — Spring Data auditing

1. Add `AuditedTask` with `@CreatedDate`/`@LastModifiedDate`.
2. Add `@CreatedBy`/`@LastModifiedBy`.
3. Attach `AuditingEntityListener`.
4. Enable `@EnableJpaAuditing`.
5. Provide `AuditorAware<String>` and `DateTimeProvider`.
6. In tests, use `Clock.fixed`/`MutableClock`.
7. Persist with actor A.
8. Flush/clear and assert creation metadata.
9. Advance time and update with actor B.
10. Flush/clear and assert modification metadata.
11. Test with missing auditor and verify policy.
12. Run bulk JPQL to prove the listener does not run per row.

## 61. Practice E — Triggers and DB defaults

1. Create a table with `DEFAULT CURRENT_TIMESTAMP`.
2. Map `createdAt` with `insertable=false, updatable=false`.
3. Persist an entity without setting `createdAt` in Java.
4. Flush, then refresh/reload the value.
5. Determine DB timezone and timestamp precision.
6. Update a field and observe whether `DEFAULT` updates `updatedAt`.
7. Add an update timestamp trigger on the test DB.
8. Repeat via direct JDBC.
9. Compare DB-generated timestamps with application `Clock`.
10. Decide authority and refresh policy.

## 62. Practice F — Rollback

1. Commit an initial Document at T0/A.
2. Open another transaction.
3. Change title at T1/B and flush.
4. Throw an exception and roll back.
5. Open a fresh EM.
6. Load Document and confirm it still has T0/A and the old title.
7. Confirm persisted `version` did not increment due to rollback.
8. If audit revisions/outbox exist, confirm no committed row exists for the failed update.
9. Explain why `@PostUpdate` is not after commit.

## 63. Practice G — Bulk updates and `@Version`

1. Load Document#42 at version N.
2. Use a JPQL bulk UPDATE to change `title` without setting audit fields.
3. Observe that callbacks do not run automatically.
4. Inspect the DB and observe the metadata/version mismatch.
5. Rewrite the bulk query to set `updatedAt`/`updatedBy`.
6. Add version increment/`expectedVersion` predicate if needed.
7. Check affected row count.
8. Clear persistence context and reload.
9. Explain why you cannot rely solely on `@PreUpdate`.
10. Repeat with native SQL/trigger test.

## 64. Practice H — Concurrency

1. Use two independent EntityManagers/transactions.
2. Both load version N before either commits.
3. A modifies `title` with T1/A1.
4. B modifies `title` with T2/B1.
5. Let A commit successfully.
6. Let B flush/commit and record the exception.
7. Roll back B.
8. Read state from a fresh context.
9. Assert A1/T1's metadata, un-overwritten by B1/T2.
10. Attempt retrying transaction B per policy.
11. Do not use `updatedAt` as a concurrency key instead of `@Version`.

## 65. Practice I — Aggregate children

1. Create an Order with Lines.
2. Record parent Order `updatedAt`.
3. Add a Line via JPA.
4. Flush/commit.
5. Observe whether parent `@PreUpdate` ran.
6. Define the business requirement "Order is modified when a Line changes".
7. Add parent touch in domain/service.
8. Use injected `Clock` for parent timestamp.
9. Re-test persisted parent audit metadata.
10. Explain ownership and differing SQL operations.

## 66. Practice J — Actors and security

1. Create an HTTP command accepting only `title`, not `createdBy`.
2. Obtain the actor from the authenticated principal.
3. Record `createdBy` as a stable user ID.
4. Perform an update from actor B.
5. Reject attempts by clients to modify `createdBy` via request body.
6. Test anonymous requests and verify no fake metadata is written.
7. Test a scheduled job with a service actor.
8. Test an async consumer with explicit audit context.
9. Test tenant mismatch.
10. Verify response DTOs do not leak unauthorized actor fields.

## 67. Practice K — Audit history and outbox

1. Create table `document_revisions`.
2. When updating Document, write a revision row in the same transaction.
3. Store actor, `Instant`, old/new title, and request ID per policy.
4. Commit and verify both Document and revision persisted.
5. Roll back and verify neither exists as a committed update.
6. Add an outbox table for `DocumentUpdated` events.
7. Write outbox in the same transaction.
8. Write a consumer reading the outbox with retries and idempotency.
9. Simulate worker crash after commit but before publish.
10. Prove the outbox row remains for retry.
11. Distinguish last-modified fields from full history.

## 68. Practice L — Timezones and precision

1. Use an `Instant` T0 with whole seconds.
2. Persist and reload on the target DB.
3. Use an `Instant` with non-zero nanoseconds.
4. Record DB/driver precision and rounding behavior.
5. Build a response formatted in `Asia/Ho_Chi_Minh`.
6. Verify the underlying UTC `Instant` does not change after formatting.
7. Test with an app server running a different default timezone.
8. Avoid `LocalDateTime.now()` for absolute audit timestamps.
9. Test backward clock jumps and monotonic policies.
10. Add a unique ID when sorting by `updatedAt`.

---

## 69. Pre-production checklist

| Question | Decision required |
|---|---|
| What does `createdAt` mean? | Insert time, processing time, or event time? |
| What does `updatedAt` mean? | Business modification, flush, DB update, or commit? |
| Where do `createdBy`/`updatedBy` come from? | Authenticated actor/service identity |
| Are actor IDs stable? | Do not use mutable display names |
| Is there an actor for batch jobs? | Explicit service actor |
| Is a `Clock` abstraction used? | No static system time in core domain |
| Do unit tests assert exact `Instant`? | `Clock.fixed`/`MutableClock` |
| Does CREATE use one `Instant`? | `createdAt=updatedAt` per policy |
| Does a no-op update alter `updatedAt`? | Explicit contract and test |
| Is `@Version` used for concurrency? | Timestamps do not replace version |
| Is `@Column(updatable=false)` set on creation fields? | Extra ORM protection |
| Are database constraints present? | NOT NULL, FK, permissions/triggers if needed |
| Do JPA callbacks run on all write paths? | Persist/dirty update vs. bulk/native |
| Is Spring Data auditing used? | Listener, enabled, `DateTimeProvider`, `AuditorAware` |
| Are there two competing timestamp sources? | App vs. DB trigger; choose one authority |
| Are `flush`/`clear` tested? | Persisted state, not just Java objects |
| Is real commit tested? | Separate transaction outcome test |
| Is rollback tested? | No "ghost" audits |
| Are tests run on the target production DB? | Precision, timezone, triggers, dialect |
| Is a mutable clock used in tests? | No `sleep` |
| Is async actor context tested? | Thread propagation / explicit context |
| Are child collections in aggregates covered? | Touch parent audit if required by business |
| Are JPQL bulk/native writes handled? | Explicit stamps/triggers/versions |
| Are external writers accounted for? | Coherence strategy |
| Is full history needed? | Revision table/Envers/triggers/CDC |
| Are external events emitted? | Outbox/after-commit policy |
| Is soft delete used? | `deletedAt`/`deletedBy` |
| Is audit PII handled properly? | Retention/access control |
| Are results sorted by `updatedAt`? | Index + unique tie-breaker |
| Are migrations/imports handled? | Source vs. imported timestamps |
| Is performance measured? | Avoid no-op writes/index churn |
| Are stress/concurrency tests run? | Optimistic conflict winner metadata |

---

## 70. Common misconceptions

### 70.1. "Putting `Instant.now()` in `@PrePersist` makes it fully testable"

No. Callbacks may work, yet tests can only assert approximate time ranges, making them flaky. For deterministic tests, inject `Clock` or use a controllable time source.

### 70.2. "`@PreUpdate` runs after every `save()`"

No. Callbacks belong to the UPDATE lifecycle, not repository method names. Without a dirty UPDATE, providers may skip calling it.

### 70.3. "`@PostUpdate` is after commit"

No. It runs during the UPDATE lifecycle, possibly before transaction completion and subsequent rollback.

### 70.4. "`flush` means the audit is durably saved"

No. Flush sends SQL inside the transaction, which can still roll back.

### 70.5. "`createdAt` and `updatedAt` should each call `Instant.now()` separately on creation"

Unnecessary. For a single creation event, capturing one `Instant` and assigning both is cleaner.

### 70.6. "`createdBy` can be taken from `System.getProperty("user.name")`"

That is usually the OS process user, not the authenticated business actor.

### 70.7. "Clients can send `updatedBy` themselves"

Never trust untrusted input for audit identity. The server must use an authenticated actor source.

### 70.8. "`@Column(updatable=false)` stops all SQL from modifying `createdAt`"

No. It affects ORM-managed SQL, not database constraints against native or external writes.

### 70.9. "`@Version` and `updatedAt` are interchangeable"

No. Version handles concurrency detection; timestamps record time and can collide or round.

### 70.10. "Bulk JPQL UPDATE automatically calls `@PreUpdate` on every row"

No. Bulk DML skips per-managed-instance entity lifecycle callbacks.

### 70.11. "Spring Data `@CreatedDate` is part of the Jakarta Persistence standard"

No. It is a Spring Data auditing extension.

### 70.12. "Annotating `@CreatedDate` is enough without enabling auditing"

No. You still need the listener and Spring Data auditing configuration.

### 70.13. "`Clock.systemUTC()` guarantees every server has the right time"

No. UTC conventions do not synchronize physical clocks. Time-sync infrastructure and skew policies are still needed.

### 70.14. "`LocalDateTime` can be assumed to mean UTC"

No. It carries neither timezone nor offset.

### 70.15. "DB `DEFAULT CURRENT_TIMESTAMP` automatically updates on every UPDATE"

No. `DEFAULT` typically applies on INSERT; UPDATE requires a trigger, statement, or application logic.

### 70.16. "Database-generated timestamps appear immediately on the entity after `persist`"

No. Generated-value mapping or explicit refresh may be needed.

### 70.17. "Calling `find` again in the same EntityManager proves the DB saved properly"

No. L1 may return the same managed object. Use `flush`/`clear` or a fresh context, while accounting for L2.

### 70.18. "An update callback on a parent definitely runs when a child collection changes"

No. SQL may update only the child or join table; test aggregate semantics explicitly.

### 70.19. "Each callback corresponds to one user action"

No. Callbacks track persistence lifecycle, not business commands directly.

### 70.20. "An audit log only needs `updatedAt` and `updatedBy`"

That suffices only for last-modified metadata, not full history or compliance trails.

### 70.21. "Emitting events from `@PostPersist` guarantees no events on rollback"

No. Callbacks are not after commit.

### 70.22. "A Spring `AFTER_COMMIT` listener guarantees delivery even if the server crashes"

No. If guaranteed delivery is needed, use a transactional outbox/CDC or suitable durable mechanism.

### 70.23. "Because the actor uses thread-locals, async works automatically"

No. Context propagation must be configured and tested, or the actor passed explicitly.

### 70.24. "No need to test on the production-target DB"

Precision, timestamp mappings, trigger behavior, and transaction semantics vary across DBMSs. Integration tests on the target catch issues in-memory DBs miss.

---

## 71. Review questions

1. How do `createdAt`, `updatedAt`, `createdBy`, and `updatedBy` differ in meaning?
2. Why must "modification time" be defined before attaching annotations?
3. Which operation is `@PrePersist` tied to?
4. Does `@PreUpdate` run when there is no dirty UPDATE?
5. Can `@PostUpdate` run before a transaction rolls back?
6. Why is `@PostUpdate` unsuitable for immediately sending external messages?
7. Does a bulk JPQL UPDATE invoke `@PreUpdate` per entity?
8. Why do native SQL inserts/updates not trigger JPA listeners?
9. What options exist for time sources in the app vs. DB?
10. Why use `Clock` instead of `Instant.now()` in testable logic?
11. How do you create a `Clock.fixed` at a given `Instant`?
12. How does `MutableClock` help test create and update?
13. Why do tests not need `Thread.sleep()`?
14. Why should `createdAt` and `updatedAt` use the same `Instant` at CREATE under some contracts?
15. What benefits does the `CurrentActor` abstraction bring?
16. Why not use display names or OS users as audit IDs?
17. For scheduled jobs lacking a web principal, how should actors be designed?
18. Does an actor automatically appear inside an async thread?
19. Should `updatedBy` be accepted from a JSON request?
20. At what level does `@Column(updatable=false)` protect?
21. Why does `updatedAt` not replace `@Version`?
22. How does low timestamp precision affect concurrent version checks?
23. How does service stamping aid deterministic testing?
24. What is the weakness of service stamping when adding a new write path?
25. Why are both `flush` and `clear` needed when testing persistence?
26. Is `flush` equal to `commit`?
27. What does a test rolling back `@Transactional` at the end prove?
28. How do you test real commit and transaction visibility?
29. After rollback, should the mutated Java object be used to assert persisted state?
30. Which framework provides Spring Data `@CreatedDate` and `@LastModifiedDate`?
31. What is the role of `@EnableJpaAuditing`?
32. What data does `AuditorAware` supply?
33. How does `DateTimeProvider` help testing?
34. If `AuditorAware` returns empty while `createdBy` has `nullable=false`, what can happen?
35. When using DB `DEFAULT CURRENT_TIMESTAMP`, why might the Java field not have a value immediately?
36. What error can happen if both a trigger and service assign timestamps?
37. Is DB `CURRENT_TIMESTAMP` guaranteed to be the commit timestamp?
38. Why is `LocalDateTime` insufficient to express an instant?
39. Why is `Instant` generally better suited for auditing?
40. How does database precision affect `assertEquals`?
41. Does `Clock.systemUTC()` solve clock skew?
42. When a clock moves backward, what policies can be chosen?
43. Why should a timestamp not be the sole sort key?
44. Is a parent's `@PreUpdate` guaranteed to run when adding an `OrderLine`?
45. If the aggregate requires parent `updatedAt` to change, what should be done?
46. How does audit history differ from last-modified metadata?
47. When should a revision table/Envers/CDC be used?
48. What problem does a transactional outbox solve?
49. Does an after-commit event handler guarantee delivery if the process crashes?
50. In a multi-tenant app, how must actor identity and tenant context be designed?
51. What metadata does soft delete require?
52. Does hard delete leave behind last-modified columns?
53. Why must bulk updates handle versions separately?
54. How should two transactions updating the same entity be tested for optimistic conflict?
55. After a conflict, which actor owns the final audit metadata?
56. Why must no-op updates be tested?
57. Should `updatedAt` be stamped on every GET request?
58. How must data migrations distinguish `createdAt` from `sourceCreatedAt`?
59. When can testing exact timestamps be stricter than time-window assertions?
60. What minimum scenarios belong in an audit metadata test matrix?

---

## 72. End-of-lesson quick reference

| Need | Suggested solution | Limits to remember |
|---|---|---|
| Easily unit-tested `createdAt`/`updatedAt` | Service + injected `Clock` | Must cover every write path |
| Testable `createdBy`/`updatedBy` | `CurrentActor` abstraction | Real security contexts have many variants |
| Auto-stamp on JPA insert/update | `@PrePersist`/`@PreUpdate` | Does not run for bulk/native |
| Using Spring Data | `@CreatedDate`/`@LastModifiedDate` + `AuditingEntityListener` | Enable auditing, provider, actor |
| Testing exact timestamps | `Clock.fixed`/`MutableClock` | Verify DB precision |
| Testing persisted state | `flush`/`clear` + reload | Flush is not commit |
| Testing rollback | `TransactionTemplate`/separate EM | Do not read stale objects |
| Write-once creation columns | `@Column(updatable=false)` | Does not block native SQL |
| All writers need DB timestamps | `DEFAULT`/triggers | App state needs refresh; DB-specific |
| Prevent lost updates | `@Version`/locking | `updatedAt` is not enough |
| Child change means parent changed | Touch aggregate root | Do not rely on parent callback |
| Bulk JPQL | Set audit fields explicitly, version policy | Bypasses entity listeners |
| Store full history | Revision table/Envers | Different from four metadata columns |
| Reliable post-commit events | Transactional outbox | Worker retries/idempotency |
| Proper UTC usage | `Instant` + timezone conversion at boundaries | Does not fix clock skew |
| Secure audit actor | Server-authenticated stable ID | Never trust client fields |
| Sorting by `updatedAt` | `ORDER BY updatedAt, id` | Timestamps can collide |
| Measuring performance | SQL logs/metrics | Avoid no-op writes, index churn |

### Decision diagram

```text
                   AUDIT METADATA NEEDED
                           |
                           v
              Who is the time/actor source?
                /           |           \
           Application    Spring Data     Database
                |         auditing         |
                v             |            v
       Clock + Actor       DateTimeProvider DEFAULT/trigger
       domain/service      AuditorAware     refresh/mapping
                |             |            |
                +-------------+------------+
                              |
                              v
                    Lifecycle write paths
                   /          |          \
            JPA persist    managed UPDATE  bulk/native
                 |             |             |
                 v             v             v
         @PrePersist?     @PreUpdate?     bypasses callbacks
                 |             |             |
                 +-------------+-------------+
                               |
                               v
                     TRANSACTION OUTCOME
                        /          \
                     COMMIT       ROLLBACK
                       |             |
                       v             v
                Persist metadata   No committed
                + optional history  change
                       |
                       v
            Test persisted state with fresh EM
                       |
                       v
             Test concurrency + clock + actor
```

**Closing principle:** high-quality audit metadata is not determined by choosing `@PreUpdate` over `@CreatedDate`, but by **a clear semantic contract for the fields, trustworthy time and actor sources, coverage across all write paths, and real transaction testing**. For testable time, inject `Clock` or `DateTimeProvider` and use fixed instants; for trustworthy actor trails, obtain them from auth/service contexts behind an abstraction; to verify data was saved, `flush`, separate persistence contexts, and inspect committed state; for full history or external events, design appropriate revisions and outboxes. JPA callbacks are helpful, yet **they are not after-commit hooks, do not handle bulk/native writes, and do not replace optimistic locking**. Only when these boundaries are well understood will a system have accurate, reproducible, and extensible audit fields.
