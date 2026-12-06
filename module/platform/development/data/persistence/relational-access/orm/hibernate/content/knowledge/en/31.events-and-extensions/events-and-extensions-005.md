# Creation, Modification Metadata, and Ownership of Metadata Updates

In a Java application using Hibernate/JPA, beyond business data such as order number, amount, or status, an entity often needs to store **metadata about creation and modification**:

- **`createdAt`**: when was the record created?
- **`updatedAt` / `lastModifiedAt`**: when was the record most recently updated?
- **`createdBy`**: which actor created the record?
- **`updatedBy` / `lastModifiedBy`**: which actor performed the most recent modification?
- Sometimes there are also **change source**, **correlation ID**, **change reason**, **revision**, **`deletedAt`**, or **job ID**.

These fields look simple, yet mistakes in **ownership and update timing** easily make metadata inconsistent. An entity has `updatedAt` while a bulk HQL UPDATE leaves it unchanged; a service updates `createdAt` from client input; a database trigger alters the timestamp after Hibernate already cached the old value in the persistence context; or `@PreUpdate` records a change and then the transaction rolls back — all of these can cause audit information to be misinterpreted.

In the **Events and Extensions** chapter, three questions must be answered:

1. **Who is responsible for updating metadata?** JPA entity callbacks, Hibernate timestamp mechanisms, Spring Data JPA auditing, the application service, or the database?
2. **When is metadata updated?** At `persist()`, at dirty checking/flush, when SQL executes, or when the transaction commits?
3. **Which write paths can bypass that mechanism?** Bulk JPQL/HQL, native SQL, migration scripts, ETL, multiple apps sharing the DB, upserts, and triggers.

The goal of this lesson is to build a consistent, testable, and operable policy. **No single annotation solves all of the questions above completely.**

---

## 1. What Is Creation/Modification Metadata?

Suppose an orders table:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(19, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_by VARCHAR(100) NOT NULL,
    updated_by VARCHAR(100) NOT NULL,
    version BIGINT NOT NULL
);
~~~

A row might look like:

| Field | Illustrative Value | Meaning |
| --- | --- | --- |
| `id` | 9001 | Record identifier |
| `tenant_id` | 42 | Data scope |
| `status` | `PAID` | Business status |
| `created_at` | `2026-11-15T03:00:00Z` | When the row was created |
| `updated_at` | `2026-11-15T08:25:00Z` | When it was most recently updated |
| `created_by` | `user-17` | Actor who created the row |
| `updated_by` | `batch-2026-11` | Actor/system that modified it most recently |
| `version` | `6` | Version used for concurrency checks |

### 1.1. Metadata Categories Must Not Be Mixed

| Category | Examples | Purpose |
| --- | --- | --- |
| **Creation metadata** | `createdAt`, `createdBy` | Record row origin |
| **Modification metadata** | `updatedAt`, `updatedBy` | Record most recent change |
| **Concurrency metadata** | `@Version` | Detect concurrent updates/stale writes |
| **Business time** | `paidAt`, `shippedAt`, `effectiveFrom` | Business-meaningful event/timestamp |
| **Deletion metadata** | `deletedAt`, `deletedBy` | Soft-delete and deletion cause |
| **Audit history** | revision, before/after, event log | Trace the *entire* sequence of changes |
| **Trace metadata** | correlationId, requestId, jobId | Link operation to logs/jobs/messages |

For instance, `paidAt` is not `updatedAt`. An order's shipping address may be edited after payment, changing `updatedAt` while `paidAt` remains unchanged. Likewise, `version` is not a clock and does not state who edited the record.

### 1.2. "Last Modified" Must Be Clearly Defined

A system needs to decide whether `updatedAt` means:

- When **entity state changed and was flushed**?
- When **the database executed UPDATE**?
- When **the transaction committed**?
- When **the business event occurred**?
- When **the source system notified of the change**?

These are distinct moments. Most common auditing annotations record when the application/ORM processed the write, **not an exact commit timestamp**. If legal reporting or distributed systems require commit-time ordering, design specifically around DB/event logs.

## 2. A Clear Ownership Policy

A sound design picks an **authoritative source** for each field.

| Field | Typical Owner | Who Must Not Write Arbitrarily |
| --- | --- | --- |
| `createdAt` | Hibernate/JPA/Spring Data auditing or DB | API client, arbitrary mapper updates |
| `updatedAt` | Same standardized mechanism across all write paths | Arbitrary controller/DTO mapping |
| `createdBy` | Server-side actor resolver/application context | Unverified raw actor ID sent by user |
| `updatedBy` | Server-side actor resolver; with DB triggers, requires secure context | Raw request JSON |
| `version` | ORM optimistic locking or DB version mechanism | Freeform DTO edits |
| `paidAt` | Payment domain operation | Generic auditing listener |
| `deletedAt` | Soft-delete domain/application policy | Generic save unaware of deletion |
| Audit history | Audit subsystem / append-only event log | A single `updatedAt` column |

### 2.1. Avoid Two Owners Writing the Same Column

Do not simultaneously have:

~~~java
@UpdateTimestamp
private Instant updatedAt;
~~~

along with a `@PreUpdate` listener setting `updatedAt`, and also a database trigger always updating `updated_at`, **without defining which one is the source of truth**.

Those mechanisms can compete, produce different timestamps, or leave Hibernate's state stale. Pick one authoritative source, or clearly define how DB-generated values are read back.

### 2.2. Three Common Architectures

1. **ORM-owned:** Hibernate/JPA callbacks or Spring Data auditing populate metadata; suitable when nearly all writes go through one ORM application.
2. **Database-owned:** DEFAULTs/triggers populate timestamps for all SQL writers; suitable when multiple services, scripts, or ETL write to the DB.
3. **Intentional hybrid:** Database owns timestamps while the application owns actor/source metadata and passes trusted context; requires clear ownership and state synchronization.

No single default fits every system. What matters is **consistency across all write paths**.

## 3. JPA Lifecycle: Where Are Callbacks Triggered?

JPA provides lifecycle callbacks:

| Callback | Typical Attachment Point |
| --- | --- |
| `@PrePersist` | Before persisting a new entity into the DB |
| `@PostPersist` | After the corresponding persist/insert operation per lifecycle |
| `@PreUpdate` | Before executing entity UPDATE per dirty checking |
| `@PostUpdate` | After the corresponding entity UPDATE |
| `@PreRemove` | Before removing an entity |
| `@PostRemove` | After removing an entity |
| `@PostLoad` | After the entity is loaded/refreshed appropriately |

In practice, **exact timing relative to flush/statements/ID strategies can vary by provider and mapping**; do not rely on callbacks to claim commit happened.

~~~mermaid
flowchart TD
    A["New entity"] --> B["persist()"]
    B --> C["@PrePersist"]
    C --> D["INSERT at appropriate time"]
    D --> E["@PostPersist"]
    E --> F{"Transaction"}
    F -->|"Commit"| G["Durable data"]
    F -->|"Rollback"| H["Not committed"]
    I["Managed entity modified"] --> J["Dirty checking / flush"]
    J --> K{"Entity UPDATE needed?"}
    K -->|"Yes"| L["@PreUpdate, UPDATE, @PostUpdate"]
    K -->|"No"| M["No default PreUpdate"]
    L --> F
~~~

### 3.1. `@PreUpdate` Does Not Mean "Every Time a Setter Is Called"

Example:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
order.setStatus(OrderStatus.PAID);
order.setStatus(OrderStatus.PAID);
~~~

JPA does not invoke `@PreUpdate` each time a setter executes. The callback attaches to the update lifecycle determined by the provider during synchronization/flush.

If the entity ends up not dirty or producing no UPDATE, **do not assume `@PreUpdate` will be invoked**. Some mappings/bytecode enhancements have differing details; test the real write path.

### 3.2. `@PostUpdate` Is Not Guaranteed Commit

`@PostUpdate` may have run, yet the transaction later rolls back due to a constraint or failure in another operation. Therefore, **do not send emails, webhooks, or non-rollbackable messages inside a JPA callback** just because `PostUpdate` ran.

