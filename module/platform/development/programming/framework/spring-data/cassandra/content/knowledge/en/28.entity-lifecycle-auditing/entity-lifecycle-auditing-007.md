# @EnableCassandraAuditing and AuditorAware in Spring Data Cassandra

An application managing orders, approval requests, or business records often needs to answer: **"Who created this record, who modified it last, and when did those changes happen?"** Spring Data Cassandra provides an **entity auditing** mechanism to auto-populate properties such as `createdBy`, `createdAt`, `lastModifiedBy`, and `lastModifiedAt` when saving entities through supported persistence paths.

The two key components are:

- **`@EnableCassandraAuditing`:** enables Spring Data Cassandra's auditing infrastructure.
- **`AuditorAware<T>`:** supplies the actor (*auditor*) identity when the framework processes an entity, typically from Spring Security or a trusted application context.

This lesson belongs to the **Entity Lifecycle and Auditing** chapter of the **SPRING_DATA_CASSANDRA** module. We connect entity mapping, `CassandraRepository`, `CassandraTemplate`, and CQL with auditing; distinguish pre- and post-save timing, new-entity detection, direct CQL bypass risks, background jobs, security, concurrency, TTLs, and integration testing.

> **Scope:** Examples use Java 17+, Spring Data Cassandra, and Spring Security. APIs, constructors, and options may vary across Spring Data versions; check your actual libraries when implementing. Examples assume the `commerce` keyspace already exists; this content does not replace specialized QA review or execution testing.

## 1. What Problem Does Auditing Solve?

A table without auditing fields:

```sql
CREATE TABLE commerce.tasks_by_id (
    task_id uuid PRIMARY KEY,
    tenant_id text,
    status text,
    description text
);
```

After multiple requests update `status`, looking at the current record alone cannot reveal who edited it. We add auditing fields:

```sql
CREATE TABLE commerce.audited_tasks_by_id (
    task_id uuid PRIMARY KEY,
    tenant_id text,
    status text,
    description text,
    created_by text,
    created_at timestamp,
    modified_by text,
    modified_at timestamp,
    version bigint
);
```

In this example, `task_id` is the **partition key** as well as the full primary key. Cassandra queries a specific task via `WHERE task_id = ?`. `tenant_id` is a business attribute and **does not enforce authorization on its own**: in a multi-tenant system, verify caller permissions before returning data; you may also redesign the primary key around tenant based on access patterns.

When a task is created:

| Field | Illustrative Value | Meaning |
| --- | --- | --- |
| `created_by` | `user:alice` | Who created the task. |
| `created_at` | `2026-11-25T09:00:00Z` | When the application recorded creation time. |
| `modified_by` | `user:alice` | Last modifier; may also be populated on creation depending on config. |
| `modified_at` | `2026-11-25T09:00:00Z` | Last modification time per auditing. |
| `version` | Framework-managed value | Used for optimistic locking, **not** a timestamp. |

After a subsequent update by `user:bob`, initial creation values are expected to **stay unchanged**, while `modified_by`/`modified_at` reflect the new operation.

**This is current-record metadata**, not a complete historical log of every change. If you need to inspect every event, who transitioned `NEW → APPROVED`, and why, design a **separate history/event log**.

## 2. The Four Auditing Annotations and Their Roles

Spring Data uses annotations from `org.springframework.data.annotation`:

```java
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
```

| Annotation | Populated Data | Supplied By |
| --- | --- | --- |
| `@CreatedBy` | Actor creating the entity. | `AuditorAware<T>`. |
| `@LastModifiedBy` | Most recent modifying actor. | `AuditorAware<T>`. |
| `@CreatedDate` | Application-determined creation timestamp. | `DateTimeProvider` or auditing default. |
| `@LastModifiedDate` | Last modification timestamp. | `DateTimeProvider` or auditing default. |

**`AuditorAware` does not supply timestamps.** It returns *who* is performing the operation. Dates and times are decided by the auditing infrastructure through a date/time provider; standardize on UTC with a system clock-sync strategy.

Some systems use only `@CreatedDate`/`@LastModifiedDate`, in which case a human auditor is unnecessary. When populating `@CreatedBy`/`@LastModifiedBy`, however, a trusted auditor source is required. Without an auditor, do not expect user fields to populate on their own.

## 3. Enabling Auditing with @EnableCassandraAuditing

Minimal Spring configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration
@EnableCassandraAuditing
public class CassandraAuditingConfig {
}
```

This annotation activates Spring Data's auditing infrastructure for Cassandra persistence callbacks and mapping. It is **not a CQL statement** and does not add columns to your schema.

To specify the bean supplying the actor:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration
@EnableCassandraAuditing(auditorAwareRef = "currentActorAuditor")
public class CassandraAuditingConfig {
}
```

`auditorAwareRef` selects an `AuditorAware` bean by name, which is useful when multiple auditor sources exist in the same application context. Explicit selection avoids ambiguity between web users and service principals.

### 3.1. What @EnableCassandraAuditing Does Not Do

It **does not**:

- Create or `ALTER` Cassandra tables or add `created_by`/`created_at` columns.
- Identify users automatically if the application has not provided an appropriate `AuditorAware`.
- Turn handwritten CQL `UPDATE` statements into audited updates.
- Create triggers on the Cassandra server, audit external clients, or capture all cluster queries.
- Provide cross-partition ACID transactions, optimistic concurrency, or versioning for entities without those mechanisms.
- Store an immutable history of every change.
- Enforce tenant access control or guarantee that the current principal is trustworthy.
- Guarantee that audit dates match Cassandra write timestamps.

This auditing lives **on the Spring application side**. A `cqlsh` script, another worker using the Java driver directly, or a service without auditing enabled can write rows without passing through Spring Data callbacks.

