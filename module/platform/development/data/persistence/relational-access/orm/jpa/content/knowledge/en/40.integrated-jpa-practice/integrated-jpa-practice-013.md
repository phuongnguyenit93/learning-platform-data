# Comparing Behavior Between Plain JPA and Spring Integration

**Jakarta Persistence (JPA)** is the specification defining entity mapping, persistence context management, querying, and database synchronization. **Spring Data JPA** and **Spring ORM** provide integration layers that streamline repository creation, `EntityManager` injection, transaction management, exception translation, and infrastructure configuration.

A common misconception treats "plain JPA" and "Spring Data JPA" as **two completely different persistence engines**. In most projects, both use the **exact same JPA provider** (such as Hibernate), the same JDBC driver, and the same database. What changes is primarily **who creates/closes the `EntityManager`, who begins/commits transactions, how repositories are invoked, and how exceptions travel through framework layers**.

This lesson belongs to **Data Persistence Relational Access ORM JPA**, chapter **Integrated Practice**, directly titled **"Comparing Behavior Between Plain JPA and Spring Integration"**.

After this lesson, you will know how to:

1. Build an identical entity model for plain JPA `RESOURCE_LOCAL` and Spring Boot + Spring Data JPA.
2. Distinguish `EntityManagerFactory`, `EntityManager`, Spring-managed proxies, and transaction-bound persistence contexts.
3. Implement one business use case in both styles while upholding identical data invariants.
4. Compare `persist`, `merge`, `remove`, and dirty checking against `JpaRepository.save`, `saveAndFlush`, and `delete`.
5. Distinguish `flush` and `commit` when managing transactions manually vs. via `@Transactional`.
6. Understand rollback rules, propagation, self-invocation, `readOnly`, OSIV, and lazy loading.
7. Compare standard JPA/provider exceptions against Spring's exception translation.
8. Test against the same database and schema, avoiding "differences" actually caused by DDL or test transaction setups.
9. Compare SQL, concurrency, locks, versioning, performance, connection pools, and caching.
10. Pick the right API without over-relying on framework quirks.

**Key idea:** *Spring does not alter JPA's core guarantees. Spring orchestrates and automates resource lifecycles, transactions, and repositories; any fair comparison must hold entity mappings, provider, database, and transaction boundaries constant.*

---

## 1. Diagram of Both Deployment Approaches

### 1.1. Plain JPA — Application-Managed `RESOURCE_LOCAL`

```text
Application service
      |
      | createEntityManager()
      v
EntityManagerFactory
      |
      v
EntityManager
      |
      | getTransaction().begin()
      | persist/find/flush
      | getTransaction().commit()
      | close()
      v
JPA provider (Hibernate, EclipseLink, ...)
      |
      v
JDBC/DataSource -> Database
```

The application explicitly controls when to create and close each `EntityManager`, start/roll back/commit transactions, and handle errors.

### 1.2. Spring Boot + Spring ORM + Spring Data JPA

```text
HTTP endpoint / background job
             |
             v
Spring service bean
      @Transactional
             |
             v
Spring AOP transaction interceptor
             |
             v
JpaTransactionManager
             |
     +-------+-------------+
     |                     |
     v                     v
@PersistenceContext    JpaRepository
EntityManager proxy    implementation
     |                     |
     +----------+----------+
                |
                v
    Transaction-bound EntityManager
                |
                v
       JPA provider -> JDBC -> DB
```

In typical setups, `JpaRepository` delegates to the JPA provider's `EntityManager` under the hood. Spring's transaction manager coordinates transactions and persistence contexts; application code **must never manually close** a Spring-managed `EntityManager`.

### 1.3. Using Spring Without Spring Data JPA

You can write:

```java
@Repository
public class InventoryDao {

    @PersistenceContext
    private EntityManager em;
}
```

and invoke JPA `find`, `persist`, `merge`, JPQL, and Criteria API directly. That is still **pure JPA**, with Spring managing resources and transactions.

Thus it makes sense to compare three tiers, not merely two:

| Approach | Primary Data API | Who Manages Transactions / Resources? |
| --- | --- | --- |
| Plain JPA `RESOURCE_LOCAL` | `EntityManager` | Application code |
| Spring ORM + JPA | `EntityManager` | Spring transaction manager |
| Spring Data JPA | Repository + JPA | Spring Data / Spring transaction manager |

### 1.4. "Plain JPA" Does Not Forbid Containers

In Jakarta EE, JPA often runs with a **container-managed `EntityManager`** and JTA transactions. This guide uses **Java SE + `RESOURCE_LOCAL`** as the baseline plain-JPA setup to contrast against Spring—without claiming every non-Spring application manages transactions manually like Java SE.

---

# Part I — One Data Model, Two Ways to Drive It

## 2. Use Case: Inventory Reservation

Suppose an API receives a command to reserve stock:

```text
requestId = "req-001"
sku       = "SKU-RED"
quantity  = 3
```

Initial state:

```text
inventory_items
sku       | available | version
----------+-----------+--------
SKU-RED   | 100       | 0
```

After a successful reservation:

```text
inventory_items
sku       | available | version
----------+-----------+--------
SKU-RED   | 97        | 1

stock_movements
request_id | sku       | quantity
-----------+-----------+---------
req-001    | SKU-RED   | 3
```

Requirements:

- Inventory must never drop below zero.
- Never insert a movement record if stock cannot be deducted.
- Never deduct stock twice when a request is retried with the same `requestId`.
- Never write duplicate `requestId` rows.
- Concurrent transactions must never silently overwrite available inventory.
- Operations succeed only once the database transaction commits.
- Clients must not pick arbitrary tenants/warehouses in multi-tenant apps (kept single-tenant here for clarity).

### 2.1. Why Choose This Use Case?

It forces us to exercise **entity lifecycles, transaction atomicity, idempotency, concurrency, and exception handling** instead of a trivial `findById` lookup.

---

## 3. Shared PostgreSQL Schema

```sql
CREATE TABLE inventory_items (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_inventory_nonnegative
        CHECK (available >= 0)
);

CREATE TABLE stock_movements (
    request_id VARCHAR(100) PRIMARY KEY,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT fk_movement_inventory
        FOREIGN KEY (sku)
        REFERENCES inventory_items(sku),
    CONSTRAINT ck_movement_positive
        CHECK (quantity > 0)
);
```

The examples assume controlled migrations created this schema.

**Note:** `version` needs a valid initial value when inserting fixtures; JPA providers manage initial versions automatically for `@Version` entities (exact values vary by provider/strategy). When seeding via raw SQL, populate `version` explicitly.

### 3.1. Never Let Each Framework Generate a Different Schema

If plain JPA runs Hibernate auto-create while Spring runs Flyway, apparent behavioral discrepancies in tests may stem purely from **DDL differences**, not from the persistence APIs.

### 3.2. `UNIQUE` Enforces Idempotency Across Replicas

`request_id` serves as the primary key so repeated requests cannot insert duplicate movement rows. That is a database invariant—not a feature unique to Spring or plain JPA.

---

## 4. Shared `InventoryItem` Entity

```java
package com.example.inventory.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @Column(length = 100)
    private String sku;

    @Column(nullable = false)
    private int available;

    @Version
    @Column(nullable = false)
    private long version;

    protected InventoryItem() {
    }

    public InventoryItem(String sku, int available) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU is required"
            );
        }
        if (available < 0) {
            throw new IllegalArgumentException(
                "Available amount cannot be negative"
            );
        }
        this.sku = sku;
        this.available = available;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (available < quantity) {
            throw new IllegalStateException(
                "Insufficient stock"
            );
        }
        available -= quantity;
    }

    public String getSku() {
        return sku;
    }

    public int getAvailable() {
        return available;
    }

    public long getVersion() {
        return version;
    }
}
```

Zero Spring dependencies: uses strictly `jakarta.persistence` annotations.

### 4.1. What Does `@Version` Mean?

When two transactions read the same version and attempt updates, the JPA provider provides optimistic locking via version checks—raising an optimistic conflict rather than letting one overwrite the other silently.

### 4.2. Dirty Checking Does Not Depend on Spring Data Repositories

When an entity is managed inside a persistence context and active transaction:

```java
InventoryItem item =
    em.find(InventoryItem.class, "SKU-RED");

item.reserve(3);
```

the JPA provider detects the change and issues `UPDATE` at flush. Calling `em.merge(item)` or `repository.save(item)` is unnecessary simply to enable dirty checking on an already **managed entity**.

### 4.3. A Java Object Is Not Necessarily Managed

An entity instantiated with `new`, detached, or left after its EM closed is not automatically dirty-checked in a fresh context. That JPA entity lifecycle rule applies equally across both setups.

---

## 5. Shared `StockMovement` Entity

