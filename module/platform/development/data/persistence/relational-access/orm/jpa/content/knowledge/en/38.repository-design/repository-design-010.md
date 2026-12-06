# Keeping Business Logic Independent of Technical Resource Lifecycles When Designing JPA Repositories

An application using Jakarta Persistence (JPA) needs more than just reading and writing entities properly. It must also ensure that **business rules** remain accurate when changing transaction configuration, JPA provider, `EntityManager` management strategy, retry mechanisms, data loading strategies, or even moving a task into a background worker.

For example, the rule:

> "A reservation can only be confirmed while in DRAFT status, with a valid quantity, and belonging to an authorized customer/organization."

is a **business** rule. That rule should not live inside a sequence of operations tied to:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();
tx.begin();

// Business logic mixed with persistence.

em.flush();
tx.commit();
em.close();
~~~

When business decisions and technical operations are mixed into the same method, every switch from `RESOURCE_LOCAL` to JTA/Spring, fetch strategy change, audit addition, or database error handling adjustment can force edits to rules unrelated to the database.

This lesson explains how to design **the Repository as a boundary between the domain model and storage mechanisms**, so that:

- The domain decides **what is permitted to happen**.
- The application service coordinates **a use case and transaction boundary**.
- The repository abstraction provides **an aggregate-oriented access language**.
- The JPA adapter manages **entity state, flushing, locking, queries, and technical exceptions**.
- Infrastructure/containers manage **connections, persistence contexts, transaction managers, and cleanup**.

This **does not mean eliminating JPA from every domain class** in every project. There are many trade-offs. The practical goal is preventing business logic from depending on **when resources open/close, provider-specific APIs, or accidental SQL paths**.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business invariants**, **use-case orchestration**, **repository contracts**, and **technical resource lifecycles**.
2. Explain why `EntityManager`, persistence context, JDBC connection, and transaction are distinct concepts.
3. Determine where `@Transactional`, `flush()`, `clear()`, and `close()` belong.
4. Write a domain model testable without a JPA runtime.
5. Design repository ports returning aggregates or domain-oriented results rather than leaking JPA `Query`/`EntityManager`.
6. Write JPA adapters using managed entities/DTO mappings within transaction scope.
7. Handle optimistic locking, rollbacks, validation, and external side effects without embedding infrastructure details in the domain.
8. Identify lazy loading, detached entity, N+1, and OSIV bugs caused by misplaced boundaries.
9. Distinguish domain unit tests from persistence/transaction integration tests.
10. Weigh using JPA entities directly in the domain against separating a dedicated persistence model.

## 2. Two Lifecycles That Should Not Be Mixed

**The business lifecycle** describes states meaningful to the domain:

~~~text
Reservation:
  DRAFT -> CONFIRMED -> FULFILLED
      \       |
       \      v
        ---> CANCELED
~~~

**The technical lifecycle** of a persistence operation might be:

~~~text
Acquire EntityManager / persistence context
          |
          v
Begin transaction
          |
          v
Query / materialize / manage entities
          |
          v
Dirty checking + flush SQL
          |
          v
Commit or rollback
          |
          v
Release resources
~~~

These two lifecycles interact, yet are not identical.

A Reservation marked **CONFIRMED on a Java object** does not mean the transaction has committed. Conversely, a committed transaction does not guarantee domain operations verified all invariants if code bypassed domain methods.

### Takeaway

A domain state transition is a **business rule**; a transaction commit is a **technical guarantee of atomicity and durability**. Good design combines them without letting domain methods manage storage resources directly.

## 3. EntityManager Is Not Simply a "Database Connection"

`EntityManager` is the JPA API for interacting with a persistence context, entity state, and queries.

A mental model:

~~~text
Application service
       |
       v
EntityManager (JPA)
       |
       v
Persistence context
  identity map / state tracking / actions
       |
       v
JPA provider / JDBC
       |
       v
Database connection / transaction resources
~~~

Scopes can vary:

- A transaction-scoped persistence context binds to the transaction.
- An application-managed `EntityManager` has a lifecycle governed by the application.
- In JTA/container-managed environments, connection acquisition/release can be lazy and coordinated by the framework/provider.
- Database transactions, persistence contexts, and JDBC connections do not necessarily start and end at identical moments across providers.

**Never treat `EntityManager` as a global singleton or pass it throughout the domain** assuming it is "just a connection."

## 4. What Does the Technical Resource Lifecycle Include?

| Resource | Responsibility | Why it does not belong in domain rules |
| --- | --- | --- |
| `EntityManager` | Manages persistence context/query operations | Domain should not know open/close timing |
| Persistence context | Identity map, dirty tracking, lifecycle | Domain logic should not rely on L1 cache |
| `EntityTransaction` | Begin/commit/rollback `RESOURCE_LOCAL` | Confirm rule does not equal commit |
| JTA/Spring transaction manager | Transaction/container boundary | Independent of domain state |
| JDBC Connection | Database communication | Domain should not request connections |
| PreparedStatement/ResultSet | SQL execution, result iteration | Domain should not close cursors |
| Lock/timeout | Concurrency/resource protection | Business policy separated from implementation |
| Second-level cache | Provider-shared caching | Infrastructure optimization |
| Messaging client | Sending events outside DB | Never make network calls in domain methods |

The domain can express intent such as "confirm reservation" or "fail because canceled," without calling `commit()` or inspecting Hibernate `Session` to decide state.

## 5. Layer Boundaries

A typical structure:

~~~text
HTTP / CLI / Scheduler
        |
        v
Application service / Use case
  - authenticated principal
  - authorization
  - transaction boundary
  - repository calls
  - domain operations
        |
        v
Domain model
  - entities / value objects
  - invariants
  - transitions
  - domain events
        ^
        |
Repository port (interface)
        ^
        |
JPA repository adapter
  - EntityManager
  - JPQL / Criteria
  - persistence mapping
  - technical exception mapping
        |
        v
JPA provider + database
~~~

Source-code dependencies normally point inward toward domain/application contracts:

~~~text
Application -> Domain
Infrastructure -> Repository port + Domain
Domain -X-> Infrastructure
~~~

Not every project requires separate JAR modules. Separation can start with clean packages and explicit API boundaries.

## 6. Rule for Assigning Responsibility

Ask one question before adding logic:

> "If tomorrow we swap Hibernate for another provider or switch transaction managers, would this rule remain intact?"

If **yes**, it is likely infrastructure-independent domain or application logic.

If the logic involves:

- JPQL syntax.
- `em.find()`.
- `flush()/clear()`.
- JDBC cursors/streams.
- Retrying due to SQL state.
- Connections or transaction managers.

then it is a persistence or application infrastructure detail.

### Not every validation belongs in the domain

- Input format and HTTP DTO validation belong at the boundary.
- User permissions and tenant scope belong in application/security layers.
- "Cannot CONFIRM a CANCELED Reservation" is a domain invariant.
- SQL `UNIQUE`/`FK`/`CHECK` are database constraints and defense-in-depth.

These layers complement rather than replace each other.

## 7. Anti-Pattern: EntityManager Inside a Domain Entity

Design to avoid:

~~~java
public class Reservation {

    public void confirm(EntityManager em) {
        if (status != Status.DRAFT) {
            throw new IllegalStateException(
                "Cannot confirm");
        }

        status = Status.CONFIRMED;
        em.merge(this);
        em.flush();
    }
}
~~~

Problems:

- The domain method requires a JPA runtime to test.
- Ownership of transactions and rollbacks is unclear.
- `merge(this)` behaves differently from mutating a managed instance.
- `flush()` may emit SQL earlier than the caller intends.
- The domain cannot run in a memory-only batch simulation.
- Changing persistence strategies forces changes to business methods.

### Alternative

~~~java
public void confirm() {
    if (status != Status.DRAFT) {
        throw new InvalidReservationTransition(
            "Only DRAFT can be confirmed");
    }

    status = Status.CONFIRMED;
}
~~~

The domain only performs validation and state transitions. The application service handles loading/saving and transaction boundaries.

## 8. Anti-Pattern: Repository Making Business Decisions

Example:

~~~java
public void confirm(UUID reservationId) {
    em.createQuery(
        "UPDATE ReservationRecord r " +
        "SET r.status = 'CONFIRMED' " +
        "WHERE r.id = :id")
      .setParameter("id", reservationId)
      .executeUpdate();
}
~~~

Here the repository alters state without guaranteeing:

- Whether status is DRAFT or CANCELED.
- Proper tenant/authorization scope.
- Sufficient data and business preconditions.
- Required domain events.
- Optimistic version checks.

### Are bulk updates always wrong?

No. If a genuine use case is "expire all overdue DRAFT reservations," a conditional bulk update with an explicit version/tenant policy and side-effect design can be valid. Yet it must be a **deliberate architectural/application decision**, not a repository silently bypassing invariants to optimize SQL.

## 9. Domain APIs Should Speak Business Language

Compare:

~~~java
reservation.setStatus(Status.CONFIRMED);
~~~

with:

~~~java
reservation.confirm();
~~~

`confirm()` can enforce:

- Only from DRAFT.
- Quantity > 0.
- Not yet expired.
- Preserving identity and owner.
- Recording a domain event for the application.

With a public setter, any caller can put the aggregate into an invalid state.

### Do not turn the domain into a bag of getters and setters

A behavioral domain model protects invariants even when running outside a persistence context.

## 10. Running Example: Reservation

Suppose a system lets users reserve a quantity of product units in advance.

Rules:

1. Reservations are created with a positive integer quantity.
2. Each Reservation belongs to a tenant and customer.
3. DRAFT can be confirmed.
4. CANCELED cannot be re-confirmed.
5. CONFIRMED cannot be "confirmed again" unless the API contract is explicitly idempotent.
6. Upon successful confirmation, the system records an event for downstream systems.

Not all of these rules can be enforced by `@Column(nullable=false)`. Mapping helps the database enforce structural constraints; the domain governs valid transitions.

## 11. Domain State and Domain Exception

~~~java
package com.example.reservation.domain;

public enum ReservationStatus {
    DRAFT,
    CONFIRMED,
    CANCELED
}
~~~

Domain exception:

~~~java
package com.example.reservation.domain;

public final class InvalidReservationTransition
        extends RuntimeException {

    public InvalidReservationTransition(String message) {
        super(message);
    }
}
~~~

`InvalidReservationTransition` does not extend `PersistenceException` because this failure is a business state error, not an ORM problem.

## 12. Domain Entity Without JPA Dependencies

~~~java
package com.example.reservation.domain;

import java.time.Instant;
import java.util.UUID;

public final class Reservation {

    private final UUID id;
    private final UUID tenantId;
    private final UUID customerId;
    private final int units;
    private final Instant expiresAt;
    private ReservationStatus status;