## 4. Building AuditorAware<String> from Spring Security

The `AuditorAware<T>` interface belongs to Spring Data Commons:

```java
import java.util.Optional;
import org.springframework.data.domain.AuditorAware;

public interface AuditorAware<T> {
    Optional<T> getCurrentAuditor();
}
```

Here `T` is **the type of the actor fields on your entity**. If the entity declares `String createdBy` and `String modifiedBy`, `AuditorAware<String>` is the natural fit.

An implementation using Spring Security's `SecurityContextHolder`:

```java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component("currentActorAuditor")
public class SecurityAuditorAware implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return Optional.empty();
        }

        String principalName = authentication.getName();

        if (principalName == null || principalName.isBlank()) {
            return Optional.empty();
        }

        // Pick a stable identifier; this is an illustrative example.
        return Optional.of("user:" + principalName);
    }
}
```

This design makes several key points clear:

1. **Never treat anonymous tokens as authenticated users.**
2. Never use raw data from a request body as the actor.
3. Extract the principal from an authenticated security context.
4. Return `Optional.empty()` when **no** trusted principal exists.
5. Ensure the actor type matches the entity's fields.

**`authentication.getName()` is not necessarily an immutable user ID**: some setups return mutable emails or display names. In production, prefer a **stable subject ID** (e.g., tenant-scoped user ID or IdP `sub`) and a consistent namespace policy such as `user:...` or `service:...`.

### 4.1. Never Use an Unverified Client-Supplied Actor

Unsafe:

```java
// Anti-pattern: client self-reports who modified the record.
String actor = request.getHeader("X-User-Name");
task.setModifiedBy(actor);
repository.save(task);
```

Any client can spoof headers unless protected by a trusted authentication layer/gateway. Read `SecurityContext` after authentication/authorization, or obtain the actor from a verified command.

When multiple actor categories exist (users, services, scheduled jobs), store unambiguous, stable formats:

```text
user:42c8d1...
service:billing-consumer
job:daily-expiration
migration:v2026-11
```

Never write access tokens, passwords, session cookies, or entire JWT claim sets into `modified_by`. Auditing metadata should be minimal, traceable, and free of secrets.

## 5. Mapping an Entity with Auditing Annotations

Java entity for `commerce.audited_tasks_by_id`:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("audited_tasks_by_id")
public class AuditedTask {

    @PrimaryKey("task_id")
    private UUID taskId;

    @Column("tenant_id")
    private String tenantId;

    @Column("status")
    private String status;

    @Column("description")
    private String description;

    @CreatedBy
    @Column("created_by")
    private String createdBy;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @LastModifiedBy
    @Column("modified_by")
    private String modifiedBy;

    @LastModifiedDate
    @Column("modified_at")
    private Instant modifiedAt;

    @Version
    @Column("version")
    private Long version;

    public AuditedTask() {}