```java
package com.example.inventory.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "stock_movements")
public class StockMovement {

    @Id
    @Column(name = "request_id", length = 100)
    private String requestId;

    @Column(nullable = false, length = 100)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected StockMovement() {
    }

    public StockMovement(
            String requestId,
            String sku,
            int quantity,
            Instant createdAt) {

        if (requestId == null || requestId.isBlank() ||
                sku == null || sku.isBlank() ||
                quantity <= 0 || createdAt == null) {
            throw new IllegalArgumentException(
                "Invalid movement"
            );
        }
        this.requestId = requestId;
        this.sku = sku;
        this.quantity = quantity;
        this.createdAt = createdAt;
    }

    public String getRequestId() {
        return requestId;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

`StockMovement` uses an **assigned ID** (`requestId`) rather than a generated ID. That highlights an important contrast between `persist` and Spring Data `save`, because newness detection alters whether Spring Data invokes `persist` or `merge`.

### 5.1. Never Rely on Java `equals/hashCode` Alone to Block Duplicates

Two JVM instances can receive the same `requestId` simultaneously. The database primary key is the final uniqueness barrier.

### 5.2. Foreign Keys Need Multi-Tenant Policies in Production

In multi-tenant systems, scope `sku` and `requestId` appropriately with composite keys/constraints and authorization checks rather than leaving global flat keys.

---

## 6. Framework-Agnostic Command and Result

```java
package com.example.inventory.application;

public record ReserveCommand(
    String requestId,
    String sku,
    int quantity
) {
}
```

```java
package com.example.inventory.application;

public record ReservationResult(
    String requestId,
    String sku,
    int quantity,
    boolean previouslyProcessed
) {
}
```

Domain validation:

```java
public static void validate(ReserveCommand command) {
    if (command == null ||
            command.requestId() == null ||
            command.requestId().isBlank() ||
            command.sku() == null ||
            command.sku().isBlank() ||
            command.quantity() <= 0) {
        throw new IllegalArgumentException(
            "Invalid reservation request"
        );
    }
}
```

Both implementations enforce this exact contract; omitting validation in one would be an **application code difference**, not a JPA-vs-Spring difference.

---

# Part II — Plain JPA `RESOURCE_LOCAL`

## 7. Bootstrapping `EntityManagerFactory`

In Java SE, bootstrap the factory explicitly:

```java
Map<String, Object> settings = new HashMap<>();

settings.put(
    "jakarta.persistence.jdbc.driver",
    "org.postgresql.Driver"
);
settings.put(
    "jakarta.persistence.jdbc.url",
    config.jdbcUrl()
);
settings.put(
    "jakarta.persistence.jdbc.user",
    config.username()
);
settings.put(
    "jakarta.persistence.jdbc.password",
    config.password()
);

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "inventory-pu",
        settings
    );
```

Imports:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.util.HashMap;
import java.util.Map;
```

`config` represents your configuration provider. Keep production credentials in secure runtime storage, never hard-coded in Java source.

### 7.1. `persistence.xml`

File `META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="inventory-pu"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>
            com.example.inventory.domain.InventoryItem
        </class>
        <class>
            com.example.inventory.domain.StockMovement
        </class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>
    </persistence-unit>
</persistence>
```

Ensure compatible JPA provider, JDBC driver, and Jakarta APIs on the runtime classpath.

### 7.2. Factory vs. Manager Lifecycles

- `EntityManagerFactory` is normally created once per persistence unit and shared safely across threads.
- `EntityManager` represents one persistence context and is **not thread-safe**.
- Call `emf.close()` at shutdown.
- Close every application-created `EntityManager` reliably.

### 7.3. `RESOURCE_LOCAL` Transactions

Use:

```java
EntityTransaction transaction =
    em.getTransaction();

transaction.begin();
// JPA operations
transaction.commit();
```

Never call `getTransaction()` on a JTA container-managed `EntityManager`; JTA and `RESOURCE_LOCAL` are separate transaction models.

---

## 8. Plain JPA: A Complete Unit of Work

```java
package com.example.inventory.application;

import com.example.inventory.domain.InventoryItem;
import com.example.inventory.domain.StockMovement;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import java.time.Clock;

public final class PureJpaReservationService {

    private final EntityManagerFactory emf;
    private final Clock clock;

    public PureJpaReservationService(
            EntityManagerFactory emf,
            Clock clock) {
        this.emf = emf;
        this.clock = clock;
    }

    public ReservationResult reserve(
            ReserveCommand command) {

        validate(command);

        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            StockMovement previous = em.find(
                StockMovement.class,
                command.requestId()
            );

            if (previous != null) {
                ensureSamePayload(previous, command);

                em.getTransaction().commit();

                return new ReservationResult(
                    previous.getRequestId(),
                    previous.getSku(),
                    previous.getQuantity(),
                    true
                );
            }

            InventoryItem item = em.find(
                InventoryItem.class,
                command.sku()
            );

            if (item == null) {
                throw new IllegalArgumentException(
                    "Unknown SKU"
                );
            }

            item.reserve(command.quantity());

            em.persist(new StockMovement(
                command.requestId(),
                command.sku(),
                command.quantity(),
                clock.instant()
            ));

            em.flush();
            em.getTransaction().commit();

            return new ReservationResult(
                command.requestId(),
                command.sku(),
                command.quantity(),
                false
            );

        } catch (RuntimeException failure) {
            try {
                if (em.getTransaction().isActive()) {
                    em.getTransaction().rollback();
                }
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }

            throw failure;

        } finally {
            em.close();
        }
    }

    private static void validate(ReserveCommand c) {
        if (c == null || c.requestId() == null ||
                c.requestId().isBlank() ||
                c.sku() == null || c.sku().isBlank() ||
                c.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid request"
            );
        }
    }

    private static void ensureSamePayload(
            StockMovement m, ReserveCommand c) {

        if (!m.getSku().equals(c.sku()) ||
                m.getQuantity() != c.quantity()) {
            throw new IllegalStateException(
                "Request ID used for different command"
            );
        }
    }
}
```

### 8.1. What Does JPA Guarantee?

- `find` locates entities by primary key.
- Managed entities track modifications.
- `persist` enters a new entity into the persistence lifecycle.
- `flush` syncs pending SQL within the transaction.
- `commit` finalizes the transaction on success.
- Optimistic locking via `@Version` follows JPA semantics.
- Exceptions may surface at `persist`, `flush`, or `commit`.

### 8.2. What Does Application Code Own?

- Creating the `EntityManager`.
- Starting the transaction.
- Defining unit-of-work boundaries.
- Rolling back and cleaning up on failure.
- Closing the EM.
- Coordinating retries outside failed transactions.
- Mapping responses and classifying domain errors.

### 8.3. Why Doesn't `flush` Replace `commit`?

```java
em.flush();
```

catches database constraint errors early before returning, yet nothing persists durably until `commit()` succeeds.

### 8.4. Concurrent Requests Sharing the Same `requestId`

Two threads calling `em.find(StockMovement.class, requestId)` concurrently can both observe "not found". The **primary key constraint** stops the duplicate insert. When a unique violation fires, roll back and close the EM, open a fresh transaction to reload the committed movement, and validate payload equivalence—never keep using the faulted context.

### 8.5. Unknown Commit Outcome

If the connection breaks during `commit()`, callers cannot tell whether the transaction committed or rolled back. Both plain JPA and Spring require idempotency keys and reconciliation; frameworks cannot guess business intent after network loss.

---

## 9. Plain JPA: Read Operations

```java
public int currentStock(String sku) {
    EntityManager em = emf.createEntityManager();

    try {
        InventoryItem item =
            em.find(InventoryItem.class, sku);

        if (item == null) {
            throw new IllegalArgumentException(
                "Unknown SKU"
            );
        }

        return item.getAvailable();

    } finally {
        em.close();
    }
}
```

For simple `RESOURCE_LOCAL` reads, providers may permit reads outside explicit transactions—but **never conclude lazy loading, lock modes, or multi-read consistency work identically outside transactions**.

### 9.1. When Explicit Snapshots or Locks Are Needed

Always wrap them in an explicit transaction. In particular, `LockModeType.PESSIMISTIC_WRITE` requires an active transaction and follows DB locking semantics.

### 9.2. Map DTOs Before Closing the Context

Returning entities and traversing lazy associations after `em.close()` throws `LazyInitializationException`. Project or map into DTOs cleanly inside the EM boundary.

---

# Part III — Spring ORM Using `EntityManager` Directly

## 10. Spring Boot Configuration

Spring Boot with `spring-boot-starter-data-jpa` auto-configures:

- `DataSource` and connection pool.
- Hibernate/JPA provider.
- `EntityManagerFactory`.
- `JpaTransactionManager` (or matching transaction manager).
- Repository infrastructure.

Example:

```yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 12
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
```

Illustrative config only: load secrets securely at runtime, run migrations separately, and size pools from measured load.

### 10.1. Auto-Configuration Is Not a JPA Standard API

`spring.datasource.*` and `spring.jpa.*` belong to Spring Boot; plain Jakarta Persistence knows nothing about them.

### 10.2. The Provider Is Still Hibernate

When both approaches run the same Hibernate version, SQL dialect, and entity mappings, entity state management and SQL generation come from the exact same provider. Major differences stem from transaction boundaries and configuration—not because "Spring writes different SQL".

---

## 11. Spring-Managed `EntityManager`

Example:

```java
@Repository
public class StockMovementDao {

    @PersistenceContext
    private EntityManager em;

    public StockMovement find(String requestId) {
        return em.find(
            StockMovement.class,
            requestId
        );
    }

    public void insert(StockMovement movement) {
        em.persist(movement);
    }
}
```

`@PersistenceContext` is standard Jakarta Persistence. In Spring, the injected reference is typically a **shared `EntityManager` proxy** routing calls to the real `EntityManager` bound to the active transaction.

### 11.1. Never Close an Injected `EntityManager`

Wrong:

```java
em.close();
```

inside a Spring-managed DAO.