    public Reservation(
            UUID id,
            UUID tenantId,
            UUID customerId,
            int units,
            Instant expiresAt,
            ReservationStatus status) {

        if (id == null || tenantId == null
                || customerId == null || expiresAt == null
                || status == null) {
            throw new IllegalArgumentException(
                "Required fields must not be null");
        }

        if (units <= 0) {
            throw new IllegalArgumentException(
                "Units must be positive");
        }

        this.id = id;
        this.tenantId = tenantId;
        this.customerId = customerId;
        this.units = units;
        this.expiresAt = expiresAt;
        this.status = status;
    }

    public void confirm(Instant now) {
        if (now == null) {
            throw new IllegalArgumentException(
                "now must not be null");
        }

        if (status != ReservationStatus.DRAFT) {
            throw new InvalidReservationTransition(
                "Only DRAFT can be confirmed");
        }

        if (!now.isBefore(expiresAt)) {
            throw new InvalidReservationTransition(
                "Reservation has expired");
        }

        status = ReservationStatus.CONFIRMED;
    }

    public void cancel() {
        if (status != ReservationStatus.DRAFT) {
            throw new InvalidReservationTransition(
                "Only DRAFT can be canceled");
        }
        status = ReservationStatus.CANCELED;
    }

    public UUID id() { return id; }
    public UUID tenantId() { return tenantId; }
    public UUID customerId() { return customerId; }
    public int units() { return units; }
    public Instant expiresAt() { return expiresAt; }
    public ReservationStatus status() { return status; }
}
~~~

### Why pass `Instant now`?

The domain does not need to read static `Instant.now()` or depend on an infrastructure clock. The application service can pass timestamps from an injected `Clock`.

This makes testing "before expiry," "exact expiry," and "after expiry" completely deterministic.

### Should `Clock` be passed into the domain?

The domain can accept a `Clock` abstraction or an `Instant`. For simple transitions, passing explicit timestamps keeps the method resource-pure. The choice depends on complexity.

## 13. Unit-Testing the Domain Without a Database

~~~java
@Test
void draftCanBeConfirmedBeforeExpiry() {
    Instant expires =
        Instant.parse("2030-01-01T00:00:00Z");

    Reservation reservation = new Reservation(
        UUID.randomUUID(),
        UUID.randomUUID(),
        UUID.randomUUID(),
        2,
        expires,
        ReservationStatus.DRAFT
    );

    reservation.confirm(
        Instant.parse("2029-12-31T23:00:00Z")
    );

    assertEquals(
        ReservationStatus.CONFIRMED,
        reservation.status()
    );
}
~~~

No `EntityManagerFactory`, database, `@Transactional`, or container startup needed.

### Testing invalid state transitions

~~~java
@Test
void canceledReservationCannotBeConfirmed() {
    Reservation r = new Reservation(
        UUID.randomUUID(),
        UUID.randomUUID(),
        UUID.randomUUID(),
        1,
        Instant.parse("2030-01-01T00:00:00Z"),
        ReservationStatus.CANCELED
    );

    assertThrows(
        InvalidReservationTransition.class,
        () -> r.confirm(
            Instant.parse("2029-01-01T00:00:00Z")
        )
    );
}
~~~

These fast tests verify **business invariants**, not transactions or SQL.

## 14. Repository Port Expressing Required Capabilities

Interface at the domain/application boundary:

~~~java
package com.example.reservation.domain;

import java.util.Optional;
import java.util.UUID;

public interface ReservationRepository {

    Optional<Reservation> findInTenant(
        UUID reservationId,
        UUID tenantId
    );

    void save(Reservation reservation);
}
~~~

The interface:

- Does not expose `EntityManager`.
- Does not return `TypedQuery` or `Session`.
- Does not force callers to decide when to `flush()`.
- Declares required business operations: find within tenant, save aggregate.

### Repositories do not have to be generic CRUD interfaces

A port exposing dozens of generic methods like `findAll()`, `merge()`, `detach()`, and `flush()` leaks the exact details you want to hide. Design APIs around use cases and aggregate boundaries.

## 15. Application Service Orchestrating the Use Case

The application service executes:

~~~text
Input command
    |
    v
Get trusted tenant/user
    |
    v
Check permission
    |
    v
Repository.findInTenant
    |
    v
Domain.confirm(now)
    |
    v
Repository.save
    |
    v
Commit transaction / outbox effects
~~~

### Responsibilities

- Define the use-case transaction boundary.
- Supply dependencies such as repository, `Clock`, and authorization into the workflow.
- Invoke domain methods instead of replacing domain rules with setters or SQL.
- Coordinate events and external effects per consistency protocol.
- Return simple result DTOs rather than arbitrary JPA-managed graphs.

The domain does not need to know whether the service uses Spring, Jakarta Transactions, or manual resource-local transactions.

## 16. Application Service with Spring `@Transactional`

~~~java
package com.example.reservation.application;

import com.example.reservation.domain.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

@Service
public class ConfirmReservationService {

    private final ReservationRepository reservations;
    private final AuthorizationService authorization;
    private final Clock clock;

    public ConfirmReservationService(
            ReservationRepository reservations,
            AuthorizationService authorization,
            Clock clock) {
        this.reservations = reservations;
        this.authorization = authorization;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID reservationId) {
        UUID tenantId =
            authorization.requireTenantWithPermission(
                "reservation:confirm");

        Reservation reservation = reservations
            .findInTenant(reservationId, tenantId)
            .orElseThrow(
                () -> new ReservationNotFound(reservationId)
            );

        reservation.confirm(Instant.now(clock));
        reservations.save(reservation);
    }
}
~~~

`AuthorizationService` and `ReservationNotFound` are application-level contracts/types, not JPA APIs. One definition might be:

~~~java
public interface AuthorizationService {
    UUID requireTenantWithPermission(String permission);
}
~~~

### Why `@Transactional` on the service?

This marks the boundary of a **use case**, spanning loading, transition validation, saving, and other transactional writes. If each repository method opened and committed its own transaction, a multi-repository use case would lose atomicity.

### Spring proxy note

`@Transactional` takes effect only when Spring's transaction infrastructure actually intercepts the invocation. Self-invocation inside the same bean, `private` methods, or instantiating the service via `new` outside the container may fail to activate transactional behavior.

## 17. Application Services May Still Use Framework Annotations

A frequent question:

> "If an application service uses `@Transactional`, hasn't it violated infrastructure independence?"

Distinguish **two levels of independence**:

1. **Pure domain logic:** `Reservation.confirm()` depends on neither framework nor database.
2. **Application orchestration:** in a Spring application, placing `@Transactional` at the service boundary can be a pragmatic trade-off; business rules remain independently testable.

If you want the application layer framework-agnostic as well, put transactions in an outer decorator/interceptor adapter or use a transaction-runner port. No rule forbids application services from importing Spring; what matters is making dependencies and responsibilities **intentional**.

## 18. A JPA Persistence Model Can Be Separated from the Domain Model

To keep JPA annotations and provider dependencies out of domain classes, use a dedicated persistence entity:

~~~java
package com.example.reservation.persistence;

import com.example.reservation.domain.ReservationStatus;
import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "reservations")
public class JpaReservationEntity {

    @Id
    @Column(nullable = false, updatable = false)
    private UUID id;

    @Column(name = "tenant_id",
            nullable = false, updatable = false)
    private UUID tenantId;

    @Column(name = "customer_id",
            nullable = false, updatable = false)
    private UUID customerId;

    @Column(nullable = false)
    private int units;

    @Column(name = "expires_at", nullable = false)
    private Instant expiresAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ReservationStatus status;

    @Version
    private Long version;

    protected JpaReservationEntity() {
    }

    public UUID id() { return id; }
    public UUID tenantId() { return tenantId; }
    public UUID customerId() { return customerId; }
    public int units() { return units; }
    public Instant expiresAt() { return expiresAt; }
    public ReservationStatus status() { return status; }

    public void applyStatus(ReservationStatus status) {
        this.status = status;
    }
}
~~~

This is a *persistence representation*, not the place to enforce business invariants. Valid state transitions must flow through domain methods; the adapter simply synchronizes the domain-decided state.

### Where does `@Version` belong?

`@Version` is a technical mechanism protecting concurrent writes via optimistic locking. The concept of version may carry business meaning (e.g., `expectedVersion` in an API), while annotation details and SQL `WHERE version` belong to persistence/adapters.

## 19. Mapping from Persistence Entity to Domain

~~~java
package com.example.reservation.persistence;

import com.example.reservation.domain.Reservation;

final class ReservationMapper {

    private ReservationMapper() {
    }

    static Reservation toDomain(
            JpaReservationEntity row) {
        return new Reservation(
            row.id(),
            row.tenantId(),
            row.customerId(),
            row.units(),
            row.expiresAt(),
            row.status()
        );
    }
}
~~~

The domain does not need to import `jakarta.persistence.Entity` or `EntityManager` to be loaded from the database.

### Is a mapper always necessary?

No. For simple domains, many applications use the same JPA entity as the domain entity while keeping business methods inside it. Separating models fits when you need a framework-independent domain, ultra-fast unit tests, stable API boundaries, or complex storage layouts.

### The cost

Two representations require mapping, managing stale state, and avoiding unnecessary full-graph copying. Never split models purely to "check all architectural boxes" when the payoff does not justify it.

## 20. JPA Repository Adapter Implementing the Port

~~~java
package com.example.reservation.persistence;

import com.example.reservation.domain.*;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Repository;
import java.util.Optional;
import java.util.UUID;

@Repository
public class JpaReservationRepository
        implements ReservationRepository {

    @PersistenceContext
    private EntityManager em;

    @Override
    public Optional<Reservation> findInTenant(
            UUID reservationId,
            UUID tenantId) {

        return em.createQuery(
                "SELECT r FROM JpaReservationEntity r " +
                "WHERE r.id = :id " +
                "AND r.tenantId = :tenant",
                JpaReservationEntity.class)
            .setParameter("id", reservationId)
            .setParameter("tenant", tenantId)
            .getResultStream()
            .findFirst()
            .map(ReservationMapper::toDomain);
    }

    @Override
    public void save(Reservation reservation) {
        JpaReservationEntity row =
            em.find(
                JpaReservationEntity.class,
                reservation.id()
            );

        if (row == null
                || !row.tenantId().equals(
                    reservation.tenantId())) {
            throw new IllegalStateException(
                "Reservation does not belong to current scope");
        }

        row.applyStatus(reservation.status());
        // Managed row is dirty-checked by provider on flush.
    }
}
~~~

### Assumptions of this adapter

- `ConfirmReservationService.confirm()` is called inside an **active transaction**.
- The same transactional persistence context spans both load and save.
- `findInTenant()` loads a managed `JpaReservationEntity` and the mapper constructs a domain object; `em.find()` during `save` normally returns the same managed instance from the L1 identity map.
- This adapter serves **updating an existing Reservation** only. Creation or upsert requires dedicated APIs and semantics.
- The domain only allows modifying `status` in this use case; the adapter does not arbitrarily copy ID/tenant/customer/units from client input.
- Optimistic versioning is managed by the provider on the loaded `JpaReservationEntity`, not bypassed via bulk SQL.