### 3.3. Callbacks Are Not the Place for Arbitrary DB I/O

Lifecycle callbacks should be lightweight and predictable. Do not use callbacks to call repositories, create batches of other entities, run arbitrary queries, or call external HTTP services. Those operations can cause recursive flushes, coupling, unpredictable ordering, or side effects on transaction rollback.

## 4. Option 1 — JPA `@PrePersist` and `@PreUpdate` for Timestamps

An approach **without Spring Data dependency** uses JPA lifecycle callbacks in a `@MappedSuperclass`:

~~~java
package com.example.persistence;

import jakarta.persistence.*;
import java.time.Instant;

@MappedSuperclass
public abstract class TimestampedEntity {

    @Column(
        name = "created_at",
        nullable = false,
        updatable = false
    )
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @PrePersist
    protected void onCreate() {
        Instant now = Instant.now();
        createdAt = now;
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
~~~

Inheriting entity:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder extends TimestampedEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private String status;

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public void changeStatus(String nextStatus) {
        if (!java.util.Objects.equals(status, nextStatus)) {
            status = nextStatus;
        }
    }
}
~~~

### 4.1. Why Set Both `createdAt` and `updatedAt` on Insert?

Many systems define:

- `createdAt`: time of INSERT.
- `updatedAt`: time of most recent write, **including creation**.

Then both have values when a new row is created. If the domain wants `updatedAt = null` until the first modification, that is a different contract and the database column must allow NULL.

Decide consistently across APIs, reports, indexes, and integration tests.

### 4.2. Should `Instant.now()` Be Used Directly?

`Instant.now()` is simple, but depends on the JVM system clock, is hard to test with fake time, and can skew across nodes.

For critical applications, provide a way to **inject `Clock`** or a controllable audit time provider. JPA entity listeners are not automatically managed by Spring in all configurations, so dependency injection into listeners requires explicit design. Spring Data auditing provides `DateTimeProvider`, which is useful for this case.

### 4.3. At Which Layer Does `@Column(updatable=false)` Protect?

~~~java
@Column(name = "created_at", updatable = false)
private Instant createdAt;
~~~

tells the JPA provider **not to include this column in normal ORM-generated SQL UPDATEs**. It is not a database constraint automatically protecting every write path:

- Native SQL can still UPDATE the column.
- DBAs/scripts can still modify it.
- Another application can still write to it.
- Changing the Java field via reflection/mappers may not have the SQL effect a developer expects.

To keep `createdAt` immutable at the DB layer, consider write privileges, triggers, or appropriate constraints/policies.

### 4.4. What Is the Benefit of `@MappedSuperclass`?

`@MappedSuperclass` lets multiple entities share mappings/callback logic without creating a separate table for the base class. However, not every entity needs identical audit semantics. For instance, an immutable event table only needs `createdAt`, while a config table may need both `updatedAt`.

## 5. Entity Listeners Separated from the Entity

Instead of putting callbacks on a base class, you can declare a listener:

~~~java
package com.example.persistence;

import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import java.time.Instant;

public class TimestampListener {

    @PrePersist
    public void beforeInsert(PurchaseOrder order) {
        Instant now = Instant.now();
        order.initializeTimestamps(now);
    }

    @PreUpdate
    public void beforeUpdate(PurchaseOrder order) {
        order.markUpdated(Instant.now());
    }
}
~~~

Illustrative entity:

~~~java
@Entity
@EntityListeners(TimestampListener.class)
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "created_at", updatable = false, nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected PurchaseOrder() {}

    void initializeTimestamps(Instant now) {
        this.createdAt = now;
        this.updatedAt = now;
    }

    void markUpdated(Instant now) {
        this.updatedAt = now;
    }
}
~~~

This illustrates the lifecycle listener API; real projects need appropriate setters/constructors and business fields. JPA callback methods have signature, visibility, and inheritance rules that must adhere to your Jakarta Persistence version.

### 5.1. When to Choose an Entity Listener?

- Multiple entities share the same lifecycle behavior.
- You do not want entities to contain timestamp-computing code.
- You want to control callback invocation logic via JPA callbacks.
- You can keep callbacks lightweight and independent of repositories/networks.

Yet an entity listener does not automatically cover bulk HQL/native SQL. It still lives on the ORM lifecycle path.

### 5.2. Avoid Recursion Inside Listeners

Do not do something like:

~~~java
@PreUpdate
void beforeUpdate(PurchaseOrder order) {
    entityManager.persist(new AuditLog(...));
    entityManager.flush();
}
~~~

The issue is that the listener runs inside a synchronization pass; invoking `EntityManager` operations back into it can cause errors or non-portable behavior. For multi-record audit logs, use a dedicated auditing mechanism like Envers or an outbox at the service/DB layer depending on requirements.

## 6. Option 2 — Hibernate `@CreationTimestamp` and `@UpdateTimestamp`

Hibernate supports specialized timestamp annotations:

~~~java
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    // Business fields, constructors...
}
~~~

### 6.1. Meaning

- `@CreationTimestamp` tells Hibernate to automatically fill the creation timestamp when the entity is INSERTed.
- `@UpdateTimestamp` tells Hibernate to automatically update the timestamp when the ORM-managed entity is UPDATEd per mapping.

Note **these are Hibernate extensions, not standard JPA annotations**. If switching Hibernate for another JPA provider, do not assume these annotations are understood identically.

### 6.2. VM or DB Time Source?

Supporting Hibernate versions offer a mechanism to pick the timestamp source, for example:

~~~java
import org.hibernate.annotations.SourceType;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

@CreationTimestamp(source = SourceType.VM)
private Instant createdAt;

@UpdateTimestamp(source = SourceType.VM)
private Instant updatedAt;
~~~

`SourceType.VM` uses the application-side clock. Hibernate versions supporting `SourceType.DB` can obtain time from the database:

~~~java
@CreationTimestamp(source = SourceType.DB)
private Instant createdAt;

@UpdateTimestamp(source = SourceType.DB)
private Instant updatedAt;
~~~

Do not copy configurations without checking your Hibernate version and dialect. DB time sources may require an appropriate SQL function or generated-value retrieval mechanism.

### 6.3. Hibernate Timestamps Differ from Actor Auditing

These two annotations supply **time**, and do not automatically know which user is `createdBy` or `updatedBy`. Recording actors requires additional application context, listeners, or an auditing framework.

### 6.4. Should You Also Use `@PreUpdate` Simultaneously?

Normally **you should not let both `@UpdateTimestamp` and a `@PreUpdate` callback set the same field**. If business-specific logic is needed, pick one clear owner rather than writing the timestamp twice with two different instants.

### 6.5. What Counts as an "Entity UPDATE"?

Suppose:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
order.changeStatus("PAID");
~~~

Hibernate dirty checking and flush can produce an UPDATE, causing `@UpdateTimestamp` to change. Yet if code makes no persistent state change, **do not assume Hibernate emits a SQL UPDATE merely because `save()` was called**.

## 7. Option 3 — Spring Data JPA Auditing

Spring Data JPA provides auditing annotations:

- `@CreatedDate`.
- `@LastModifiedDate`.
- `@CreatedBy`.
- `@LastModifiedBy`.

With the JPA auditing infrastructure, timestamps and actors can be populated automatically when entities are created/modified per lifecycle.

### 7.1. Entity with `AuditingEntityListener`

~~~java
package com.example.orders;

import jakarta.persistence.*;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.time.Instant;

@Entity
@EntityListeners(AuditingEntityListener.class)
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @CreatedBy
    @Column(name = "created_by", nullable = false, updatable = false)
    private String createdBy;

    @LastModifiedBy
    @Column(name = "updated_by", nullable = false)
    private String updatedBy;

    @Version
    private Long version;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {}

    public void changeStatus(String next) {
        this.status = next;
    }
}
~~~

### 7.2. Enabling JPA Auditing