Spring owns the lifecycle of the transaction-bound EM; calling `close()` manually or retaining underlying EM references breaks Spring's transaction coordination.

### 11.2. One Proxy Does Not Mean One App-Wide Persistence Context

A singleton DAO holds one EM proxy, yet every transaction binds to its own underlying persistence context. Never think requests on a singleton DAO share one global L1 cache.

### 11.3. Never Call `getTransaction()` in a Spring-Managed Context

Wrong:

```java
em.getTransaction().begin();
```

inside a `@Transactional` service.

Spring's transaction manager owns begin/commit/rollback and normally rejects manual `EntityTransaction` calls on shared EM proxies.

---

## 12. Spring Service Implementing the Identical Use Case

```java
package com.example.inventory.application;

import com.example.inventory.domain.InventoryItem;
import com.example.inventory.domain.StockMovement;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;

@Service
public class SpringJpaReservationService {

    @PersistenceContext
    private EntityManager em;

    private final Clock clock;

    public SpringJpaReservationService(Clock clock) {
        this.clock = clock;
    }

    @Transactional
    public ReservationResult reserve(
            ReserveCommand command) {

        validate(command);

        StockMovement previous = em.find(
            StockMovement.class,
            command.requestId()
        );

        if (previous != null) {
            ensureSamePayload(previous, command);

            return new ReservationResult(
                previous.getRequestId(),
                previous.getSku(),
                previous.getQuantity(),
                true
            );
        }

        InventoryItem item = em.find(
            InventoryItem.class,
            command.sku()
        );

        if (item == null) {
            throw new IllegalArgumentException(
                "Unknown SKU"
            );
        }

        item.reserve(command.quantity());

        em.persist(new StockMovement(
            command.requestId(),
            command.sku(),
            command.quantity(),
            clock.instant()
        ));

        return new ReservationResult(
            command.requestId(),
            command.sku(),
            command.quantity(),
            false
        );
    }

    private static void validate(ReserveCommand c) {
        if (c == null || c.requestId() == null ||
                c.requestId().isBlank() ||
                c.sku() == null || c.sku().isBlank() ||
                c.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid request"
            );
        }
    }

    private static void ensureSamePayload(
            StockMovement m, ReserveCommand c) {

        if (!m.getSku().equals(c.sku()) ||
                m.getQuantity() != c.quantity()) {
            throw new IllegalStateException(
                "Request ID used for different command"
            );
        }
    }
}
```

### 12.1. Core Differences from Plain JPA

No manual boilerplate for:

```java
emf.createEntityManager();
em.getTransaction().begin();
em.getTransaction().commit();
em.close();
```

Spring's transaction interceptor and manager orchestrate those steps at the `@Transactional` boundary.

### 12.2. Calling `em.flush()` Is Not Required Just to Persist

Hibernate dirty checking and pending `INSERT`s sync automatically before commit. Call `flush()` only when needing constraint errors early before subsequent steps—and remember **flush still does not commit**.

### 12.3. Returning from the Service Does Not Mean Commit Already Succeeded

With proxy-based `@Transactional`, commit executes **after the method body returns and before the caller receives the return value**. Commit-time exceptions throw outside the method body.

Never put a `try/catch` **inside** `reserve` expecting to catch commit errors cleanly.

### 12.4. Missing `@Transactional` Is a Major Pitfall

Omitting `@Transactional` may let reads run, yet breaks dirty checking and `persist` (`TransactionRequiredException` or uncoordinated commits). Keep transactions at the **service unit-of-work boundary**, not accidental tiny repository transactions.

---

## 13. Spring Data JPA with `JpaRepository`

Repositories:

```java
package com.example.inventory.repository;

import com.example.inventory.domain.InventoryItem;
import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryItemRepository
        extends JpaRepository<InventoryItem, String> {
}
```

```java
package com.example.inventory.repository;

import com.example.inventory.domain.StockMovement;
import org.springframework.data.jpa.repository.JpaRepository;

public interface StockMovementRepository
        extends JpaRepository<StockMovement, String> {
}
```

Service:

```java
@Service
public class SpringDataReservationService {

    private final InventoryItemRepository items;
    private final StockMovementRepository movements;
    private final Clock clock;

    public SpringDataReservationService(
            InventoryItemRepository items,
            StockMovementRepository movements,
            Clock clock) {
        this.items = items;
        this.movements = movements;
        this.clock = clock;
    }

    @Transactional
    public ReservationResult reserve(ReserveCommand command) {
        validate(command);

        var previous =
            movements.findById(command.requestId());

        if (previous.isPresent()) {
            StockMovement m = previous.get();
            ensureSamePayload(m, command);

            return new ReservationResult(
                m.getRequestId(), m.getSku(),
                m.getQuantity(), true
            );
        }

        InventoryItem item = items.findById(command.sku())
            .orElseThrow(() ->
                new IllegalArgumentException(
                    "Unknown SKU"
                )
            );

        item.reserve(command.quantity());

        movements.save(new StockMovement(
            command.requestId(),
            command.sku(),
            command.quantity(),
            clock.instant()
        ));

        return new ReservationResult(
            command.requestId(),
            command.sku(),
            command.quantity(),
            false
        );
    }
}
```

`validate` and `ensureSamePayload` match the helpers above; production code can extract them to shared domain/application utilities.

### 13.1. `save` Is Not a Standard `EntityManager` Method

Jakarta Persistence defines `persist`, `merge`, and `remove`—not `EntityManager.save`.

`JpaRepository.save` belongs to Spring Data JPA and picks `persist` or `merge` based on entity newness detection.

### 13.2. Watch Out for Assigned IDs

`StockMovement` assigns `requestId` upfront in its constructor. Spring Data's default null-ID check may classify a non-null ID as **not new** and call `merge` instead of `persist`—potentially triggering an extra `SELECT` and returning a distinct managed copy.

To control newness explicitly, implement `Persistable<ID>` carefully (handling lifecycle flags accurately—never hard-code `isNew = true` permanently) or call `em.persist` in a custom repository/DAO.

### 13.3. Business Outcomes Should Remain Identical

Even if `save` invokes `merge` instead of `persist`, database invariants must match: one movement per `requestId` and non-negative inventory. Profile SQL counts separately when tuning performance.

---

# Part IV — `persist`, `merge`, `save`, and Dirty Checking

## 14. Method Comparison

| Need | Plain JPA | Spring ORM + JPA | Spring Data JPA |
| --- | --- | --- | --- |
| Find by ID | `em.find(Entity.class,id)` | `em.find(...)` | `repository.findById(id)` |
| New entity | `em.persist(entity)` | `em.persist(entity)` | `repository.save(entity)` |
| Detached entity | `em.merge(entity)` | `merge(entity)` | `repository.save(entity)` |
| Delete managed entity | `em.remove(entity)` | `em.remove(entity)` | `repository.delete(entity)` |
| JPQL query | `em.createQuery(...)` | `em.createQuery(...)` | `@Query` or custom repository |
| Flush | `em.flush()` | `em.flush()` | `repository.flush()` |
| Save + flush | `persist/merge` then `flush` | same | `saveAndFlush(entity)` |
| Commit | `EntityTransaction.commit()` | transaction interceptor | transaction interceptor |
| Read-only query | JPA query / DTO | `@Transactional(readOnly=true)` + JPA | repository/service reads |

**This table compares usage intent—never claiming `save` universally equals `persist` or `merge` in every case.**

---

## 15. `persist` and `merge` Differ Fundamentally

### 15.1. `persist`

```java
em.persist(newEntity);
```

Transitions a new entity into managed state per JPA lifecycle rules.

### 15.2. `merge`

```java
InventoryItem managed =
    em.merge(detached);
```

Copies state from the passed detached argument into a managed instance and returns that managed reference. **The original detached argument remains detached.**

```java
InventoryItem managed = em.merge(detached);

assertNotSame(detached, managed);
```

Commonly true when merging detached inputs (never assert inequality for *every* input, since merging an already-managed instance returns itself).

### 15.3. Never Call `merge` Blindly on Managed Entities

```java
InventoryItem item = em.find(InventoryItem.class, sku);
item.reserve(2);
```

Inside an active transaction/context, dirty checking syncs changes cleanly—`em.merge(item)` is unnecessary.

### 15.4. Always Capture the Return Value of `JpaRepository.save`

```java
InventoryItem saved =
    repository.save(detached);
```

When `save` calls `merge`, `saved` is the managed copy inside the transaction while `detached` stays detached. Never keep editing `detached` assuming changes will persist.

### 15.5. `saveAll` Does Not Guarantee JDBC Batching

`saveAll` loops across repository persistence; real JDBC batching depends on Hibernate batch settings, SQL shapes, ID generation strategies, driver support, and transaction boundaries. Like plain JPA, `saveAll` never repairs poorly scoped service transactions.

---

## 16. How Does Spring Data Decide Whether an Entity Is "New"?

Spring Data JPA typically evaluates:

1. Version attribute nullability (if non-primitive `@Version` is present).
2. Identifier nullability per strategy.
3. `Persistable.isNew()` or a custom `EntityInformation` if configured.

Exact rules vary across Spring Data versions and mappings.

### 16.1. Manually Assigned IDs

```java
@Id
private String requestId;
```

`requestId` is non-null right out of the constructor, so Spring Data's default null-ID check treats it as **not new**.

### 16.2. Implementing `Persistable<String>` When Needed

Illustrative sketch:

```java
@Entity
class StockMovement implements Persistable<String> {

    @Id
    private String requestId;

    @Transient
    private boolean isNew = true;

    @Override
    public String getId() {
        return requestId;
    }

    @Override
    public boolean isNew() {
        return isNew;
    }

    @PostLoad
    @PostPersist
    private void markNotNew() {
        isNew = false;
    }
}
```

Integrate this carefully with entity constructors, `@Transient`, `@PostLoad`, `@PostPersist` (Jakarta Persistence), serialization/detachment edge cases, and lifecycle tests before using in production.

### 16.3. When Pure JPA Portability Is Cleaner

A custom repository/DAO calling `em.persist(newMovement)` directly is explicit whenever an operation always creates new rows guarded by idempotency keys.

### 16.4. Never Treat `save` as a Portable UPSERT

`JpaRepository.save` is not an atomic SQL `INSERT ... ON CONFLICT DO UPDATE`; under concurrency, `merge` runs a `SELECT` and can still hit unique constraint violations. Real UPSERTs require DBMS-specific SQL.

---

## 17. Dirty Checking: No Need to Call `save` on Managed Entities

In Spring:

```java
@Transactional
public void reserveOne(String sku) {
    InventoryItem item = items.findById(sku)
        .orElseThrow();

    item.reserve(1);

    // Managed inside the transaction.
    // items.save(item) is not required.
}
```

This relies on standard JPA provider dirty checking—not Spring Data magic.

### 17.1. Outside a Transaction Is Different

```java
InventoryItem detached =
    items.findById(sku).orElseThrow();

detached.reserve(1);
```

Without an outer service transaction, the repository method's short persistence context closes before `findById` returns—leaving `detached` untracked with zero dirty checking.

Never assume `JpaRepository.findById` keeps entities managed permanently.

### 17.2. OSIV Can Obscure This Boundary

When Open Session in View is enabled, a read context lingers across the HTTP request after the service exits. Lazy reads may appear to succeed while outside-transaction mutations still violate intended commit semantics.

---

# Part V — Transaction Boundaries and Propagation

## 18. Who Begins, Commits, and Rolls Back?

### 18.1. `RESOURCE_LOCAL`

```java
em.getTransaction().begin();

try {
    doWork(em);
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
```

### 18.2. Spring

```java
@Transactional
public void doWork() {
    // JPA operations.
}
```

Spring's transaction interceptor opens and closes boundaries cleanly when called through a properly configured proxy.

### 18.3. Side-by-Side Comparison

| Phase | `RESOURCE_LOCAL` JPA | Spring `@Transactional` |
| --- | --- | --- |
| Before unit of work | `createEntityManager()` | Inject EM proxy / repository |
| Begin transaction | `.begin()` | Interceptor starts or joins |
| Operations | `em.find/persist...` | `em.*` or repository calls |
| Flush | Manual / auto per JPA | JPA flush per transaction / provider |
| Commit | Explicit `.commit()` | Interceptor commits on normal exit |
| Runtime exception | Application rolls back | Default rolls back when escaping proxy |
| Checked exception | Application decides | Default commits unless `rollbackFor` |
| Close EM | Application closes | Framework handles cleanup |
| Retry | Manual fresh transaction & context | Outer coordinator / fresh transaction |

**Spring does not create stronger database transactions.** Given the same database and transaction layout, ACID guarantees come from the underlying DB and transaction infrastructure.

---

## 19. Spring Rollback Rules

Spring `@Transactional` defaults to rolling back on escaping unchecked `RuntimeException` and `Error`, while **committing on checked exceptions** by default.

Example:

```java
@Transactional
public void process() throws IOException {
    updateDatabase();
    throw new IOException("Downstream unavailable");
}
```

Under default rules, throwing checked `IOException` **commits** `updateDatabase()`! Configure explicitly when business rules require rollback:

```java
@Transactional(rollbackFor = IOException.class)
public void process() throws IOException {
    updateDatabase();
    throw new IOException("Downstream unavailable");
}
```

### 19.1. Plain JPA Leaves Rollback Explicit

In `RESOURCE_LOCAL`, your `try/catch` controls rollback directly—there is no Spring checked-vs-unchecked default.

### 19.2. Swallowing Exceptions Mid-Transaction

```java
@Transactional
public void process() {
    try {
        doWrite();
    } catch (RuntimeException ex) {
        log.warn("ignored", ex);
    }
}
```

If an inner JPA/transactional call marked the transaction rollback-only, returning normally still triggers rollback plus `UnexpectedRollbackException`.

Never treat catching an exception as healing a broken JPA transaction.

### 19.3. Domain Validation Exceptions

If `InsufficientStockException` extends `RuntimeException`, Spring rolls back by default; if checked, add `rollbackFor`. In plain JPA, align `catch` clauses identically.

---

## 20. `Propagation.REQUIRED` and `REQUIRES_NEW`

Service example:

```java
@Transactional
public void outer() {
    serviceB.updateItem();
}
```

With default `REQUIRED`, calling `serviceB.updateItem()` through a Spring proxy joins `outer()`'s transaction.

### 20.1. `REQUIRED`

```text
Outer TX begins
    |
    +--> Inner method joins same TX
    |
Outer commits or rolls back entire unit
```

### 20.2. `REQUIRES_NEW`

```text
Outer TX begins
    |
    +--> Suspend outer TX
          Begin new TX
          Commit/Rollback inner
    |
    +--> Resume outer TX
Outer finishes
```

An inner `REQUIRES_NEW` transaction can commit even if the outer transaction subsequently rolls back—changing workflow **atomicity**.

### 20.3. No `REQUIRES_NEW` in `EntityTransaction`

Plain JPA `RESOURCE_LOCAL` has no `Propagation.REQUIRES_NEW` annotation. Opening a second `EntityManager`/connection/transaction mimics suspending only superficially and lacks Spring's resource-binding infrastructure.

### 20.4. Watch Connection Pool Exhaustion

`REQUIRES_NEW` acquires a second physical connection while the outer transaction still holds its connection. Small pools can deadlock on pool acquisition under nested `REQUIRES_NEW`.

---

## 21. Spring Self-Invocation and Proxy Boundaries

Faulty code:

```java
@Service
class ExampleService {

    public void launch() {
        this.writeInNewTransaction();
    }

    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void writeInNewTransaction() {
        // ...
    }
}
```

In Spring proxy-based AOP, `this.writeInNewTransaction()` **bypasses the proxy completely**, ignoring `@Transactional`.

### 21.1. Fixes

- Extract the transactional method into a separate Spring bean.
- Invoke through an injected proxy where appropriate.
- Use `TransactionTemplate`.
- Switch deliberately to AspectJ weaving if project architecture uses it.

### 21.2. Never Judge Transactions by Annotations Alone

Verify real commit/rollback database outcomes in tests rather than merely checking `@Transactional` presence.

### 21.3. Keep `@Transactional` on Public Service Boundaries

Annotations on private methods do not activate Spring AOP proxies. Keep transaction entry points on public bean methods.

---

## 22. `@Transactional(readOnly = true)` Is a Hint and Coordination Flag

```java
@Transactional(readOnly = true)
public StockDto getStock(String sku) {
    InventoryItem item = em.find(
        InventoryItem.class, sku
    );
    return new StockDto(
        item.getSku(), item.getAvailable()
    );
}
```

### 22.1. Not a Guarantee That DB Blocks All `UPDATE`s

`readOnly=true` adjusts Spring transaction definitions, provider flush hints, and JDBC connection flags depending on driver/DBMS—**never rely on it as security authorization or portable write prevention**. Use read-only DB roles/grants where strict enforcement is required.

### 22.2. Dirty-Checking Optimizations Are Provider-Specific

Hibernate can switch flush modes or skip dirty-checking snapshots in read-only transactions depending on version/config—not a universal JPA guarantee.

### 22.3. Read Consistency Still Needs Proper Isolation

Even read-only DTO endpoints run inside transactions to coordinate fetch consistency; remember `readOnly=true` alone does not enforce snapshot isolation.

---

# Part VI — Persistence Context and Lazy Loading

## 23. Identity Map Is Identical in Both Styles

Within one `EntityManager`:

```java
InventoryItem a =
    em.find(InventoryItem.class, "SKU-RED");

InventoryItem b =
    em.find(InventoryItem.class, "SKU-RED");

assertSame(a, b);
```

JPA ensures one Java instance per entity identity inside a persistence context.

### 23.1. Plain JPA

Application code explicitly scopes the `EntityManager`.

### 23.2. Spring

Spring's transaction manager and proxies scope the underlying `EntityManager` per transaction/request.

### 23.3. Different Transactions Mean Different Java Instances

Never assert `==` identity across two separate transactions—even for the same DB row.

---

## 24. `flush`, `clear`, `detach`, `refresh`

| JPA API | Meaning | Does Spring Alter Semantics? |
| --- | --- | --- |
| `em.flush()` | Sync pending changes to DB | No |
| `em.clear()` | Detach all managed entities | No |
| `em.detach(entity)` | Detach a single entity | No |
| `em.refresh(entity)` | Reload state from DB in context | No |
| `em.contains(entity)` | Check managed membership | No |
| `em.close()` | Close application-managed EM | Spring owns injected EM lifecycle |
| `em.merge(detached)` | Copy detached state to managed copy | No |

The real difference lies in **who owns `close()`** and how transaction boundaries frame these calls.

