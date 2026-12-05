# @CreatedDate, @LastModifiedDate, @CreatedBy, and @LastModifiedBy

> **Chapter:** Entity Lifecycle and Auditing  
> **Scope:** Spring Data Cassandra accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL.  
> **Objective:** configure all four auditing annotations properly, resolve actors and timestamps, detect new entities, verify inserts and updates, and understand which write paths **do not automatically run auditing** along with Cassandra's limitations in distributed environments.

## 1. The Problem: Who Changed Device State and When?

In an IoT platform, a device metadata table stores display names, firmware versions, and configuration. A device can be registered by an operator and later renamed through an admin UI; a background job may sync firmware from an external system.

The API must answer:

- Who created this metadata record?
- When was the record created?
- Which user or system modified it most recently?
- When was the most recent modification?

Example:

~~~text
tenant_id       = 11111111-1111-4111-8111-111111111111
device_id       = 22222222-2222-4222-8222-222222222222
display_name    = "Warehouse A Sensor"
created_at      = 2026-11-25T08:00:00Z
created_by      = "user:operator-42"
modified_at     = 2026-11-25T09:15:00Z
modified_by     = "service:device-sync"
~~~

Spring Data provides four annotations to populate this metadata **when entities flow through persistence paths supporting auditing**. However, they are not Cassandra server triggers: a raw CQL `UPDATE` or another worker may bypass this callback.

**The most critical Cassandra-specific caveat:** because IDs must exist before writing, Spring Data may treat a new entity with an already-assigned ID as **existing**. Without designing a new-entity detection strategy, `@CreatedDate` and `@CreatedBy` may fail to populate as expected.

## 2. What Do the Four Annotations Mean?

All four live in `org.springframework.data.annotation`.

| Annotation | Meaning | Example CQL Column | Expected Timing |
| --- | --- | --- | --- |
| `@CreatedDate` | Application timestamp when entity was created | `created_at timestamp` | When auditing detects a **new** entity |
| `@LastModifiedDate` | Timestamp when entity was modified/saved via auditing | `modified_at timestamp` | On edits; optionally also on creation |
| `@CreatedBy` | Actor resolved at creation time | `created_by text` | On creation when an auditor is available |
| `@LastModifiedBy` | Actor making the most recent change | `modified_by text` | On edits; optionally also on creation |

Syntax example:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;

@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant modifiedAt;

@CreatedBy
private String createdBy;

@LastModifiedBy
private String modifiedBy;
~~~

These annotations can be applied selectively. If you only need timestamps, `AuditorAware` is optional. If you track actors, the application needs a mechanism to resolve the current auditor.

**Audit metadata differs from audit history:** these four fields retain only the **latest state** and initial creation info. They do not record every edit, preserve before/after values of each change, or satisfy immutable-log requirements on their own.

## 3. Cassandra Does Not Automatically Update These Annotations

Expected flow when using Spring Data entities:

~~~mermaid
flowchart TD
    A["HTTP request / worker / message consumer"] --> B["Resolve trusted actor"]
    B --> C["Service mutates entity"]
    C --> D["Repository.save / Template entity insert-update"]
    D --> E["AuditingEntityCallback: BeforeConvert"]
    E --> F{"Entity detected as new?"}
    F -->|Yes| G["CreatedDate, CreatedBy, and modified fields per config"]
    F -->|No| H["LastModifiedDate, LastModifiedBy"]
    G --> I["Map into CQL statement"]
    H --> I
    I --> J["Cassandra replicas receive mutation"]
~~~

Spring Data Cassandra uses `AuditingEntityCallback` during the `BeforeConvert` phase to mark an entity as created or modified before converting it into a statement. This is a **Java application-side mechanism**, not a server-side trigger.

Consequently, each write path must be evaluated separately:

- `repository.save(entity)` and entity-level `CassandraTemplate` operations can pass through callbacks.
- `CassandraTemplate.update(Query, Update, Class)` updates by column/CQL without an entity to run auditing in that manner.
- `CqlTemplate.execute(...)`, `CqlSession.execute(...)`, and repository `@Query` methods executing `UPDATE` directly do not "know" about the four annotations on the entity.
- Workers in other services, migration scripts, `cqlsh`, CDC/replay jobs, or specialized batches may write without going through Spring auditing.

**Never promise "every UPDATE sets `modified_at`/`modified_by`" just because annotations exist on the entity.** Keeping such a promise requires a policy covering **every write path**.

## 4. Creating a Schema for Device Metadata

The example uses a table holding one row per `tenant_id + device_id`:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS telemetry.device_metadata_by_id (
    tenant_id     uuid,
    device_id     uuid,
    display_name  text,
    firmware      text,
    created_at    timestamp,
    modified_at   timestamp,
    created_by    text,
    modified_by   text,
    version       bigint,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

`SimpleStrategy` with RF=1 is strictly for learning environments. In production, replication strategy, RF, and consistency must match your actual topology—typically `NetworkTopologyStrategy` across multiple datacenters.

Here:

- `(tenant_id, device_id)` is the unique **composite partition key** of a row.
- `created_at`/`modified_at` map from `Instant` to CQL `timestamp`.
- `created_by`/`modified_by` store a simple actor identifier, never secret credentials.
- `version` serves **optimistic locking**, while also helping Spring Data recognize new entities even when IDs are already present.

This partition key serves metadata queries providing both `tenantId` and `deviceId`:

~~~sql
SELECT display_name, firmware, created_at, modified_at,
       created_by, modified_by, version
FROM telemetry.device_metadata_by_id
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222;
~~~

Cassandra does not auto-generate IDs; the application must supply both UUIDs. `version` is neither a partition key nor a clustering key column, but a column used for conditional updates.

## 5. Mapping Composite Keys in Java

A key class matching the DDL:

~~~java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class DeviceKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    public DeviceKey() { }

    public DeviceKey(UUID tenantId, UUID deviceId) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.deviceId = Objects.requireNonNull(deviceId);
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof DeviceKey that)) return false;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(deviceId, that.deviceId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, deviceId);
    }
}
~~~