### Caution with streams

`getResultStream().findFirst()` on a query returning at most one row by unique ID and tenant can work normally, yet with streaming `ResultSet`s and long-lived cursors you must manage stream closing and resources per provider semantics. Using `getResultList()` in simple examples avoids stream-lifecycle concerns.

## 21. Why Does the Adapter Not Self-Commit?

Committing inside every repository method breaks use-case boundaries:

~~~text
ConfirmReservationService:
  repository.load()
  domain.confirm()
  repository.save()      <-- commit here?
  outbox.save()          <-- fails after commit!
~~~

If `repository.save` commits immediately, the Reservation becomes CONFIRMED while the outbox event is missing. The two operations are no longer atomic.

Better:

~~~text
BEGIN (application use case)
  repository.load
  domain.confirm
  repository.save
  outbox.save
COMMIT
~~~

A repository may use `EntityManager`, yet **does not own the commit boundary** when the application service owns the transaction.

## 22. Dirty Checking Is a Mechanism, Not a Business Rule

Inside a Spring/JPA transaction:

~~~java
@Transactional
public void changeStatus(UUID id) {
    JpaReservationEntity row =
        em.find(JpaReservationEntity.class, id);

    row.applyStatus(ReservationStatus.CONFIRMED);
    // No em.merge(row) needed if row remains managed.
}
~~~

Technically, the provider detects the change and flushes at commit.

Business-wise, calling `applyStatus(CONFIRMED)` directly outside a domain transition bypasses invariants. That is why the adapter should only be invoked through proper use cases, and state-mutating methods should have restricted visibility/APIs.

### Domain methods must not rely on dirty checking

`Reservation.confirm()` must evaluate state accurately even when the object is completely detached, outside any context, or never persisted.

## 23. When Using the Same JPA Entity as the Domain Model

A pragmatic alternative:

~~~java
@Entity
public class Reservation {

    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private ReservationStatus status;

    @Version
    private Long version;

    protected Reservation() {
    }

    public void confirm(Instant now) {
        // Domain checks and state transition.
    }
}
~~~

Service:

~~~java
@Transactional
public void confirm(UUID id) {
    Reservation reservation = repository
        .findInTenant(id, currentTenant())
        .orElseThrow(NotFoundException::new);

    reservation.confirm(clock.instant());
    // Managed instance is dirty-checked.
}
~~~

### Advantages

- Less mapping and fewer copies.
- Easy access to dirty checking and associations.
- Fits CRUD and medium-complexity domains well.

### Disadvantages

- Domain classes must conform to JPA constructors, field access, mapping rules, and lazy proxies.
- Fetch boundaries affect how methods can be called.
- Entity relationships and persistence annotations can leak into domain design.
- Serializing domain objects over HTTP or using them outside transactions invites LAZY/N+1/detached pitfalls.

**Resource-lifecycle independence does not strictly require avoiding `@Entity`.** A JPA entity can hold business methods as long as those methods never open/close an EM, commit, run SQL, or assume lazy data is always available outside the use case's fetch plan.

## 24. Two Mapping Strategies and Choosing Between Them

| Criterion | Shared entity for domain and JPA | Separate domain model / JPA model |
| --- | --- | --- |
| Number of classes/mappers | Fewer | More |
| JPA dependency in domain | Annotations/mappings present | Can be zero |
| Dirty checking on aggregate | Direct | Via managed JPA row |
| Domain unit tests | Easy if methods avoid EM; annotations remain | Pure POJO |
| Lazy associations | Requires managing fetch scope | Data copied during mapping |
| Mapping cost | Low | Copy/translation overhead |
| Persistence portability | Limited | Higher |
| Rich aggregates / complex domains | Possible with discipline | Often clarifies boundaries |

Do not choose based on slogans like "the domain must never import JPA" or "everything must be `@Entity`." Weigh business complexity, team habits, testability, and infrastructure-swap needs.

## 25. Repository Contracts Should Hide Provider Details

Avoid exposing:

~~~java
interface ReservationRepository {
    EntityManager getEntityManager();
    Session unwrapHibernateSession();
    TypedQuery<?> createCustomQuery(String jpql);
    void flush();
    void clear();
}
~~~

This forces the application/service to:

- Know JPA provider APIs.
- Manage persistence context lifecycles.
- Write arbitrary queries.
- Embed infrastructure decisions in business flows.

Better:

~~~java
interface ReservationRepository {
    Optional<Reservation> findInTenant(UUID id, UUID tenantId);
    void save(Reservation reservation);
    boolean existsActiveForCustomer(
        UUID customerId, UUID tenantId);
}
~~~

These operations express domain needs. Technical implementations can swap queries or indexes without altering callers.

## 26. Repositories Serve Aggregates, Not Every Table

DDD-style Repositories typically correspond to **aggregate roots**:

~~~text
Reservation (aggregate root)
  |
  +-- ReservationItem (owned child)
  +-- ReservedSchedule (value object)
~~~

Instead of letting controllers or services update child tables independently via multiple repositories, use aggregate methods to enforce invariants:

~~~java
reservation.changeUnits(...);
reservation.confirm(...);
repository.save(reservation);
~~~

### Why is this helpful?

An invariant like "total units must not exceed reserved quota" may span multiple child rows. Allowing each table to be modified in separate transactions or layers easily breaks invariants.

### Not every database row needs its own repository

For read-only reporting, projections or query services can fetch DTOs directly without materializing aggregates, as long as authorization and data consistency are maintained.

## 27. Commands and Queries Have Different Persistence Needs

A **command** typically follows:

~~~text
Load aggregate -> evaluate business rules
-> mutate aggregate -> persist within transaction
~~~

A read-only **query**:

~~~text
Select a few scalar columns -> map to DTO -> return
~~~

If a list endpoint only displays Reservation ID, status, and expiration, loading the whole aggregate and every child entity into a managed graph is unnecessary.

Example:

~~~java
public record ReservationSummary(
    UUID id,
    ReservationStatus status,
    Instant expiresAt
) {}
~~~

And JPQL DTO projection inside the adapter:

~~~java
List<ReservationSummary> rows = em.createQuery(
        "SELECT NEW com.example.api.ReservationSummary(" +
        "r.id, r.status, r.expiresAt) " +
        "FROM JpaReservationEntity r " +
        "WHERE r.tenantId = :tenant",
        ReservationSummary.class)
    .setParameter("tenant", tenantId)
    .setMaxResults(50)
    .getResultList();
~~~

Command/query separation at the **use-case contract** level does not require heavy CQRS with two databases. Simply distinguishing aggregate write ports from DTO read ports already delivers value.

## 28. Never Let Query/Stream Outlive Resource Lifecycles

Anti-pattern:

~~~java
public Stream<JpaReservationEntity> streamAll() {
    return em.createQuery(
        "SELECT r FROM JpaReservationEntity r",
        JpaReservationEntity.class)
      .getResultStream();
}
~~~

Callers may consume the stream after the `EntityManager`/transaction has closed:

~~~text
Repository returns Stream
  -> service transaction ends
  -> controller iterates Stream
  -> cursor/connection closed, lazy loads fail
~~~

### Alternative designs

- Repository/service **consumes the stream within transaction/lifecycle scope** and returns DTOs or chunked results.
- For large exports, an application coordinator processes pages/chunks within explicit scopes.
- If streaming is truly required, use a callback/iterator abstraction defining ownership, cancellation, and closing.
- Never leak `ResultSet` or `TypedQuery` out of standard repository APIs.

Rule: **objects holding technical resources must have an explicit owner and lifetime.**

## 29. Lazy Loading and Persistence Context Lifetimes

Example:

~~~java
PurchaseOrder order =
    repository.findOrder(id);

return new OrderResponse(
    order.getId(),
    order.getCustomer().getName()
);
~~~

If `customer` is lazy and DTO mapping runs **after the context closes**, Hibernate can throw `LazyInitializationException`.

If the context stays open via OSIV, mapping can cause N+1 secondary `SELECT`s.

### Architectural takeaway

Never force domain methods or controllers to "keep an `EntityManager` open" just to run. Instead:

- Define what data the use case needs.
- Choose the fetch plan or DTO projection in the adapter.
- Construct response DTOs at the appropriate application boundary.
- Close transactions and contexts once results are materialized.

### Domain operations may require associations

If `Reservation.confirm()` needs data from items or quotas, the repository must load **sufficient business state** before invoking domain logic, or a domain service must coordinate required inputs. Never push "if LAZY fails, open another EM" into the domain.

## 30. Fetch Plans Belong in Adapters, Not Business Rules

One use case:

~~~text
Confirm Reservation:
  needs status, expiration, tenant, units
~~~

When only scalar fields are needed, the adapter loads a single JPA entity.

Another use case:

~~~text
Confirm PurchaseOrder:
  needs order lines, customer credit limit,
  applied discount policy
~~~

The adapter ensures all data required by the domain operation is loaded in the right scope.

### Do not couple the domain to Hibernate proxies

Never write inside a domain method:

~~~java
if (!Hibernate.isInitialized(lines)) {
    Hibernate.initialize(lines);
}
~~~

to "rescue" unready data. That couples the domain to Hibernate and resource lifetimes.

Instead:

- Use repository queries with `JOIN FETCH` or `EntityGraph` when appropriate.
- Load full DTOs or domain snapshots prior to invoking domain methods.
- Pass fetched inputs into domain services.
- Test both business correctness and SQL statement counts to catch N+1.

## 31. Transaction Boundaries Are Part of Application Workflows

A use case:

~~~text
BEGIN
  Verify ownership/permission
  Load Reservation
  Check domain invariants
  Update Reservation state
  Write outbox event
COMMIT
~~~

The transaction owner must enclose all writes that must be atomic.

### Wrong: each repository commits independently

~~~text
Repo A.save()  -> COMMIT
Repo B.save()  -> COMMIT
Repo C.save()  -> FAIL
~~~

The system ends up partially updated.

### Right: use case defines atomicity

~~~text
ApplicationService @Transactional
    |
    +-- Repo A
    +-- Repo B
    +-- Repo C
    |
    v
Single transaction commit/rollback
~~~

Whether implemented via Spring, JTA, or `RESOURCE_LOCAL` is an adapter/infrastructure detail. The domain never calls `begin()` or `commit()`.

## 32. How Do RESOURCE_LOCAL, JTA, and Spring Differ?

| Environment | Who begins/ends transactions? | Who closes the EntityManager? |
| --- | --- | --- |
| Java SE `RESOURCE_LOCAL` | Application/infrastructure using `EntityTransaction` | Application-managed EM owner |
| Jakarta EE/JTA | Container/JTA transaction manager or application boundary per contract | Container / respective owner |
| Spring with JPA | Spring transaction interceptor/manager | Framework proxy and EM lifecycle |