### 24.1. Pitfall of `clear()` Inside Services

Calling `clear()` detaches every managed entity in the current transaction—potentially surprising another DAO/repository sharing that Spring transaction mid-flight.

### 24.2. `flush` Does Not Free L1 Memory

Batch imports require periodic `flush()` + `clear()` to bound L1 heap growth—true in both plain JPA and Spring Data (`saveAll` does not stream memory automatically).

---

## 25. Lazy Loading After the Transaction Ends

Suppose we add:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Warehouse warehouse;
```

If a controller returns the entity and the JSON serializer reads:

```java
item.getWarehouse().getName()
```

outside an active persistence context, Hibernate throws `LazyInitializationException`.

### 25.1. Plain JPA

Once closed, the EM cannot lazy-load; fetch needed relations upfront via join fetch, entity graphs, or DTO projections.

### 25.2. Spring with OSIV

Open Session in View keeps a persistence context alive across web rendering, making serializer lazy loads **accidentally work** at significant cost:

- Queries firing outside service transactions.
- N+1 selects triggered during JSON serialization.
- Prolonged connection/session hold times.
- Hidden data access in the presentation layer.
- Harder snapshot consistency reasoning.

### 25.3. Clean Solution: Return DTOs from the Service Transaction

```java
@Transactional(readOnly = true)
public StockDto getStock(String sku) {
    InventoryItem item = em.find(
        InventoryItem.class, sku
    );

    if (item == null) {
        throw new IllegalArgumentException(
            "Unknown SKU"
        );
    }

    return new StockDto(
        item.getSku(),
        item.getAvailable()
    );
}
```

```java
public record StockDto(
    String sku,
    int available
) {
}
```

Never return entities from APIs and lean on OSIV to mask missing fetch plans.

---

# Part VII — Query APIs, Repositories, and Exception Translation

## 26. JPQL and Criteria Are Still Standard JPA

### 26.1. Plain JPA

```java
Long lowStockCount = em.createQuery(
    """
    SELECT COUNT(i)
    FROM InventoryItem i
    WHERE i.available < :threshold
    """,
    Long.class
)
.setParameter("threshold", 10)
.getSingleResult();
```

### 26.2. Spring ORM

```java
@PersistenceContext
private EntityManager em;
```

Runs the exact same JPQL query—Spring introduces no alternate JPQL syntax.

### 26.3. Spring Data Repository Method

```java
public interface InventoryItemRepository
        extends JpaRepository<InventoryItem, String> {

    List<InventoryItem> findByAvailableLessThan(
        int threshold
    );
}
```

Spring Data derives the query from method naming conventions.

### 26.4. `@Query`

```java
@Query(
    """
    SELECT i
    FROM InventoryItem i
    WHERE i.available < :threshold
    ORDER BY i.sku
    """
)
List<InventoryItem> lowStock(
    @Param("threshold") int threshold
);
```

Import `org.springframework.data.jpa.repository.Query` and `org.springframework.data.repository.query.Param`.

**Untrusted values must always be bound via parameters**, across plain JPA, Spring ORM, and Spring Data alike—never concatenate raw user strings into JPQL or native SQL.

---

## 27. Comparing `find` and `findById`

JPA:

```java
InventoryItem item =
    em.find(InventoryItem.class, sku);
```

Returns `null` if absent.

Spring Data:

```java
Optional<InventoryItem> item =
    inventoryRepository.findById(sku);
```

Returns `Optional`.

### 27.1. `Optional` Is an API Convenience Only

Entity identity, managed state, and transaction semantics remain identical.

### 27.2. `getReference` / `getReferenceById`

Both return lazy proxy references that may defer loading—never treat them as proving a row exists without touching data or verifying.

### 27.3. `findAll()` Is Dangerous on Large Tables

`findAll()` loads entire tables into memory. Use `Pageable`, DTO projections, keyset pagination, or chunked streams on large tables.

---

## 28. JPA Exceptions vs. Spring Translation

JPA and providers emit:

```java
jakarta.persistence.PersistenceException
jakarta.persistence.EntityNotFoundException
jakarta.persistence.OptimisticLockException
jakarta.persistence.TransactionRequiredException
```

Hibernate adds SQL grammar/constraint wrappers; JDBC throws `SQLException`.

Spring translates into its `DataAccessException` hierarchy:

```java
org.springframework.dao.DataAccessException
org.springframework.dao.DataIntegrityViolationException
org.springframework.dao.OptimisticLockingFailureException
org.springframework.dao.DataAccessResourceFailureException
```

### 28.1. Spring `@Repository` and Translation

Spring enables persistence exception translation for properly configured `@Repository` beans and Spring Data repositories.

**Never assume arbitrary exceptions in any `@Service` automatically convert to `DataAccessException`**—translation depends on interception paths and AOP proxies.

### 28.2. Classify by Root Cause and Transaction Phase

A `DataIntegrityViolationException` may come from a `UNIQUE`, `FK`, `CHECK`, or `NOT NULL` violation; a `PersistenceException` may wrap a JDBC network drop. Inspect root causes and SQLStates when deciding retries or API responses.

### 28.3. Where Commit Errors Surface

Plain JPA:

```java
em.getTransaction().commit();
```

sits right inside your code so `try/catch` intercepts it directly.

Spring:

```java
@Transactional
public void method() {
    // Method body ends
}
```

commits inside the outer interceptor after `method()` exits, throwing commit exceptions directly to callers. Place retry and error-mapping handlers outside `@Transactional` boundaries.

---

# Part VIII — Single Transaction vs. Multiple Transactions?

## 29. Tiny Repository Transactions Cannot Replace Service Transactions

Suppose:

```java
items.save(item);
movements.save(movement);
```

Without an outer service transaction, each call can run in its own transaction:
1. `items.save(item)` commits.
2. `movements.save(movement)` fails.
3. Stock deducted while zero movement exists—breaking atomicity.

### 29.1. Wrap the Complete Business Operation

```java
@Transactional
public void reserve(...) {
    items.save(item);
    movements.save(movement);
}
```

Both writes share one atomic service transaction.

### 29.2. Don't Assume Every Repository Method Shares Identical Defaults

`SimpleJpaRepository` configures CRUD defaults, while custom query methods require thoughtful transaction boundaries. Always place `@Transactional` on the orchestrating service.

### 29.3. `saveAndFlush` Does Not Commit the Outer Transaction

```java
movements.saveAndFlush(movement);
```

surfaces `UNIQUE` constraint errors early while still rolling back cleanly if the outer transaction aborts.

---

## 30. Isolation, Optimistic Locking, and Concurrency Share the Same Foundation

With `@Version`, both approaches catch lost updates identically:

```text
TX A reads SKU-RED version=3, available=100
TX B reads SKU-RED version=3, available=100

TX A deducts 2 -> commits version=4
TX B deducts 5 -> attempts commit with stale version 3
```

One transaction hits an optimistic locking conflict.

### 30.1. Plain JPA

Fails at `flush` or `commit`; code rolls back, closes the EM, and coordinates retries.

### 30.2. Spring

Translates into `OptimisticLockingFailureException` (or subclass/cause chain) while the transaction manager rolls back cleanly.

### 30.3. Retries Must Re-Run the Entire Unit of Work

Never reuse a faulted `EntityManager` or stale entity. Open a fresh transaction/context, reload current version, and recheck business invariants.

### 30.4. `@Transactional(isolation=...)` Is a Spring Abstraction

Spring applies configured isolation when opening a **new** transaction if supported by the transaction manager and DBMS. Plain JPA `EntityTransaction` lacks annotation isolation settings; configure isolation via DataSource, JDBC, or DBMS settings.

### 30.5. The Database Determines Isolation Behavior

Dirty reads, nonrepeatable reads, phantoms, deadlocks, and serialization errors depend on database configuration—not "Spring automatically gives stronger isolation".

---

# Part IX — Conducting a Fair Comparison Test

## 31. Experimental Control Rules

To compare both implementations fairly, keep constant:

- **Identical entity classes.**
- **Identical JPA provider and version.**
- **Identical PostgreSQL version and JDBC driver.**
- **Identical schemas and migrations.**
- **Identical test fixtures.**
- **Identical target transaction isolation and propagation.**
- **Identical domain logic and invariants.**
- **Identical `Clock` / UUID generation.**
- **Identical JDBC batching, fetch, and cache settings** when benchmarking.
- **Identical fresh-context read-back verification.**
- **Identical retry and idempotency logic** under failure tests.

Differences caused by OSIV vs. no OSIV, Flyway vs. auto-DDL, or per-method vs. service transactions reveal configuration drift—not intrinsic differences between JPA and Spring.

---

## 32. Plain JPA: Integration Test with Real `RESOURCE_LOCAL` Commits

JUnit 5 test:

```java
@Test
void pureJpaReservationCommitsAtomically() {
    String sku = "SKU-" + UUID.randomUUID();

    inTransaction(em -> {
        em.persist(new InventoryItem(sku, 10));
        return null;
    });

    ReserveCommand command =
        new ReserveCommand(
            "REQ-" + UUID.randomUUID(),
            sku,
            3
        );

    PureJpaReservationService service =
        new PureJpaReservationService(
            emf,
            Clock.systemUTC()
        );

    ReservationResult result =
        service.reserve(command);

    assertFalse(result.previouslyProcessed());

    try (EntityManagerScope verify =
            new EntityManagerScope(emf)) {

        InventoryItem stock = verify.em().find(
            InventoryItem.class, sku
        );

        StockMovement movement = verify.em().find(
            StockMovement.class,
            command.requestId()
        );

        assertEquals(7, stock.getAvailable());
        assertNotNull(movement);
        assertEquals(3, movement.getQuantity());
    }
}
```

Define `EntityManagerScope`:

```java
public final class EntityManagerScope
        implements AutoCloseable {

    private final EntityManager em;

    public EntityManagerScope(
            EntityManagerFactory emf) {
        this.em = emf.createEntityManager();
    }

    public EntityManager em() {
        return em;
    }

    @Override
    public void close() {
        em.close();
    }
}
```

`inTransaction` wraps `createEntityManager`, `begin`, `commit`, rollback, and `close` cleanly.

### 32.1. True Integration Test

Requires a real `EntityManagerFactory` and real database rather than mocks.

### 32.2. Always Verify via a Fresh `EntityManager`

Never assert on instances left in the writing context; prove durability by reading from a brand-new `EntityManager`.

---

## 33. Spring Data `@DataJpaTest`: The Default Rollback Trap

```java
@DataJpaTest
class InventoryRepositoryTest {

