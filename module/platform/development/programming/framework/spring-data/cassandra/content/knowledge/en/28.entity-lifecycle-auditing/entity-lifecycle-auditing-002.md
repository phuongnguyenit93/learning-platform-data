# ApplicationEvent and EntityCallback in the Persistence Lifecycle

> **Chapter:** Entity Lifecycle and Auditing  
> **Module:** SPRING_DATA_CASSANDRA — accessing Apache Cassandra via Spring Data entity mapping, repositories, `CassandraTemplate`, and partition-key-scoped CQL.  
> **Objective:** distinguish lifecycle `ApplicationEvent` from `EntityCallback`, pick the right stage to validate/transform entities, implement auditing in the right order, and understand operations that bypass the Spring Data Cassandra mapping lifecycle.

## 1. Scenario: Saving a Device and Auto-Populating Audit Information

An IoT application stores devices in a Cassandra table keyed by `device_id`. When creating or updating a device, the system wants to:

- Normalize the display name: trim leading and trailing whitespace.
- Record the creator/modifier and modification time.
- Log diagnostic information after a successful save.
- Validate data before writing.
- Support repositories, `CassandraTemplate`, and custom CQL statements.

A developer might think of `ApplicationListener<BeforeSaveEvent<DeviceState>>` or an `@EventListener` to trim the name before writing. However, **`BeforeSaveEvent` fires after Spring Data has already built the statement from the entity**, so mutating the Java object at that point does not necessarily change the data persisted.

Spring Data Cassandra provides two related mechanisms with different purposes:

1. **Lifecycle ApplicationEvents**: mapping lifecycle events published through Spring's event infrastructure, useful for observation or lightweight integration.
2. **EntityCallbacks**: hooks with a defined execution order at persistence checkpoints, capable of returning a transformed entity for Spring Data to use in the next step.

**Quick rule of thumb:** if you want to modify the **actual data written**, prefer `BeforeConvertCallback`; if you want to observe save/load/delete operations, consider lifecycle events without treating them as a durable business event source.

## 2. Learning Outcomes

After this lesson, you will be able to:

- Trace the path from `repository.save(entity)` through callbacks, mapping, CQL statement, Cassandra, and lifecycle events.
- Identify the hooks of `AbstractCassandraEventListener`: `onBeforeSave`, `onAfterSave`, `onBeforeDelete`, `onAfterDelete`, `onAfterLoad`, and `onAfterConvert`.
- Write a `BeforeConvertCallback<DeviceState>` with the exact signature `onBeforeConvert(entity, CqlIdentifier tableName)`.
- Explain why `BeforeSaveCallback` receives an already-built `Statement<?>`, and why mutating the entity there does not automatically update the statement.
- Use `@EnableCassandraAuditing`, `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy`.
- Understand the `isNew` risk when a Cassandra entity has a pre-assigned UUID, and why `@Version` or `Persistable` should be considered.
- Compare the behavior of synchronous APIs, reactive APIs, and CQL queries executed directly via `CqlSession`.
- Design integration tests proving data is actually persisted, callbacks run as expected at the intended hook point, and events do not replace reliable event delivery.

## 3. Concepts to Distinguish

| Concept | Where It Lives | Responsibility |
| --- | --- | --- |
| `ApplicationEvent` | Spring Framework | Broadcasts a notification through the application event multicaster |
| `CassandraMappingEvent` | Spring Data Cassandra | Base class for mapping lifecycle events |
| `AbstractCassandraEventListener<T>` | Spring Data Cassandra | Base class registering handlers for events by entity type |
| `EntityCallback<T>` | Spring Data Commons/Cassandra | Hook invoked at a specific checkpoint; can return a modified entity |
| `BeforeConvertCallback<T>` | Cassandra EntityCallback | Transforms an entity **before** building the CQL statement |
| `BeforeSaveCallback<T>` | Cassandra EntityCallback | Receives entity and statement **after** mapping to a statement |
| `AuditingEntityCallback` | Spring Data Cassandra | Populates auditing fields at the before-convert step |
| `CassandraRepository` | Spring Data | Repository API, typically routed through mapping/template mechanisms |
| `CassandraTemplate` | Spring Data Cassandra | Mapping API for insert/update/select/delete |
| `CqlTemplate`/`CqlSession` | CQL/driver | Low-level CQL execution; does not automatically trigger the full entity lifecycle |

The words **event** and **callback** are not synonymous. Events notify listeners to observe; callbacks return a value so the pipeline continues with that result. This is a fundamental distinction for ensuring entities are modified at the right stage.

## 4. Preparing a Partition-Key-Driven Schema

The example uses a small table for looking up devices by ID:

~~~sql
-- The telemetry keyspace must exist and replication must be
-- configured per environment; do not use lab RF=1 in production.
CREATE TABLE IF NOT EXISTS telemetry.device_state_by_id (
    device_id     uuid PRIMARY KEY,
    display_name  text,
    firmware      text,
    created_at    timestamp,
    updated_at    timestamp,
    created_by    text,
    updated_by    text,
    version       bigint
);
~~~

`device_id` is the partition key. Every single-device query supplies this value so Cassandra routes directly to the partition. Lifecycle events cannot substitute for query-driven table design; if you need to filter by `firmware` across all devices, you need an appropriate read model/index rather than adding an event listener or scanning the whole table.

The `version` column is used in the auditing example with Spring Data optimistic locking. It supports distinguishing new vs. existing entities while carrying its own overhead and update semantics; if the application does not need optimistic locking, consider `Persistable` and tested new-state tracking.

**Note:** DDL examples are not auto-generated from Java classes. Create tables via migrations before startup and verify `UUID`/`Instant`/`Long` compatibility with Cassandra.