`equals`/`hashCode` must include both key components; comparing only `deviceId` could confuse two devices belonging to different tenants. Using `@PrimaryKeyClass` with `@PrimaryKeyColumn` keeps mapping metadata independent of default framework naming guesses.

In APIs, always enforce tenant checks in the service/security layer. Including `tenant_id` in the primary key isolates and routes data, **without automatically providing authorization**.

## 6. Entity with All Four Auditing Fields and Version

~~~java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_metadata_by_id")
public class DeviceMetadata {

    @PrimaryKey
    private DeviceKey key;

    @Column("display_name")
    private String displayName;

    @Column("firmware")
    private String firmware;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @LastModifiedDate
    @Column("modified_at")
    private Instant modifiedAt;

    @CreatedBy
    @Column("created_by")
    private String createdBy;

    @LastModifiedBy
    @Column("modified_by")
    private String modifiedBy;

    @Version
    @Column("version")
    private Long version;

    public DeviceMetadata() { }

    public DeviceMetadata(DeviceKey key, String name) {
        this.key = key;
        this.displayName = name;
    }

    public DeviceKey getKey() { return key; }
    public void setKey(DeviceKey value) { key = value; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }

    public String getFirmware() { return firmware; }
    public void setFirmware(String value) { firmware = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }

    public Instant getModifiedAt() { return modifiedAt; }
    public void setModifiedAt(Instant value) { modifiedAt = value; }

    public String getCreatedBy() { return createdBy; }
    public void setCreatedBy(String value) { createdBy = value; }

    public String getModifiedBy() { return modifiedBy; }
    public void setModifiedBy(String value) { modifiedBy = value; }

    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
}
~~~

Key points to note:

- `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` all come from `org.springframework.data.annotation`, **not** JPA annotations.
- `@Version` comes from Spring Data Commons; in Cassandra, optimistic locking leverages lightweight transactions (LWT).
- Use `Long` rather than primitive `long` so `null` represents an unversioned new entity.
- Audit columns are **regular columns**, never part of the partition key; updating audit fields does not alter the primary key.
- This entity includes setters for illustration; immutable domain objects/records require constructors, mappings, and callbacks supported by your Spring Data version.

**Never let clients arbitrarily write** `createdBy` or `modifiedBy`. These fields must come from a trusted authentication system or background job identity, never from incoming JSON requests.

## 7. Enabling Auditing with @EnableCassandraAuditing

Add the Cassandra starter per Spring Boot dependency management:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
}
~~~

Declare auditing in configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration
@EnableCassandraAuditing(
    auditorAwareRef = "currentAuditor",
    modifyOnCreate = true)
public class CassandraAuditConfiguration {
}
~~~

`@EnableCassandraAuditing` registers auditing infrastructure for the **imperative** path. Putting the four annotations on an entity without enabling auditing will not make the framework auto-populate them.

Configurable attributes:

| Attribute | Purpose | Javadoc Default |
| --- | --- | --- |
| `auditorAwareRef` | Selects the `AuditorAware` bean when multiple exist | Empty string; auto-wires single bean if present |
| `dateTimeProviderRef` | Selects the `DateTimeProvider` bean supplying timestamps | Empty string |
| `setDates` | Whether to populate created/modified dates | `true` |
| `modifyOnCreate` | Whether to populate modified fields on creation | `true` |

With `modifyOnCreate = true`, a new entity gets both `createdAt`/`createdBy` and `modifiedAt`/`modifiedBy` populated upon creation. If business rules require modified fields to appear **only after the first update**, set `modifyOnCreate = false` and test on your exact version.

**There is no built-in `spring.cassandra.auditing.enabled` flag directly replacing** the auditing configuration above. Verify exact property names and capabilities against the Spring Data version your app uses.

## 8. AuditorAware: Getting the Actor Identity from a Trusted Source

When using `@CreatedBy` or `@LastModifiedBy`, Spring Data requires an `AuditorAware<T>`. Here the actor field is `String`, so the bean is `AuditorAware<String>`.

Example using Spring Security for an **imperative** application:

~~~java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

@Configuration
public class CurrentActorConfiguration {

    @Bean("currentAuditor")
    public AuditorAware<String> currentAuditor() {
        return () -> Optional.ofNullable(
                    SecurityContextHolder.getContext()
                        .getAuthentication())
            .filter(Authentication::isAuthenticated)
            .filter(auth ->
                !(auth instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName)
            .filter(name -> !name.isBlank());
    }
}
~~~

This example requires Spring Security and assumes `Authentication.getName()` yields an authenticated identifier matching your audit policy. With OAuth2/JWT, you may need to map a stable claim such as subject ID (`sub`) rather than assuming a mutable username is durable.

**Why exclude anonymous tokens?** Spring Security can issue an `AnonymousAuthenticationToken` whose `isAuthenticated()` returns true depending on configuration. Checking only `Authentication::isAuthenticated` does not necessarily filter out anonymous callers.

In batch jobs or message consumers lacking an HTTP `SecurityContext`, the bean above may return `Optional.empty()`. That should not accidentally be interpreted as an "end-user" actor. Define an explicit system actor policy deliberately.

## 9. Actors for Workers, Schedulers, and Message Consumers

A background task updates firmware based on an event from an external system. No user is logged in directly, yet auditing is still needed:

~~~text
Operation: firmware sync
Actor:     service:firmware-sync
Origin:    trusted scheduled job/message consumer
Request:   internal correlation ID
~~~

Two common design patterns:

1. **Service identity:** configure a stable identity for the worker, such as `service:firmware-sync`, derived from the trusted execution environment.
2. **On-behalf-of actor:** if a job executes on behalf of a user, store that user's identity along with source metadata/correlation ID after verifying delegation authorization.

Never take `createdBy` or `modifiedBy` directly from a request body or arbitrary client header. An `X-Actor: admin` header does not make the caller an admin.

To distinguish user vs. service actors, use prefixed stable strings or a structured audit model separating `actor_type` and `actor_id`. If querying by actor becomes a primary access pattern, design a dedicated audit-events table for that query rather than running ad hoc `WHERE modified_by = ?` filters on a device-partitioned metadata table.

## 10. DateTimeProvider and Audit Timestamps

`@CreatedDate`/`@LastModifiedDate` obtain timestamps from Spring Data's `DateTimeProvider`. The default uses the current system time; a custom provider can be supplied via `dateTimeProviderRef`.

Example using `Clock` for test controllability:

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