~~~java
package com.example.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration
@EnableJpaAuditing(auditorAwareRef = "auditorProvider")
public class JpaAuditingConfiguration {
}
~~~

The application requires Spring Data JPA and proper auditing/listener configuration; merely adding annotations to fields without enabling the auditing infrastructure is not enough.

### 7.3. `AuditorAware` Determines Who Is Operating

~~~java
package com.example.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

import java.util.Optional;

@Configuration
public class AuditorConfiguration {

    @Bean("auditorProvider")
    public AuditorAware<String> auditorProvider() {
        return () -> {
            Authentication authentication =
                SecurityContextHolder.getContext()
                    .getAuthentication();

            if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
                return Optional.of("system");
            }

            return Optional.ofNullable(authentication.getName());
        };
    }
}
~~~

This example assumes the application uses Spring Security and the security context reflects an authenticated principal. Without Spring Security, `AuditorAware` can retrieve the actor from another **trusted request/job context**.

### 7.4. Why Not Take the Actor from the Request Body?

Do not directly accept:

~~~json
{
  "status": "PAID",
  "updatedBy": "admin"
}
~~~

and save `updatedBy = "admin"`. A user can spoof the actor. `createdBy`/`updatedBy` must come from **server-authenticated/authorized identity**, or a system source with equivalent trust.

The client may provide a business reason, but the performer's identity should never be chosen by the client.

### 7.5. Anonymous and System Jobs

`AuditorAware` returning `Optional.empty()` when no actor exists can leave a `nullable=false` `createdBy` field unpopulated, causing a constraint failure. Available policies:

- Use a clearly identified system actor such as `system:scheduler`.
- For batch jobs, use `job:<jobId>` or a stable service account.
- Reject the write if the business rule requires an authenticated human actor.
- Allow NULL if the metadata contract truly accepts an unknown actor.

**Do not abuse `"system"` to mask authentication gaps.** If a user-facing write requires an accountable user, a missing actor is an error rather than a fallback case.

## 8. Is `@LastModifiedDate` Set on INSERT?

In Spring Data auditing, a common default configuration marks entities **modified on creation**. That means upon insert:

~~~text
createdAt  = now
updatedAt  = now
createdBy  = actor
updatedBy  = actor
~~~

Spring Data JPA `@EnableJpaAuditing` has a `modifyOnCreate` option in supported versions to control this behavior.

If business logic demands:

~~~text
createdAt  = now
updatedAt  = null until the first UPDATE
~~~

configure it accordingly and map the column as nullable. Do not assume `updatedAt` is null or non-null on creation without writing a test to confirm.

### 8.1. API Rules Must Be Clear

A REST API returning:

~~~json
{
  "createdAt": "2026-11-15T03:00:00Z",
  "updatedAt": "2026-11-15T03:00:00Z"
}
~~~

is reasonable if "most recent write" includes INSERT. Another API wanting to distinguish "never edited since creation" can use `revision=0` or an explicit flag/domain concept, rather than relying on whether two timestamps are equal.

### 8.2. Precision Can Vary

Two timestamps can differ by a few microseconds due to how generators run, clock sources, or DB precision. Do not rely on exact timestamp equality as the sole proof that a row was never modified.

## 9. Time in Tests: `DateTimeProvider` and `Clock`

Using `Instant.now()` directly forces tests to sleep or assert approximate times; tests become flaky. Spring Data auditing can obtain time via `DateTimeProvider`.

Configuration example:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;

@Configuration
public class AuditTimeConfiguration {

    @Bean
    public Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean("auditDateTimeProvider")
    public DateTimeProvider dateTimeProvider(Clock auditClock) {
        return () -> Optional.of(Instant.now(auditClock));
    }
}
~~~

And:

~~~java
@Configuration
@EnableJpaAuditing(
    auditorAwareRef = "auditorProvider",
    dateTimeProviderRef = "auditDateTimeProvider"
)
public class JpaAuditingConfiguration {
}
~~~

The `@EnableJpaAuditing` snippets here illustrate **one unified configuration**; a project declares only one appropriate auditing configuration, rather than copying duplicate `@EnableJpaAuditing` beans.

### 9.1. `Clock` in Integration Tests

A test can inject:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-11-15T03:00:00Z"),
    java.time.ZoneOffset.UTC
);
~~~

and configure a test `DateTimeProvider` based on that clock, making timestamp assertions independent of machine speed.

If testing time advancing between insert and update, use an adjustable test clock or a step-advancing provider instead of `Thread.sleep()`.

### 9.2. VM Clocks Can Skew

In multi-JVM systems, if nodes suffer clock skew, timestamps of two updates may not reflect real-world order. Use NTP/time synchronization, or choose database-owned time if strict ordering is required and the DB fits.

Even with synchronized clocks, timestamps still do not replace transaction serialization or optimistic locking.

## 10. Option 4 — Database Default for `created_at`

If the DB is responsible:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE
        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE
        NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

The syntax above follows PostgreSQL style; other DBs have different type/default syntax.

**`DEFAULT` only takes effect when the INSERT omits the column or explicitly uses `DEFAULT` per DB syntax.** If the ORM still sends `created_at = NULL`, the DB default may not fire and the `NOT NULL` constraint will fail.

### 10.1. Mapping to Omit the Column from INSERT

DB-owned example:

~~~java
@Column(
    name = "created_at",
    nullable = false,
    insertable = false,
    updatable = false
)
private Instant createdAt;
~~~

With `insertable=false`, Hibernate normally omits the column from INSERT, letting the DB default populate it. However, **the Java entity may not yet have the newly generated value right after persist/flush**, depending on mapping and Hibernate version.

If the service needs to read back the DB-generated value, consider:

- Hibernate-generated property mapping such as `@Generated` per compatible version.
- `em.flush()` followed by `em.refresh(entity)` in an appropriate transaction.
- Re-querying after commit using a fresh `EntityManager`.

Do not automatically assume the Java field is synchronized with a DB trigger/default when no generated-value strategy is configured.

### 10.2. `DEFAULT` Does Not Automatically Handle UPDATE

A SQL default on `updated_at` runs on INSERT, not automatically on UPDATE. If using DB-owned `updatedAt`, a trigger or explicit timestamp assignment in SQL UPDATE statements is usually needed.

## 11. Database Triggers for `updated_at`

PostgreSQL illustration:

~~~sql
CREATE OR REPLACE FUNCTION touch_purchase_order()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = clock_timestamp();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_purchase_order_updated_at
BEFORE UPDATE ON purchase_orders
FOR EACH ROW
EXECUTE FUNCTION touch_purchase_order();
~~~

This trigger sets `updated_at` on **every UPDATE** to the table, including UPDATEs changing an unimportant field or rewriting the exact same value.

### 11.1. Advantages

- Covers UPDATEs from Hibernate, JDBC, native SQL, and other scripts.
- Does not depend on the application enabling JPA lifecycle listeners.
- Clock can be unified at the database.
- Prevents bulk HQL UPDATEs from forgetting to update the timestamp.

### 11.2. Trade-Offs

- Logic resides in the DB, requiring migrations/version control.
- Hibernate may hold stale `updatedAt` if not re-fetched.
- Trigger executes on UPDATE even if the transaction later rolls back; final data still rolls back with the transaction.
- A no-op UPDATE can still cause `updatedAt` to change.
- Syntax and semantics differ across PostgreSQL/MySQL/Oracle/SQL Server.
- Actor metadata needs a trusted mechanism to pass context to the DB; it does not appear automatically.

### 11.3. `CURRENT_TIMESTAMP` vs. `clock_timestamp()`

On PostgreSQL, `CURRENT_TIMESTAMP` reflects transaction start time, whereas `clock_timestamp()` is the actual wall-clock time at invocation.

A long transaction may UPDATE many rows; with transaction timestamp, rows may share the same value; with wall-clock time, values can advance per invocation. Choose per your metadata contract.

Do not confuse a timestamp captured during UPDATE with a **commit timestamp**. Triggers still execute *before* commit.