## 5. Java Entity: Mapping and Auditing Metadata

~~~java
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

@Table("device_state_by_id")
public class DeviceState {

    @PrimaryKey("device_id")
    private UUID deviceId;

    @Column("display_name")
    private String displayName;

    @Column("firmware")
    private String firmware;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @LastModifiedDate
    @Column("updated_at")
    private Instant updatedAt;

    @CreatedBy
    @Column("created_by")
    private String createdBy;

    @LastModifiedBy
    @Column("updated_by")
    private String updatedBy;

    @Version
    private Long version;

    public DeviceState() { }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }

    public String getFirmware() { return firmware; }
    public void setFirmware(String value) { firmware = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }

    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant value) { updatedAt = value; }

    public String getCreatedBy() { return createdBy; }
    public void setCreatedBy(String value) { createdBy = value; }

    public String getUpdatedBy() { return updatedBy; }
    public void setUpdatedBy(String value) { updatedBy = value; }

    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
}
~~~

In Cassandra applications, UUID keys are typically generated **before** saving. Do not pass a `null` ID expecting Cassandra to auto-generate a UUID. Without a reliable new-entity detection strategy, auditing may treat an object already carrying an ID as an existing entity, breaking `createdAt` and `createdBy`.

`@Version Long` is one option that bases `isNew` on a null version at creation while enabling optimistic locking. You must check the generated CQL/LWT statements and the cost of optimistic locking on a real cluster—do not add `@Version` solely to fix an audit test without evaluating performance.

## 6. Timeline of the Persistence Lifecycle

A typical `repository.save(entity)` passes through a mapping pipeline corresponding to `CassandraTemplate`. Conceptual diagram:

~~~mermaid
flowchart TD
    A["Repository / CassandraTemplate saves entity"] --> B["BeforeConvertCallback + auditing"]
    B --> C["Map entity to INSERT/UPDATE Statement"]
    C --> D["BeforeSaveEvent and BeforeSaveCallback"]
    D --> E["Execute statement on Cassandra"]
    E --> F["AfterSaveEvent / post-save handling"]
    F --> G["Return result to caller"]
~~~

Events and callbacks may have distinct emission points, and exact ordering depends on the API and version. In Spring Data Cassandra, documentation notes that lifecycle events are published **before** the corresponding entity callbacks; therefore, understand clearly that `BeforeSaveEvent` occurs **after the statement has been built**, not "before mapping."

Keep these two concepts separate:

- **Before convert:** the entity can still be modified to change the values going into the statement.
- **Before save:** the statement is already formed; merely modifying the entity does not automatically re-map the statement.

This is the single most important principle when designing normalization, validation, and auditing.

## 7. Spring Data Cassandra ApplicationEvents

An `AbstractCassandraEventListener<DeviceState>` can override these hooks:

| Hook | When It Fires | Example Use |
| --- | --- | --- |
| `onBeforeSave` | Before actual insert/update, **after statement creation** | Log/inspect statement metadata or metrics |
| `onAfterSave` | After the template completes the save step | Observe outcome/record lightweight metrics |
| `onBeforeDelete` | Before delete command via template | Log deliberate deletion audit details |
| `onAfterDelete` | After the delete step via template | Deletion metrics; do not treat as a transaction hook |
| `onAfterLoad` | After fetching a row from Cassandra, before converting to POJO | Observe read volume |
| `onAfterConvert` | After converting a row into a Java object | Inspect mapped entity state |

Lifecycle mapping events primarily target **root-level types**; do not assume separate events fire for every nested object/UDT inside an aggregate root. Event frequency can also be very high when reading many rows, adding overhead if listeners do heavy work.

**Do not assume every `CassandraTemplate` method emits the full set of save events.** Direct CQL updates, `Query + Update`, custom statements, and different template overloads may have different hook coverage. Test the exact API path your application uses.

## 8. Writing a Listener to Observe ApplicationEvents

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.cassandra.core.mapping.event.AbstractCassandraEventListener;
import org.springframework.data.cassandra.core.mapping.event.AfterSaveEvent;
import org.springframework.data.cassandra.core.mapping.event.BeforeSaveEvent;
import org.springframework.stereotype.Component;

@Component
public class DeviceStateEventListener
        extends AbstractCassandraEventListener<DeviceState> {

    private static final Logger log =
        LoggerFactory.getLogger(DeviceStateEventListener.class);

    @Override
    public void onBeforeSave(BeforeSaveEvent<DeviceState> event) {
        DeviceState source = event.getSource();
        log.debug("About to save device {}, version={}",
            source.getDeviceId(), source.getVersion());
    }

    @Override
    public void onAfterSave(AfterSaveEvent<DeviceState> event) {
        DeviceState source = event.getSource();
        log.debug("Save completed for device {}",
            source.getDeviceId());
    }
}
~~~

This listener only observes. Avoid logging sensitive payloads, tokens, or full user data. Hooks should stay lightweight and never block threads for long.

**Do not use `onAfterSave` to claim Cassandra has synchronized every replica or committed a multi-table transaction.** Cassandra write consistency only confirms acknowledgment per CL; other replicas may not have converged yet. Spring events are signals from the **client-side pipeline**, not durable cluster event logs.

## 9. Why Mutating an Entity in BeforeSaveEvent Is Error-Prone

Suppose code does this:

~~~java
@Override
public void onBeforeSave(BeforeSaveEvent<DeviceState> event) {
    DeviceState state = event.getSource();
    state.setDisplayName(state.getDisplayName().trim());
}
~~~