In a JTA context, never call `em.getTransaction().begin()` as in `RESOURCE_LOCAL`. `EntityManager.getTransaction()` applies to `RESOURCE_LOCAL` entity managers; JTA transactions are managed separately.

### What must the domain know?

Usually **nothing**. The domain receives aggregate state and performs transitions. The application knows which use cases require atomicity, while infrastructure picks the mechanism.

## 33. RESOURCE_LOCAL: Example Managing Resources Outside the Domain

A Java SE entry point can be structured as:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    // Create a repository implementation scoped to em.
    ReservationRepository repository =
        new JpaScopedReservationRepository(em);

    UUID tenantId = authorization
        .requireTenantWithPermission(
            "reservation:confirm");

    Reservation reservation = repository
        .findInTenant(reservationId, tenantId)
        .orElseThrow(
            () -> new ReservationNotFound(reservationId)
        );

    reservation.confirm(clock.instant());
    repository.save(reservation);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }
    }
    throw ex;
} finally {
    em.close();
}
~~~

Here `JpaScopedReservationRepository` represents an adapter with the same logic as `JpaReservationRepository`, accepting `EntityManager` via constructor; it is not a built-in JPA API class. This illustrates an **infrastructure entry point** while keeping domain classes independent of `EntityManager`.

### Why close in `finally`?

So resources are released even when `find`, domain transitions, `flush`, or `commit` throw exceptions.

### Why roll back in `catch`?

An exception before commit must not leave the transaction open. When commit outcome is unknown due to a connection drop, do not assume the operation was not persisted; for retryable operations, use idempotency or outcome verification.

## 34. Abstracting a Unit of Work

When the application layer avoids Spring annotations yet still needs to express atomicity:

~~~java
public interface ReservationUnitOfWork
        extends AutoCloseable {

    ReservationRepository reservations();

    void commit();

    @Override
    void close();
}

public interface UnitOfWorkFactory {
    ReservationUnitOfWork begin();
}
~~~

Application:

~~~java
try (ReservationUnitOfWork uow =
        uowFactory.begin()) {

    Reservation reservation = uow.reservations()
        .findInTenant(id, tenantId)
        .orElseThrow(
            () -> new ReservationNotFound(id)
        );

    reservation.confirm(now);
    uow.reservations().save(reservation);
    uow.commit();
}
~~~

In a resource-local adapter, `close()` must roll back if the transaction is still active and uncommitted, then close the `EntityManager`. When no transaction is active, it cleans up accordingly.

### Is a Unit of Work abstraction worth it?

It can help with multiple entry points or transaction managers, or when keeping the application framework-neutral. Yet for a straightforward Spring application, `@Transactional` on services is clear enough with less boilerplate. Never wrap every `EntityManager` operation in an abstraction that adds no value.

## 35. Unit of Work Does Not Always Equal a Single Repository

One transaction can span multiple repository ports:

~~~text
UoW / Transaction
   |
   +-- ReservationRepository
   +-- InventoryReservationRepository
   +-- OutboxRepository
   |
   v
Commit atomically (if sharing DB/transaction resource)
~~~

### What if there are multiple databases?

A default `@Transactional` applies to a specific transaction manager. If repositories target independent DBs, datasources, or transaction managers, distributed atomic commit does not happen automatically.

When coordinating multiple systems, evaluate JTA/XA where truly appropriate or sagas/outbox/inbox and compensations according to business consistency needs.

## 36. `@Transactional(readOnly = true)` for Query Use Cases

Example:

~~~java
@Transactional(readOnly = true)
public ReservationSummary findSummary(UUID id) {
    UUID tenantId =
        authorization.requireTenantWithPermission(
            "reservation:read");

    return queryPort.findSummaryInTenant(id, tenantId)
        .orElseThrow(
            () -> new ReservationNotFound(id)
        );
}
~~~

Read-only is a transaction policy hint and potential provider optimization depending on configuration; it **does not automatically convert entity queries into DTOs** and does not replace access control.

### Why not return a managed JPA entity?

To prevent:

- Lazy access outside transactions.
- Serialization triggering extra SQL.
- APIs accidentally exposing persistence fields.
- Callers mutating managed entities in layers lacking authority.

For read use cases, DTO projections keep outputs cleanly independent of resource lifecycles.

## 37. Flush Belongs to Persistence, Not Business Transitions

`flush()` instructs the provider to synchronize pending changes to the database within an active transaction.

~~~java
Reservation reservation = ...;
reservation.confirm(now);
repository.save(reservation);
// Flushing normally happens via transaction manager/provider.
~~~

### Do not call flush unconditionally after every domain operation

Calling `em.flush()` on every entity update can:

- Issue JDBC calls too frequently.
- Lose JDBC batching benefits.
- Shift when constraint violations surface.
- Complicate multi-write coordination in a use case.

### When is an explicit flush useful?

- Detecting constraint violations before the next step **within the same transaction**.
- Ensuring SQL is synchronized before an operation depending on DB state.
- Batch processing flushing per chunk.

Still, an explicit flush **is not a commit**; domain methods must never trigger flush simply because they change state.

## 38. Clear and Detach Have Major Consequences

`em.clear()` detaches all managed entities in the persistence context.

If a repository quietly calls:

~~~java
em.clear();
~~~

after a method without the caller knowing, other JPA entities held by the caller also become detached. Modifying them afterward will no longer be dirty-checked automatically.

### In batches

The pattern:

~~~java
em.flush();
em.clear();
~~~

bounds persistence context memory growth when processing thousands of entities. Yet that belongs to the **batch or transaction coordinator**, never as a hidden side effect of a generic repository method.

### With a separate domain POJO model

Since domain aggregates are not managed JPA entities, `clear()` does not directly alter domain objects. However, an adapter holding managed JPA rows or snapshots will detach them and must honor context boundaries when saving later.

## 39. Merge and Detached State

JPA `merge(detachedEntity)` does not simply "reattach the original object." It copies state into a managed instance and returns that managed instance.

Common mistake:

~~~java
Product managed = em.merge(detachedProduct);
// Code keeps editing detachedProduct expecting it to be tracked:
detachedProduct.setName("New name");
~~~

Edits to the detached object after `merge` may not flush because `managed` is the tracked instance.

### Keep `merge` off the domain API

Repository ports should expose use-case-appropriate aggregate save operations, while JPA adapters choose `persist`, managed dirty checking, `merge`, or query updates.

### Never merge a raw entity from request JSON

Clients could submit stale state, another `tenantId`, foreign keys, or restricted fields. Use command DTOs, authorization, and domain transitions before persisting.

## 40. Do Not Assume Automatic Persistence for Unmanaged Aggregates

When separating domain and persistence models:

~~~java
Reservation reservation = repository.findInTenant(...);
reservation.confirm(now);
~~~

The domain `Reservation` is not a managed JPA entity. **There is no automatic dirty checking on domain POJOs.**

You must call:

~~~java
repository.save(reservation);
~~~

so the adapter updates a managed `JpaReservationEntity`.

### When sharing the JPA entity in the domain

If the entity remains managed, changes inside a transaction can be dirty-checked even without calling `save` explicitly. Calling `repository.save` can still remain useful to express intent under team conventions.

**Never mix both models without clear ownership.** A port returning detached domain POJOs cannot rely on JPA dirty checking on those objects.

## 41. Business Exceptions Differ from Infrastructure Failures

| Failure category | Example | Primary handling layer |
| --- | --- | --- |
| Business invariant | Confirming a CANCELED Reservation | Domain |
| Not found in scope | Missing ID or wrong tenant | Application/repository policy |
| Authorization | User lacks confirm permission | Application/security |
| Optimistic conflict | `@Version` mismatch | JPA/infrastructure → application policy |
| Unique/FK constraint | Database rejects write | Infrastructure/DB → application policy |
| Query timeout | SQL runs too long | Infra/runtime → use-case error |
| Connection failure | DB unavailable | Infra/ops → retry / circuit breaker |
| Serialization failure | Response mapping bug | API/application |

An `InvalidReservationTransition` must not be wrapped into "database unavailable"; likewise, an `OptimisticLockException` should not blindly turn into a domain validation error.

### Changing technology should not alter business language

Use cases may translate infrastructure exceptions into application-level errors such as `ConcurrencyConflict` to keep API contracts stable, preserving causes for diagnostics rather than hiding root causes.

## 42. Transaction Rollback When a Domain Method Fails

In Spring:

~~~java
@Transactional
public void confirm(UUID id) {
    Reservation reservation = repository
        .findInTenant(id, tenantId())
        .orElseThrow(NotFoundException::new);

    reservation.confirm(clock.instant());
    repository.save(reservation);
}
~~~

If `confirm()` throws an unchecked domain exception, Spring marks the transaction for rollback by default under standard transaction rules.

### Yet Java objects may already have mutated

If a domain method mutates several fields before throwing at the end, **database rollback does not rewind in-memory Java object state**. Domain methods should validate preconditions first before mutating, or guarantee consistent transitions.

### Checked exceptions

Spring's default rollback rules treat checked exceptions differently from unchecked ones; if the application uses checked business exceptions, configure `rollbackFor` or an explicit error strategy.

Never write domain methods assuming "every exception automatically rolls back in every transaction framework."

## 43. Optimistic Locking When Two Requests Confirm Simultaneously

Suppose:

~~~text
DB Reservation DRAFT, version=7

TX A reads DRAFT, version=7
TX B reads DRAFT, version=7

TX A confirms -> UPDATE ... WHERE version=7
             -> version=8, commit

TX B confirms -> UPDATE ... WHERE version=7
             -> conflict
~~~

`@Version` detects lost updates on managed JPA entity writes processed by version-aware providers.

### The domain need not see SQL version predicates

The domain simply checks "transitioning from DRAFT to CONFIRMED is valid for the state I hold." The database/JPA raises a conflict when that state is stale.

### Combining both layers

- Domain invariants ensure logic holds on the loaded snapshot.
- Optimistic versioning ensures updates never silently overwrite concurrent writes.

Relying on only one is insufficient for all scenarios.

## 44. Retries Must Open a Fresh Transaction and Persistence Context

When a transaction fails with an optimistic lock conflict:

~~~text
Attempt 1:
  Load version 7
  Confirm
  Flush conflict -> rollback

Attempt 2:
  New transaction/context
  Reload version 8
  Re-evaluate business rule
  Commit or return conflict
~~~

Never retry by calling `flush()` again on the same broken `EntityManager` assuming state heals itself.

### Not every conflict should retry automatically

If request B finds the reservation already CONFIRMED, domain rules may require returning a conflict or idempotent success depending on API contract. A retry observes the CONFIRMED state and decides per business semantics, not automatically inside Hibernate.

### Retry bounds