    @Bean("auditTime")
    public DateTimeProvider auditTime(Clock auditClock) {
        return () -> Optional.of(Instant.now(auditClock));
    }
}
~~~

Update the configuration annotation to:

~~~java
@EnableCassandraAuditing(
    auditorAwareRef = "currentAuditor",
    dateTimeProviderRef = "auditTime",
    modifyOnCreate = true)
~~~

In unit/integration tests, swap `Clock.systemUTC()` for `Clock.fixed(...)` or a controllable provider so tests never need `Thread.sleep(...)`.

### Audit Dates Are Not Cassandra Writetime

| Timestamp | Source | Purpose |
| --- | --- | --- |
| `created_at`/`modified_at` | Spring Data auditing / provider | Application-level creation/modification time |
| `WRITETIME(column)` | Cassandra mutation timestamp | Replica conflict resolution / last-write-wins |
| `event_time` | Business timestamp from device | When the device event occurred |
| `received_at` | Ingest service | When the system ingested the event |

These timestamps can differ. Cassandra `timestamp` typically stores **millisecond** precision, whereas Java `Instant` supports nanoseconds; tests must account for exact conversion precision.

## 11. Cassandra-Specific Issue: Entities with Pre-Assigned IDs May Not Be Treated as New

In SQL/JPA, many applications rely on auto-incremented IDs generated on `INSERT`. Cassandra does not auto-generate primary keys on write, so applications routinely write:

~~~java
DeviceMetadata entity = new DeviceMetadata(
    new DeviceKey(tenantId, deviceId), "Warehouse A Sensor");
repository.save(entity);
~~~

By default, Spring Data uses **ID inspection**: if the ID is non-null, the entity is typically considered **not new**. With Cassandra, IDs are always assigned beforehand, so this default check is **insufficient** for auditing to recognize an initial creation.

The unwanted result can look like:

~~~text
Newly constructed entity:
  key        = populated
  createdAt  = null
  createdBy  = null

Spring Data detects:
  "non-null id" -> not new

Auditing on save:
  updates modifiedAt/modifiedBy
  may skip createdAt/createdBy
~~~

Spring Data Cassandra documentation explicitly advises: for auditing to work properly with application-assigned IDs, consider **optimistic locking with `@Version`** or implementing `Persistable` to control `isNew()`.

This is the first thing to inspect if tests show `@LastModifiedDate` populated while `@CreatedDate` stays null.

## 12. Option 1: Using @Version to Detect New Entities

The entity in section 6 has:

~~~java
@Version
@Column("version")
private Long version;
~~~

When creating a new entity, `version == null`. Spring Data can use the version state to recognize the entity as new, even though `DeviceKey` already holds both UUIDs. Once the first save succeeds, the version is managed via Spring Data Cassandra's optimistic locking mechanism.

Benefits:

- Clearly distinguishes new vs. persisted entities across many scenarios.
- Helps prevent lost updates when two writers modify the same entity concurrently.
- Integrates cleanly with auditing to populate created fields on creation.

Trade-offs:

- Cassandra optimistic locking relies on **lightweight transactions (LWT)** checking `IF NOT EXISTS` or version conditions on updates/deletes.
- LWT incurs consensus overhead and higher latency than plain writes.
- Concurrent writes with stale versions trigger optimistic locking failures that must be handled intentionally.
- Avoid putting LWT on paths ingesting hundreds of thousands of telemetry events per second without a business need.
- `@Version` does not turn multiple tables/partitions into SQL transactions or replace consistency controls.

In this lesson, `device_metadata_by_id` is assumed to have relatively low metadata update traffic. For massive time-series event ingestion, choose a different architecture rather than mechanically attaching `@Version` and audit callbacks to every event.

## 13. Option 2: Persistable to Control isNew() Yourself

If you do not want LWT solely to detect "new," Spring Data lets entities implement `Persistable<ID>`. **Abbreviated** example illustrating the mechanism:

~~~java
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;