The code looks reasonable because the hook is named "BeforeSave." However, Spring Data Cassandra has already converted the entity into a statement **before** emitting this event. Modifying `state` here may mutate the Java object **without updating the values bound in CQL**.

As a result, this can happen:

~~~text
Input data:            "  Warehouse A  "
Built statement:       "  Warehouse A  "
Listener mutates Java object to: "Warehouse A"
Persisted data:        "  Warehouse A  "   (still has whitespace)
~~~

This bug is hard to spot when tests inspect only the object after `save` instead of reading the row back from Cassandra.

To normalize values **before mapping**, use `BeforeConvertCallback`. To inspect a concrete CQL statement, `BeforeSaveCallback` can be used to **inspect**, keeping in mind it does not automatically re-map the entity.

## 10. EntityCallback: Ordered Synchronous Hooks

`EntityCallback` lets code return a modified entity or a new object at checkpoints. Spring Data invokes callbacks in a defined order within the synchronous pipeline; the reactive path provides corresponding interfaces.

For Cassandra, officially documented callbacks include:

| Callback | Core Signature | Meaning |
| --- | --- | --- |
| `BeforeConvertCallback<T>` | `T onBeforeConvert(T entity, CqlIdentifier tableName)` | Modify entity **before** statement construction |
| `BeforeSaveCallback<T>` | `T onBeforeSave(T entity, CqlIdentifier tableName, Statement<?> statement)` | Receives entity and generated statement; mutating entity does not update statement |
| `AuditingEntityCallback` | `Object onBeforeConvert(Object entity, CqlIdentifier tableName)` | Populates created/modified metadata |
| `ReactiveBeforeConvertCallback<T>` | Returns `Publisher<T>`/`Mono<T>` per reactive API | Hook on the reactive execution chain |
| `ReactiveBeforeSaveCallback<T>` | Returns a reactive publisher per reactive API | Hook before executing statement in a reactive flow |

Do not infer from another module's interface names that Cassandra necessarily has `AfterSaveCallback` or `AfterConvertCallback` with identical semantics. Cassandra's own documentation should be your source of truth.

**Unlike event publishing**, which depends on `ApplicationEventMulticaster`, entity callbacks are designed to run sequentially and pass the returned entity downstream, making them better suited for data transformation.

## 11. Using BeforeConvertCallback to Normalize Data

Example normalizing names and validating length before Spring Data constructs the statement:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import org.springframework.core.annotation.Order;
import org.springframework.data.cassandra.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(50)
public class NormalizeDeviceName
        implements BeforeConvertCallback<DeviceState> {

    @Override
    public DeviceState onBeforeConvert(
            DeviceState entity, CqlIdentifier tableName) {

        if (entity.getDeviceId() == null) {
            throw new IllegalArgumentException(
                "deviceId is required");
        }

        String raw = entity.getDisplayName();
        if (raw != null) {
            String normalized = raw.strip();
            if (normalized.length() > 120) {
                throw new IllegalArgumentException(
                    "displayName is too long");
            }
            entity.setDisplayName(normalized);
        }

        return entity;
    }
}
~~~

Here:

1. The hook runs **before the entity is converted into a CQL statement**.
2. `entity.setDisplayName(normalized)` affects the value Spring Data writes.
3. `return entity` is part of the callback contract.
4. `@Order(50)` runs before the auditing callback, which has order `100` in current Cassandra documentation; verify against your actual version if strict ordering matters.
5. Validation must also be enforced on direct CQL paths if the system has DAOs using `CqlSession` outside entity mapping.

For immutable entities, instead of mutating in place, the callback can return a **copy** with the normalized field if your project's mapping supports that pattern. Do not assume setters exist on records or immutable objects.

## 12. BeforeSaveCallback: The Statement Is Already Built

Exact signature of the Cassandra callback:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Statement;
import org.springframework.data.cassandra.core.mapping.event.BeforeSaveCallback;
import org.springframework.stereotype.Component;

@Component
public class DeviceStatementInspector
        implements BeforeSaveCallback<DeviceState> {

    @Override
    public DeviceState onBeforeSave(
            DeviceState entity,
            CqlIdentifier tableName,
            Statement<?> statement) {

        if (statement == null) {
            throw new IllegalStateException("Statement missing");
        }

        // Inspection only; do not assume modifying entity here
        // will update values already mapped into the statement.
        return entity;
    }
}
~~~

`Statement<?>` is the statement already constructed from the entity. If the callback calls `entity.setDisplayName(...)` here, the statement is **not automatically regenerated**.

You can use this hook to inspect statement properties or emit metrics, while avoiding:

- Relying on `statement.toString()` as a complete CQL representation with exact bound values.
- Reading/logging sensitive values.
- Executing additional queries continuously, adding network I/O to every write.
- Modifying statements in ways unsupported by the API contract.
- Triggering non-idempotent side effects when callers retry.

To ensure normalization is persisted, use `BeforeConvertCallback` or a service-layer validation step before `save`, and read data back to prove it.

## 13. Comparing Event Listeners and Entity Callbacks

| Criterion | ApplicationEvent | EntityCallback |
| --- | --- | --- |
| API Style | Spring application event/listener | Callback interface bound to entity type |
| Strongest Use Case | Observation, logging, lightweight integration | Mutating/validating entity at hook points |
| Ordering | Depends on multicaster and listener config | Ordered in the pipeline; supports `@Order`/`Ordered` |
| Asynchronous Execution | Can be async if multicaster uses an executor | Separate sync/reactive contracts running inside the processing chain |
| Returns Modified Entity | Not the primary contract of events | Yes; caller uses the entity returned by the callback |
| Before Mapping | Do not rely on `BeforeSaveEvent` for this | Use `BeforeConvertCallback` |
| After Mapping | `BeforeSaveEvent`, `AfterSaveEvent` | `BeforeSaveCallback` receives the statement |
| Fired on Low-Level CQL? | Not by default | Not by default |
| Suitable as a Durable Event Log? | **No** | **No** |