For retryable transient conflicts: cap attempts, use backoff/jitter, and verify idempotency. For payments or order creation, never retry blindly when commit outcome is uncertain.

## 45. When Business Rules Require Synchronization Across Multiple Aggregates

For example:

> "Each seat in a screening can be booked by at most one active Reservation."

A pure domain method:

~~~java
reservation.confirm(now);
~~~

cannot prevent two concurrent transactions from confirming the same seat when each sees its own snapshot.

### Multiple layers of protection are needed

- Domain rules validate aggregate conditions.
- The application coordinates checks and writes inside transactions.
- Repositories can use pessimistic locking or optimistic concurrency where needed.
- Database `UNIQUE`/`EXCLUSION` constraints or an atomic seat-allocation model enforce uniqueness.
- Business-specific retry and conflict handling.

### Check-then-act races

~~~text
TX A: seatAvailable = true
TX B: seatAvailable = true
TX A: insert Reservation
TX B: insert Reservation
~~~

Simply reading availability and then writing lets two transactions collide. Database constraints or atomic locking/versioning protocols establish the real concurrency boundary.

**Resource independence does not mean ignoring database consistency mechanisms.** It means the domain states the rule while application and infrastructure enforce atomicity.

## 46. Domain Events Should Not Send Messages Directly

Avoid:

~~~java
public void confirm() {
    status = ReservationStatus.CONFIRMED;
    kafkaProducer.send(
        "reservations",
        "confirmed:" + id
    );
}
~~~

Risks:

- The domain couples to the Kafka client.
- Unit tests require a network or broker.
- Messages can fire before DB commit while the transaction subsequently rolls back.
- Retrying the domain method duplicates messages.
- Broker failures can leave domain objects mutated while persistence is inconsistent.

### Distinguishing event types

**A domain event** represents an occurrence within an aggregate in domain terms.

**An integration event** is a message sent to external systems requiring serialization, schema versioning, delivery, and retry policies.

The domain can record event data, but must never drive message producers or network lifecycles.

## 47. Creating Domain Events as Data

Example:

~~~java
public record ReservationConfirmed(
    UUID reservationId,
    UUID tenantId,
    Instant occurredAt
) {}
~~~

An aggregate can accumulate pending domain events:

~~~java
private final List<ReservationConfirmed> events =
    new ArrayList<>();

public void confirm(Instant now) {
    requireDraftAndNotExpired(now);
    status = ReservationStatus.CONFIRMED;

    events.add(
        new ReservationConfirmed(id, tenantId, now)
    );
}
~~~

The second snippet illustrates **an extended variant** of the earlier `Reservation` domain model: `requireDraftAndNotExpired()` extracts the validation from `confirm()` into a helper, and `events` are accumulated by the aggregate.

### Who processes events?

The application service collects events after the transition and writes them to an outbox or dispatches them per workflow. Design event draining carefully so events are neither lost nor duplicated when transactions fail or retry.

Never let the domain call `em.persist(outboxRow)` directly.

## 48. Transactional Outbox

When confirmation must notify shipping or send email, an outbox is a common solution:

~~~text
BEGIN DB TRANSACTION
  Load Reservation
  Domain confirm()
  Save Reservation status
  Save OutboxEvent(reservation-confirmed)
COMMIT DB TRANSACTION

Background Publisher
  Read unpublished outbox events
  Publish to broker
  Mark delivered/retry
~~~

Key point: **Reservation update and outbox insert share the same DB transaction** (using the same resource and transaction manager). If the transaction rolls back, both roll back.

### Delivery semantics

An outbox publisher can crash after publishing and before marking the row delivered, so design for **at-least-once delivery** and idempotent consumers. Never claim outbox alone guarantees end-to-end exactly-once delivery.

### Business independence

The domain simply states "Reservation was confirmed"; application/infrastructure decides when to store/publish the event, how many times to retry, and how to manage broker connections.

## 49. `@TransactionalEventListener` and After-Commit Side Effects

In Spring, a listener can execute:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void onReservationConfirmed(
        ReservationConfirmed event) {
    notificationSender.send(event);
}
~~~

This avoids sending notifications before transaction commit in certain workflows.

### However, it has limits

If the process crashes right after DB commit and before the listener finishes sending, the event is lost. After-commit listeners do not provide durability or retries by themselves.

When the requirement is **never lose events**, use an outbox or equivalent durable messaging mechanism. The domain still never touches network connections.

## 50. Avoid Calling External APIs Inside Long Transactions

Risky example:

~~~java
@Transactional
public void confirm(UUID id) {
    Reservation reservation = repository.load(id);
    reservation.confirm(clock.instant());
    repository.save(reservation);

    emailGateway.sendConfirmation(id); // Network call
}
~~~

If the network call stalls for several seconds:

- Transactions and connections remain tied up.
- Locks are held longer.
- Remote timeouts threaten DB transactions.
- If the email sends and the DB then rolls back, the side effect cannot be rolled back.

### Alternative design

Inside the transaction, record a durable intent (outbox). After commit, a separate worker sends the email and retries idempotently.

Not every external call inside a transaction is strictly forbidden everywhere, yet you must understand atomicity, timeouts, resource ownership, and failure modes rather than hoping DB rollback undoes network side effects.

## 51. Domain Logic in Background Workers

A command can be triggered from:

~~~text
HTTP controller
CLI command
Scheduled job
Message consumer
Workflow worker
~~~

When domain methods are independent of `EntityManager`, the same `Reservation.confirm(now)` works across all entry points.

### Yet every entry point still needs its own transaction

A worker running on another thread must never assume it inherits the `EntityManager` or `ThreadLocal` transaction from a prior HTTP thread.

Design:

~~~text
Worker receives command
  -> application service begins its own transaction
  -> repository loads domain state
  -> domain evaluates rule
  -> repository saves
  -> commit/rollback
~~~

Never pass managed entities or proxies across a message queue or thread boundary expecting the worker to reuse the same persistence context.

## 52. `@Async` and `@Transactional` Do Not Share Context Automatically

In Spring:

~~~java
@Async
public void sendNotification(...) {
    // Executes in another thread.
}
~~~

An async invocation runs with a different thread and `EntityManager` context, and has no active transaction unless explicitly configured for that method.

### Risks

~~~text
Service loads managed Order
  -> @Async method receives Order object
  -> caller transaction ends
  -> async accesses lazy order.getLines()
  -> LazyInitializationException or unexpected behavior
~~~

### Better

Pass **IDs or immutable DTOs** across async boundaries. The worker starts its own use case and transaction, loading needed data through the repository in its own scope.

Resource-lifecycle independence prevents code from assuming entity proxies stay alive across threads.

## 53. HTTP Requests and Transactions Should Not Be One and the Same

Controller:

~~~java
@PostMapping("/reservations/{id}/confirm")
public ResponseEntity<Void> confirm(
        @PathVariable UUID id) {

    service.confirm(id);
    return ResponseEntity.noContent().build();
}
~~~

The controller handles HTTP input/output, while the service executes the use case. The controller needs no `EntityManager`.

### Why not put `@Transactional` on the controller?

Wrapping HTTP serialization, network calls, upload parsing, or response streaming in a transaction holds resources too long and widens the boundary needlessly.

Transactions should normally enclose only the application operations needing atomicity.

### HTTP status mapping

Application exceptions can map to:

| Scenario | Typical API status |
| --- | --- |
| Reservation absent in tenant | 404 |
| User lacks permission | 403 |
| Invalid transition | 409 or 422 per contract |
| Optimistic version conflict | 409 |
| DB temporarily unavailable | 503 |
| Malformed request validation | 400 |

These are API contract choices, not mandatory Jakarta Persistence mappings.

## 54. Technical Independence Does Not Mean Skipping Authorization

Application service:

~~~java
UUID tenantId = authorization
    .requireTenantWithPermission(
        "reservation:confirm");

Reservation reservation = repository
    .findInTenant(id, tenantId)
    .orElseThrow(...);
~~~

The repository adapter enforces:

~~~sql
WHERE id = ? AND tenant_id = ?
~~~

### Never trust client-supplied tenant IDs

If an API accepts a user-provided `tenantId` without verifying permissions, even a "pure domain" repository port can be abused to read unauthorized data.

### Defense-in-depth

Combine application authorization policies, tenant predicates in repositories, and database RLS/constraints where appropriate. A resource-independent business operation still requires a **trusted authorization context**.

## 55. Database Constraints Complement Domain Invariants

Domain:

~~~java
if (units <= 0) {
    throw new IllegalArgumentException(
        "Units must be positive");
}
~~~

The database can reinforce:

~~~sql
CHECK (units > 0)
UNIQUE (tenant_id, business_reference)
FOREIGN KEY (customer_id) REFERENCES customers(id)
~~~

### Why both?

- Domain validation gives fast, user-friendly errors.
- Database constraints protect data across multiple writers, scripts, migrations, and concurrent races.
- Provider flush/commit may raise constraint exceptions, which the application must handle without leaking SQL internals.

The domain should never inspect vendor `SQLState` to enforce "units must be positive"; infrastructure should recognize constraint violations to raise suitable application errors.

## 56. Mapping Database Exceptions to Application Errors

An adapter can catch provider-specific exceptions at the boundary and translate them to a stable error contract when helpful:

~~~text
SQLException / JDBC ConstraintViolation
         |
         v
JPA / Spring exception translation
         |
         v
Application conflict/unavailable error
         |
         v
Controller maps to HTTP response
~~~

### Never disguise every error as "not found"

A query timeout does not mean the database lacks the Reservation.

An optimistic conflict does not mean access was denied.

A connectivity failure is not a domain validation failure.

### Preserve causes

Log technical errors within proper diagnostic scope using correlation IDs, while never returning stack traces, DB schemas, raw bind parameters, or connection secrets to clients.

## 57. Timeouts Belong to Infrastructure Policy

A repository adapter can configure:

~~~java
query.setHint(
    "jakarta.persistence.query.timeout",
    2000
);
~~~

This is a JPA query timeout hint, normally in milliseconds; actual enforcement depends on provider, driver, and database.

Spring service:

~~~java
@Transactional(timeout = 5)
public void confirm(UUID id) {
    // Use case...
}
~~~

`timeout=5` here is in seconds on Spring's transaction annotation, governing transaction policy rather than guaranteeing a hard deadline for the entire HTTP request.

### What does the domain need?

The business may define a **reservation expiration** via `expiresAt`, which is completely distinct from a query execution timeout.

Never confuse:

~~~text
Reservation expires in 15 minutes
~~~

with:

~~~text
SQL query timeout = 2 seconds
~~~

One is a **business rule**; the other is a **technical resource limit**.

## 58. Never Use JPA Provider APIs in Domain Services

A domain service may compute decisions across multiple entities or value objects:

~~~java
public final class ReservationPolicy {

    public boolean canConfirm(
            Reservation reservation,
            InventoryAvailability availability) {
        return reservation.status()
                    == ReservationStatus.DRAFT
            && availability.remainingUnits()
                    >= reservation.units();
    }
}
~~~