public class PersistableDeviceMetadata
        implements Persistable<DeviceKey> {

    private DeviceKey key;

    @Transient
    private boolean newEntity;

    // Constructor for objects loaded from Cassandra requires newEntity=false.
    protected PersistableDeviceMetadata() {
        this.newEntity = false;
    }

    // Factory dedicated to new entity creation.
    public static PersistableDeviceMetadata create(DeviceKey key) {
        PersistableDeviceMetadata entity =
            new PersistableDeviceMetadata();
        entity.key = key;
        entity.newEntity = true;
        return entity;
    }

    @Override
    public DeviceKey getId() {
        return key;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    // Other fields/mapping/audit annotations must be declared as well.
    // After a successful save, update newEntity=false
    // before reusing the object for an update.
}
~~~

This is **not a complete entity to copy directly into production**: it omits `@Table`, `@PrimaryKey`, columns, and the four audit fields. It demonstrates only the new-state detection pattern.

Conditions you must guarantee:

- New entities created via the factory have `isNew() == true`.
- Entities loaded from Cassandra have `isNew() == false`.
- After a successful save, if the object is reused, update its `isNew` state accordingly.
- Mark `newEntity` with `@Transient` so it is not persisted to Cassandra.
- If using immutable entities, use callbacks/factories or copies carrying the proper state.
- `Persistable` **provides no protection against concurrent write conflicts**; if optimistic locking is needed, design it separately.

For many teams, `@Version` is easier to manage on low-write metadata tables; `Persistable` fits when strict lifecycle conventions and thorough tests are in place.

## 14. First Insert: How Are Created and Modified Fields Populated?

Assume auditing is enabled with `modifyOnCreate = true`, the new entity is detected properly, and `AuditorAware` returns `user:operator-42`.

Expected sequence:

~~~text
Before save:
  key         = (tenant, device)
  displayName = "Warehouse A"
  version     = null
  createdAt   = null
  createdBy   = null
  modifiedAt  = null
  modifiedBy  = null

Spring auditing on new entity:
  createdAt   = now
  createdBy   = user:operator-42
  modifiedAt  = now
  modifiedBy  = user:operator-42

After successful save:
  version     = version managed by Spring Data
~~~

If configured with `modifyOnCreate = false`, modified fields can remain empty on creation per auditing rules.

**Do not hardcode assumptions about "version starting at 0 or 1"** in business logic without verifying your implementation/version; assert non-null and proper increments across updates in integration tests.

### Save in Cassandra Is Not Plain RDBMS INSERT

Cassandra uses upsert semantics for many `INSERT`/`UPDATE` statements. With optimistic locking, Spring Data can use LWT conditions to insert only when the row does not yet exist. Without version or conditions, writing to an existing key updates the existing row rather than failing as a separate duplicate.

**Do not assume `@CreatedDate` causes Cassandra to reject overwriting an existing row.** Audit metadata records actor/time; creation-only constraints, versions, and existence checks are separate requirements.

## 15. Updating an Entity: Preserving Created Fields, Updating Modified Fields

Repository:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceMetadataRepository
        extends CassandraRepository<DeviceMetadata, DeviceKey> {
}
~~~

Illustrative service:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class DeviceMetadataService {
    private final DeviceMetadataRepository repository;

    public DeviceMetadataService(DeviceMetadataRepository repository) {
        this.repository = repository;
    }

    public DeviceMetadata register(
            UUID tenantId, UUID deviceId, String name) {
        DeviceMetadata fresh = new DeviceMetadata(
            new DeviceKey(tenantId, deviceId), name);
        return repository.save(fresh);
    }

    public DeviceMetadata rename(DeviceKey key, String newName) {
        DeviceMetadata current = repository.findById(key)
            .orElseThrow(() ->
                new IllegalArgumentException("Device not found"));
        current.setDisplayName(newName);
        return repository.save(current);
    }
}
~~~

With a valid entity update path and properly managed version, expectations are:

~~~text
createdAt  -> preserved
createdBy  -> preserved
modifiedAt -> updated per time provider
modifiedBy -> updated per current AuditorAware
version    -> incremented per optimistic locking
~~~

Note when business rules require "do not modify if nothing changed": calling `save` again even if the name did not change can still trigger modified auditing. The service must compare values before deciding to write, or explicitly accept that no-op saves count as recorded edits.

In distributed systems, two writers reading the same version and renaming differently will cause an optimistic locking conflict. Return an appropriate business error or prompt the client to reload rather than retrying blindly forever.

## 16. Partial Updates via Query + Update May Bypass Auditing Callbacks

To update **only one field** without rewriting the full entity:

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.query.Update;

public void renameDirectly(
        CassandraTemplate template,
        UUID tenantId, UUID deviceId, String newName) {

    Query query = Query.query(
        Criteria.where("tenant_id").is(tenantId)
            .and("device_id").is(deviceId));

    Update update = Update.update("display_name", newName);

    template.update(query, update, DeviceMetadata.class);
}
~~~

This builds a `Query`/`Update`-based mutation rather than necessarily passing through entity auditing callbacks. **Never assume** `modified_at` and `modified_by` are populated automatically here.

If this write path is required by the business, set audit fields explicitly using the same trusted time/actor sources:

~~~java
import java.time.Instant;

Update update = Update.update("display_name", newName)
    .set("modified_at", Instant.now(clock))
    .set("modified_by", actorId);

template.update(query, update, DeviceMetadata.class);
~~~

Two things to weigh carefully:

1. On tables with `@Version`, direct query updates can **bypass entity optimistic locking**, causing lost updates or leaving `version` unchanged contrary to expectations. Do not mix this with `repository.save` without a consistent concurrency policy.
2. Standard Cassandra `UPDATE` has **upsert** semantics. If the row must already exist, use conditional mechanisms such as `IF EXISTS` or version conditions when required, factoring in LWT overhead.

To preserve created fields, **never** include `created_at`/`created_by` in patch mutations. Inspect the actual generated CQL and its impact on other columns.

## 17. CqlSession, CqlTemplate, and @Query UPDATE Do Not Run Spring Data Auditing

An explicit CQL statement:

~~~sql
UPDATE telemetry.device_metadata_by_id
SET firmware = '1.2.4'
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222;
~~~

When executed via `CqlSession.execute(...)`, `CqlTemplate.execute(...)`, `cqlsh`, or a repository `@Query` containing DML, the server sees only CQL. It knows nothing about `@LastModifiedDate` or `@LastModifiedBy` on your Java class.

An update statement setting audit fields deliberately:

~~~sql
UPDATE telemetry.device_metadata_by_id
SET firmware = ?,
    modified_at = ?,
    modified_by = ?
WHERE tenant_id = ?
  AND device_id = ?;
~~~

Bind parameters instead of concatenating actors or device names from requests into CQL strings. Reuse the exact same actor and timestamp sources as entity auditing.

**Never call direct DML "audited" merely because the code runs inside Spring Boot.** Write integration tests covering all primary writers: REST services, event consumers, scheduled jobs, migrations/maintenance tasks, and batches.

## 18. Auditing and Versions Do Not Replace a Change-History System

Suppose a record is edited three times:

~~~text
08:00  operator-42 created device
08:30  operator-42 updated display_name
09:15  firmware-sync updated firmware
10:00  operator-17 updated display_name
~~~

In the end, the four audit fields can tell you only:

~~~text
created_by    = operator-42
created_at    = 08:00
modified_by   = operator-17
modified_at   = 10:00
~~~

They **do not preserve** the edits at 08:30 and 09:15. If full traceability is required for operations, compliance, or security, build an append-only/audit-event model separate from the metadata table.

Example audit read-model table partitioned by device/day:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.device_audit_by_day (
    tenant_id       uuid,
    device_id       uuid,
    audit_day       date,
    occurred_at     timestamp,
    audit_event_id  uuid,
    actor_id        text,
    operation       text,
    correlation_id  text,
    detail          text,
    PRIMARY KEY (
        (tenant_id, device_id, audit_day),
        occurred_at, audit_event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, audit_event_id ASC
);
~~~

When reading:

~~~sql
SELECT occurred_at, audit_event_id, actor_id, operation
FROM telemetry.device_audit_by_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND audit_day = '2026-11-25'
LIMIT 50;
~~~

Audit history requires stable event IDs, deduplication/replay policies, read permissions, retention, secret masking, and consistency between metadata rows and event logs. Two independently written Cassandra tables **do not form a multi-partition ACID transaction**.

If legal requirements demand tamper-proof auditing, ordinary Cassandra tables do not provide legal-grade immutability on their own. Add write controls, immutable/digitally signed storage, or dedicated audit systems per actual compliance needs.

## 19. Distributed Data: createdAt Is Not Absolute Server Time

In Cassandra, multiple application instances can write concurrently to the same partition. `DateTimeProvider` normally draws time from the **application's clock**, not necessarily the Cassandra server's clock.

Distinguish clearly:

- `created_at`: when the application considered the entity new and populated audit metadata.
- `modified_at`: when the application saved the entity through auditing.
- Cassandra mutation timestamp: governs cell-level replica reconciliation per engine rules.
- Sensor `event_time`: when the device recorded an event, distinct from HTTP request time.

Therefore, an API write that is later by wall-clock **does not always win** over another write if client timestamps or replica conflicts are handled differently. `@Version` blocks updates based on stale versions where supported, yet does not replace mechanisms for globally ordered business event streams.

Across multiple instances, standardize NTP synchronization, UTC timezone policy, and timestamp types. Never call `LocalDateTime.now()` in a server's local timezone to store into Cassandra `timestamp` assuming all services share one timezone.

## 20. Using Instant and Testing Timestamp Precision

CQL `timestamp` typically has **millisecond** resolution, whereas Java `Instant` supports nanoseconds. In tests, never compare before/after round-trips without accounting for truncation.

Canonicalization example:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant now = Instant.now(clock)
    .truncatedTo(ChronoUnit.MILLIS);
~~~

A custom `DateTimeProvider` for auditing:

~~~java
@Bean("auditTime")
DateTimeProvider auditTime(Clock clock) {
    return () -> Optional.of(
        Instant.now(clock).truncatedTo(ChronoUnit.MILLIS));
}
~~~

Use UTC for presentation and `Instant` for absolute points in time. When displaying in a user's local timezone, convert at the API/frontend layer instead of forcing `Instant` into local time before storing.

In tests, compare the `Instant` round-tripped from Cassandra against a millisecond-truncated value, or use a millisecond-aligned `Clock.fixed`. Avoid `Thread.sleep(10)` just hoping `modifiedAt > createdAt`: they can still tie due to resolution or fast execution.

## 21. Auditing and TTL/Tombstones

An IoT system might set a TTL on telemetry data, whereas device metadata and audit tables usually have different retention needs.

Expired Cassandra TTLs hide values and can produce tombstones. If audit fields carry TTLs:

- `created_at`/`created_by` could expire before the metadata record's lifecycle ends.
- A subsequent update could alter the TTL of rewritten cells.
- `modified_at`/`modified_by` could vanish asynchronously from other fields if TTLs differ.
- Tombstones and compaction affect disk usage and read performance; never assume data is physically erased the instant TTL expires.

Accordingly, maintain **separate TTL policies** for metadata, telemetry events, and audit event logs. If audit history requires long retention, never copy a short sensor-event table TTL onto audit tables.

Audit fields do not make deletes or compactions fully traceable on their own. To record who deleted an entity, emit a **deletion audit event** beforehand or reliably alongside deletion rather than relying solely on four fields on the row being deleted.

## 22. Reactive Auditing Uses Different Infrastructure Than Imperative

If your app uses `ReactiveCassandraRepository` or `ReactiveCassandraTemplate`, enable the matching configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableReactiveCassandraAuditing;

@Configuration
@EnableReactiveCassandraAuditing(
    auditorAwareRef = "reactiveAuditor",
    modifyOnCreate = true)
public class ReactiveAuditConfiguration {
}
~~~

Reactive auditor provider:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

@Configuration
public class ReactiveActorConfiguration {

    @Bean("reactiveAuditor")
    public ReactiveAuditorAware<String> reactiveAuditor() {
        return () -> ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication())
            .filter(Authentication::isAuthenticated)
            .filter(auth ->
                !(auth instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName)
            .filter(name -> !name.isBlank());
    }
}
~~~

**Never use `ThreadLocal` `SecurityContextHolder` as the primary actor source in reactive flows** when identity lives in the Reactor context. When using schedulers, thread-switching operators, or message consumers, explicitly design and test security context propagation.

Do not enable both imperative and reactive auditing with identically named providers without knowing which infrastructure each repository uses. Choose the matching annotation and `AuditorAware`/`ReactiveAuditorAware` for your application model.

## 23. Integration Testing: Create, Save, Update, and Read Back

To verify Spring Data against real Cassandra, use an isolated test keyspace or Testcontainers with DDL migrations, a Spring context configured with auditing, and a controllable auditor provider. Contract-verifying test example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DeviceMetadataAuditingIT {

    @Autowired
    DeviceMetadataRepository repository;

    @Test
    void createAndUpdatePreserveCreatedFields() {
        DeviceKey key = new DeviceKey(
            UUID.randomUUID(), UUID.randomUUID());

        DeviceMetadata created = repository.save(
            new DeviceMetadata(key, "Warehouse A"));

        assertThat(created.getCreatedAt()).isNotNull();
        assertThat(created.getModifiedAt()).isNotNull();
        assertThat(created.getCreatedBy()).isNotBlank();
        assertThat(created.getModifiedBy()).isNotBlank();
        assertThat(created.getVersion()).isNotNull();

        DeviceMetadata reloaded =
            repository.findById(key).orElseThrow();

        var originalCreatedAt = reloaded.getCreatedAt();
        var originalCreatedBy = reloaded.getCreatedBy();

        reloaded.setDisplayName("Warehouse B");
        DeviceMetadata updated = repository.save(reloaded);

        assertThat(updated.getCreatedAt())
            .isEqualTo(originalCreatedAt);
        assertThat(updated.getCreatedBy())
            .isEqualTo(originalCreatedBy);
        assertThat(updated.getModifiedAt()).isNotNull();
        assertThat(updated.getModifiedBy()).isNotBlank();
        assertThat(updated.getDisplayName()).isEqualTo("Warehouse B");
    }
}
~~~

**Preconditions for this example:** the test registers an `AuditorAware<String>` returning a deterministic identity (or mocked security context), migrations created `version bigint`, the entity is detected as new by Spring Data via `@Version`, and real Cassandra is running. If the actor provider returns empty, `isNotBlank()` will fail—which is a signal to check configuration, never a reason to hardcode a fake username in production.

### Verifying Actor Changes Between Two Saves

A more thorough test should:

1. Save initially under actor `user:creator`.
2. Load the entity from Cassandra and change `displayName`.
3. Save again under actor `user:editor`.
4. Read back; expect `createdBy` to remain creator while `modifiedBy` is editor.
5. Verify `createdAt` stayed unchanged while `modifiedAt` reflects the time provider.
6. Verify `version` incremented with no concurrent write interfering.

Do not require `modifiedAt > createdAt` if both operations occur within the same millisecond. Supply two distinct fixed timestamps via `DateTimeProvider` to prove deterministic updates.

## 24. Testing Write Paths That Bypass Entity Callbacks

Alongside repository tests, test direct CQL update statements:

~~~sql
UPDATE telemetry.device_metadata_by_id
SET display_name = 'Warehouse C'
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222;
~~~

After this statement, never assume `modified_by` and `modified_at` were auto-updated by Spring.

An essential test:

- Seed metadata via the repository and record its audit fields.
- Invoke `CqlSession`/`CqlTemplate` or `CassandraTemplate.update(Query, Update, ...)`.
- Read metadata back and inspect which fields actually changed.
- If policy requires auditing every change, update the CQL code to write modified fields intentionally and re-test.
- When entities use `@Version`, verify whether updates outside repositories bypass version checks and decide whether to prohibit that path.

This test catches a serious bug: the CRUD service is fully audited, yet a background worker updates metadata directly, leaving `modifiedBy` stale even though `firmware` changed.

## 25. Testing Optimistic Locking and Concurrency

Scenario:

~~~text
Actor A reads row at version V.
Actor B reads the same row at version V.
Actor A edits display_name and saves, succeeding -> version V+1.
Actor B edits firmware on the version-V object and saves.
~~~

When Spring Data uses `@Version`, B's save can be rejected because the version no longer matches. Tests should assert the version-appropriate optimistic locking exception, verify the final row state, and confirm A's audit metadata was not silently overwritten.

Operationally:

- If B retries by reloading and reapplying changes, actor B appropriately becomes the latest `modifiedBy`.
- If B retries the **stale entity** without refreshing version, you risk retry loops or lost updates if a write path bypasses LWT.
- If worker mutations bypass repositories, `version` and auditing may not advance, breaking assumptions of other clients.

Therefore, never mix two writer styles without a unified policy. The four audit annotations do not solve concurrency on their own; optimistic locking is an additional mechanism with performance trade-offs.

## 26. Preventing Spoofing and Protecting Audit Metadata

`createdBy` and `modifiedBy` can become sensitive data in multi-tenant systems. Minimum safeguards:

- Actors must come from authenticated/authorized identities or trusted service identities.
- Never accept `createdBy`, `createdAt`, or `modifiedBy` from public DTOs as arbitrary client-supplied fields.
- Verify the caller is authorized for `tenant_id`/`device_id`; partitioning a repository query by key does not replace authorization.
- Never store access tokens, raw JWTs, passwords, unnecessary personal emails, or secrets in actor fields.
- Store stable IDs and resolve display names from the identity system when needed.
- Enforce redaction, retention, and read-access restrictions on audit histories.
- If compliance requires tamper-proof auditing, use immutable storage, digital signatures, or centralized logging designed for that purpose.

**Never rely on audit fields as your sole authorization rule.** `createdBy="user:42"` does not mean user 42 still has permission to edit the record after roles or tenant memberships change.

## 27. Troubleshooting: Why Is Auditing Not Populated?

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| All four fields are null | `@EnableCassandraAuditing` missing, entity skips callbacks, or wrong mapping | Spring config, write path, and DDL |
| `createdAt` null while `modifiedAt` has value | Pre-assigned ID causes Spring Data to treat entity as existing | Check `@Version` or `Persistable.isNew()` |
| `createdBy`/`modifiedBy` null | `AuditorAware` returns empty or isn't registered/selected | `SecurityContext`, bean name, job identity |
| Modified fields populated on initial insert | `modifyOnCreate=true` is the default | Change policy if only updates should populate them |
| CQL update succeeds yet `modifiedAt` is stale | `Query`/`Update` or raw CQL skips entity auditing | Write modified fields explicitly or unify write paths |
| Audit timestamps skew across instances | Clock/timezone or precision mismatch | UTC, NTP, `Clock`, and millisecond truncation |
| Save fails with optimistic locking failure | Stale object version or concurrent edit | Intentional reload-and-retry; measure LWT |
| Direct CQL edits row yet version stays unchanged | Bypassed entity optimistic locking | Ban/refactor writer or enforce explicit conditions |
| `@CreatedDate` changes on every save | Entity repeatedly flagged as new, or code overwrites field | Check `isNew()`, `Persistable` lifecycle |
| Single-node Cassandra test passes yet prod breaks | Concurrency/CL untested, or external job bypasses callbacks | Multi-writer integration and distributed tests |
| Modified audit disappears after TTL | Audit columns inherit TTL/rewrite semantics unexpectedly | Check TTLs, mutations, and compaction |
| Actor name wrong with JWT | Using mutable username/display name instead of stable ID | Identity/claim mapping policy |

When debugging, log entity ID, operation, actor type, policy version, and correlation ID where permitted—**never log sensitive payloads**. If mapping seems wrong, compare `DESCRIBE TABLE`, `system_schema`, and actual CQL rather than staring only at Java annotations.

## 28. Auditing Design Choice Matrix

| Situation | Recommended Approach | What Not to Assume |
| --- | --- | --- |
| Low-traffic device metadata CRUD | Entity auditing + `@Version` + repository | `@Version` has zero cost |
| Pre-assigned entity ID without LWT | `Persistable`/`isNew` with tested lifecycle | `isNew` flag updates itself after save |
| Only need create/modify timestamps | `@CreatedDate` and `@LastModifiedDate` | `AuditorAware` is mandatory |
| Need HTTP user actor | `AuditorAware<String>` backed by security principal | Client headers are trusted identities |
| Reactive WebFlux | `@EnableReactiveCassandraAuditing` + `ReactiveAuditorAware` | `ThreadLocal` always holds the actor |
| Scheduled job / message consumer | Explicit service identity and correlation ID | `SecurityContextHolder` always has a user |
| Partial update via `Query + Update` | Set modified fields explicitly; check concurrency | Entity callbacks run automatically on query updates |
| Multiple services writing the same table | Standardize audit policy and version/actor/time across writers | One Spring service governs every mutation |
| Need history of every change | Dedicated audit event stream/table | Four latest-audit fields are an immutable history |
| Need non-deletable compliance audit | Immutable store/controls, authorization, retention, integrity | Plain Cassandra tables are strictly append-only |

## 29. Process for Rolling Out Auditing in a Project

1. **Finalize business rules:** what counts as create/edit, whether no-ops count as edits, recognized actors, and whether audit history is needed.
2. **Design schema:** four regular audit columns (`timestamp`/`text`); define TTL and retention.
3. **Choose new-entity detection strategy:** `@Version`/LWT or `Persistable` with lifecycle tests.
4. **Enable auditing:** `@EnableCassandraAuditing` or reactive variant; wire the right auditor bean.
5. **Standardize actors:** extract from security principals or trusted service identities; enforce tenant authorization.
6. **Standardize timestamps:** UTC, `Instant`, `DateTimeProvider`/`Clock`, and precision rules.
7. **Inventory write paths:** repositories, templates, CQL, batches, consumers, migrations; add explicit auditing wherever callbacks do not run.
8. **Integration-test thoroughly:** inserts, updates, actor changes, empty principals, no-ops, concurrency, and time precision.
9. **Test distributed behavior:** CLs, multi-writers, optimistic locking, and retried requests.
10. **Observe in production:** missing-audit rates, LWT latency, failed updates, principal resolution errors, and write p95/p99.
11. **Roll out in phases:** schema migrations first, canary, verify audit data, backfill plan for legacy rows.
12. **Protect history:** if immutable auditing is required, build a dedicated append-only/reconciliation pipeline.

### Legacy Data Lacking Audit Fields

After adding audit columns, pre-existing rows do not magically gain accurate `created_at`/`created_by` history. Do not backfill them with `now()` and pretend that was the "true creation time."

Define an explicit policy: `unknown`/`legacy-import`, timestamps taken from verified historical sources, or a separate `migrated_at` field. If you only know the migration date, you cannot fabricate the original creator.

## 30. Practice Exercises

### Exercise A — The Four Annotations

For a new device registered by `user:alice` and later having its firmware updated by `service:firmware-sync`, specify expected values for `createdAt`, `modifiedAt`, `createdBy`, and `modifiedBy` before and after each operation with `modifyOnCreate=true`.

**Hint:** created fields keep initial actor/time; modified fields reflect the last write.

### Exercise B — Why Is CreatedDate Null?

An entity has a `@PrimaryKey` assigned before save, no `@Version`, and does not implement `Persistable`. After saving, `modifiedAt` is non-null while `createdAt` is null. Explain the `isNew()` strategy and propose two fixes.

### Exercise C — LWT Trade-Offs

Device metadata sees a few updates per day; telemetry events see tens of thousands of writes per second. Choose where `@Version` fits and where another approach should be considered. State consensus costs, concurrency behavior, and lost-update risks.

### Exercise D — Safe AuditorAware

Write an `AuditorAware<String>` pulling a stable user ID from Spring Security, excluding anonymous tokens and returning `Optional.empty()` when no principal exists. Design an identity for scheduled jobs without trusting arbitrary HTTP headers.

### Exercise E — DateTimeProvider

Set up `Clock.fixed` for tests; execute create and update at two controlled timestamps, verifying `createdAt` stays immutable while `modifiedAt` advances. Why should `Thread.sleep` not be used to prove correctness?

### Exercise F — Query Update and Callbacks

A service uses `CassandraTemplate.update(Query, Update, DeviceMetadata.class)` to rename a device. Explain why auditing cannot be promised to run automatically and write an intentional update setting `modified_at`/`modified_by`. If the entity uses `@Version`, what else must be considered?

### Exercise G — Reactive Auditing

An application uses WebFlux and `ReactiveCassandraRepository`. Why is `ThreadLocal` `SecurityContextHolder` unreliable for reactive chains? Pick the replacement annotation/provider and describe how to test context propagation.

### Exercise H — Auditing vs. Audit Log

A record changes firmware five times; which questions can and cannot be answered by the four audit fields? Design a `tenant/device/day` audit-events table with event IDs to preserve history, noting dual-write and replay challenges.

### Exercise I — Timestamps and Consistency

Two services with clocks skewed by a few seconds both write metadata. Is `modifiedAt` guaranteed to match the newest Cassandra write timestamp? Propose appropriate Clock/UTC policies, optimistic locking, and monitoring.

### Exercise J — Backfilling Legacy Data

One million device rows existed before auditing was added, with no creator history. Draft a backfill policy that avoids fabricating `createdBy`/`createdAt`, specifying which fields stay null/unknown and how to record migration provenance.

**Passing criteria:** learners accurately distinguish the four annotations, enable auditing, implement `AuditorAware`, understand `isNew()` issues with Cassandra IDs, recognize callbacks do not cover every CQL path, and design tests and policies for multi-tenant/multi-writer systems.

## 31. Pre-Production Auditing Checklist

- [ ] Distinguished four-field audit metadata from an immutable audit history?
- [ ] Enabled `@EnableCassandraAuditing` or its reactive counterpart matching the app model?
- [ ] Annotations come from Spring Data and CQL mappings match exact column names?
- [ ] Pre-assigned entity IDs use a proper `isNew()` strategy: `@Version` or `Persistable`?
- [ ] Measured LWT overhead if using `@Version` on hot write paths?
- [ ] `modifyOnCreate` matches the business contract?
- [ ] `AuditorAware` bean resolves stable actor IDs and rejects anonymous tokens?
- [ ] Scheduled jobs/workers use trusted identities rather than client headers?
- [ ] `DateTimeProvider`/`Clock` standardized on UTC, millisecond precision, and testability?
- [ ] Every repository, template, raw CQL, batch, and consumer path has an audit policy?
- [ ] Direct CQL or `Query + Update` is not mistakenly assumed to run callbacks automatically?
- [ ] If using `@Version`, do all writers honor the concurrency strategy?
- [ ] `createdAt`/`createdBy` are not unintentionally overwritten on updates?
- [ ] Integration tests cover inserts, updates, null fields, actor changes, no-ops, and retries?
- [ ] Verified tenant authorization, data confidentiality, and read permissions on audit fields?
- [ ] Separate TTL/retention policies configured for metadata vs. audit history?
- [ ] Legacy data marked with provenance rather than fabricated creation times/actors?
- [ ] Metrics collected for audit completeness, actor resolution errors, LWTs, and latency?
- [ ] If full history is required, an event log/reconciliation pipeline and integrity controls exist?

## References

- [Spring Data Cassandra — Auditing Configuration](https://docs.spring.io/spring-data/cassandra/reference/cassandra/auditing.html): `@EnableCassandraAuditing`, `AuditorAware`, and reactive auditing.
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/cassandra/reference/data-commons/4.2/auditing.html): the four annotations, `DateTimeProvider`, `AuditorAware`, and `ReactiveAuditorAware`.
- [Spring Data Cassandra — EnableCassandraAuditing Javadoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/config/EnableCassandraAuditing.html): `auditorAwareRef`, `dateTimeProviderRef`, `setDates`, and `modifyOnCreate`.
- [Spring Data Cassandra — Lifecycle Events and Callbacks](https://docs.spring.io/spring-data/cassandra/reference/cassandra/events.html): `AuditingEntityCallback` and the `BeforeConvert` phase.
- [Spring Data Cassandra — Entity State Detection](https://docs.spring.io/spring-data/cassandra/reference/repositories/core-concepts.html): `@Version`, `Persistable`, ID inspection, and Cassandra-specific notes.
- [Spring Data Cassandra — Persisting Entities](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): save, update, and optimistic locking with LWT.
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): primary keys and table schemas.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): upserts, conditional writes, timestamps, and TTLs.