If the goal is controlling persisted data, callbacks are the clearer choice. If you only need telemetry/logging, event listeners can fit, within their cost and ordering constraints.

## 14. Ordering of Callbacks and Auditing

According to current Spring Data Cassandra documentation:

- `AuditingEntityCallback` implements `BeforeConvertCallback` at **order 100**.
- `BeforeConvertCallback` and `BeforeSaveCallback` normally default to `Ordered.LOWEST_PRECEDENCE` unless another order is declared.
- `@Order` or implementing `Ordered` can control ordering.
- Corresponding mapping events are published before EntityCallbacks per the documentation, though you should never rely on asynchronous listener order to mutate state.

Example:

~~~text
@Order(50) NormalizeDeviceName
    ↓
order 100 AuditingEntityCallback
    ↓
other BeforeConvertCallbacks (if any, in order)
    ↓
Map entity -> Statement
    ↓
BeforeSaveEvent / BeforeSaveCallback
    ↓
Execute CQL
~~~

Choosing order 50 has a clear reason: auditing sees the normalized entity before writing metadata.

**This does not mean every callback runs exactly once in all situations.** An HTTP request can retry `save`; an ORM/reactive layer or subscription can execute again; callers may also save multiple times. Keep callback logic idempotent and never depend on "called strictly once system-wide."

## 15. Enabling Cassandra Auditing

Spring Data Cassandra supports annotation-based auditing:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;
import org.springframework.data.domain.AuditorAware;

@Configuration
@EnableCassandraAuditing(auditorAwareRef = "auditorProvider")
public class CassandraAuditConfiguration {

    @Bean
    public AuditorAware<String> auditorProvider() {
        // Demo value to show created_by/updated_by fields.
        // Production must use identity from an authenticated auth context.
        return () -> java.util.Optional.of("system-demo");
    }
}
~~~

When an entity has `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy`, the auditing infrastructure can populate metadata at **before-convert**, provided new vs. existing detection works accurately.

`@EnableCassandraAuditing` also offers options such as `setDates`, `modifyOnCreate`, and `dateTimeProviderRef`. Because `modifyOnCreate` typically defaults to true, a new entity may get both created and lastModified fields populated upon creation. If your product requires `updatedAt` to appear only on the second edit, configure the policy accordingly and test it.

Do not let `createdBy` and `updatedBy` rely on self-reported usernames from HTTP clients when authentication exists; extract the principal from your security layer or a trusted service identity.

## 16. AuditorAware Retrieving the Right Actor

In servlet-based Spring Security applications, the provider can read the authenticated principal:

~~~java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public final class SecurityAuditorAware
        implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null ||
                !authentication.isAuthenticated()) {
            return Optional.empty();
        }

        String principalName = authentication.getName();
        return Optional.ofNullable(principalName);
    }
}
~~~

This is only an illustration: an anonymous token can still be marked authenticated in some Spring Security setups. Real applications must exclude anonymous principals and define behavior for system/batch jobs.

If using **reactive Spring WebFlux**, do not use `ThreadLocal`-based `SecurityContextHolder` as a default cross-thread solution. Use `ReactiveAuditorAware` with Reactor context/security integration.

Do not dump full access tokens, unnecessary personal emails, or PII into `created_by`. Use a stable actor ID or service account ID aligned with retention and data governance policies.

## 17. Cassandra Does Not Auto-Generate IDs and Its Effect on Auditing isNew

With Cassandra, applications usually generate UUIDs before inserting:

~~~java
DeviceState state = new DeviceState();
state.setDeviceId(java.util.UUID.randomUUID());
state.setDisplayName("Warehouse A");

repository.save(state);
~~~

Without `@Version` or a reliable `Persistable.isNew()` strategy, Spring Data Commons defaults may use the ID to determine newness. Since the ID is already non-null, the object may be treated as **not new**, preventing `@CreatedDate`/`@CreatedBy` from working as expected.

There are two approaches:

1. **Optimistic locking with `@Version`:** a null version indicates a new entity; version is managed on save while guarding against concurrent updates.
2. **`Persistable<UUID>`:** provides `isNew()` accurately maintained across the lifecycle; transient state fields must be marked `@Transient`.

Avoid making `isNew() { return true; }` permanently: every subsequent save would be treated as creation, corrupting audited timestamps. When an entity is loaded from Cassandra and saved again, ensure the `isNew` state is properly updated.

With `@Version`, optimistic locking is typically backed by LWT/conditional writes, adding overhead compared to plain upserts. Check benchmarks for your Spring Data Cassandra version and device write SLOs before choosing it.

## 18. Auditing Is Not an Immutable History of Every Operation

`created_at`/`updated_at` and `created_by`/`updated_by` are **current-state metadata** on the entity. They do not automatically store a permanent record for each mutation.

Example:

~~~text
10:00 device created:
  created_by = alice
  updated_by = alice

10:05 bob updates firmware:
  created_by = alice
  updated_by = bob

10:15 carol updates displayName:
  created_by = alice
  updated_by = carol
~~~

After the final update, the main table reflects only the latest metadata. If business rules require knowing **who changed what, before/after values, and when**, design a separate audit history/event log table with appropriate retention, idempotency, and access controls.

Cassandra has TTLs, tombstones, replication, and consistency. `updated_at` is a business timestamp in a column; it is not necessarily equal to Cassandra's cell **writetime** or the instant every replica converges.