### 11.4. When a Trigger Exists, How Should the ORM Handle It?

If the database owns `updated_at`, the application typically avoids writing that field:

~~~java
@Column(
    name = "updated_at",
    nullable = false,
    insertable = false,
    updatable = false
)
private Instant updatedAt;
~~~

Coordinate with an INSERT DEFAULT/trigger so the column gets an initial value. If Hibernate must always read the new value, use version-supported generated property mapping or appropriate refresh.

Do not simultaneously place `@UpdateTimestamp` on the same column and rely on a trigger to overwrite it without an explicit policy.

### 11.5. Protecting Immutable `created_at` in the DB

`@Column(updatable=false)` is an ORM directive. If multiple writers can execute native SQL, to guarantee `createdAt` never changes you can use:

- A trigger rejecting changes to `created_at`.
- SQL permissions restricting UPDATE on the column.
- An append-only storage model where appropriate.

Cost and protection needs vary by system; not every small CRUD app needs a dedicated protective trigger.

## 12. Actors in DB Triggers: Harder Than Timestamps

The database knows the session user/role, yet applications typically use **one technical DB account** for thousands of users. If a trigger sets `updated_by = current_user`, it may only yield `app_service`, not the business user.

A PostgreSQL approach is passing actor context in a controlled way:

~~~sql
SELECT set_config('app.actor_id', 'user-17', true);
~~~

The `true` parameter scopes it transaction-locally in the appropriate context. The trigger can read:

~~~sql
current_setting('app.actor_id', true)
~~~

However, this design comes with strict requirements:

- Only the authenticated server may determine the actor.
- Context must be set **every transaction** prior to writes.
- Pooled connections must not leak context across requests.
- Never allow clients to arbitrarily set actor/session variables unchecked.
- Need fallback policy for schedulers/ETL.
- Test transaction boundaries and connection reuse.
- DB functions/triggers must be under version control.

This is a PostgreSQL-specific extension. For most single-database Spring apps, **Spring Data `AuditorAware` is simpler for actors** when all writes pass through JPA; with multiple writers, you need a policy to pass actors to the DB or log audits from a unified layer.

## 13. Spring Data Auditing vs. Hibernate Timestamps: Which to Choose?

| Criterion | JPA Callbacks | Hibernate Timestamps | Spring Data Auditing | DB Default/Trigger |
| --- | --- | --- | --- | --- |
| Standard JPA | Yes | No | Not standard JPA | No |
| Timestamps | Self-implemented | Built-in | Built-in | Built-in |
| Actor | Self-supplied context | Not built-in | `AuditorAware` | Requires DB/session context |
| Easy testing with `Clock` | Requires design | Depends on generator/time source | `DateTimeProvider` | DB test/time control |
| Covers bulk HQL | No | Not automatic for entity callbacks | No | Trigger can cover SQL UPDATE |
| Covers native SQL | No | No | No | Yes, if trigger is on table |
| Covers external writers | No | No | No | Yes |
| DB portability | Higher | Hibernate-bound | Spring Data-bound | Lower if trigger is vendor-specific |
| Syncs DB-generated values | ORM-owned | ORM knows generator | ORM-owned | Requires refresh/generated mapping |
| Best suited for | Pure JPA apps, simple logic | Hibernate-only timestamps | Spring Boot + Security + JPA | Multi-writer DBs/ETL |

### 13.1. When Using Spring Boot + JPA

If most writes go through Spring Data JPA and you need both created/updated time and actor, **Spring Data auditing is usually the clearest choice**.

If you only need timestamps and accept Hibernate dependency, `@CreationTimestamp`/`@UpdateTimestamp` minimize boilerplate.

If multiple applications/scripts edit the DB, lean toward database-owned timestamps rather than relying on every writer to remember the rules.

### 13.2. Do Not Pretend One Approach Covers Everything

Spring auditing is convenient, yet **does not automatically run when a DBA updates via SQL**. Database triggers cover SQL, yet DB actors do not automatically know the Spring Security principal. Full coverage requires combining responsibilities transparently.

## 14. Dirty Checking: When Does `updatedAt` Change?

In Hibernate, changes to a managed entity's persistent state are typically detected at flush.

~~~java
@Transactional
public void changeStatus(Long id, OrderStatus status) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);
    order.changeStatus(status);
    // UPDATE may only happen at flush/commit.
}
~~~

### 14.1. What If the Value Did Not Change?

~~~java
order.changeStatus(order.getStatus());
~~~

If the entity ends up not dirty, Hibernate may not issue a SQL UPDATE. Then `@PreUpdate`, `@UpdateTimestamp`, or `@LastModifiedDate` may **not** change `updatedAt`, depending on write path and mapping.

Do not use `repository.save(entity)` as a guaranteed "touch timestamp" command when no persistent state changed.

### 14.2. What If Only a Collection Changed?

For example, adding an item to `order.lines` without changing any column in `purchase_orders`. Hibernate might only INSERT into `order_lines` or UPDATE a join table, without necessarily updating the `Order` row.

In that case, `order.updatedAt` **does not necessarily change** even though the business aggregate changed.

If business logic requires "any change to the `Order` aggregate updates `order.updatedAt`," put the logic in the domain/application service, for instance:

~~~java
public void addLine(OrderLine line, Instant now) {
    lines.add(line);
    line.setOrder(this);
    this.updatedAt = now;
}
~~~

Still, if a generic `@UpdateTimestamp`/`@PreUpdate` owner exists, do not create conflicts. You can use a `revisionTouch` field or have the domain operation mark the root dirty so the auditing mechanism updates the timestamp when the root UPDATE actually runs. The key is that **"aggregate modified" differs from "row modified."**

### 14.3. `@DynamicUpdate` and Update SQL

Hibernate `@DynamicUpdate` may include only dirty columns in SQL UPDATE, affecting SQL shape/batching. If a DB trigger owns `updatedAt`, it can still update that column. If an ORM annotation owns it, understand how it gets updated/included in SQL per the active generator mechanism.

Do not optimize SQL shapes before establishing correct metadata semantics.

## 15. Merge, Detached Entities, and Metadata Sources

JPA `EntityManager.merge()` copies persistent state from a detached/new entity onto a managed instance. A careless DTO-to-entity mapper might carry `createdAt`, `createdBy`, `updatedAt` from the request into the entity and call `merge()`.

Anti-pattern example:

~~~java
@PostMapping("/orders/{id}")
public Order update(
        @PathVariable Long id,
        @RequestBody Order incoming) {

    incoming.setId(id);
    return repository.save(incoming);
}
~~~

Issues:

- The client can supply a forged `createdAt`.
- Omitted fields may map to NULL/defaults and overwrite data.
- `repository.save()` may call `merge()` depending on new/existing entity detection.
- Metadata and optimistic lock versions can become corrupted.
- The entity API is exposed directly in requests/responses.

### 15.1. Better Approach: DTO and Managed Entity

~~~java
public record ChangeOrderStatusRequest(OrderStatus status) {}

@Transactional
public void changeStatus(
        Long orderId,
        ChangeOrderStatusRequest request) {

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId
    );

    if (order == null) {
        throw new EntityNotFoundException();
    }

    order.changeStatus(request.status());
    // createdAt/updatedAt/actor are handled by the proper owner.
}
~~~

Map only permitted business fields. Metadata should be read-only in API requests or absent from write DTOs, except for historical import use cases with explicit policies.

### 15.2. `@Column(updatable=false)` Does Not Solve Mass Assignment Completely

The annotation can omit a field from SQL UPDATEs, yet DTO-to-entity mapping can still corrupt Java object state temporarily. Moreover, other audit fields or native SQL may still be written.

The primary solution is **command DTO whitelisting and ownership**, not solely an ORM mapping flag.

### 15.3. Historical Data Imports Are a Special Case

A data migration job may need to preserve `originalCreatedAt` from a legacy system. You should neither fabricate the current timestamp nor let arbitrary API clients set `createdAt`.

You can store:

- `createdAt`: when the row was created in the current system.
- `sourceCreatedAt`: when the original record was created in the source system.
- `importedAt`: when the import occurred.

If business rules decide preserved historical creation time must be `createdAt`, establish an import-specific policy, validation, and clear audit provenance. Do not weaken generic auditing for every API just for one migration.

## 16. Bulk JPQL/HQL UPDATE Bypasses Lifecycle Callbacks

One of the most critical traps:

~~~java
int affected = em.createQuery("""
    update PurchaseOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """)
    .setParameter("newStatus", OrderStatus.COMPLETED)
    .setParameter("oldStatus", OrderStatus.PAID)
    .executeUpdate();
~~~

Bulk updates **do not run as a loop fetching each managed entity and calling setters**. Thus do not expect `@PreUpdate`, `@UpdateTimestamp`, or Spring Data `@LastModifiedDate` to automatically populate metadata for each row on this bulk DML path.

### 16.1. Set Metadata Explicitly If ORM/App Owns It

Suppose the entity has `updatedAt`, `updatedBy`, numeric version, and tenant:

~~~java
Instant now = clock.instant();
String actor = currentActor.id();

int affected = em.createQuery("""
    update PurchaseOrder o
    set o.status = :newStatus,
        o.updatedAt = :now,
        o.updatedBy = :actor,
        o.version = o.version + 1
    where o.tenantId = :tenantId
      and o.status = :oldStatus
    """)
    .setParameter("newStatus", OrderStatus.COMPLETED)
    .setParameter("oldStatus", OrderStatus.PAID)
    .setParameter("now", now)
    .setParameter("actor", actor)
    .setParameter("tenantId", authenticatedTenantId)
    .executeUpdate();
~~~

This example illustrates **manually managing numeric version and metadata in bulk DML**; it assumes an entity mapping with those corresponding fields. It does not replace a full concurrency strategy if business logic must check an expected version per row.

### 16.2. If a DB Trigger Owns `updatedAt`

You do not need to set `updatedAt` in every bulk SQL if a trigger handles it reliably. Yet `updatedBy` still needs a policy. Do not simultaneously set the timestamp in the application and let a trigger overwrite it differently without synchronization.

### 16.3. Persistence Context Can Become Stale

After a bulk update, previously loaded managed entities may still hold old `status`, `updatedAt`, and `version`. Depending on the use case, use `em.clear()`, `refresh()`, or a fresh context to re-read.

`em.clear()` detaches all managed entities; flush any pending changes that must be preserved before clearing to avoid losing unsynchronized updates.

### 16.4. Do Not Forget Tenant and Soft-Delete Filters

A bulk DML easily causes severe damage if authorization predicates are omitted:

~~~hql
update PurchaseOrder o set o.status = :status
~~~

Scope it by tenant/business constraints appropriately. Auditing does not replace authorization; accurate row metadata on the wrong tenant's row is still a security bug.

## 17. Native SQL, JDBC, and Scripts

The write paths below **do not pass through entity lifecycle callbacks**:

~~~sql
UPDATE purchase_orders
SET status = 'COMPLETED'
WHERE id = 9001;
~~~

~~~java
jdbcTemplate.update("""
    update purchase_orders
       set status = ?
     where id = ?
    """,
    "COMPLETED",
    9001L
);
~~~

The same applies to Flyway/Liquibase data migrations, ETL pipelines, DBA scripts, or other applications sharing the database.

If the application owns timestamps via ORM, enforce a rule that **all hand-written SQL populates metadata itself**:

~~~sql
UPDATE purchase_orders
SET status = :status,
    updated_at = :now,
    updated_by = :actor
WHERE tenant_id = :tenantId
  AND id = :id;
~~~

Or choose DB triggers to avoid relying on every writer setting `updated_at` correctly.

### 17.1. Native SQL Can Bypass `@Version`

A native UPDATE does not automatically increment version or check expected version merely because the Java entity has `@Version`. When optimistic concurrency is needed:

~~~sql
UPDATE purchase_orders
SET status = :status,
    updated_at = :now,
    updated_by = :actor,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND version = :expectedVersion;
~~~

If `affectedRows = 0`, the application must distinguish not found / unauthorized / stale version per policy; never assume success.

### 17.2. Syncing with Entity Caches

Native DML/triggers can leave the persistence context and caches out of sync with new data. Use `EntityManager` synchronization/refresh/clear and appropriate cache invalidation strategies. Accurate metadata in the DB while the Java entity returns an old timestamp is still an API-layer bug.

## 18. INSERT, UPDATE, and Soft Delete

### 18.1. Creation

On INSERT:

~~~text
createdAt = now
updatedAt = now (if chosen by contract)
createdBy = currentActor
updatedBy = currentActor (if chosen by contract)
~~~

`createdAt` and `createdBy` should normally be treated as immutable afterward per standard policy.

### 18.2. Business Modification

When status/amount/address changes:

~~~text
createdAt/createdBy: unchanged
updatedAt/updatedBy: updated
version: incremented per optimistic locking policy
~~~

### 18.3. Soft Delete

A soft-delete operation might record:

~~~text
deletedAt = now
deletedBy = actor
updatedAt = now
updatedBy = actor
status = DELETED
~~~

However, not every system treats soft delete as "last modification"; define semantics explicitly. If soft delete is implemented via HQL/native UPDATE, generic `@PreUpdate` is not automatically invoked.

### 18.4. Physical Delete

When a row is physically DELETEd, all metadata on that row vanishes too unless audit history/archival exists. `@PreRemove` may run on the entity remove path, yet does not guarantee callback audits survive deletion or transaction commit.

If you must prove who deleted data, use audit logs, soft-delete, tombstones, or durable events/outbox as required.

## 19. `@Version` Does Not Replace `updatedAt`

Example:

~~~java
@Version
@Column(name = "version", nullable = false)
private Long version;
~~~

Optimistic locking typically uses version like:

~~~sql
UPDATE purchase_orders
SET status = ?,
    version = ?
WHERE id = ?
  AND version = ?;
~~~

If another transaction modified the row, the old version no longer matches and the UPDATE affects 0 rows; Hibernate handles the conflict per the optimistic locking contract.

### 19.1. Why Are Timestamps Poor Default Substitutes for Version?

Timestamps suffer from precision limits and clock skew. Two close operations can land on the same timestamp after database rounding; VM clocks can skew across nodes. Timestamp order is also not a guaranteed serialization order.

`@Version` is generally far more reliable for ORM optimistic concurrency. You can keep both `version` and `updatedAt` because they serve different purposes.

### 19.2. Versioned UPDATEs Also Need a Metadata Owner

Hibernate incrementing `version` does not mean it populates `updatedBy`. Conversely, a listener updating `updatedAt` does not guarantee concurrent-writer detection without a version/locking policy.

## 20. Transaction Rollbacks and Metadata Truthfulness

A callback may execute:

~~~java
@PreUpdate
void updateMetadata() {
    updatedAt = Instant.now();
}
~~~

and then Hibernate sends a SQL UPDATE. Yet the transaction can roll back.

Key takeaway:

- **Metadata on the Java entity** may have changed.
- **SQL logs** may show an UPDATE.
- **Database committed state** may still hold the old value due to rollback.

Thus, never emit an "Order successfully updated" event inside `@PreUpdate` or `@PostUpdate`.

### 20.1. After-Commit Events

If a task must run *after transaction commit*, Spring supports mechanisms such as:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void afterCommit(OrderUpdatedEvent event) {
    // ...
}
~~~

However, an after-commit listener runs in-process and can be lost if the process crashes before executing. When durable message delivery is required, **transactional outbox** is usually the right choice.

### 20.2. Outbox and Audit History Differ

An outbox records events to emit to other systems. Audit history records changes for traceability/recovery/compliance. They may share some data, but do not assume a single outbox table doubles as a complete audit log.

## 21. Current Metadata Is Not an Audit Trail

A row:

~~~text
createdAt = 03:00
createdBy = user-17
updatedAt = 08:25
updatedBy = user-29
~~~