Here `InventoryAvailability` is an immutable domain value containing available units observed at check time.

The domain service never invokes:

~~~java
em.createQuery("SELECT ...");
session.lock(...);
jdbcTemplate.query(...);
~~~

The application and repositories prepare inputs for the policy, then enforce that invariants still hold at commit via versioning, locking, or constraints.

### Crucial for concurrency

An availability snapshot can go stale immediately after being read. The domain policy evaluates the snapshot cleanly, while infrastructure applies atomic enforcement (inventory row versioning, conditional decrement-if-available SQL, locking, or constraints) to prevent overselling.

## 59. Domain Models Need Not Know Whether Entities Are Managed or Detached

In a separated domain POJO design:

~~~text
JPA Entity managed in persistence context
        |
        v
Mapper -> Domain Reservation (plain Java object)
        |
        v
Domain transition
        |
        v
Repository save -> apply state to managed JPA row
~~~

The domain never asks `em.contains(reservation)` because `Reservation` is not managed by JPA.

### When sharing a JPA entity

Write business methods so transitions remain valid whether managed or detached, while **callers understand** that mutating a detached object will not flush automatically.

Thus:

~~~java
reservation.confirm(now);
~~~

has stable **business semantics**, while **persistence semantics** depend on how repositories and applications manage the object.

## 60. Testing the Domain with Plain JUnit

A state-transition test matrix:

| Initial state | Operation | Expected |
| --- | --- | --- |
| DRAFT, before expiry | confirm | CONFIRMED |
| DRAFT, exact expiry | confirm | Exception, DRAFT |
| DRAFT, expired | confirm | Exception, DRAFT |
| CONFIRMED | confirm | Exception, CONFIRMED |
| CANCELED | confirm | Exception, CANCELED |
| DRAFT | cancel | CANCELED |
| CONFIRMED | cancel | Exception, CONFIRMED |
| units <= 0 | construct | Exception |

### Where does independence show?

These tests **do not require**:

- Spring context.
- `EntityManagerFactory`.
- Hibernate Session.
- Testcontainers.
- Database fixtures.
- Transaction rollbacks.

They verify business rules rapidly and deterministically.

## 61. Unit-Testing Application Services with Fake Repositories

A fake repository can store state in memory:

~~~java
final class InMemoryReservationRepository
        implements ReservationRepository {

    private final Map<UUID, Reservation> data =
        new HashMap<>();

    @Override
    public Optional<Reservation> findInTenant(
            UUID id, UUID tenantId) {
        Reservation r = data.get(id);
        if (r == null || !r.tenantId().equals(tenantId)) {
            return Optional.empty();
        }
        return Optional.of(copy(r));
    }

    @Override
    public void save(Reservation reservation) {
        data.put(reservation.id(), copy(reservation));
    }

    void seed(Reservation reservation) {
        data.put(reservation.id(), copy(reservation));
    }

    Reservation saved(UUID id) {
        return data.get(id);
    }

    private static Reservation copy(Reservation r) {
        return new Reservation(
            r.id(),
            r.tenantId(),
            r.customerId(),
            r.units(),
            r.expiresAt(),
            r.status()
        );
    }
}
~~~

### Why does the fake create copies?

If the fake returned the raw reference stored in the map, the application could call `reservation.confirm()` and forget `repository.save()`, yet tests would still pass because the map holds the same reference. Copy-on-read and copy-on-save keep the fake faithful to detached domain snapshot semantics.

### Limitations of fakes

Fakes do not simulate:

- DB transaction rollbacks.
- `@Version` conflicts.
- JDBC constraints.
- Isolation and locking.
- JPA lazy loading.

Those require dedicated integration tests. Fakes support unit-testing orchestration only.

## 62. Unit-Testing Service Orchestration

Example:

~~~java
@Test
void serviceConfirmsUsingRepositoryAndClock() {
    UUID id = UUID.randomUUID();
    UUID tenant = UUID.randomUUID();
    UUID customer = UUID.randomUUID();

    InMemoryReservationRepository repo =
        new InMemoryReservationRepository();

    repo.seed(new Reservation(
        id,
        tenant,
        customer,
        3,
        Instant.parse("2030-01-01T00:00:00Z"),
        ReservationStatus.DRAFT
    ));

    AuthorizationService auth =
        permission -> tenant;

    Clock fixedClock = Clock.fixed(
        Instant.parse("2029-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    ConfirmReservationService service =
        new ConfirmReservationService(
            repo,
            auth,
            fixedClock
        );

    service.confirm(id);

    assertEquals(
        ReservationStatus.CONFIRMED,
        repo.saved(id).status()
    );
}
~~~

The test injects no `EntityManager`. `@Transactional` on the class has no interceptor under manual instantiation, yet **this test targets orchestration and domain logic**, not transactional integration. Transaction tests must run through Spring-managed beans.

## 63. Contract Tests for the Repository Port

Since domain/application layers only see `ReservationRepository`, a shared contract test suite is valuable:

~~~text
findInTenant(existing ID, correct tenant)
    -> returns appropriate Reservation

findInTenant(existing ID, wrong tenant)
    -> returns empty / forbidden per agreed contract

findInTenant(nonexistent ID, tenant)
    -> empty

save(valid transition within transaction)
    -> committed state updated

save(stale version)
    -> concurrency conflict, not silent overwrite
~~~

The fake repository can pass the in-memory behavioral subset; the JPA adapter must run contract tests against a real database, especially for tenant scoping, versioning, and commit/rollback.

### Fakes need not mimic every infrastructure detail

Fakes do not need to simulate provider exception classes, flush timing, or SQL counts. They only need to uphold key application-boundary contracts.

## 64. Integration Testing the JPA Adapter

A test with a Spring-managed transaction:

~~~text
Arrange:
  Create Reservation DRAFT
  Commit fixture

Act:
  Call managed ConfirmReservationService
  Transaction commits

Assert:
  New EntityManager reads CONFIRMED
  Version advanced if mapped/update performed
  No cross-tenant data read
~~~

### Why re-read using a fresh context?

Re-reading from the same `EntityManager` holding managed state may read the L1 identity map rather than committed DB values. Open a fresh transaction/`EntityManager` to prove real persistence.

### Do not assert only mock interactions

Testing transactional JPA paths must verify **database state**, not just `verify(repository).save(...)`.

## 65. Integration Testing Rollbacks

Scenario:

~~~text
BEGIN
  Load Reservation
  Domain transitions to CONFIRMED
  Simulate failure in second write/outbox save
ROLLBACK

New transaction:
  Reservation remains DRAFT
  Outbox has no corresponding event
~~~

### What to verify

- The error happens **before commit**.
- The real transaction manager rolls back.
- No partial writes commit.
- Exceptions are not caught, swallowed, and committed anyway.

### Mind Spring Test's default rollback

A `@Transactional` test method rolls back by default at test end, which can mask whether the application service commits or rolls back like production. When testing commit boundaries, use explicit transaction orchestration such as `TransactionTemplate`, then inspect state in a fresh read transaction/context.

## 66. Integration Testing Optimistic Concurrency

Use two independent `EntityManager`s/transactions:

~~~text
TX A loads Reservation version=3, DRAFT
TX B loads Reservation version=3, DRAFT

TX A transitions -> CONFIRMED, commits
TX B transitions -> CONFIRMED, tries commit

Expect:
  TX B gets optimistic conflict
  DB state remains valid
~~~

### Never use the same `EntityManager` in tests

Two references inside one persistence context usually point to the same managed instance, failing to reproduce concurrent version conflicts.

### Provider behavior

Exceptions can surface at `flush()` or `commit()`, and Spring/JPA may wrap them. Assert conflict semantics/types fitting your stack rather than assuming the exact throwing line.

## 67. Integration Testing Domain + Database Constraints

The domain constructor rejects `units <= 0`, yet the database also needs constraints when data can arrive via multiple paths.

Tests:

~~~text
1. Domain unit test rejects invalid units.
2. Adapter integration test persists valid units.
3. Database test verifies CHECK/NOT NULL/UNIQUE.
4. Concurrent test verifies uniqueness/locking behavior.
~~~

Do not treat JPA `@Column(nullable=false)` as proof the database actually enforces every constraint; verify migrations and schemas in the test environment.

## 68. Testing Query Boundaries and Lazy Loading

A service returning:

~~~java
List<ReservationSummary>
~~~

instead of:

~~~java
List<JpaReservationEntity>
~~~

can be verified for:

- Serialization after the service transaction without needing an `EntityManager`.
- Zero extra SQL emitted by the JSON serializer.
- No tenant, customer, or internal fields leaked beyond the DTO contract.
- Bounded pagination and SQL counts.

### When business logic needs a collection

The adapter loads the required fetch graph or projection, and the application builds DTOs within transaction scope. Afterward, the controller merely serializes value objects.

Never fix `LazyInitializationException` by letting controllers open `EntityManager`s on unchecked IDs.

## 69. Testing Outbox Durability

Scenario:

~~~text
TX A:
  confirm Reservation + insert outbox row
  commit
Expect:
  both Reservation status and outbox event visible

TX B:
  confirm another Reservation + insert outbox row
  failure -> rollback
Expect:
  neither update nor outbox event committed
~~~

Publisher tests:

- Events publish after commit.
- Crashes/retries may publish duplicates.
- Consumers handle duplicates idempotently.
- Outbox status, attempt counters, and cleanup remain bounded.

**Domain unit tests need no broker**; messaging integration tests are where brokers or durable transports are tested.

## 70. Do Not Use `TransactionRequiredException` for Business Checks

`TransactionRequiredException` indicates an operation needed an active transaction and lacked one. It does not mean the Reservation expired or a business rule failed.

Example:

~~~java
em.createQuery(
    "UPDATE JpaReservationEntity r " +
    "SET r.status = :status WHERE r.id = :id")
  .setParameter("status", ReservationStatus.CONFIRMED)
  .setParameter("id", id)
  .executeUpdate();
~~~

Bulk DML requires a transaction; missing one is an **application/infrastructure wiring bug**, not domain logic.

### Proper fix

Fix transaction boundaries or manager configuration rather than catching and turning it into "Reservation not found" or "cannot confirm."

## 71. Overly Broad Generic Repositories Leak Lifecycles

Interface:

~~~java
interface GenericRepository<T> {
    void persist(T entity);
    T merge(T entity);
    void flush();
    void detach(T entity);
    void clear();
    List<T> findAll();
}
~~~

may help as an internal technical utility, yet should not serve as the default **domain repository port**.

### Why?

- Callers must track when entities are managed.
- Aggregate ownership is obscured.
- `findAll()` invites loading entire tables.
- `merge`/`flush`/`clear` let business layers manipulate persistence contexts.
- The interface fails to express concrete use cases.

A domain-oriented port:

~~~java
interface ReservationRepository {
    Optional<Reservation> findInTenant(UUID id, UUID tenantId);
    void save(Reservation reservation);
}
~~~

enforces cleaner boundaries. Generic technical repositories in infrastructure are fine if genuinely useful and kept from leaking into domain APIs.

## 72. Bulk DML Statements Need an Explicit Policy

Example:

~~~java
int updated = em.createQuery(
        "UPDATE JpaReservationEntity r " +
        "SET r.status = :canceled " +
        "WHERE r.status = :draft " +
        "AND r.expiresAt < :now " +
        "AND r.tenantId = :tenant")
    .setParameter(
        "canceled", ReservationStatus.CANCELED)
    .setParameter(
        "draft", ReservationStatus.DRAFT)
    .setParameter("now", now)
    .setParameter("tenant", tenantId)
    .executeUpdate();
~~~

This executes an expiration job far more efficiently than loading each aggregate, provided business rules permit it.

### However, bulk DML typically bypasses

- Per-entity business methods.
- Corresponding JPA entity lifecycle callbacks.
- Automatic optimistic `@Version` checks/increments of managed updates.
- Synchronization with managed entities already in L1 cache.
- Certain auditing and event hooks.

### Make the decision explicit

An "Expire reservations" use case must specify:

- Which rules can be expressed in the SQL `WHERE` clause.
- Whether per-reservation events or audits are required.
- How concurrent `CONFIRM`/`EXPIRE` races are resolved via predicates, versions, or locks.
- How L1/L2 caches are invalidated or refreshed.

Never turn a generic repository into a place that silently bulk-updates statuses while skipping business invariants.

## 73. Transaction Considerations in Large Batch Jobs

A job:

~~~text
For each Reservation:
  Load
  Confirm/Expire
  Save
~~~

inside one massive transaction and one `EntityManager` retains too many managed entities, inflating heap and dirty-checking time.

### Solutions

- Query in chunks/keyset pages where appropriate.
- Load only the required graph.
- `flush`/`clear` in the batch coordinator during writes.
- Use transaction-per-chunk when business rules allow partial commits.
- Track checkpoints and idempotency for restarts.

### Keep `flush`/`clear` out of domain methods

Every `reservation.confirm()` must retain identical semantics across HTTP requests, batch jobs, or simulations. Only the batch coordinator decides when to release persistence resources.

### Splitting transactions changes atomicity

A job committing 1,000 rows per batch can leave partial progress on failure; verify business acceptance rather than optimizing memory blindly.

## 74. Transactions and Thread Confinement

A standard `EntityManager` must not be shared across threads arbitrarily. In Spring, an injected shared `EntityManager` proxy routes to the current transaction's `EntityManager`, yet that **does not make an actual persistence context thread-safe**.

### Never pass managed entities to a thread pool

~~~java
executor.submit(
    () -> reservation.getItems().size()
);
~~~

If `reservation` is a managed JPA entity or holds lazy associations from another thread's context, this risks lifecycle/threading failures or undefined results.

Better:

~~~text
Main thread:
  submit ReservationId command

Worker thread:
  start own use case/transaction
  load required state
  process/commit
~~~

Even when passing a detached POJO across threads, ensure immutability/thread-safety of the model and snapshot consistency—lack of JPA management alone does not guarantee thread safety.

## 75. Domain Constructors and Lifecycle Callbacks

JPA requires an accessible no-arg constructor on entities. Lifecycle callbacks such as `@PrePersist` and `@PreUpdate` can assist technical metadata:

~~~java
@PrePersist
void assignCreatedAt() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
~~~

### Never put whole business workflows in callbacks

Unsuitable example:

~~~java
@PreUpdate
void onConfirm() {
    kafkaProducer.send(...);
    chargeCreditCard(...);
}
~~~

Callbacks fire according to JPA lifecycle/flush timing, may run unexpectedly, and are skipped by bulk DML. External side effects inside callbacks complicate transaction consistency, retries, and testing.

### Invoke domain rules explicitly

Methods like `reservation.confirm(now)` communicate intent far better than callbacks inferring transitions from a status field and driving workflows behind the scenes.

## 76. Domain Events Should Not Depend on `onFlush`

If events are only generated when JPA flushes:

~~~text
Domain transition
   |
   v
Wait for ORM dirty checking
   |
   v
Lifecycle listener inspects changes
   |
   v
Generate event
~~~

then use cases become dependent on provider flush timing, `@PreUpdate` behavior, and bytecode enhancement.

### Transparent alternative

Domain methods record events **when the transition happens**, the application stores outbox rows **inside the transaction**, and the outbox publisher delivers post-commit.

### When are listeners appropriate?

Simple metadata auditing or well-tested provider listeners can fit when behavior is well understood. Never use listeners to hide business commands needing authorization and domain validation.

## 77. Domain Unit Tests Need Not Know About `@Version`

A test:

~~~java
reservation.confirm(now);
assertEquals(
    ReservationStatus.CONFIRMED,
    reservation.status()
);
~~~

does not need to assert `@Version` incremented from 5 to 6. Versioning belongs to persistence consistency tests.

### Two separate questions

1. **Business:** Is the state transition valid?
2. **Persistence:** Are concurrent updates detected, and do commits/rollbacks work?

Mixing both into one full-Spring/DB test makes domain tests slow and harder to diagnose, whereas pure domain unit tests alone fail to verify optimistic locking.

## 78. Observability Should Not Invade the Domain

Technical telemetry:

~~~text
operation=reservation.confirm
transactionDurationMs=...
sqlStatements=...
dbConnectionWaitMs=...
optimisticConflicts=...
outboxPending=...
~~~

belongs in application/infrastructure tracing, metrics, and logging layers.

The domain can produce business events or transition reasons, without importing SQL tracers or connection-pool metrics into `Reservation.confirm()`.

### Correlation IDs

Request/command IDs can pass through application context to link logs, outbox rows, and retries, without becoming mandatory fields on every domain entity.

### Watch sensitive data

Never log raw customer PII, tenant secrets, or full SQL bind values just to debug transaction timing.

## 79. Refactoring from a Service Mixing Technical Concerns

Suppose initial code looks like:

~~~java
public void confirm(UUID id) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();
        JpaReservationEntity row =
            em.find(JpaReservationEntity.class, id);

        if (row.status() != ReservationStatus.DRAFT) {
            throw new IllegalStateException();
        }

        row.applyStatus(ReservationStatus.CONFIRMED);
        em.flush();
        tx.commit();
    } catch (RuntimeException e) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw e;
    } finally {
        em.close();
    }
}
~~~