**Do not treat auditing annotations as a tamper-proof compliance audit log.** Auditing requirements call for durable storage, retention, immutability controls, reconciliation, and dedicated recovery procedures.

## 19. Asynchronous ApplicationEvent: Ordering and Mutation Risks

Spring uses `ApplicationEventMulticaster` to publish events. If the multicaster is configured with an async `TaskExecutor` or listeners run asynchronously, handlers can execute on another thread at unpredictable times relative to the persistence pipeline.

Dangerous example:

~~~text
Thread A:
  map DeviceState -> Statement
  publish BeforeSaveEvent
  execute CQL

Thread B:
  BeforeSaveEvent listener
  mutate state.displayName
~~~

There is no guarantee Thread B finishes mutating **before** Thread A executes the statement. Even with synchronous listeners, by the time `BeforeSaveEvent` is fired, the statement has already been generated.

Consequences:

- Do not use async `ApplicationEvent` listeners to validate required data before save.
- Do not use listeners to generate UUIDs/keys or auditing timestamps needed in the statement.
- Do not rely on event ordering across multiple listeners to enforce business invariants.
- Do not trigger non-idempotent side effects without accounting for retries and timeouts.

Use `BeforeConvertCallback` for mutations that must stay synchronous with statement construction. Use event listeners for observation—especially lightweight metrics/logs; when reliable async workflows are needed, use a proper message log or outbox architecture.

## 20. Reactive EntityCallback and Reactive Cassandra

Spring Data Cassandra separates **synchronous** and **reactive** callbacks. When using reactive persistence APIs, synchronous callbacks do not automatically run in all cases; reactive interfaces like `ReactiveBeforeConvertCallback<T>` are required.

Conceptual example:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import org.springframework.data.cassandra.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class ReactiveDeviceNormalizer
        implements ReactiveBeforeConvertCallback<DeviceState> {

    @Override
    public Mono<DeviceState> onBeforeConvert(
            DeviceState entity, CqlIdentifier tableName) {

        if (entity.getDisplayName() != null) {
            entity.setDisplayName(entity.getDisplayName().strip());
        }

        return Mono.just(entity);
    }
}
~~~

Reactive callbacks execute within the publisher's lifecycle, typically **upon subscription**. If a `Mono` is subscribed to multiple times, the pipeline may run multiple times and re-invoke the callback.

Do not block a reactive callback to make synchronous HTTP/CQL calls, as doing so can stall the event loop. If asynchronous interaction is genuinely needed, keep it inside the reactive chain with explicit timeouts, error handling, and context propagation.

For reactive auditing, use `ReactiveAuditingEntityCallback` and `ReactiveAuditorAware` rather than copying a servlet `ThreadLocal` provider.

## 21. CqlSession and Raw CQL Bypass the Entity Lifecycle Mapping

Spring Data lifecycle callbacks apply when operations pass through the corresponding **mapping/template pipeline**. If code calls the driver directly:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;

public final class RawDeviceWriter {
    private final CqlSession session;

    public RawDeviceWriter(CqlSession session) {
        this.session = session;
    }

    public void updateFirmware(java.util.UUID id, String firmware) {
        var ps = session.prepare(
            "UPDATE telemetry.device_state_by_id "
          + "SET firmware = ? WHERE device_id = ?");
        session.execute(ps.bind(firmware, id));
    }
}
~~~

The driver receives only CQL and bound values; it does not turn `RawDeviceWriter` into a Spring Data entity save. Consequently:

- `NormalizeDeviceName` does not run automatically.
- Auditing callbacks do not auto-populate `updated_at` and `updated_by`.
- `AfterSaveEvent<DeviceState>` is not automatically emitted just because CQL wrote a matching row.
- Validation logic must be enforced in the service/DAO or a shared domain component.
- Consistency, timeouts, retries, TTL, and idempotency must be controlled per contract.

**Watch your query shape:** the CQL example on the demo table includes the partition key `device_id`, making it valid; for composite-key tables, bind all required components and never use `ALLOW FILTERING` to "patch" a key-incomplete mutation.

## 22. Query + Update Is Not Necessarily Equivalent to save(entity)

When using `CassandraTemplate`, there are multiple update paths:

~~~java
template.insert(deviceState);
template.update(deviceState);

template.update(query, update, DeviceState.class);
~~~

These paths can go through different execution branches. `update(query, update, ...)` can operate directly on the specified columns without having a **complete domain entity** to pass through callbacks like `save(entity)`.

Therefore, do not assume:

~~~text
"Every Cassandra update automatically calls BeforeConvertCallback,
so audit updated_at is always populated."
~~~

Instead:

- Identify the exact API each service uses.
- Write integration tests for that exact API, verifying the persisted fields.
- For partial updates, specify `updated_at`/`updated_by` mutations intentionally if callbacks do not participate.
- Do not call `repository.save(entity)` just to "trigger auditing" when a PATCH API must preserve omitted columns. Full-entity saves can have different null/tombstone semantics.

Events and callbacks are **contracts of a specific API path**, not database triggers for every CQL mutation.

## 23. Read Lifecycle: AfterLoadEvent and AfterConvertEvent

When reading entities through `CassandraTemplate` mapping methods:

~~~text
SELECT from Cassandra
  ↓
Row returned
  ↓
AfterLoadEvent
  ↓
Map row -> DeviceState
  ↓
AfterConvertEvent
  ↓
Return DeviceState to caller
~~~

`AfterLoadEvent` fires once a row has been retrieved but before conversion into an entity. `AfterConvertEvent` fires after mapping, suitable when listeners need to observe the constructed Java object.