only tells you creation and the most recent edit. It **does not tell you**:

- How many times it was edited.
- Which fields were ever edited.
- What before/after values were.
- Who edited it the second time.
- Why it was edited.
- Which transactions rolled back.
- Whether it was deleted and restored.

If tracing all revisions is required, consider:

- Hibernate Envers (entity revision auditing per capability/version).
- Append-only audit event table.
- Database triggers writing audit history.
- CDC/change data capture where appropriate.
- Event sourcing if the whole business model is designed around event streams.

### 21.1. What Does Hibernate Envers Add?

Hibernate Envers can store revision records for audited entities via its mechanism, allowing inspection of entity version histories. However, identify supported write paths: **bulk HQL/native SQL generally bypass normal entity lifecycle auditing**, so do not assume Envers captures all changes if the DB has multiple writers.

A system's audit history needs tests covering all critical paths.

### 21.2. CDC Does Not Automatically Have Business Actors

CDC can observe changes in the database log, yet normally does not know the Spring principal unless the actor is stored in the row, transaction context, or event metadata. Provenance must be designed, not just physical change capture.

## 22. Clocks, Timezones, and Database Precision

### 22.1. Which Type Should Be Stored?

In Java, `Instant` is usually a good choice for audit timestamps because it represents an absolute point in time.

In the DB, exact types depend on the database:

- PostgreSQL: `timestamptz`/`TIMESTAMP WITH TIME ZONE` has semantics matching an instant.
- Some DBs use `TIMESTAMP`/`DATETIME` without storing timezone; an explicit UTC policy is required.
- Driver/JDBC mappings govern conversions between Java and SQL.

Do not assume every database stores timezone offsets or nanosecond precision identically.

### 22.2. UTC Configuration

If data spans multiple timezones, standardize storage/serialization to UTC and convert to business timezones at the presentation layer when appropriate.

However, `Instant` does not automatically fix misconfigured Hibernate/JDBC/database session timezones. Verify data read back from the target DB, especially across DST boundaries if regional timezone display is required.

### 22.3. Time Resolution

The JVM can create an `Instant` with precision differing from the database column. For example, a value:

~~~text
2026-11-15T08:25:00.123456789Z
~~~

may be stored by the database with microsecond/millisecond precision depending on DB/column, causing exact `Instant` assertions to fail.

In integration tests, compare according to DB-supported precision or re-read saved values to verify the contract. Do not use timestamp equality as an optimistic lock replacing `version`.

### 22.4. Clock Skew and Ordering

If two writers on different servers have skewed clocks:

~~~text
Node A executes first, but clock = 10:00:05
Node B executes later, but clock = 10:00:03
~~~

B's `updatedAt` may be earlier than A's. For critical ordering, use a more reliable ordering mechanism such as sequences/revisions/DB coordination or event logs, not wall-clock timestamps alone.

## 23. Actors, Security, and Privacy

### 23.1. Recording Durable Identifiers

Usually store a stable actor ID (`userId`/service account ID), not just display name or email since those can change. For UI display, join/resolve to current names subject to access permissions.

### 23.2. Actors May Not Be Human Users

Common actors:

- Human user via HTTP.
- Service account of an internal API.
- Scheduled job.
- Message consumer.
- Data migration.
- Operations administrator.
- Automated repair process.

Instead of one generic `"system"` string for everything, when traceability is required, store `sourceSystem`, `jobId`, or `correlationId` under an explicit retention/privacy policy.

### 23.3. `SecurityContext` Is Usually Thread-Bound

If processing moves to `@Async` or another worker thread, do not assume the HTTP thread's `SecurityContextHolder` propagates automatically. `AuditorAware` in a background thread may return empty/system.

Pass an **immutable, server-validated actor context** into jobs/messages, or apply explicitly configured context propagation. Never pass mutable entities/`EntityManager` across threads; `Session`/`EntityManager` are not thread-safe objects.

### 23.4. Do Not Blindly Trust Actors from Kafka/Events

A message containing a `userId` field is not inherently trustworthy; establish the producer trust boundary and apply appropriate authentication/signatures/authorization. If a message comes from a lower-trust source, verify the actor before writing it into metadata.

### 23.5. Audit Metadata Can Be Personal Data

`createdBy`/`updatedBy` can identify an individual. Control read permissions, retention periods, and deletion/anonymization policies accordingly. Audit compliance requirements can differ from regular user data; designs must balance compliance and privacy.

## 24. Immutable Entities and Append-Only Data

Not every table needs `updatedAt`. For audit events, ledgers, or append-only entries, modifying data may be forbidden by design. In that case:

~~~java
@Entity
@org.hibernate.annotations.Immutable
@Table(name = "audit_events")
public class AuditEvent {

    @Id
    private Long id;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false, nullable = false)
    private Instant createdAt;

    // Immutable event fields...
}
~~~

`@Immutable` is a Hibernate-specific mapping hint; it is not a database constraint preventing native SQL UPDATEs. If strict immutability is required, enforce it additionally via DB privileges/schema/append-only storage models.

### 24.1. Why Not Force `updatedAt` onto Immutable Events?

If a record is created once and never updated, `updatedAt` adds little value and can mislead readers into assuming history can be edited. Use separate `occurredAt` and `recordedAt` if event time differs from ingestion time.

## 25. Schema Migration and Legacy Data

When adding auditing fields to an existing table with millions of rows:

### 25.1. Avoid Adding `NOT NULL` Immediately Without Data

A safe migration path:

1. Add nullable columns or an appropriate default.
2. Deploy code writing metadata for new/updated rows.
3. Backfill old rows under an approved policy.
4. Check missing/invalid rates.
5. Add `NOT NULL`/constraints/indexes once data complies.
6. If DB triggers exist, deploy and test them as official schema objects.

Conceptual example:

~~~sql
ALTER TABLE purchase_orders
ADD COLUMN created_at TIMESTAMP WITH TIME ZONE,
ADD COLUMN updated_at TIMESTAMP WITH TIME ZONE;
~~~

Backfilling needs business semantics rather than setting all historical rows to `CURRENT_TIMESTAMP`.

### 25.2. Do Not Fabricate Fake History

If an old table lacks original creation timestamps, setting `createdAt = now` on a 5-year-old row can mislead consumers.

Options:

- Use existing timestamps from a trusted source.
- Set `createdAt` to migration time and store `metadataOrigin = MIGRATED`.
- Allow null/unknown when business policy permits.
- Store `importedAt` and `sourceCreatedAt` separately.

Document the migration decision so analytics consumers understand the field's limitations.

### 25.3. Rolling Deployments

While multiple application versions run side by side, a newer version may write metadata differently from an older version. For zero-downtime deploys, design compatible schema defaults/triggers and deployment ordering so nulls or wrong creators do not appear.

## 26. Testing JPA Lifecycle with Integration Tests

Unit tests calling `onCreate()` directly verify Java logic, yet do not prove JPA callbacks run at the right times. Integration tests with `EntityManager` and a DB are needed.

### 26.1. Testing Creation

~~~java
@Test
void creationMetadataIsPersisted() {
    PurchaseOrder order = createValidOrder();

    em.persist(order);
    em.flush();
    em.clear();

    PurchaseOrder reloaded =
        em.find(PurchaseOrder.class, order.getId());

    assertThat(reloaded.getCreatedAt()).isNotNull();
    assertThat(reloaded.getUpdatedAt()).isNotNull();
}
~~~

`createValidOrder()` is a test fixture; the entity needs corresponding mappings/getters. `flush()`/`clear()` help read persisted state, though the test may still be inside an uncommitted transaction. If verifying commit/rollback, set appropriate transaction boundaries.

### 26.2. Testing `updatedAt` on Dirty Entities

A test should:

1. Persist the entity and commit.
2. Advance the test clock to a later time.
3. Open a new transaction and load the managed entity.
4. Perform a change on a persistent field.
5. Flush/commit.
6. Re-read the entity in a fresh persistence context.
7. Assert `createdAt` stayed unchanged and `updatedAt` reflects the update per precision policy.