This code mixes EM management, transactions, querying, and domain transitions, while omitting tenant and expiration checks.

### Step-by-step refactoring roadmap

1. **Write domain invariant tests** for DRAFT/CONFIRMED/CANCELED and expiration.
2. **Extract domain method `confirm(now)`** handling transitions independently of EM.
3. **Create a Repository port** expressing tenant-scoped find + save.
4. **Move JPQL/JPA mappings** into the adapter.
5. **Lift the transaction boundary** to the application service or transaction decorator.
6. **Use trusted tenant and `Clock`** instead of request-supplied tenants or static time.
7. **Route external side effects** via outbox/after-commit policies if needed.
8. **Write integration tests** verifying commit/rollback, versioning, and tenant scope.

### You do not need to rewrite the whole architecture at once

Simply extracting business transitions from the EM-managing class unlocks standalone unit testing. Afterward, extract repository ports, DTOs, outbox, and transaction policies incrementally based on risk.

## 80. Decision Table: Where Does Logic Belong?

| Logic | Suggested home | Reason |
| --- | --- | --- |
| "Only DRAFT can be confirmed" | Domain entity | Business invariant |
| "Units must be > 0" | Domain / value object | Business validation |
| "User has permission to confirm" | Application / security | Trusted identity/permissions |
| "Find Reservation within tenant" | Repository port + adapter | Business-oriented query, enforced scope |
| "Transaction spans reservation and outbox" | Application service / tx boundary | Use-case atomicity |
| "JPQL query / Criteria" | JPA adapter | Persistence implementation |
| "`EntityManager.close()`" | Resource owner / infrastructure | Technical lifecycle |
| "Flush every 100 rows" | Batch infrastructure coordinator | Performance and resources |
| "`ORDER BY` + fetch plan" | Query adapter | SQL and data-access efficiency |
| "Prevent leaking customer PII" | Application API / authorization / DTO | Data protection |
| "Increment version on update" | JPA `@Version` / DB | Concurrency enforcement |
| "Outbox publish retries" | Messaging infrastructure | Delivery lifecycle |
| "Reservation expired" | Domain rule using injected time | Business temporal rule |
| "Query timeout 2s" | Infrastructure policy | Operational guardrail |
| "Retry optimistic conflict" | Application orchestrator | Fresh transaction + domain re-evaluation |
| "HTTP 409 on conflict" | API adapter / controller | Protocol mapping |
| "DB CHECK/UNIQUE" | Schema migrations | Defense-in-depth |

## 81. Synthesis Diagram: Who Owns Which Lifecycle?

~~~text
Client/Worker
    |
    v
Application service
    | authorization, Clock, transaction policy
    |
    +------ Repository port
    |             |
    |             v
    |        JPA adapter
    |        EM/queries/mapping
    |             |
    |             v
    |           Database
    |
    +------ Domain aggregate
    |        invariants/transitions
    |
    +------ Outbox port
                  |
                  v
             Outbox DB row

Transaction commit
    |
    v
Background publisher
    |
    v
Broker / external system
~~~

Key boundaries:

- **Domain** decides state transitions.
- **Application service** defines a unit of work.
- **Repository adapter** knows how to read/write via JPA.
- **Transaction/infrastructure** guarantees commit, rollback, and resource cleanup.
- **Publisher** handles external delivery post-commit per durability policy.

## 82. Practice Exercises

### Exercise 1 — Two lifecycles

Distinguish "Reservation is CONFIRMED" from "transaction is COMMITTED." Does either automatically guarantee the other?

**Hint:** No. In-memory state and database durability are distinct concepts.

### Exercise 2 — EntityManager in the domain

What is wrong with defining `reservation.confirm(EntityManager em)`?

**Hint:** Couples domain to JPA, flush/transaction timing, resource ownership, and test runtimes.

### Exercise 3 — Layering

Does the rule "Only DRAFT can be confirmed" belong to the domain, application service, or repository adapter?

**Hint:** Domain invariant.

### Exercise 4 — Transactions

A use case updates Reservation and Outbox. Which layer decides both belong in the same transaction?

**Hint:** Application/use-case boundary; adapters perform persistence.

### Exercise 5 — Repository port

Why is `Repository.getEntityManager()` usually an unsuitable API for domain or application code?

**Hint:** Leaks technical persistence lifecycle details.

### Exercise 6 — `@Version`

Does domain method `confirm()` need to know about Hibernate's SQL version predicate?