If a page contains 10,000 rows, events/listeners can fire once per row. Logging entire objects or calling external services inside every `onAfterConvert` easily causes N+1 I/O and spikes p99 latency.

Do not modify persisted state just to compute display fields inside a read event while expecting Cassandra to save them automatically. If you need computed UI fields, build them in DTO mapping, the service layer, or an appropriate projection.

## 24. Delete Lifecycle: BeforeDeleteEvent and AfterDeleteEvent

Cassandra deletes work via tombstones rather than immediate physical erasure. With template entity deletion:

~~~text
CassandraTemplate.delete(...)
    ↓
BeforeDeleteEvent
    ↓
Execute DELETE CQL
    ↓
AfterDeleteEvent
~~~

The after-delete event does not mean tombstones have been compacted/purged or synced to every replica. It merely reflects an API/statement milestone under the active consistency level.

If the business requires retaining an audit event on deletion, an `AfterDeleteEvent` listener writing to another system **does not form an atomic transaction** with the CQL DELETE. If Cassandra deletes successfully yet the listener fails or the process is killed, the audit record may be missing. If the listener writes first and DELETE fails, an inaccurate "deleted" audit record may remain.

Solutions should consider durable event logs, supported command/audit outbox workflows, and reconciliation rather than relying on an in-memory listener.

## 25. Do Not Confuse ApplicationEvent with Reliable Domain Events

Lifecycle `ApplicationEvent`s are internal notifications of the mapping process; they are not automatically delivered to Kafka, RabbitMQ, or persisted durably if the process crashes.

Dangerous example:

~~~java
@Override
public void onAfterSave(AfterSaveEvent<DeviceState> event) {
    externalGateway.sendDeviceUpdated(event.getSource());
}
~~~

If `externalGateway` is slow, fails, or succeeds before the client times out and retries, behavior can diverge from expectations:

- Users see a successful save while the message never arrives.
- Messages can be sent twice.
- Downstream consumers may process duplicates without idempotency keys.
- Listener side effects increase API latency and error rates.
- Spring Events provide no replay after a service restart.

For critical data, one approach is writing **domain events to a durable source** with idempotent projectors/consumers. Cassandra does not provide ACID transactions spanning Kafka and multiple Cassandra partitions; you must design retries, deduplication, reconciliation, and partial failure handling.

## 26. Idempotency of Callbacks and Event Listeners

A normalization callback using `strip()` is an idempotent operation:

~~~text
"  Warehouse A  " -> "Warehouse A"
"Warehouse A"     -> "Warehouse A"
~~~

If the callback runs repeatedly, the result stays identical. By contrast, the following actions are typically non-idempotent:

- Incrementing a counter every time `BeforeConvertCallback` runs.
- Generating a new event UUID on every save/retry.
- Sending emails/notifications from `onAfterSave` without deduplication.
- Writing an audit history record without a stable event ID.
- Generating a random timestamp inside a callback so retries alter mutation ordering.

Cassandra relies on write timestamps and replica conflict resolution. When retrying a CQL mutation, a client timeout does not mean the previous write failed. Therefore, lifecycle side effects require an **idempotency policy**, not merely placing them inside an "after" hook.

## 27. Testing: Verify Persisted Data, Not Just Java Objects

To verify that `BeforeConvertCallback` truly normalizes names, write and then read back from Cassandra.

Suppose the repository is:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceStateRepository
        extends CassandraRepository<DeviceState, UUID> {
}
~~~

Integration test template (assuming schema and test Cassandra are prepared):

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DeviceStateLifecycleIT {

    @Autowired
    DeviceStateRepository repository;

    @Test
    void beforeConvertNormalizationIsPersisted() {
        DeviceState state = new DeviceState();
        UUID id = UUID.randomUUID();
        state.setDeviceId(id);
        state.setDisplayName("  Warehouse A  ");

        repository.save(state);

        DeviceState loaded =
            repository.findById(id).orElseThrow();

        assertThat(loaded.getDisplayName()).isEqualTo("Warehouse A");
    }
}
~~~

Use Testcontainers or a dedicated integration test cluster with production-like schema/migrations. Never use a mocked `CassandraRepository` to conclude that Spring Data actually invokes your callback.

**Note:** because the example entity includes `@Version`, the test requires Cassandra infrastructure/version supporting optimistic locking and a table with the matching `version` column. If your project does not use `@Version`, substitute a verified new-state tracking strategy.

## 28. Testing: Why BeforeSave Is Insufficient to Mutate the Statement

An important test pairs two callbacks:

1. `BeforeConvertCallback` replaces `displayName` with the normalized value.
2. `BeforeSaveCallback` tries to change `displayName` to a different string **after** the statement has been created.

Logic illustration:

~~~text
Input:            "  Warehouse A  "
BeforeConvert:    "Warehouse A"
Statement:        display_name="Warehouse A"
BeforeSave:       entity.displayName="Warehouse B"

Direct Cassandra read:
  display_name = "Warehouse A" (if the callback only mutated the object)
~~~

This test illustrates why an API returning a Java object with `Warehouse B` does not prove persistence holds `Warehouse B`. The proper assertion is **reading the row back from the database** or inspecting the CQL/bound values through safe driver mechanisms.

Do not intentionally deploy broken test callbacks into production; keep them in isolated test fixtures and remove them from context afterward.

## 29. Testing: Created/Modified Auditing and isNew

Test matrix:

| Scenario | Expectation to Verify |
| --- | --- |
| Create with pre-assigned UUID and null version | `createdAt`/`createdBy` populated; version managed |
| Re-save entity that already has a version | `createdAt` preserved; `updatedAt`/`updatedBy` reflect the new actor |
| Save with stale version due to concurrent update | Optimistic locking handles conflict properly instead of silently overwriting |
| Read entity then save again | Newness is not mistaken for creation |
| Unauthenticated execution | Actor falls back to system identity per policy or auditing field absent; never spoofed |
| Async/reactive save | Matching provider/callback runs; actor context is not lost |
| Raw `CqlSession` UPDATE | Do not assume auditing callbacks run automatically |
| Partial `Query + Update` | Verify explicitly whether auditing fields are written |
| Retry of the same mutation | Does not emit unintended duplicate audit events |
| Delete via raw CQL | Do not expect Spring mapping events to fire |

If production uses multiple write paths, test **each path** rather than a single happy-path `repository.save`. Tests should assert database state in Cassandra, not just mock callback invocations.

## 30. Testing: Recording Lifecycle Events and Ordering

You can use a test-only listener storing event markers in a **test-isolated** in-memory collection, then assert observed stages:

~~~text
BeforeConvertCallback
BeforeSaveEvent
BeforeSaveCallback
AfterSaveEvent

Read:
AfterLoadEvent
AfterConvertEvent
~~~

Events and callbacks do not necessarily cover every overload/API, and exact ordering must be verified against your Spring Data Cassandra version. Do not write tests relying on the completion order of **asynchronous event listeners**, as executors can interleave execution.

To test ordering reliably:

- Use only a synchronous event multicaster in ordering-verification tests.
- Record markers with a thread-safe queue/test probe.
- Create an entity with a unique ID and filter markers by that ID.
- Avoid listeners executing side effects outside the test database.
- Assert that `BeforeConvertCallback` modifies values before the CQL statement is generated.
- Query the database to prove the change persisted.
- Verify no events are received for raw `CqlSession` paths that bypass mapping.
- Do not assert that a callback is called **exactly once per request lifetime** when retries exist.

## 31. Performance: Lifecycle Hooks Can Multiply Costs by Row Count

An API reading 2,000 devices can trigger `AfterLoadEvent` and `AfterConvertEvent` repeatedly. If each event listener runs an extra query, latency can spike dramatically.

Example:

~~~text
SELECT 2,000 DeviceState rows
    ↓
AfterLoadEvent × 2,000
AfterConvertEvent × 2,000
    ↓
If each listener executes one extra query:
Can add ~4,000 requests
~~~

This is an **N+1** anti-pattern caused by lifecycle hooks. Keep event listeners simple; avoid network calls or logging entire rows. For UI data enrichment, consider read-model projections, bounded batch lookups, or appropriate DTO mapping.

Monitor:

- p95/p99 latency of `save`/`find`.
- Callback/event invocation count per request and execution time.
- CPU, GC, and heap allocation when reading large row sets.
- Number of extra CQL queries/round trips triggered by listeners.
- Timeouts/retries when callbacks inflate processing time.
- Audit metadata missing rates and mapping errors.
- Side-effect failures, duplicate messages, and reconciliation drift.

Spring Data documentation allows disabling lifecycle event publication on certain Template APIs; if considering this optimization, check your version/configuration and ensure **disabling events does not inadvertently disable auditing callbacks** required by the business.

## 32. Common Pitfalls

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Listener trims name but DB still has spaces | `BeforeSaveEvent` runs after statement mapping | Use `BeforeConvertCallback` |
| Auditing created fields are not populated | Entity with pre-assigned UUID treated as existing | Use `@Version` or `Persistable` properly |
| Callback mutates entity but statement is unchanged | Mutating too late in `BeforeSaveCallback` | Move mutation to before-convert |
| Async listener runs late/unpredictably | Relying on async `ApplicationEventMulticaster` | Use `EntityCallback` for mutations |
| Raw CQL fails to populate `updatedAt` | Bypasses mapping callbacks | Update audit fields explicitly or via shared service |
| `afterSave` event sends duplicate messages | Retries/timeouts, missing idempotency key | Durable event log, deduplication, and reconciliation |
| Events never fire on direct queries | Driver does not emit Spring Data lifecycle events | Do not treat events as database triggers |
| Audit timestamps change unexpectedly after save | `isNew`/`modifyOnCreate`/`DateTimeProvider` config | Lock down auditing policy; test create and update |
| Reactive flow loses actor | Using `ThreadLocal` in reactive chain | Use `ReactiveAuditorAware` and reactive context |
| Reading 10k rows is very slow | Listener performs I/O per row | Remove N+1 calls and measure callback overhead |
| `AfterDelete` fires yet data remains on replicas | Tombstones/consistency/compaction | Understand Cassandra delete semantics |
| Version conflict occurs on save | Optimistic locking working as designed | Handle concurrent edits per contract |

## 33. Workflow for Choosing a Hook for a Business Requirement

For each new requirement, ask in order:

1. **Does the actual CQL value written need to change?** If yes, use service validation or `BeforeConvertCallback`.
2. **Is created/modified metadata needed?** Enable auditing and design `isNew` and the actor provider clearly.
3. **Do we just need to observe save/load/delete?** Use lightweight listeners and understand hook timing.
4. **Do we need durable audit history or reliable domain events?** Design an event log/outbox/reconciliation pipeline; do not treat Spring events as a commit log.
5. **Does every write path go through Spring Data entity mapping?** Inspect repository, template, and raw CQL paths individually.
6. **Is the application synchronous or reactive?** Pick matching callbacks and auditor providers.
7. **Are concurrency, retries, TTL, or tombstones involved?** Ensure idempotency and a clear consistency policy.
8. **Are there integration tests reading rows back?** Do not assert only Java objects or listener invocations.
9. **What is the runtime cost?** Measure callback/event overhead under target throughput and large datasets.
10. **Who owns the behavior?** Document lifecycle and audit policies per model/endpoint.