    @Autowired
    InventoryItemRepository items;

    @Test
    void createsItem() {
        items.save(
            new InventoryItem("SKU-TEST", 10)
        );

        assertTrue(
            items.findById("SKU-TEST").isPresent()
        );
    }
}
```

Spring Boot's `@DataJpaTest` **runs each test inside a transaction that rolls back at test exit**.

### 33.1. What This Proves

Repositories can save and read back **within the test's ambient transaction**.

### 33.2. What This Does Not Prove

Does not prove data ever committed visibly to other transactions, nor does it prove service-layer `@Transactional` boundaries behave properly in production.

### 33.3. `flush` and `clear` Inside Rollback Tests

```java
testEntityManager.flush();
testEntityManager.clear();
```

forces SQL emission and fresh L1 reading inside the test transaction without committing anything.

### 33.4. Deferred / Commit-Time Constraints

Constraints evaluated at commit will never fail inside `flush()` alone; verify them across real transaction commit boundaries.

---

## 34. Spring Service: Testing Real Commits

Spring Boot integration test structure:

```java
@SpringBootTest
class SpringReservationIT {

    @Autowired
    SpringJpaReservationService service;

    @Autowired
    InventoryItemRepository items;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Autowired
    EntityManagerFactory emf;

    private TransactionTemplate tx;

    @BeforeEach
    void setUp() {
        tx = new TransactionTemplate(transactionManager);
    }

    @Test
    void commitsReservation() {
        String sku =
            "SKU-" + UUID.randomUUID();

        tx.executeWithoutResult(status ->
            items.save(new InventoryItem(sku, 10))
        );

        ReserveCommand command =
            new ReserveCommand(
                "REQ-" + UUID.randomUUID(),
                sku,
                3
            );

        service.reserve(command);

        EntityManager verify =
            emf.createEntityManager();

        try {
            InventoryItem persisted =
                verify.find(InventoryItem.class, sku);

            StockMovement movement =
                verify.find(
                    StockMovement.class,
                    command.requestId()
                );

            assertEquals(
                7, persisted.getAvailable()
            );
            assertNotNull(movement);

        } finally {
            verify.close();
        }
    }
}
```

### 34.1. Never Put `@Transactional` on This Test Class/Method

An ambient rollback-only test transaction swallows service commits and hides uncommitted state until assertions pass falsely. Keep test boundaries independent.

### 34.2. Use Testcontainers / Real Databases

Verify against real PostgreSQL migrations and schemas rather than trusting H2 defaults.

### 34.3. Identical Business Outcomes

Under shared fixtures, clocks, and databases, plain JPA and Spring implementations produce equivalent business outcomes.

---

## 35. Testing Rollback When `StockMovement` Insert Fails

Test design:

1. Seed `InventoryItem` with `available=10` and commit.
2. Seed `StockMovement` with `requestId=REQ-1` and commit.
3. Submit a conflicting command with **the same** `REQ-1` and altered payload (or force a concurrent duplicate insert).
4. Expect rejection, leaving `available=10` untouched after rollback.
5. Verify via fresh context read-back.

### 35.1. Distinguish Validation Rejections from DB Unique Constraints

Pre-checking `find` throws `IllegalStateException`; to test the DB `UNIQUE` constraint directly, coordinate concurrent threads or direct duplicate inserts.

### 35.2. Exception Timing Differs Cleanly

Plain JPA may fail at `em.flush()` or `commit()`; Spring may throw from `save`, explicit flush, or the commit interceptor. Assert atomicity and error semantics rather than exact stack frame lines for portability.

### 35.3. Database Outcome Must Stay Atomic

Neither implementation may ever leave a partial state where inventory dropped without a movement row or vice versa.

---

## 36. Testing Managed Identity and Dirty Checking

Inside one transaction in either approach:

```java
InventoryItem first =
    em.find(InventoryItem.class, sku);

InventoryItem second =
    em.find(InventoryItem.class, sku);

assertSame(first, second);