**Hint:** No; provider/adapter handles optimistic locking while domain handles transitions.

### Exercise 7 — Separating models

Give two benefits and two costs of using a separate `Reservation` POJO alongside `JpaReservationEntity`.

**Hint:** Independent tests/portability vs. mapper maintenance and stale-state policies.

### Exercise 8 — Shared model

Is sharing one JPA entity as the domain model always wrong?

**Hint:** No; keeping business methods free of EM and resource operations can be completely sensible.

### Exercise 9 — Managed vs. detached

You mutate a detached JPA entity and commit a transaction that does not manage it; what happens?

**Hint:** Not dirty-checked automatically; requires proper persistence flow.

### Exercise 10 — Domain POJO

When domain models are separate from JPA entities, why must the service call `repository.save(reservation)` after `reservation.confirm()`?

**Hint:** Domain objects are not managed JPA entities.

### Exercise 11 — Merge

`em.merge(detached)` returns a managed instance. Are further edits to `detached` tracked automatically by the provider?

**Hint:** No; operate on the returned managed instance or use use-case-specific mappings.

### Exercise 12 — Flush

Why avoid calling `em.flush()` inside every domain method?

**Hint:** It is a persistence timing concern that triggers premature DB I/O and increases coupling.

### Exercise 13 — Clear

A generic repository calls `em.clear()` before returning. What side effect can this cause?

**Hint:** Detaches other managed entities currently held by the caller.

### Exercise 14 — `RESOURCE_LOCAL`

In Java SE `RESOURCE_LOCAL`, who ensures `EntityManager.close()` runs in `finally`?

**Hint:** Infrastructure / the application-managed EM resource owner.

### Exercise 15 — JTA

Should you call `em.getTransaction().begin()` on a JTA-managed `EntityManager`?

**Hint:** No; JTA/container transaction managers govern transactions separately.

### Exercise 16 — Spring `@Transactional`

If a service uses `@Transactional` yet is instantiated via `new`, will Spring intercept the method?

**Hint:** No; managed proxies or instrumentation are required.

### Exercise 17 — Threads

Why should you not pass a managed `PurchaseOrder` with LAZY Lines into `@Async` expecting the worker to reuse the context?

**Hint:** Transactions and EMs are normally thread-bound and not thread-safe to share.

### Exercise 18 — DTO

An endpoint only displays ID/status/expiresAt. Why is returning `ReservationSummary` from the Repository better than returning the full JPA entity graph?

**Hint:** Bounded fields, no reliance on lazy resource lifecycles, and controllable serialization.

### Exercise 19 — Lazy exceptions

A service returns an entity and the controller calls `getCustomer().getName()` after the transaction closes. What fails?

**Hint:** `LazyInitializationException` or provider-specific lifecycle errors.

### Exercise 20 — OSIV

Does enabling OSIV eliminate lazy-loading performance issues?

**Hint:** No; it can cause N+1 queries during serialization.

### Exercise 21 — Tenants

A user passes `tenantId` in the request body; the repository queries using that value. Is this a safe boundary?

**Hint:** Not yet; resolve scope from trusted identity/authorization.

### Exercise 22 — Constraints

The domain rejects negative units. Does the database still need a `CHECK` constraint?

**Hint:** Usually yes, as defense-in-depth for other writers and concurrency.

### Exercise 23 — Concurrent booking

Two transactions both see a seat available. Why is domain `canReserve()` insufficient?

**Hint:** Snapshot race; atomic DB constraints, locking, or versioning are required.

### Exercise 24 — Optimistic conflict

TX A and B both load version 3 and update. After A commits, should B silently overwrite?

**Hint:** No when `@Version` is used properly; handle the conflict explicitly.

### Exercise 25 — Retries

After `OptimisticLockException`, should you call `flush()` again on the same `EntityManager`?

**Hint:** No; roll back, open a fresh transaction/context, reload, and re-evaluate.

### Exercise 26 — Domain events

Why should `reservation.confirm()` not invoke a Kafka producer directly?

**Hint:** Side effects may fire before commit and cannot be rolled back.

### Exercise 27 — Outbox

What does writing the Outbox row and Reservation status in the same transaction guarantee?

**Hint:** Atomicity between the state change and durable event intent.

### Exercise 28 — Exactly-once

Does transactional outbox automatically guarantee consumers process events once?

**Hint:** No; duplicate delivery is normal, requiring idempotent consumers.

### Exercise 29 — After commit

A Spring listener runs after commit, yet the process crashes before sending the email. Can the notification be lost?

**Hint:** Yes; durable outboxes/queues address higher reliability needs.

### Exercise 30 — Batching

A job processes 2 million rows without clearing the context. Should optimization live in the domain method or the batch coordinator?

**Hint:** The batch coordinator owns chunks, transaction boundaries, and flush/clear.

### Exercise 31 — Bulk DML

Does a bulk JPQL `UPDATE` on Reservation status invoke `confirm()` and entity callbacks like managed updates?

**Hint:** No; invariants, versioning, and events must be handled separately.

### Exercise 32 — Read-only

Does `@Transactional(readOnly=true)` turn an entity query into a DTO query?

**Hint:** No.

### Exercise 33 — Fake repositories

Why should a fake repository copy-on-read when testing a detached domain model?

**Hint:** Prevents tests from passing via shared Java references when the service forgets `save`.

### Exercise 34 — Integration tests

Why open a fresh `EntityManager`/transaction to verify state after commit?

**Hint:** Prevents L1 cache from hiding actual database values.

### Exercise 35 — Rollbacks

A transaction updates Reservation and then the outbox save fails. What should the test assert?

**Hint:** Neither the status update nor the outbox insert committed.

### Exercise 36 — Error mapping

Should a database timeout be mapped to `InvalidReservationTransition`?

**Hint:** No; technical availability errors differ from business invariants.

### Exercise 37 — Query timeouts

Is a 15-minute reservation expiry the same kind of limit as a 2-second query timeout?

**Hint:** No; business temporal rules differ from operational timeouts.

### Exercise 38 — Refactoring

A legacy service calls `EntityManager` directly, checks status, and calls `em.flush()`. Name three incremental steps to decouple without rewriting the whole app.

**Hint:** Extract domain transitions, Repository port/adapter, and use-case transaction boundaries.

### Exercise 39 — Multiple databases

Does a single Spring `@Transactional` wrapping two repositories on two independent databases automatically provide full atomicity?

**Hint:** Not by default; inspect transaction managers, XA/JTA, or eventual consistency/sagas.

### Exercise 40 — Synthesis design

Design the **Confirm Reservation** use case for a multi-tenant system updating inventory and sending notifications. Specify:

1. Domain invariants and state transitions.
2. Required repository ports.
3. Trusted authorization and tenant scope.
4. Transaction boundary.
5. Optimistic locking or atomic inventory reservation.
6. Outbox/integration events.
7. Database-free unit tests.
8. Integration tests for commits, rollbacks, and conflicts.
9. Retry and idempotency policies.
10. Resource ownership and cleanup.

**Hint:** Never let the domain invoke `EntityManager` or brokers. Application owns units of work, adapters manage JPA/DB, and publishers handle post-commit integration delivery.

## 83. Quick Reference Table

| Concept | Principle |
| --- | --- |
| Domain invariant | Holds independently of JPA context state |
| Domain entity | Methods express business behavior |
| Application service | Orchestrates use cases and transactions |
| Repository port | Business-oriented data access contract |
| JPA adapter | JPQL/Criteria, entity mappings, managed state |
| `EntityManager` | Technical persistence context API |
| Transaction manager | Begin/commit/rollback lifecycle |
| JDBC Connection | Infrastructure resource |
| `@Transactional` | Placed at the appropriate use-case boundary |
| `RESOURCE_LOCAL` | `EntityTransaction` managed by resource owner |
| JTA | Never use `EntityTransaction` as in `RESOURCE_LOCAL` |
| Managed JPA entity | Eligible for provider dirty tracking |
| Detached JPA entity | Changes do not flush automatically |
| Detached domain POJO | Requires adapter `save` for persistence |
| `merge()` | Copies state into a managed instance; does not "reattach" original object |
| `flush()` | Synchronizes SQL; not a commit |
| `clear()` | Detaches whole context; can drop unflushed state |
| Fetch plan | Decided inside query adapter |
| Lazy loading | Depends on context lifetime; handle at boundaries |
| DTO projection | Output independent of managed graphs |
| Aggregate root | Protects invariants of a business unit |
| `@Version` | Optimistic concurrency control |
| DB constraints | Defense-in-depth and atomic enforcement |
| Authorization | Application/security, trusted scope |
| Domain event | Business occurrence, not a network request |
| Outbox | Durable event intent in the same DB transaction |
| Event consumer | Idempotent under at-least-once delivery |
| Retry | Fresh transaction, reload and re-evaluate |
| `@Async`/background | Never shares EM/transaction by default |
| Batch processing | Flush/clear and chunking in coordinator |
| Bulk JPQL | Can bypass domain lifecycle and `@Version` policy |
| Domain unit tests | No JPA or DB required |
| Fake repository | Tests orchestration; does not replace DB tests |
| Integration tests | Verify commit/rollback/SQL/version/tenant |
| Good design | Business logic stays stable even as resources change |

## Conclusion

**Keeping business logic independent of technical resource lifecycles is central to resilient JPA Repository design.** Rules such as "which Reservation can be confirmed," "which transitions are valid," or "units must be positive" belong clearly in the domain. They must never depend on whether a Hibernate Session is open, whether an `EntityManager` is managed or detached, when flush runs, or how JDBC connections are released.

The application service orchestrates **a use case**: verifying identity/permissions, calling repositories, invoking domain methods, setting atomic transaction boundaries, and recording outbox events where needed. The repository port expresses business-meaningful operations, while the JPA adapter handles JPQL/Criteria, entity mappings, loaded state, and database persistence. The resource owner or framework handles open/close, flushing, rollbacks, timeouts, and cleanup.

Separating domain models from JPA entities increases domain independence at the cost of mappers and state copying; sharing a JPA entity can remain sensible as long as business methods do not manage persistence lifecycles. Do not adopt complex layer diagrams purely for architectural style. The real measure is whether **business rules can be understood, tested, and changed without altering resource-management logic**, while persistence and transaction behavior are verified via dedicated integration tests.

When handling concurrency and external side effects, "pure domain" never means ignoring the database. `@Version`, database constraints, locks, and transaction boundaries remain essential to preserve correctness under concurrent writers; transactional outbox and idempotency keep DB state and external notifications consistent. These technical mechanisms **support domain invariants** rather than leaking into domain method signatures.

Practical rule: **Domain decides what is valid; application defines the unit of work; repository translates intent into data access; infrastructure owns resource lifecycles and technical consistency boundaries.** With those responsibilities clear, applications can swap providers, transaction models, fetch plans, or batch/async execution without rewriting core business rules.