Do not use `Thread.sleep()` to simulate "elapsed time" when `Clock`/`DateTimeProvider` is available.

### 26.3. Testing No-Op Updates

Call a setter with the same value or `repository.save()` on a non-dirty entity; inspect SQL and metadata. Behavior can depend on provider/mapping, so verify against the **contract the application promises**.

### 26.4. Testing That Callbacks Do Not Fire on Bulk Updates

~~~java
int count = em.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    """)
    .setParameter("status", OrderStatus.COMPLETED)
    .executeUpdate();
~~~

Then read the DB in a new context and check whether `updatedAt` changed. If ORM callbacks are the owner and the query did not set metadata, you expose the gap; if a DB trigger is the owner, the outcome differs. This is an important test to prove ownership.

### 26.5. Testing Actor Changes

- Create entity as actor `user-A`.
- Update as actor `user-B`.
- Assert `createdBy=user-A`, `updatedBy=user-B`.
- Run background job with service account and verify actor policy.
- Test invalid/anonymous principals to confirm rejection or proper fallback.

### 26.6. Testing Rollbacks

Perform an update and throw an exception to roll back the transaction. Then read the DB in a new transaction; `updatedAt` and business fields must reflect the **old committed state**, not the Java object mutated in the failed transaction.

### 26.7. Testing Concurrency

Use two transactions with the same entity version performing conflicting updates; verify optimistic conflict occurs and only the committed version/timestamp survives per policy.

## 27. Spring Data `@DataJpaTest` and Auditing Configuration

`@DataJpaTest` typically provides a JPA slice and test transactions, yet **does not necessarily load all `@Configuration`/`@EnableJpaAuditing`/`AuditorAware` beans like `@SpringBootTest`**.

When testing auditing:

- Import the appropriate auditing config.
- Provide a deterministic test `AuditorAware`.
- Provide a controllable `DateTimeProvider`/`Clock`.
- Use a DB product/driver close to production when evaluating timestamp precision/SQL triggers.
- Watch out for default test rollback so it is not confused with committed results.

Illustrative example:

~~~java
@DataJpaTest
@Import({
    JpaAuditingConfiguration.class,
    AuditTestConfiguration.class
})
class PurchaseOrderAuditingIT {

    @Autowired
    private TestEntityManager entityManager;

    @Test
    void recordsCreator() {
        PurchaseOrder order = newValidOrder();
        entityManager.persistAndFlush(order);
        assertThat(order.getCreatedBy()).isEqualTo("test-user");
    }
}
~~~

`AuditTestConfiguration` is assumed to define a test `AuditorAware<String>` and `DateTimeProvider`. Do not copy the test as standalone runnable code without matching entity/fixtures/imports.

### 27.1. Ensuring Spring Boot Tests Do Not Mask Bugs

A test class annotated with `@Transactional` already opens a transaction, hiding missing transaction proxy configuration in the service layer. If verifying post-commit metadata, use `TransactionTemplate` or transaction testing utilities to separate scopes and re-read.

## 28. Failure Scenarios to Diagnose

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `createdAt` null after INSERT | Auditing disabled, listener unregistered, DB default overridden by `NULL` | Mapping, generated SQL, entity listeners |
| `createdBy` null | `AuditorAware` returns empty, missing principal, lost async context | Auth/job context and fallback policy |
| `updatedAt` unchanged after `save()` | Entity not dirty or `save()` produced no UPDATE | SQL logs, persistence context |
| `updatedAt` unchanged after bulk UPDATE | Bulk bypasses ORM lifecycle | Explicit SET or DB trigger |
| `updatedAt` in Java differs from DB | Trigger/default altered value, ORM not refreshed | Generated mapping, refresh/readback |
| `createdAt` modified on PUT | DTO mass assignment/merge or native SQL | Command DTO whitelist and DB policies |
| `updatedAt` changed without business value change | Trigger runs on every UPDATE or ORM issued UPDATE | Trigger semantics and SQL logs |
| `updatedBy=system` on user request | Absent `SecurityContext`, async, wrong bean config | `AuditorAware` and auth path |
| `updatedAt` moves backward across servers | Clock skew, JVM timestamps | Clock sync, DB source/time semantics |
| Timestamps off by microseconds | DB precision truncation | Column/JDBC precision and test expectations |
| New `updatedAt` yet update rolled back | Looking at Java entity/logs instead of committed DB | Re-read after transaction |
| `@Version` changed yet `updatedAt` did not | Two different ownership mechanisms | ORM generator/listener/bulk path |
| Change history missing | Only current metadata exists, no audit trail | Envers/history/outbox/CDC policy |
| Metadata differs between app and scripts | Multiple writers without shared contract | Move to DB ownership or enforce write standard |
| Actor attributed to wrong tenant | Unverified identity/client-supplied metadata | Server-side identity + tenant checks |

### 28.1. Enabling Logging to Inspect Actual SQL

Hibernate 6 in Spring Boot, development environment example:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Bind TRACE can expose sensitive data; never enable broadly in production. Inspect INSERT/UPDATE SQL to see whether Hibernate populates metadata columns; with DB triggers, re-read the DB because triggers can alter values after Hibernate sends the SQL template.

### 28.2. Do Not Equate SQL UPDATE with Commit

A SQL log showing UPDATE does not prove the transaction committed. If `@PostUpdate` or SQL logs emit "business event succeeded," false events can fire on transaction rollbacks.

## 29. Criteria for Choosing a Metadata Owner

Before deciding architecture, answer:

1. How many **writers** touch the table? Only Hibernate, or also JDBC/scripts/ETL?
2. Are **`createdBy`/`updatedBy`** required as business actors? Where do actors come from?
3. Must metadata be consistent **across multiple services**?
4. Is timestamp sourced from JVM or DB? Are special precision/ordering rules needed?
5. Are **bulk HQL/native SQL** executed frequently?
6. Are there **soft deletes**, upserts, historical imports, or append-only entities?
7. Is auditing **all revisions** required or only the latest?
8. Does the API need to return metadata values **immediately after flush**?
9. Are database triggers/SQL migration tooling well-operated?
10. Is there an integration test plan covering all write paths?

### 29.1. Common Selection Patterns

- **Single Spring Boot app, mostly JPA, actor needed:** Spring Data auditing + `AuditorAware` + test `Clock`.
- **Hibernate-only, timestamps only:** `@CreationTimestamp`/`@UpdateTimestamp`.
- **Plain JPA without Spring, simple:** `@PrePersist`/`@PreUpdate` or entity listener.
- **Multiple SQL writers:** DB-owned defaults/triggers for timestamps; actor needs an explicit context contract.
- **Need history of every edit:** Envers/audit history/CDC or supplementary event model; not just four metadata columns.
- **Heavy bulk mutations:** Explicitly set metadata/version or use tested DB triggers.
- **High time precision/strict ordering:** Design DB/revision/transaction semantics, do not rely on `updatedAt` alone.

## 30. Implementation Checklist

- [ ] `createdAt` and `updatedAt` have clear semantics: insert/update/commit/business time.
- [ ] `createdBy` and `updatedBy` come from server-verified actors.
- [ ] **One authoritative owner** defined per field.
- [ ] Not accidentally attaching `@UpdateTimestamp`, JPA listeners, and DB triggers to own the same column.
- [ ] Metadata is not freely mapped from request DTOs.
- [ ] `createdAt`/`createdBy` remain immutable per policy.
- [ ] `@Version` is used independently when optimistic locking is needed.
- [ ] Understand `@PreUpdate` ties to actual entity UPDATE, not every setter.
- [ ] Tested relation/collection-only changes if `updatedAt` represents the aggregate.
- [ ] Bulk HQL/native SQL/scripts update metadata per contract.
- [ ] Database defaults actually execute (INSERT does not override with NULL).
- [ ] ORM knows how to refresh DB-generated timestamps when needed.
- [ ] Timezone/precision/clock source standardized.
- [ ] `AuditorAware` handles anonymous, batch jobs, and async clearly.
- [ ] Soft delete/physical delete have appropriate history.
- [ ] Events emit after commit or via outbox when reliability is needed.
- [ ] Integration tests verify insert, update, no-op, bulk, rollback, merge, version, and actor.
- [ ] Migrations/backfills do not fabricate fake history.
- [ ] SQL logging/metrics do not leak sensitive metadata.

## 31. Hands-On Exercises

### Exercise 1 — Separating Metadata Types

An `Order` has `createdAt`, `updatedAt`, `paidAt`, `version`, and `deletedAt`. Classify each field as persistence metadata, business time, or concurrency/deletion metadata. Why not use `updatedAt` in place of `paidAt`?

### Exercise 2 — `@PrePersist` and `@PreUpdate`

Write a `@MappedSuperclass` with `createdAt`/`updatedAt`; initialize both in `@PrePersist`, and only update `updatedAt` in `@PreUpdate`. Explain why calling a setter does not immediately invoke `PreUpdate`.

### Exercise 3 — Save Yet `updatedAt` Does Not Change

A service loads a managed entity, calls a setter with the exact old value, and calls `repository.save()`. After commit, `updatedAt` stays the same. Is this necessarily a bug? How should SQL/dirty checking be inspected?

### Exercise 4 — Hibernate Annotations

Compare `@CreationTimestamp` and `@UpdateTimestamp` with JPA callbacks. Do they automatically know the current user? How can they depend on Hibernate version?

### Exercise 5 — Spring Data Auditing

Write an entity with `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy`. Which listener annotation and configuration are required? Where does `AuditorAware` get the actor?

### Exercise 6 — `@LastModifiedDate` on Creation

An application wants `updatedAt = createdAt` at INSERT. If tests show `updatedAt` is null, which configurations/column mappings should be checked?

### Exercise 7 — Actor from Client

A client sends JSON containing `updatedBy="admin"`. Why must this field not be trusted? How should the DTO and server-side auditor be designed?

### Exercise 8 — Background Job

A scheduled job runs without an HTTP user's `SecurityContext`. When auditing `createdBy`/`updatedBy`, which actor should be used? How should job source/correlation ID be identified?

### Exercise 9 — DB Default and INSERT NULL

A column `created_at DEFAULT CURRENT_TIMESTAMP NOT NULL` still raises a NOT NULL violation when Hibernate INSERTs. Why? How does `insertable=false` help?

### Exercise 10 — Trigger and Stale Entity

A PostgreSQL trigger changes `updated_at` after UPDATE. Hibernate returns an entity with the old `updatedAt`. Explain the cause and at least two ways to read the new value.

### Exercise 11 — Bulk HQL

A bulk HQL UPDATE changes the status of 10,000 Orders, yet `updatedAt`/`updatedBy` remain old. Why? Write HQL updating metadata and numeric version with tenant scope.

### Exercise 12 — Native SQL

JDBC code updates `Order` directly. Which annotations are not automatically invoked? Why must version/metadata/tenant predicates be ensured in SQL?

### Exercise 13 — Collection-Only Change

An `OrderLine` is added without updating columns on `Order`. Is `Order`'s `@PreUpdate` guaranteed to run? If business logic requires `order.updatedAt` to change, how should it be designed?

### Exercise 14 — Rollback

`@PostUpdate` ran, then the transaction rolled back. Can the callback be used to send an "order updated successfully" email? What solution is appropriate?

### Exercise 15 — Audit History

A row only has `createdAt/by` and `updatedAt/by`. Can you tell which fields were edited in the past 20 edits? When do you choose Envers/audit table/CDC?

### Exercise 16 — Optimistic Locking

Two nodes update a row nearly simultaneously, and timestamps round to the same millisecond. Why is `updatedAt` insufficient to detect concurrent updates? What role does `@Version` play?

### Exercise 17 — Migration

A 5-year-old table gets `createdAt` added. Why is backfilling everything to `NOW` potentially misleading? Propose a schema and `sourceCreatedAt`/`importedAt` strategy.

### Exercise 18 — Multi-Writer Architecture

Three applications and an ETL job all modify the `orders` table. Should ORM callbacks or DB triggers own `updatedAt`? How must `createdBy`/`updatedBy` be supplied?

### Exercise 19 — Integration Tests

Build a test matrix covering insert, update, no-op, rollback, bulk HQL, native SQL, soft-delete, missing actor, time precision, and optimistic conflicts. Indicate which tests need a real DB.

### Exercise 20 — Designing Ownership

A project uses Spring Data auditing on `updatedAt`, Hibernate `@UpdateTimestamp` on the same field, plus a DB trigger. Analyze the risks and outline how to transition to one clear owner.

### Answer Hints

- **Exercise 1:** `created`/`updated` are persistence metadata; `paidAt` is a business event; `version` is concurrency; `deletedAt` is deletion metadata.
- **Exercise 2:** Callbacks bind to lifecycle/flush, not setter calls.
- **Exercise 3:** Not necessarily; if the entity is not dirty, UPDATE may not run.
- **Exercise 4:** Hibernate annotations populate timestamps, do not resolve actors; depend on provider/version.
- **Exercise 5:** `AuditingEntityListener`, `@EnableJpaAuditing`, `AuditorAware`, and `DateTimeProvider` if needed.
- **Exercise 6:** Check `modifyOnCreate`, nullable mapping, and auditing listener/config.
- **Exercise 7:** Users can spoof it; map only business fields and obtain principal server-side.
- **Exercise 8:** Service account/job identity with clear provenance, not a fake user.
- **Exercise 9:** SQL `INSERT NULL` can override `DEFAULT`; omit the column using proper mapping.
- **Exercise 10:** Trigger runs DB-side; refresh, generated-value mapping, or re-query.
- **Exercise 11:** Bulk bypasses callbacks; explicitly set `updatedAt`/`updatedBy`/`version` and filter tenant.
- **Exercise 12:** Lifecycle callbacks do not run on native SQL; protect metadata, version, and permissions manually.
- **Exercise 13:** Not guaranteed; mark aggregate root dirty or apply an explicit domain policy.
- **Exercise 14:** No; callbacks do not prove commit; use after-commit/outbox.
- **Exercise 15:** No; revision history/audit events are needed if every edit is required.
- **Exercise 16:** Clock precision/skew; `@Version` performs optimistic concurrency checks.
- **Exercise 17:** Fabricates fake history; distinguish `sourceCreatedAt`/`importedAt` and record provenance.
- **Exercise 18:** DB triggers usually cover timestamps better; actors require a trusted context contract.
- **Exercise 19:** DB integration tests verify lifecycle, timestamp precision, triggers, and transactions.
- **Exercise 20:** Multiple owners cause overwrites/stale state; pick one owner, migrate, and test every write path.

---

## Summary

**Creation/modification metadata is an owned data contract**, not merely four columns or one annotation. To get the data right, define:

1. **Semantics:** `createdAt`, `updatedAt`, actor, version, business event time, and audit history are distinct concepts.
2. **Ownership:** JPA callbacks, Hibernate timestamps, Spring Data auditing, or DB defaults/triggers must have clear ownership scopes; never write the same field across multiple layers unintentionally.
3. **Write paths:** Entity dirty checking has callbacks/generators, while bulk HQL, native SQL, ETL, and migrations can bypass the ORM lifecycle. Metadata must be handled across all supported write paths.
4. **Transactions:** `@PreUpdate`/`@PostUpdate` and SQL logs do not prove commit. Data is durable only after a successful transaction; reliable events need after-commit semantics or an outbox.
5. **Security:** Actors come from server authentication, not arbitrary payloads; handle background/async jobs and tenant context transparently.
6. **Verifiability:** Test insert, update, no-op, bulk DML, rollback, triggers, precision, clock skew, and optimistic locking on the target database.

**A consistent ownership policy, safe DTOs, integration tests, and clear migration procedures are worth far more than stacking auditing annotations without knowing how they interact.**