    public UUID getTaskId() { return taskId; }
    public void setTaskId(UUID value) { taskId = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public String getDescription() { return description; }
    public void setDescription(String value) { description = value; }

    public String getCreatedBy() { return createdBy; }
    public void setCreatedBy(String value) { createdBy = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }

    public String getModifiedBy() { return modifiedBy; }
    public void setModifiedBy(String value) { modifiedBy = value; }

    public Instant getModifiedAt() { return modifiedAt; }
    public void setModifiedAt(Instant value) { modifiedAt = value; }

    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
}
```

With this schema:

- `taskId` locates the partition directly.
- `@CreatedBy`/`@LastModifiedBy` point to **two distinct columns**.
- `Instant` maps to CQL `timestamp` via standard converters.
- `@Version Long` enables optimistic locking on supported persistence paths while also marking a new entity with an **already-assigned** ID when `version` is `null`.
- Setters are included for completeness in the example; services **should not** manually assign version or audit fields during normal business operations.

### 5.1. @Version Is Not an Auditing Annotation

`@Version` guards concurrent updates using Spring Data Cassandra's optimistic locking/LWT protocol where supported by the API. It **does not** replace `@LastModifiedDate`.

Suppose two requests read task version 4 and try to save two different statuses. You cannot rely on `modifiedAt` to ensure only one wins: application clocks can skew, two requests can hit the same timestamp, and Cassandra reconciles by write timestamp. You need CAS/`@Version`.

### 5.2. Auditing Does Not Grant Edit Permissions

Even if `modifiedBy = user:bob`, Cassandra does not know whether Bob is authorized to update tasks for that `tenant_id`. Authentication and authorization must run **before persistence**; never rely on auditing outcomes to legitimize an unauthorized write.

## 6. Repository Save: Creation and Update Flows

Repository:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface AuditedTaskRepository
        extends CassandraRepository<AuditedTask, UUID> {
}
```

Task service:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class AuditedTaskService {

    private final AuditedTaskRepository tasks;

    public AuditedTaskService(AuditedTaskRepository tasks) {
        this.tasks = tasks;
    }

    public AuditedTask create(String tenantId, String description) {
        AuditedTask row = new AuditedTask();
        row.setTaskId(UUID.randomUUID());
        row.setTenantId(tenantId);
        row.setDescription(description);
        row.setStatus("NEW");

        // Do not populate createdAt/createdBy/version manually.
        return tasks.save(row);
    }

    public AuditedTask changeStatus(UUID taskId, String newStatus) {
        AuditedTask row = tasks.findById(taskId)
            .orElseThrow(() -> new IllegalArgumentException("Not found"));

        // Check tenant permissions and state machine in the business layer.
        row.setStatus(newStatus);

        // Auditing applies when saving through a supported persistence path.
        return tasks.save(row);
    }
}
```

In `create`:

- `taskId` already holds a UUID, while `version = null` using wrapper `Long`; Spring Data applies the appropriate new-state detection metadata.
- `@CreatedBy` receives the actor from `AuditorAware` when the entity is treated as new.
- `@CreatedDate` receives the timestamp from the framework.
- `@LastModified...` fields **may also be populated on creation** depending on `modifyOnCreate`.
- `@Version` is managed by the framework under optimistic-locking semantics; never hardcode an assumed initial version.

In `changeStatus`:

- The entity is **loaded from the DB**, retaining its existing version.
- On save, auditing typically preserves `createdBy`/`createdAt` and updates `modifiedBy`/`modifiedAt`.
- If the version became stale due to another writer, the write can be rejected under the optimistic-locking protocol; never blindly retry with an unconditional `UPDATE`.
- Always use the **entity returned by `save`** for subsequent operations, since mapping/version/callbacks may produce a new object instance.

### 6.1. Auditing Expectations Table

| Operation | `createdBy` / `createdAt` | `modifiedBy` / `modifiedAt` |
| --- | --- | --- |
| Create new entity via repository | Populated if auditor/date providers are available. | May also be populated, depending on `modifyOnCreate`. |
| Update existing entity via repository | Initial creation metadata preserved. | Updated for the write. |
| Save stale entity and LWT rejects it | **Do not assume DB changed**. | Never infer from the in-memory object; re-read DB. |
| Send raw CQL `UPDATE` bypassing mapping | Entity auditing does not run automatically. | Caller must set audit fields explicitly if needed. |
| Client lacks a valid principal | `AuditorAware` may return empty. | Actor may be absent or rejected by the business layer. |

Auditing is not an **automatic guarantee for everything touching Cassandra**. You must audit every write path in your system.

## 7. Configuring Creation/Modification Timestamps and modifyOnCreate

Some applications want:

- `created_at` populated on creation.
- `modified_at` populated on creation as well.
- Or `modified_at` populated only upon **a subsequent edit after creation**.

In `@EnableCassandraAuditing`, `modifyOnCreate` controls whether last-modified fields are set when a new entity is created (per supported API versions). Illustrative configuration:

```java
@Configuration
@EnableCassandraAuditing(
    auditorAwareRef = "currentActorAuditor",
    modifyOnCreate = false
)
public class CassandraAuditingConfig {
}
```

With `modifyOnCreate = false`, `modified_by`/`modified_at` are expected to populate only on updates after creation rather than on the initial insert. If your project uses the default configuration, **do not guess whether modified fields are null on creation**—check your version's configuration and integration tests.

### 7.1. DateTimeProvider and Testable Clocks

When you need to test exact timestamps or standardize clocks, Spring Data auditing supports supplying time through `DateTimeProvider` instead of calling `Instant.now()` directly in services.

Configuration example:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;

@Configuration
public class AuditingTimeConfig {

    @Bean
    Clock auditingClock() {
        return Clock.systemUTC();
    }

    @Bean("auditingDateTimeProvider")
    DateTimeProvider auditingDateTimeProvider(Clock auditingClock) {
        return () -> Optional.of(Instant.now(auditingClock));
    }
}
```

And reference the provider by name on versions supporting `dateTimeProviderRef`:

```java
@Configuration
@EnableCassandraAuditing(
    auditorAwareRef = "currentActorAuditor",
    dateTimeProviderRef = "auditingDateTimeProvider"
)
public class CassandraAuditingConfig {
}
```

**Only one `@EnableCassandraAuditing` configuration bean should enable auditing in a real configuration.** The configuration snippets above are **illustrative alternatives/additions**, not meant to be copied as three separate `@EnableCassandraAuditing` classes into one app. In production, bean names and generic date types must match your running Spring Data API.

### 7.2. Why Use Clock in Tests?

With `Clock.fixed(...)`, tests can assert `createdAt`/`modifiedAt` against a deterministic `Instant`, avoiding flaky millisecond-window assertions.

Remember, though, **the application clock is not Cassandra's clock**. Audit dates can differ from `WRITETIME(column)`, CQL write timestamps, and replica clocks; that is normal when layers are clearly defined.

## 8. When Is AuditorAware Called in the Entity Lifecycle?

Spring Data Cassandra provides entity callbacks and lifecycle hooks. Auditing runs inside the **mapping/persistence path** to populate annotated fields before the entity is translated into a CQL mutation.

```mermaid
sequenceDiagram
    participant API as HTTP/Service
    participant SEC as Authentication context
    participant REPO as Repository/Template
    participant AUD as Auditing callback
    participant DB as Cassandra

    API->>SEC: Authenticate and authorize
    API->>REPO: save(entity)
    REPO->>AUD: Process entity in lifecycle
    AUD->>SEC: AuditorAware.getCurrentAuditor()
    SEC-->>AUD: Optional(actor ID)
    AUD->>AUD: Set created/modified metadata per isNew
    AUD-->>REPO: Enriched entity
    REPO->>DB: INSERT/UPDATE CQL
    DB-->>REPO: Response or error
    REPO-->>API: Entity/result or exception
```

This diagram shows only **conceptual ordering**, not exact callback/event names across every version. Key points to watch:

1. The auditor is resolved **when the entity operation is processed**, not automatically when the HTTP request starts.
2. Audit fields may be populated on the in-memory object **before** Cassandra confirms the write.
3. If the write **fails or times out**, having new metadata on the in-memory object **does not prove the DB committed**.
4. If another converter or custom entity callback edits the same fields, callback ordering can alter the result.
5. CQL statements bypassing entity mapping **do not automatically trigger these callbacks**.

### 8.1. Pre-Write Auditing Metadata Is Not "Saved Successfully"

Scenario:

```text
Service calls repository.save(entity)
→ Auditing assigns modified_by = user:bob
→ Driver sends UPDATE, awaits CL
→ WriteTimeoutException
```

At this point, you must never look at `entity.getModifiedBy()` and claim "Bob's edit saved successfully." The mutation may have applied on some replicas or the response may have been lost. The application needs proper error handling, idempotency, and read reconciliation per business rules.

### 8.2. Event Callbacks Are Not Transaction Hooks

Never use an auditing callback to send emails, charge payments, or publish non-idempotent business events. Retries or repeated callback invocations can cause duplicate side effects, and Cassandra provides no automatic ACID transaction across the database and external systems.

## 9. New-State Detection: An Assigned ID Does Not Mean the Entity Exists

Auditing must distinguish **create** from **update**, making the new-entity detection strategy critical.

Spring Data Commons typically checks:

- Implements `Persistable<ID>` → calls the entity's `isNew()`.
- No `Persistable` but has `@Version` → uses the version field; a wrapper type like `Long` with `null` usually indicates a new entity.
- Neither → inspects ID; `null` typically means new.

Suppose a UUID is pre-assigned:

```java
AuditedTask row = new AuditedTask();
row.setTaskId(UUID.randomUUID());
row.setStatus("NEW");
// version stays null; the framework can detect it as a new entity.
```

If you remove `@Version` while still using pre-assigned IDs, the framework may treat the entity as **not new** even though no row exists in the DB. Auditing may then take the last-modified path instead of setting creation metadata, depending on the API and new-state strategy.

**Therefore, "`createdAt` is missing" is not necessarily an `@EnableCassandraAuditing` misconfiguration.** Before tweaking auditing settings, verify whether the framework views the entity as new or existing.

### 9.1. Persistable.isNew Requires Proper Lifecycle Management

```java
import org.springframework.data.domain.Persistable;
import org.springframework.data.annotation.Transient;

public class ExampleNewState implements Persistable<UUID> {

    @Transient
    private boolean newEntity = true;

    // Illustrative excerpt: full key fields/getters supplied by the entity.
    @Override
    public UUID getId() {
        return id;
    }

    @Override
    @Transient
    public boolean isNew() {
        return newEntity;
    }
}
```

In this snippet, `id` is a field the actual entity must declare and map; the excerpt illustrates only the new-state methods and is **not a complete compilable class**.

If an entity loaded from Cassandra still has `newEntity == true`, auditing can overwrite **created metadata wrongly** on the next save, and persistence may treat it as a creation instead of an update. When choosing `Persistable`, design constructors/callbacks to flip `isNew()` to `false` after hydration or successful save, and integration-test that lifecycle.

**Recommendation:** Do not add `Persistable` when `@Version Long` and default strategies already satisfy your requirements. Two conflicting new/existing signals create hard-to-diagnose bugs.

## 10. Auditing with CassandraTemplate and Repositories vs. Raw CQL

Writes can arrive through many APIs:

| API | Passes Through Entity Mapping/Auditing? | What to Verify |
| --- | --- | --- |
| `CassandraRepository.save(entity)` | Typical entity persistence path. | `isNew`, `@Version`, callbacks, auditor. |
| `CassandraTemplate.insert(entity)` | Supported entity mapping path. | Version and audit fields populated properly. |
| `CassandraTemplate.update(entity)` | Can pass through entity callbacks per API/version. | Verify actual update path and generated CQL. |
| `CassandraTemplate` column-level query/update | Do not assume all APIs emit entity events. | Test exact overload and mapping behavior. |
| `CqlTemplate.execute("UPDATE ...")` | **Does not auto-run entity auditing.** | Bind `modified_by`/`modified_at` yourself if required. |
| `CqlSession.execute(statement)` | **Does not auto-run entity auditing.** | Caller manages actor, timestamp, and CAS. |
| Repository `@Query` with raw CQL `UPDATE` | Do not assume entity callbacks run. | Verify executed statement and audit fields. |
| CQL batches, migration scripts, `cqlsh` | Bypass Spring entity callbacks. | Audit via batch/script protocol explicitly. |

In particular, **`saveAll` is not "transactional auditing."** It does not create a cross-partition ACID transaction or guarantee all entities save atomically together. Every mutation must adhere to Cassandra's retry and consistency rules.

### 10.1. Partial Updates with CqlTemplate

Suppose `PATCH /tasks/{id}/status` updates only `status`. Using raw CQL:

```sql
UPDATE commerce.audited_tasks_by_id
SET status = 'APPROVED'
WHERE task_id = 11111111-1111-1111-1111-111111111111;
```

Entity auditing **does not automatically inject `modified_by`/`modified_at`** into that CQL. An explicit statement does:

```sql
UPDATE commerce.audited_tasks_by_id
SET status = 'APPROVED',
    modified_by = 'user:bob',
    modified_at = '2026-11-25T10:00:00Z'
WHERE task_id = 11111111-1111-1111-1111-111111111111;
```

This sets the audit fields inside the **same mutation**, yet **still does not enforce optimistic concurrency**, because a plain Cassandra update can upsert and overwrite under concurrent writers.

### 10.2. When Entities Use @Version, Direct CQL Must Honor CAS

For versioned entities, a raw `UPDATE` that neither checks nor increments `version` can **break the optimistic locking contract** across the entire application. Use a conditional statement such as:

```sql
UPDATE commerce.audited_tasks_by_id
SET status = 'APPROVED',
    modified_by = 'user:bob',
    modified_at = '2026-11-25T10:00:00Z',
    version = 5
WHERE task_id = 11111111-1111-1111-1111-111111111111
IF version = 4;
```

Here:

- `version = 5` is the new value computed by the client/protocol.
- `IF version = 4` is a **Cassandra LWT condition**.
- Never use `SET version = version + 1` on a regular `bigint` column; that is invalid CQL syntax for regular columns.
- When `[applied] = false`, never report success; reload and handle the conflict.
- On timeout, the outcome is uncertain; never assume the mutation rolled back.

When mixing `@Version` repositories and raw CQL, all writers must agree on how versions advance and audit fields update, or services will observe inconsistent metadata.

## 11. Java Driver Example: Fetching the Auditor Before a Conditional Update

A service can use a Spring-managed `CqlSession` together with the configured `AuditorAware<String>`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.domain.AuditorAware;
import org.springframework.stereotype.Service;

@Service
public class ConditionalTaskUpdater {