first.reserve(1);
```

Commit, open a fresh EM, and verify stock dropped by 1.

### 36.1. Requires Sharing One Underlying Context

In Spring, run both repository calls inside one `@Transactional` service so both hit the same transaction-bound persistence context; non-transactional repository calls get separate short-lived contexts where `assertSame` will fail.

### 36.2. Never Treat Exact SQL Counts as a Portable Contract

L1/L2 caching and fetch strategies vary across providers; identity semantics do not prescribe exact SQL query counts.

---

## 37. Testing `persist` vs. `save` on Assigned IDs

Experiment:

**Plain JPA:**

```java
em.persist(
    new StockMovement(
        "REQ-" + UUID.randomUUID(),
        sku, 1, clock.instant()
    )
);
```

**Spring Data JPA:**

```java
movements.save(
    new StockMovement(
        "REQ-" + UUID.randomUUID(),
        sku, 1, clock.instant()
    )
);
```

### 37.1. Identical Committed Rows

When schemas and data match, both persist identical `StockMovement` rows.

### 37.2. Executed SQL May Differ

Because `requestId` is assigned upfront, `save` may choose `merge` and emit a pre-`SELECT` before `INSERT`. Measure via SQL/JDBC logs against your specific Spring Data and Hibernate versions rather than assuming universal behavior.

### 37.3. Verify Returned Instance Identity After `merge`

When `save` uses `merge`, the returned entity may be a different instance than the passed argument—never keep editing the old detached object.

---

## 38. Testing Optimistic Locking Across Two Transactions

Use two independent EntityManagers (plain JPA) or two separate Spring threads/transactions:

```text
TX A reads SKU-RED version 0
TX B reads SKU-RED version 0
TX A reserves 1, commits
TX B reserves 2, attempts commit
```

Expected: `@Version` catches the conflict rather than committing both stale edits.

### 38.1. Plain JPA

Open two EMs with separate `EntityTransaction`s; roll back and close on failure.

### 38.2. Spring

Invoke `@Transactional` services across two threads or isolated `TransactionTemplate` blocks—never share one outer test transaction.

### 38.3. Avoid Scheduler Guesswork

Use `CountDownLatch` barriers with timeouts to ensure both read version 0 before A commits.

### 38.4. Assert Committed DB State

Read back via a fresh context to verify only valid committed updates or proper domain retries took effect.

---

# Part X — Standardized Comparison Testing

## 39. Scenarios to Compare

| Behavior | Plain JPA | Spring ORM / JPA | Business Expectation |
| --- | --- | --- | --- |
| Persist new entity | `em.persist` | `em.persist` or `save` | Row exists post-commit |
| Managed update | Dirty checking | Dirty checking | Accurate `UPDATE` |
| Detached update | `em.merge` | `merge` / `repository.save` | Managed copy reflects edits |
| Rollback on failure | Manual rollback | Interceptor per rollback rules | Zero partial DB writes |
| Checked exception | Code decides | `rollbackFor` if required | Matches contract |
| Duplicate key | DB constraint | DB constraint + translation | Blocks duplicates |
| Optimistic conflict | JPA exception | Translated Spring exception | Zero lost updates |
| Lazy outside scope | Context closed | OSIV may mask | API maps DTOs upfront |
| Flush | `em.flush` | `em.flush` / `repo.flush` | Not committed yet |
| Commit | Explicit | Proxy exit | Visible post-commit |
| Retry | App coordinator | `RetryTemplate` / outer coordinator | Fresh TX, idempotent |
| Repository helpers | Custom DAO code | `JpaRepository` | Identical JPA invariants |
| SQL batching | Provider config | Provider config | Measure empirically |
| Exception handling | JPA/provider/JDBC | `DataAccessException` translation | Classified accurately |
| Test fixtures | Explicit TX | Spring test TX | Fresh commit read-back |

---

## 40. Never Benchmark Frameworks from One Arbitrary Request

People frequently ask:

> "How much slower is Spring Data JPA than plain JPA?"

There is no single multiplier. Differences come from:

- Repository proxy dispatch.
- `EntityManagerFactory` bootstrap.
- Connection pool acquisition.
- Dynamic query generation.
- Hibernate flush and dirty checking.
- SQL execution plans, indexes, and DB I/O.
- Fetch plans and N+1 queries.
- Network round trips.
- Transaction scope boundaries.
- Session-per-request / OSIV overhead.
- Batch sizes and ID generation.
- Logging and instrumentation.
- HikariCP tuning.

### 40.1. Measure at the Right Granularity

Track end-to-end p50/p95 latency, DB round trips, SQL executions, rows scanned/written, heap allocations, pool occupancy, and transaction durations.

### 40.2. Match Warm-Up and Schemas

Comparing mismatched DDL, indexes, drivers, or pool sizes proves nothing about framework overhead.

### 40.3. `saveAll` Does Not Guarantee Batching

`saveAll` is merely a collection convenience; JDBC batching comes from Hibernate and driver settings.

### 40.4. One Java Call Does Not Equal One SQL Query

`save` can emit `SELECT` + `INSERT`/`UPDATE`, `find` can hit L1 cache cleanly, and `persist` can defer `INSERT` until flush. Always count actual SQL rather than Java calls.

---

# Part XI — Choosing When to Use Each Style

## 41. When Plain JPA `RESOURCE_LOCAL` Fits

Good fit for:

- Standalone Java SE tools, CLIs, or small batch jobs without Spring.
- Direct fine-grained control over `EntityManager` lifecycles.
- Dedicated data migration or import utilities.
- Minimal framework-free provider reproduction tests.
- Systems with existing custom transaction orchestration.

Trade-offs:

- Boilerplate begin/commit/rollback/close blocks.
- Easy to leak EMs or forget rollbacks.
- Harder to compose transactions cleanly across services.
- Manual DataSource/pool/metrics setup.
- Risk of fragmenting transactions across tiny methods.

### 41.1. Plain JPA Is Not Less Safe or Slower

Given identical provider, schema, DB, and transactions, data integrity and SQL match Spring.

---

## 42. When Spring ORM + `EntityManager` Fits

Good fit for:

- Spring DI and declarative `@Transactional` services.
- Dynamic JPQL and Criteria queries.
- Custom aggregate persistence workflows.
- Explicit `persist`, `merge`, and `remove` semantics.
- Avoiding manual `EntityManager` cleanup boilerplate.

Trade-offs:

- Must understand AOP proxy boundaries.
- Watch out for self-invocation.
- Avoid abusing OSIV.
- `@Transactional` never replaces isolation or idempotency design.
- Exception translation relies on proper bean/proxy wiring.

---

## 43. When Spring Data JPA Fits

Good fit for:

- Standard CRUD and common repository queries.
- Clean type-safe repository interfaces.
- Built-in pagination, sorting, and DTO projections.
- Seamless Spring Boot + transaction integration.
- Cutting boilerplate data-access code.

Trade-offs:

- Must understand how `save` picks `persist` vs. `merge`.
- Assigned IDs require intentional newness strategies.
- Derived query names can generate suboptimal SQL.
- Repository methods never replace service transaction boundaries.
- Careless `findAll` / unpaged queries overload DB and heap.
- Does not magically prevent N+1, stale caches, races, or missing idempotency.

**Adopt tools to eliminate boilerplate—never to avoid learning JPA fundamentals.**

---

# Part XII — Common Misconceptions

## 44. "Spring Data JPA Isn't Real JPA"

False. Spring Data JPA runs directly atop your JPA provider, `EntityManager`, entity mappings, and transaction manager.

## 45. "`save()` Always Issues an INSERT"

False. `save()` picks `persist` or `merge` based on entity newness—assigned IDs often trigger `merge`.

## 46. "`save()` Always Issues an UPDATE When ID Is Non-Null"

Not always. `merge` inserts a new row if no matching row exists in the database—never treat it as an atomic portable UPSERT.

## 47. "Managed Entities Require Calling `save()` After Every Setter"

Unnecessary inside an active JPA transaction—dirty checking synchronizes edits automatically on flush/commit.

## 48. "Spring Auto-Commits Inside `saveAndFlush()`"

False. Flushing is not committing; outer transactions can still roll back.

## 49. "Adding `@Transactional` Gives Nested Methods Independent Transactions"

False. Default `REQUIRED` joins existing outer transactions; `REQUIRES_NEW` needs proper proxy invocation.

## 50. "`this.transactionalMethod()` Goes Through the Proxy"

In proxy-based Spring, self-invocation bypasses transaction interceptors.

## 51. "Spring Rolls Back on All Checked Exceptions"

False under defaults; configure `rollbackFor` when domain rules require rollback on checked exceptions.

## 52. "`readOnly=true` Is a Database Security Lock"

False. It is a transaction optimization hint; enforce real write restrictions via DB roles/grants.

## 53. "Spring's `@PersistenceContext` Injects One Global Singleton `EntityManager`"

False. It injects a thread-safe proxy routing each call to the active transaction's bound `EntityManager`.

## 54. "Code Should Call `em.close()` on Injected Spring EMs"

False. Spring owns that lifecycle—calling `close()` corrupts transaction management.

## 55. "OSIV Cures All Lazy-Loading Bugs"

False. It masks missing fetch plans behind presentation-layer N+1 selects and consistency quirks.

## 56. "A Green `@DataJpaTest` Proves Production Commits Work"

False. `@DataJpaTest` rolls back by default, leaving commit boundaries untested.

## 57. "Different SQL Between Plain JPA and Spring Means Spring Rewrites JPQL"

Not usually. Differences come from `save` calling `merge`, provider configs, flush modes, schemas, fetch plans, caching, or session scope.

## 58. "Spring Automatically Fixes Optimistic Locking Conflicts"

False. Providers detect conflicts and abort; application code must design retries or conflict UX.

## 59. "An Exception from `commit()` Proves Rollback Happened"

Not on connection drops mid-commit; design idempotency keys and reconciliation.

## 60. "Switching Frameworks Eliminates N+1"

False. Solving N+1 requires fetch plans, projections, batching, and SQL profiling.

---

# Part XIII — Comprehensive Practice Exercises

## 61. Exercises with Solutions

### Exercise 1. Should Entities Extend `JpaRepository`?

**Solution:** No. Entities are `@Entity` classes; define separate repository interfaces extending `JpaRepository<InventoryItem, String>`.

### Exercise 2. In Plain JPA, Who Closes `EntityManager`?

**Solution:** The application code that created it, unconditionally inside `finally` even on failure.

### Exercise 3. With Spring `@PersistenceContext`, Should You Call `em.close()`?

**Solution:** No; Spring's container infrastructure manages its lifecycle.

### Exercise 4. Two `find()` Calls for the Same ID Inside One Persistence Context?

**Solution:** The L1 identity map returns the exact same managed Java instance (never infer exact SQL counts from this alone).

### Exercise 5. Two `find()` Calls Across Two Independent Transactions?

**Solution:** Typically two separate Java object instances backed by the same DB row.

### Exercise 6. Mutating a Managed Entity Without Calling `save()`?

**Solution:** JPA dirty checking synchronizes changes automatically at flush/commit.

### Exercise 7. Mutating a Detached Entity Without Calling `merge()`?

**Solution:** Changes are untracked in any new context; reload a managed copy or merge properly.

### Exercise 8. Which Object Does `em.merge(detached)` Return?

**Solution:** It returns the managed instance; the passed-in `detached` input stays detached.

### Exercise 9. Can `JpaRepository.save(new StockMovement(requestId))` Trigger an Extra `SELECT`?

**Solution:** Yes—because the pre-assigned ID looks non-new under default rules, causing `save` to call `merge`. Profile SQL against your version.

### Exercise 10. Does `saveAll` Guarantee JDBC Batching?

**Solution:** No; batching depends on Hibernate settings, ID strategies, drivers, and transaction scope.

### Exercise 11. In Plain JPA, Calling `flush()` Followed by `rollback()`?

**Solution:** Flushed SQL is never durable—rollback undoes all changes within the transaction.

### Exercise 12. Calling Spring `saveAndFlush()` Inside an Outer Transaction?

**Solution:** Remains inside the outer transaction and rolls back if the outer transaction aborts.

### Exercise 13. Throwing Checked `IOException` Inside `@Transactional`?

**Solution:** Default Spring rules commit on checked exceptions; add `rollbackFor = IOException.class` if rollback is required.

### Exercise 14. Throwing an Unchecked Exception from a Service?

**Solution:** Spring rolls back automatically when exiting the proxy; plain JPA requires explicit catch/rollback code.

### Exercise 15. Catching an Exception Inside `@Transactional` and Returning Normally?

**Solution:** If the transaction was marked rollback-only, returning triggers `UnexpectedRollbackException`. Never keep reusing a faulted context.

### Exercise 16. Does `REQUIRES_NEW` Always Run Inside the Outer Transaction?

**Solution:** No; when properly invoked through a proxy, it suspends the outer transaction and commits/rolls back independently.

### Exercise 17. Calling `this.requiresNewMethod()` Inside the Same Bean?

**Solution:** Bypasses the Spring proxy, ignoring `@Transactional`.

### Exercise 18. Does `@Transactional(readOnly=true)` Portably Block SQL `UPDATE`s?

**Solution:** Not as a security boundary; enforce strict read-only guarantees using database roles and permissions.

### Exercise 19. Controller Lazy-Loading After Service Transaction Exit?

**Solution:** Throws `LazyInitializationException` once closed (unless OSIV masks it); map DTOs inside the service transaction.

### Exercise 20. Saving to Two Repositories Without an Outer Service Transaction?

**Solution:** Risks splitting across two separate transactions and losing atomicity; always wrap business units of work in a service `@Transactional`.

### Exercise 21. Optimistic Conflicts Across Two Concurrent Updates?

**Solution:** JPA `@Version` semantics behave identically; only exception wrappers and boundary timing differ.

### Exercise 22. Querying Newly Saved Data After `persistAndFlush` in `@DataJpaTest`?

**Solution:** Only sees uncommitted changes inside the test's rollback transaction—does not prove real commits.

### Exercise 23. Comparing Spring on PostgreSQL vs. Plain JPA on H2?

**Solution:** Unfair comparison; lock down identical DB engines, drivers, migrations, and providers.

### Exercise 24. H2 Allowing Nulls in `UNIQUE` Differently from PostgreSQL?

**Solution:** Database engine semantic difference—not Spring vs. JPA.

### Exercise 25. Plain JPA Logs SQL While Spring Suppresses Logs?

**Solution:** Instrumentation skew; align logging configs before comparing.

### Exercise 26. Calling `findAll()` on a Million-Row Table?

**Solution:** Use pagination, projections, or bounded streaming—frameworks never make unbounded `findAll()` memory-safe.

### Exercise 27. Does `@Repository` Translate Every Exception Everywhere?

**Solution:** Only along properly proxied repository paths; never assume universal translation everywhere.

### Exercise 28. API Returns HTTP 500 After Connection Loss at `COMMIT`?

**Solution:** Commit outcome is unknown; reconcile via durable `requestId` / idempotency keys.

### Exercise 29. Two Concurrent Threads Send Identical `requestId`?

**Solution:** Pre-read checks cannot race-guard alone; DB primary keys enforce uniqueness while apps handle the conflict cleanly.

### Exercise 30. In-Memory `Set` Losing Idempotency Keys After Restart?

**Solution:** Persist idempotency state durably in the DB with unique constraints.

### Exercise 31. Can You Use Spring ORM Without Spring Data Repositories?

**Solution:** Yes—inject `@PersistenceContext EntityManager` inside Spring-managed transactional services.

### Exercise 32. Can Plain JPA Use JTA in Jakarta EE?

**Solution:** Yes, when container-managed; this lab used `RESOURCE_LOCAL` as a concrete Java SE baseline.

### Exercise 33. Does `TransactionTemplate` Avoid Self-Invocation Pitfalls?

**Solution:** Yes—it manages transactions programmatically without relying on AOP method proxies, though propagation rules still matter.

### Exercise 34. Different SQL Because `save` Chose `merge` Over `persist`?

**Solution:** Quite common with assigned IDs; inspect newness detection and SQL/JDBC instrumentation.

### Exercise 35. Verifying Commits Using the Writing `EntityManager`?

**Solution:** L1 cache hides real DB state; always verify with a fresh EM and transaction.

### Exercise 36. Setting `ddl-auto=update` in Production?

**Solution:** Avoid in production; manage schemas via Flyway/Liquibase migrations and real DDL tests.

### Exercise 37. Does Migrating from Plain JPA to Spring Mean Rewriting Schemas?

**Solution:** No—keep entities, schemas, and domain invariants stable while swapping orchestration infrastructure.

### Exercise 38. Can N+1 Persist After Adopting Spring Data JPA?

**Solution:** Yes; still apply fetch joins, `EntityGraph`, DTO projections, and SQL verification.

### Exercise 39. Modifying Fields on a Detached Entity Returned by a Service?

**Solution:** Zero automatic persistence outside transactions; invoke explicit write commands in fresh transactions.

### Exercise 40. When Should You Choose a Custom DAO Over `JpaRepository`?

**Solution:** When needing explicit `persist`/`merge` control, complex dynamic Criteria/JPQL, batching, or native SQL tuning—still paired cleanly with Spring transactions.

---

## 62. Side-by-Side Comparison Checklist

### Configuration

1. Both use identical entity classes?
2. Identical JPA provider, version, and dialect?
3. Identical database engine, version, and JDBC driver?
4. Identical migrations, DDL, indexes, and constraints?
5. Identical connection pools and pool caps when benchmarking?
6. Identical L2 and query cache configurations?
7. Identical JDBC batching and ID generation settings?
8. Identical clock and timezone settings?

### Entities and APIs

9. Clear distinction between `persist` and `merge`?
10. Awareness of `JpaRepository.save` newness detection?
11. Assigned-ID strategy properly handled?
12. Avoided redundant `merge` on already-managed entities?
13. Clear distinction between managed and detached instances?
14. Identical domain invariants across both implementations?
15. All parameters bound safely in queries?
16. Verified lazy loading and DTO projections?

### Transactions

17. `RESOURCE_LOCAL` handles begin/commit/rollback/close reliably?
18. Spring `@Transactional` services invoked through proxies?
19. Self-invocation pitfalls avoided?
20. Checked-exception rollback rules explicitly aligned?
21. `REQUIRED` vs. `REQUIRES_NEW` and atomicity verified?
22. Clear separation between `flush` and `commit`?
23. Multi-repository operations grouped inside service transactions?
24. No retries inside already-faulted transactions?
25. Idempotency designed for lost commit acknowledgments?

### Testing

26. Both plain JPA and Spring tested against identical DB fixtures?
27. Fresh EM read-back used post-commit to confirm durability?
28. Aware of `@DataJpaTest` default rollback?
29. Real service transaction boundaries tested?
30. Optimistic concurrency tested across two transactions?
31. Duplicate `requestId` / `UNIQUE` races tested?
32. Rollback tested when secondary inserts fail?
33. Post-service lazy loading verified safely?
34. JPA exceptions vs. Spring translation cleanly distinguished?
35. Assigned-ID `save` semantics tested?
36. SQL compared under identical provider configs?
37. Latency and DB round trips measured rather than guessing from Java calls?
38. Verified green tests aren't artifacts of warm L1 caches?
39. Tested commit-time failures, not merely `persist`-time failures?
40. Documented provider/vendor-specific caveats explicitly?

---

## 63. Implementation Selection Flow

```text
                      JPA application
                             |
                             v
                  Need Spring platform?
                      /           \
                     No           Yes
                     |             |
                     v             v
          Java SE / Jakarta   Spring transaction
          EE integration      infrastructure
                     |             |
                     |             v
                     |       Do CRUD/query conventions
                     |       fit the workload?
                     |           /        \
                     |         Yes         No
                     |          |           |
                     |          v           v
                     |     Spring Data    Spring ORM
                     |     JpaRepository  EntityManager DAO
                     |          |           |
                     +----------+-----------+
                                |
                                v
                    Same JPA provider/entities
                                |
                                v
                   Proper transaction boundaries
                                |
                                v
                  Commit + fresh EM verification
                                |
                                v
                   Business invariants upheld