A well-designed lifecycle hook keeps **one small, deterministic, testable responsibility**, rather than becoming a place where every service silently hooks into persistence.

## 34. Practice Exercises

### Exercise A — Choosing the Right Hook

An API saves `display_name="  Warehouse A  "` and requires the DB to contain only `"Warehouse A"`. Would you choose `onBeforeSave(BeforeSaveEvent)` or `BeforeConvertCallback`? Explain when the CQL statement is built.

**Hint:** before-convert so the mutation enters the statement; before-save events occur after mapping.

### Exercise B — Auditing with Pre-Assigned UUIDs

An entity has a `@PrimaryKey UUID` generated before save and uses `@CreatedDate`. Why might Spring Data treat the entity as already existing? Propose using `@Version` or `Persistable.isNew` and note the trade-offs of each.

### Exercise C — Changing Actor per Request

You configure `AuditorAware<String>` to read the actor ID from Spring Security. What should you check when running background jobs without user authentication? When migrating to WebFlux, why can a `ThreadLocal`-based synchronous provider fail?

### Exercise D — Callback Ordering

You have a normalization callback with `@Order(50)`, the auditing callback at order 100, and another callback with no declared order. State the expected order and why tests are required whenever behavior depends on ordering.

### Exercise E — Reading Many Rows

A query returns 5,000 rows, and each `onAfterConvert` calls a metadata API to enrich the entity. Calculate the extra requests generated and propose moving this logic out of the listener.

### Exercise F — CqlSession Bypass

One service uses `repository.save`, while another calls `session.execute(UPDATE ...)`. Why do audit fields update differently? Design a service contract so both persistence paths enforce consistent validation and auditing.

### Exercise G — BeforeSaveCallback

Write a `BeforeSaveCallback<DeviceState>` that only inspects `Statement<?>`, then describe a test proving that changing `displayName` inside this callback does not automatically update the generated statement.

### Exercise H — Durable Event Delivery

An `onAfterSave` listener sends a notification when a device updates its firmware. Analyze at least three scenarios causing missing or duplicate notifications, and propose a durable log, idempotency key, and retry/reconciliation design.

### Exercise I — Optimistic Locking

Two users edit the same entity containing `@Version`. Describe expected optimistic locking behavior and why adding `@Version` solely for auditing can increase write latency on Cassandra.

### Exercise J — Comprehensive Testing

Build a test matrix covering repository insert/update, template partial update, raw CQL, reactive save, delete, and read-many. Identify which callbacks/events are expected to fire and how to measure them on a test cluster.

**Passing criteria:** learners distinguish Events from Callbacks, choose before-convert for mutations, understand that the statement already exists in before-save, configure auditing/isNew properly, avoid confusing Spring events with durable transaction events, and test both low-level and repository write paths.

## 35. Production Readiness Checklist for Lifecycle Hooks

- [ ] Does the chosen hook match its role: mutate, audit, or observe?
- [ ] If mutating data, does it execute before statement construction?
- [ ] Are `BeforeSaveEvent`/`BeforeSaveCallback` avoided for field edits expected to auto-persist?
- [ ] Does the callback return a valid entity and avoid non-idempotent side effects?
- [ ] Are `@Order`/`Ordered` values and auditing callback order documented and tested?
- [ ] Are entity ID/`version`/`isNew` accurate for created/modified auditing?
- [ ] Does `AuditorAware` retrieve a trusted actor, and do reactive flows use `ReactiveAuditorAware`?
- [ ] Do repositories, `CassandraTemplate`, and raw CQL share a consistent audit policy?
- [ ] Are `AfterSaveEvent`s not treated as durable messages or proof that all replicas committed?
- [ ] Does the system handle retries and duplicates for all side effects?
- [ ] Do integration tests read rows back from the database after saving?
- [ ] Do callbacks/events avoid N+1 I/O on read-many or save-many paths?
- [ ] Are empty data, timeouts, optimistic-lock conflicts, and schema errors distinguished?
- [ ] Are latency and error metrics collected for the hooks themselves?
- [ ] Do CQL migrations, keyspace, partition key, consistency, and TTL match business requirements?

## References

- [Spring Data Cassandra — Lifecycle Events and Entity Callbacks](https://docs.spring.io/spring-data/cassandra/reference/cassandra/events.html): lifecycle events, ordering, and supported Cassandra callbacks.
- [Spring Data Cassandra — BeforeConvertCallback Javadoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/mapping/event/BeforeConvertCallback.html): mutation before statement creation.
- [Spring Data Cassandra — BeforeSaveCallback Javadoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/mapping/event/BeforeSaveCallback.html): generated statement and callback semantics.
- [Spring Data Cassandra — AbstractCassandraEventListener Javadoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/mapping/event/AbstractCassandraEventListener.html): event listener methods.
- [Spring Data Cassandra — Auditing Configuration](https://docs.spring.io/spring-data/cassandra/reference/cassandra/auditing.html): `@EnableCassandraAuditing` and auditor providers.
- [Spring Data Cassandra — Core Concepts / Is-New Detection](https://docs.spring.io/spring-data/cassandra/reference/repositories/core-concepts.html): `@Version`, `Persistable`, and Cassandra ID specifics.
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/cassandra/reference/data-commons/3.5/auditing.html): `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy`.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): entity mapping, `@Table`, `@PrimaryKey`, `@Column`, and `@Version`.
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/): partition keys, mutations, consistency, and TTL.