    private final CqlSession session;
    private final AuditorAware<String> actorProvider;
    private final Clock clock;

    public ConditionalTaskUpdater(
            CqlSession session,
            AuditorAware<String> actorProvider,
            Clock clock) {
        this.session = session;
        this.actorProvider = actorProvider;
        this.clock = clock;
    }

    public boolean approve(UUID taskId, long expectedVersion) {
        String actor = actorProvider.getCurrentAuditor()
            .orElseThrow(() -> new SecurityException(
                "Cannot audit task modification without an actor"));

        if (expectedVersion == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Version overflow");
        }

        Instant now = Instant.now(clock);

        SimpleStatement statement = SimpleStatement.builder(
                "UPDATE commerce.audited_tasks_by_id " +
                "SET status=?, modified_by=?, modified_at=?, version=? " +
                "WHERE task_id=? IF version=?")
            .addPositionalValues(
                "APPROVED", actor, now,
                expectedVersion + 1,
                taskId, expectedVersion
            )
            .build();

        return session.execute(statement).wasApplied();
    }
}
```

This example illustrates a conditional update requiring a valid actor. Production code must also add:

- Authorization checks confirming the caller can edit the task and tenant **before writing**.
- CL and serial CL tailored to RF and topology.
- Clear distinction between CAS false, timeouts, and driver errors.
- Bounded retries with idempotency reconciliation.
- Never creating a `CqlSession` per request or closing the shared session after an update.
- Consistent versioning rules across all writers.

The takeaway: **`AuditorAware` provides the actor; it does not rewrite raw CQL for you.** Here raw CQL binds `modified_by`/`modified_at` explicitly rather than depending on entity callbacks.

## 12. Multiple AuditorAware Beans and Background Job Identities

Not every mutation comes from an HTTP user. A system may include:

- Users authenticated via Spring Security.
- Message consumer service accounts.
- Daily scheduled jobs.
- Deliberately operated migrations/backfills.

An `AuditorAware` reading only `SecurityContextHolder` may return empty on a background job's thread. **That is not a Cassandra bug**; the job simply has no end-user security principal.

### 12.1. Choosing Actors Deliberately by Workload Type

One design pattern:

```java
public record AuditCommandContext(
    String actorId,
    String operationId,
    String tenantId
) {}
```

The HTTP layer builds `AuditCommandContext` from the **authenticated** principal. The job layer builds `actorId` from managed configuration, e.g., `job:retention-cleanup`. Never accept `actorId` from an untrusted payload and treat it as verified identity.

When auditing relies on `ThreadLocal`:

- Background workers must set an explicit context for execution, or
- Use a separate auditor strategy reading a trusted application context, or
- Bind audit fields explicitly in CQL statements.

Never default to `user:admin` as a fallback whenever no security context exists—that falsifies the audit trail. If business rules require an actor, **reject writes with missing actors** instead of silently faking one.

### 12.2. When Multiple AuditorAware Sources Exist

Two beans such as `webActorAuditor` and `jobActorAuditor` may coexist. Use `auditorAwareRef` to select one explicitly, or build **a composite auditor** with clear precedence rules over trusted contexts.

Never register two separate `@EnableCassandraAuditing` configurations just to switch beans per request: actor selection belongs **inside the provider**, while Spring configuration should avoid duplicate or ambiguous infrastructure beans.

## 13. Async/Reactive: Auditor Timing and Security Context Propagation

This is a frequent source of bugs when moving from synchronous to asynchronous execution.

### 13.1. SecurityContextHolder Is Bound to the Thread

Traditional `SecurityContextHolder` relies on `ThreadLocal`. If code runs on another thread without propagation, `AuditorAware#getCurrentAuditor()` may return `Optional.empty()` or the wrong actor.

Anti-pattern example:

```java
// Do not assume the HTTP thread context propagates to every async callback.
CompletableFuture.runAsync(() -> {
    repository.save(task);
});
```

If the callback runs on a different executor thread, an audit provider reading `SecurityContextHolder` may see no principal. Do not fix this by blindly copying `Authentication` or storing a global static actor; use a **lifecycle-scoped context propagation** strategy with safe thread pools.

Options include:

- Using Spring Security-managed executors to propagate security contexts properly.
- Capturing the authenticated actor ID in an immutable command after checking permissions before the async boundary.
- Using official reactive security contexts in reactive pipelines.
- Writing concurrent request tests to ensure thread reuse never leaks a prior request's actor.

### 13.2. ReactiveAuditorAware Is Not Equivalent to Imperative AuditorAware

With Spring Security + WebFlux, the security context usually travels in the **Reactor Context**, not a fixed `ThreadLocal`. Spring Data Commons provides `ReactiveAuditorAware<T>`, returning a reactive publisher for the actor.

Conceptual example:

```java
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public class ReactiveSecurityAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication())
            .filter(authentication ->
                authentication != null && authentication.isAuthenticated())
            .map(authentication -> "user:" + authentication.getName());
    }
}
```

When using reactive Cassandra auditing, **verify the matching auditing annotation/configuration for your Spring Data Cassandra version**, typically the reactive auditing setup paired with `ReactiveAuditorAware`. Never assume `@EnableCassandraAuditing` with a `ThreadLocal`-based `AuditorAware` can automatically read `ReactiveSecurityContextHolder` inside every publisher.

Always exclude **anonymous principals** in WebFlux as well; in production, filter out unauthenticated actors, use stable IDs, and execute queries only after authorization succeeds.

### 13.3. Subscription Time Differs from Assembly Time

A reactive repository returning a `Mono` may execute CQL only when WebFlux subscribes, **after** the controller method has already returned the publisher. Thus the auditor must be resolvable **when the callback executes**, not just when Java builds the repository call.

Never store a per-request actor in a mutable singleton field like `currentUser` on an `AuditorAware` bean. Overlapping subscriptions will mix identities and attribute one tenant's edits to another user.

## 14. CreatedAt, ModifiedAt, Cassandra Timestamps, and Consistency

Keep four time concepts separate:

| Value | Source | Purpose |
| --- | --- | --- |
| `created_at` | Application auditing / date provider | Records when the app treated the entity as created. |
| `modified_at` | Application auditing / date provider on save | Records the latest modification observed by the app. |
| `WRITETIME(column)` | CQL metadata from Cassandra | Used for replica cell reconciliation, in microseconds. |
| `TTL(column)` | Expiration metadata | Remaining lifetime of a TTL-bound value. |

Example:

```sql
SELECT
    status,
    created_by,
    created_at,
    modified_by,
    modified_at,
    WRITETIME(status) AS status_write_time,
    TTL(status) AS status_ttl
FROM commerce.audited_tasks_by_id
WHERE task_id = 11111111-1111-1111-1111-111111111111;
```

Never assume:

- `modified_at` always equals `WRITETIME(status)`.
- A newer `modified_at` means that mutation automatically "wins" against all other writers.
- Cassandra physically reclaims data the moment `TTL(status)` expires.
- A `LOCAL_ONE` read returning stale state proves the auditing callback failed to run.

### 14.1. Clock Skew and Misleading Timestamps

If two JVMs have skewed clocks, `modified_at` can appear **earlier** than a previous save's timestamp even though the mutation ran later. Audit timestamps aid traceability; they do not replace optimistic locking or event ordering.

When business consistency matters, use `@Version`/LWT or an aggregate version protocol. Never rely on `modifiedAt` alone to decide which state transition wins.

### 14.2. TTL and Tombstones on Audit Fields

When a table sets `default_time_to_live` or writes specify `USING TTL`:

- `created_by`/`created_at` may inherit the mutation's TTL.
- Partial updates touching only `status` leave older audit fields with their original TTLs.
- Full-entity writes with a new TTL may refresh audit fields' lifetimes if included in the mutation.
- Once TTL values expire, tombstones/expiration metadata still carry operational costs until compaction and repair conditions are met.

**Never assume "audit metadata lives forever" if table retention expires it.** If legal or business rules require long-term history, design an audit log with dedicated retention, backups, and access controls.

## 15. Limitations of Automatic Auditing

Automatic auditing typically knows only the **current actor** and **timestamp**. It does not capture:

- Why a user changed status.
- Which fields changed from what prior values to what new values.
- How many prior updates occurred.
- Whether external systems (email/payment) succeeded.
- Who executed a mutation outside Spring Data.
- Whether the user actually held permission for that tenant.

If you need a verifiable, non-overwritable audit trail:

```sql
CREATE TABLE commerce.task_history_by_id_day (
    task_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    actor_id text,
    old_status text,
    new_status text,
    reason text,
    PRIMARY KEY ((task_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

This history table uses a query-driven partition key by task/day and clusters by time/event ID. **It is not created by `@EnableCassandraAuditing`**; the application must write business events and manage idempotency, replay, and consistency between current state and history.

If the current row updates while the history write fails, state diverges. A Cassandra logged batch **does not provide snapshot isolation or ACID transactions across external systems**. Use durable event/outbox/CDC/reconciliation protocols whenever strong audit guarantees are required.

## 16. Testing @EnableCassandraAuditing and AuditorAware

Unit-testing an `AuditorAware` proves how it extracts a principal, yet **does not prove entity mapping or Cassandra callbacks ran**. You need at least one integration test with a Spring context and a real Cassandra instance.

### 16.1. Unit Test With and Without Authentication

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Optional;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

class SecurityAuditorAwareTest {

    private final SecurityAuditorAware auditor =
        new SecurityAuditorAware();

    @AfterEach
    void clearSecurityContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void returnsAuthenticatedPrincipal() {
        SecurityContextHolder.getContext().setAuthentication(
            new TestingAuthenticationToken(
                "alice-42", "not-used", "ROLE_USER"
            )
        );

        assertEquals(
            Optional.of("user:alice-42"),
            auditor.getCurrentAuditor()
        );
    }

    @Test
    void returnsEmptyWhenNoPrincipal() {
        SecurityContextHolder.clearContext();
        assertTrue(auditor.getCurrentAuditor().isEmpty());
    }
}
```

Never let `SecurityContext` leak from one test into the next. Likewise, application executors using thread pools need explicit context cleanup/propagation policies.

### 16.2. Integration Test: Create Then Update

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

@SpringBootTest
class CassandraAuditingIntegrationTest {