```

**Picking a framework never replaces understanding JPA.** A poorly scoped Spring application loses or corrupts data just as easily as poorly written plain JPA.

---

## 64. Conclusion

When comparing plain JPA against Spring integration, keep three distinct layers clearly separated:

**Standard JPA Layer:**

- Entity lifecycle states and persistence contexts.
- `persist`, `merge`, `remove`, `find`, JPQL, and Criteria API.
- Dirty checking, flushing, and optimistic versioning.
- Relationship mappings, cascades, and orphan removal.
- Environment-appropriate transaction integration semantics.

**Provider / Database Layer:**

- SQL generation, batching, and fetch strategies.
- JDBC and driver behaviors.
- Database constraints, locks, and isolation semantics.
- Cache internals and physical query timings.

**Spring Layer:**

- DI, auto-configuration, and environment wiring.
- Transaction interceptors, `@Transactional`, propagation, and rollback rules.
- Shared `EntityManager` proxies and lifecycle coordination.
- Spring Data repositories, `save` newness detection, pagination, and derived queries.
- Exception translation and integration test utilities.

Key practical principles:

1. **Spring Data JPA still runs on JPA**—it is not a separate ORM specification.
2. **Plain JPA `RESOURCE_LOCAL` manages EMs and transactions manually; Spring automates both via transaction infrastructure.**
3. **New entities go through `persist`, detached copies through `merge` per JPA semantics; `save` chooses dynamically via newness detection.**
4. **Managed entities are dirty-checked automatically**—calling `save` after every setter is not required.
5. **`flush()` and `saveAndFlush()` never commit.**
6. **`@Transactional` enforces proxy boundaries, propagation, and rollback rules** you must understand upfront.
7. **Spring `readOnly=true` and OSIV never replace consistency rules, security checks, or fetch planning.**
8. **An injected `EntityManager` proxy is not a global persistence context**—never manually close it.
9. **Keep all writes belonging to one business operation inside one service transaction boundary.**
10. **Verify real commits using fresh `EntityManager`s**, especially given `@DataJpaTest`'s rollback defaults.
11. **Compare across identical providers, drivers, DBs, and schemas**, avoiding false blame from mismatched settings.
12. **On concurrency conflicts or network drops, both models require rollback/context disposal plus idempotent retries/reconciliation.**
13. **Optimize from measurements** of SQL, round trips, and transaction duration rather than API branding.
14. **Pick tools deliberately**: plain JPA for minimal standalone control, Spring ORM for custom JPA control inside Spring, Spring Data JPA for clean CRUD/query productivity.

**JPA defines persistence semantics; Spring organizes how applications wire and drive JPA. When mappings, transaction boundaries, databases, and domain logic align, both uphold identical invariants—and any behavioral difference traces cleanly back to its exact layer.**