    @Autowired
    AuditedTaskRepository tasks;

    @AfterEach
    void clearPrincipal() {
        SecurityContextHolder.clearContext();
    }

    private void authenticate(String user) {
        SecurityContextHolder.getContext().setAuthentication(
            new TestingAuthenticationToken(
                user, "not-used", "ROLE_USER"
            )
        );
    }

    @Test
    void recordsCreatorAndLastModifier() {
        authenticate("alice-42");

        AuditedTask input = new AuditedTask();
        UUID id = UUID.randomUUID();
        input.setTaskId(id);
        input.setTenantId("shop-42");
        input.setStatus("NEW");

        AuditedTask created = tasks.save(input);

        assertEquals("user:alice-42", created.getCreatedBy());
        assertNotNull(created.getCreatedAt());
        assertNotNull(created.getVersion());

        // Re-read to ensure we are testing persisted values.
        AuditedTask loaded = tasks.findById(id).orElseThrow();
        assertEquals("user:alice-42", loaded.getCreatedBy());
        var creationTime = loaded.getCreatedAt();

        authenticate("bob-17");
        loaded.setStatus("APPROVED");
        tasks.save(loaded);

        AuditedTask updated = tasks.findById(id).orElseThrow();

        assertEquals("user:alice-42", updated.getCreatedBy());
        assertEquals(creationTime, updated.getCreatedAt());
        assertEquals("user:bob-17", updated.getModifiedBy());
        assertNotNull(updated.getModifiedAt());
    }
}
```

This test requires:

1. `@EnableCassandraAuditing(auditorAwareRef = "currentActorAuditor")` loaded in the Spring context.
2. `SecurityAuditorAware` bean matching name and type.
3. Table `commerce.audited_tasks_by_id` having all columns with matching types.
4. Working Spring Data mapping/repository and Cassandra `CqlSession`.
5. Unique test UUID with no competing writers.
6. `modifyOnCreate` aligned with expectations (the test asserts modified metadata after update).
7. `@Version` using optimistic locking matching the installed version.

A passing auditing test **still does not prove** correctness under node failures or concurrent writers; write separate tests for LWT and consistency.

### 16.3. Testing with Clock.fixed and Providers

To verify timestamps without relying on system delays:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
    Instant.parse("2026-11-25T09:00:00Z"),
    ZoneOffset.UTC
);
```

Inject this `Clock` into the test context's `DateTimeProvider`; with auditing configured properly, `@CreatedDate`/`@LastModifiedDate` can be asserted against exact `Instant` values.

**Never use `Thread.sleep(1000)` as the sole way to separate `createdAt` and `modifiedAt`**, because tests become sensitive to scheduler jitter and fail to verify whether the right clock source is wired.

### 16.4. Negative Test for Raw CQL

An integration test can:

1. Create a task via the repository under principal `alice`.
2. Execute raw CQL `UPDATE ... SET status='CLOSED' WHERE task_id=?` under principal `bob`.
3. Read back and verify **`modified_by` still holds the old value** when CQL omits the field.
4. Confirm raw CQL does not trigger entity auditing.
5. Run a raw CQL statement binding `modified_by`/`modified_at` and CAS version.
6. Read back to verify the direct-write auditing protocol works.

Do not interpret this result as advice to bypass `@Version` in raw CQL; if the entity uses `@Version`, tests must enforce optimistic locking.

## 17. Troubleshooting: Auditing Missing or Wrong Actor

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `created_by`/`modified_by` always null | Auditing not enabled or missing matching `AuditorAware` bean. | Inspect `@EnableCassandraAuditing`, bean names, logs/context. |
| Dates populated yet actor null | Date provider active, auditor returns empty. | Check authentication and `getCurrentAuditor()`. |
| Created fields missing on new entity | Entity treated as **not new** due to ID/version/`Persistable`. | Check `isNew`, `@Version Long`, and persistence path. |
| Created fields change on update | Unintended mapping/callback or wrong entity state. | Test create/update; inspect actual CQL and new-state detection. |
| Actor is anonymous | Checking only `isAuthenticated` without filtering anonymous tokens. | Exclude `AnonymousAuthenticationToken` or require trusted principals. |
| Actor belongs to another user | `ThreadLocal`/security context leaked across thread pool reuse. | Verify propagation and context cleanup in callbacks/jobs. |
| Auditing skipped on `CqlTemplate.execute` | Raw CQL bypasses entity lifecycle. | Bind audit fields explicitly or use mapping APIs. |
| Audit metadata changed yet write timed out | In-memory fields set before DB ACK. | Reconcile against DB; never judge from RAM objects. |
| Some records lack audit columns | Legacy data or incomplete migration. | Inspect schema, backfill plan, and writer rollout. |
| `LastModifiedDate` populated at creation | `modifyOnCreate` setting. | Verify expectation and version. |
| `createdAt` differs from `WRITETIME(created_by)` | App clock differs from Cassandra write metadata. | Understand both concepts; check clock skew. |
| `@Version` conflicts on raw UPDATE | One writer bypassed version protocol. | Enforce CAS across all write paths. |
| `AuditorAware` empty in WebFlux | Reactive context differs from `ThreadLocal`. | Use version-appropriate reactive auditor/context support. |
| Audit timestamps expire while entity persists | Per-cell TTL or table default TTL. | Query `TTL(column)`; inspect CQL mutations and retention. |
| Ambiguous injection with multiple `AuditorAware` beans | No explicit bean selection. | Use `auditorAwareRef` or a composite provider. |

## 18. Design and Security Checklist

Before enabling auditing in production, verify:

1. **Schema has properly typed audit columns** (`text`, `timestamp`) and a migration plan?
2. **Only the needed auditing configuration exists**, with an explicit `AuditorAware` bean?
3. Are `@CreatedBy`/`@LastModifiedBy` the **same type** as `AuditorAware<T>`?
4. Does the auditor principal use a **stable ID**, rather than a mutable display name or email?
5. How are anonymous or missing authentications handled?
6. Do scheduled jobs/service accounts use a distinct, verifiable actor namespace?
7. Are clients blocked from spoofing `created_by`/`modified_by` via request payloads?
8. Does authentication/tenant authorization run **before persistence**, never relying on auditing for access control?
9. Are new entities detected reliably via `@Version` or `Persistable.isNew()`?
10. Do repositories, templates, direct CQL, and batches share **one consistent auditing policy**?
11. If using `@Version`, do all writers honor the CAS/version protocol?
12. Does async/reactive code propagate **audit/security context at execution time**?
13. Are retries/timeouts treated as **uncertain outcomes**, never automatic rollbacks?
14. Do `created_at`/`modified_at` use consistent UTC clocks and clock-skew policies?
15. Could TTLs/default TTLs cause audit fields to vanish before retention limits?
16. Do you actually need a **separate historical audit trail** beyond the four current-state fields?
17. Do tests verify values **after reading back from Cassandra**, not just in-RAM objects?
18. Is personal data in audit fields protected against unauthorized reads and excessive logging?

## 19. Scenario Exercises

**A — Enabling Auditing.** An entity has `@CreatedBy` and `@LastModifiedBy`, yet values stay null. What are the first three conditions to verify?

**B — AuditorAware Type.** An entity has `String createdBy`, while the provider implements `AuditorAware<Long>`. Are these types compatible? How should they be aligned?

**C — Pre-Assigned ID.** A service assigns a UUID before saving, and the entity has neither `@Version` nor `Persistable`. Why might `@CreatedDate` fail to populate as expected?

**D — Anonymous Actor.** An authentication object has `isAuthenticated()==true` yet represents an anonymous user. Why should `getCurrentAuditor()` never return `user:anonymousUser`?

**E — Raw CQL.** A worker executes `CqlSession.execute("UPDATE ... SET status=?")`. Why does `modified_by` not update automatically even with `@EnableCassandraAuditing`?

**F — Concurrency.** Two users read version 3 and both update status, each getting a `modified_at` timestamp. Why can't auditing timestamps replace optimistic locking?

**G — Timeouts.** Auditing sets `modifiedBy` on the object to Bob, then `repository.save` times out. Can you announce Bob's save succeeded?

**H — Background Jobs.** A scheduler runs without an HTTP `SecurityContext`, so `AuditorAware` returns empty. Should you fall back to `user:admin`? What is better?

**I — WebFlux.** A reactive repository creates a `Mono` on an HTTP thread that is subscribed later. Why can a `ThreadLocal`-based `AuditorAware` fail? What should you do?

**J — createdAt vs. WRITETIME.** Cassandra's `WRITETIME(status)` differs from `modifiedAt`. Is this definitely an auditing bug?

**K — TTL.** A table has a 7-day default TTL. Can you promise `createdBy`/`createdAt` will persist indefinitely?

**L — Audit Trail.** A current record holds created/modified metadata. Can it reveal every change made over two years? What else must be designed?

**M — LWT.** Raw CQL `UPDATE ... IF version=3` returns `[applied]=false`. Should you retry with an unconditional `UPDATE` to "ensure it saves"?

**N — Testing.** Does a unit test mocking the repository to return an entity with `createdBy` populated prove Spring Data's auditing callback runs on real Cassandra?

### Answer Hints

1. `@EnableCassandraAuditing` is enabled, `AuditorAware` bean matches type/name, and **the save path goes through entity mapping/callbacks**; also check `isNew`.
2. No. Match the types, e.g., `AuditorAware<String>` for `String` fields.
3. ID-based new detection can treat the entity as existing. Use `@Version Long` or properly managed `Persistable`.
4. Anonymous tokens do not represent authenticated users; filter anonymous principals to protect actor integrity.
5. Raw CQL skips entity callbacks; bind actor/timestamp directly in the mutation or use mapping APIs.
6. Audit timestamps are not CAS conditions; enforce `@Version`/`IF version=?` per protocol.
7. No. Audit fields may be set before server confirmation; read and reconcile per contract.
8. No. Use a `job:...` identity from a trusted workflow, or reject writes if policy requires an actor.
9. `ThreadLocal` does not follow Reactor Context automatically; use reactive auditing/security context or safe propagation.
10. Not necessarily. Audit dates come from the application while `WRITETIME` is Cassandra metadata with different units and semantics.
11. No. TTL can expire audit fields; use separate retention if long-term storage is required.
12. No. Current-row auditing stores only creator and last modifier; build a history/event log with retention and durable write workflows.
13. No. CAS false indicates a condition conflict; reload and resolve in the state machine rather than bypassing.
14. No. Real integration tests with `@EnableCassandraAuditing`, security context, and Cassandra schema are required.

**Key takeaway:** `@EnableCassandraAuditing` activates metadata population in the **entity persistence lifecycle**; `AuditorAware<T>` identifies **who** performed the action, while `@CreatedDate`/`@LastModifiedDate` record **when** via the time-provider infrastructure. With Spring Data Cassandra, pay close attention to **`isNew`**, **`@Version`**, principal security, raw CQL paths bypassing callbacks, async/reactive contexts, and retry/timeout semantics. The four audit fields describe only the **current** creation/modification state—they never replace an **immutable audit trail** or concurrency/authorization controls.

### Version-Aligned References

- [Spring Data Cassandra — Auditing](https://docs.spring.io/spring-data/cassandra/reference/cassandra/auditing.html)
- [Spring Data Cassandra — Object mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/mapping.html)
- [Spring Data Cassandra — Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)
- [Spring Data Commons — Entity state detection](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html)
- [Spring Security — Authentication and SecurityContextHolder](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Reactive security context](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Apache Cassandra — CQL and conditional updates](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
