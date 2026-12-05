# BeforeConvertCallback and BeforeSaveCallback in Spring Data Cassandra

When an entity is saved through Spring Data Cassandra, data does not travel straight from a Java object down to Cassandra. The framework must resolve table metadata, keys, mapped properties, and CQL types, construct an `INSERT` or `UPDATE`, and then hand the statement to the driver. **Entity callbacks** allow an application to intercept specific checkpoints in this lifecycle.

The two most important callbacks before a write operation are **`BeforeConvertCallback<T>`** and **`BeforeSaveCallback<T>`**. Their names look similar, yet the **timing** of when they fire differs—and so does their ability to change the values **actually written to Cassandra**.

- **`BeforeConvertCallback`:** runs **before the entity is converted into a CQL statement**. Entity values modified here can be mapped into the statement prepared for writing.
- **`BeforeSaveCallback`:** runs **after the statement has been built**, yet before saving. The callback can inspect the statement and return the entity; however, **modifying the entity at this stage does not automatically update the values already placed into the statement**.

This lesson belongs to the **Entity Lifecycle and Auditing** chapter of the **SPRING_DATA_CASSANDRA** module. We will build an order-persistence example, clarify callback and auditing order, distinguish synchronous from reactive callbacks, test what actually gets written, and handle issues involving IDs, TTLs, optimistic locking, retries, and side effects.

> **Version and scope:** Example signatures use Spring Data Cassandra based on Java driver 4.x, corresponding to modern Spring Data lines (e.g., 4.x–5.x). Some overloads and lifecycle details depend on your running version; check your project's APIs and integration tests. Examples assume the `commerce` keyspace has already been created appropriately. Do not run this logic directly in production without testing.

## 1. Seeing the Write Lifecycle Clearly

A conceptual entity save flow:

```mermaid
flowchart TD
    A["Service / repository.save(entity)"] --> B["Resolve entity metadata, new/existing state"]
    B --> C["BeforeConvertCallback: can modify entity"]
    C --> D["Auditing in before-convert: created/modified metadata"]
    D --> E["Cassandra mapping converts entity into INSERT/UPDATE Statement"]
    E --> F["BeforeSaveCallback: statement already built"]
    F --> G["Driver sends CQL to Cassandra"]
    G --> H["ACK result / error / timeout"]
    H --> I["Post-write, return entity / other callbacks per API"]
```

**This diagram only illustrates the order of major checkpoints**, not every internal method or lifecycle event across every Spring Data version. Relative positioning of callbacks within the same phase may be affected by `@Order`/`Ordered`.

Decision boundary:

```text
BeforeConvertCallback
       │
       ├─ Mutate object / return a different object
       ▼
  MAPPING TO STATEMENT       ← CRITICAL BOUNDARY
       │
       ▼
BeforeSaveCallback
       │
       ├─ Can observe / validate entity + statement
       └─ Mutating the object here DOES NOT AUTOMATICALLY AFFECT the built statement
       ▼
  Cassandra driver execute
```

Do not confuse `BeforeSaveCallback` with "a last chance to set a field and guarantee the DB receives it." **The name "before save" refers to timing relative to execution, not that mapping will automatically run again.**

### 1.1. Quick Comparison Table

| Criterion | `BeforeConvertCallback<T>` | `BeforeSaveCallback<T>` |
| --- | --- | --- |
| Stage | Before building the CQL statement. | After mapping has built the statement, before execution. |
| Method | `onBeforeConvert(T, CqlIdentifier)` | `onBeforeSave(T, CqlIdentifier, Statement<?>)` |
| Receives statement? | No. | Yes, for observation/inspection in modern APIs. |
| Returns | Original entity or modified entity. | Original entity or modified entity. |
| Modifying a mapped field so DB writes the new value | **Appropriate.** | **Inappropriate** if only mutating the entity after statement creation. |
| Inspecting the constructed statement | Statement does not exist yet. | **Appropriate**, though do not rely on arbitrarily mutating the statement. |
| Default auditing | Cassandra auditing participates in this phase. | Not the typical phase for generating auditing metadata. |
| Responsibility | Normalization, setting defaults, pre-mapping validation. | Final invariant checks, observability metadata, fail-fast decisions. |

## 2. Exact API Signatures and Imports

Cassandra callbacks live in the `org.springframework.data.cassandra.core.mapping.event` package.

### 2.1. BeforeConvertCallback

```java
package example.lifecycle;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import org.springframework.data.cassandra.core.mapping.event.BeforeConvertCallback;

public final class OrderBeforeConvert
        implements BeforeConvertCallback<OrderRecord> {

    @Override
    public OrderRecord onBeforeConvert(
            OrderRecord entity, CqlIdentifier tableName) {

        // At this stage, the mapped Statement has not been created yet.
        return entity;
    }
}
```

In this contract:

- `entity` is the object the framework is preparing to convert into write data.
- `tableName` is a `CqlIdentifier`, **not a raw table name string** supplied by an API client.
- The method returns **a valid entity** (either the same object or a new object for immutable types).
- The returned value becomes the input for the subsequent mapping step.

### 2.2. BeforeSaveCallback

```java
package example.lifecycle;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Statement;
import org.springframework.data.cassandra.core.mapping.event.BeforeSaveCallback;

public final class OrderBeforeSave
        implements BeforeSaveCallback<OrderRecord> {

    @Override
    public OrderRecord onBeforeSave(
            OrderRecord entity,
            CqlIdentifier tableName,
            Statement<?> statement) {

        // The Statement has already been mapped from the entity in a prior step.
        return entity;
    }
}
```

Note that **`Statement<?>`** comes from the Java driver package `com.datastax.oss.driver.api.core.cql`. Do not confuse it with JDBC `java.sql.Statement`.

Java driver 4.x `Statement` instances are typically handled via **immutable builder/copy-style APIs**. `BeforeSaveCallback` does not return a `Statement` to replace the pipeline's CQL statement. Therefore, treat the `statement` parameter as an **object for inspection**, not an official mechanism for patching arbitrary CQL values.

### 2.3. Callbacks Are Spring Components, Not Annotations on Entity Methods

Register a `@Component` implementing the interface or a `@Bean` in the `ApplicationContext`. Do not assume Spring Data Cassandra will automatically discover an entity method named `onBeforeSave` if the class does not register a valid callback.

Being able to filter callbacks by entity type is a benefit of generic `BeforeSaveCallback<OrderRecord>`. Avoid unnecessary "catch-all" `<Object>` callbacks when you only want to handle a specific aggregate.

## 3. A Consistent Domain Model for Practice

Suppose an API manages order statuses. A table supporting lookup by `order_id`:

```sql
CREATE TABLE commerce.orders_by_id (
    order_id uuid PRIMARY KEY,
    tenant_id text,
    status text,
    status_normalized text,
    amount decimal,
    created_at timestamp,
    updated_at timestamp,
    created_by text,
    updated_by text,
    version bigint
);
```

This design serves only the read path **by full partition key `order_id`**. If the product needs to list orders by `tenant_id` and date, you must design another query table or separately evaluated index; callbacks cannot fix CQL/query modeling limitations.

### 3.1. Entity Mapping the Schema

```java
package example.lifecycle;

import java.math.BigDecimal;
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

@Table("orders_by_id")
public class OrderRecord {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("tenant_id")
    private String tenantId;

    @Column("status")
    private String status;

    @Column("status_normalized")
    private String statusNormalized;

    @Column("amount")
    private BigDecimal amount;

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
    @Column("version")
    private Long version;

    public OrderRecord() {}

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public String getStatusNormalized() { return statusNormalized; }
    public void setStatusNormalized(String value) {
        statusNormalized = value;
    }

    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal value) { amount = value; }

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
```

**Why use `@Version Long`?**

In this example, the service assigns the `UUID` before saving. For entities not implementing `Persistable`, `Long version = null` typically helps Spring Data recognize a new entity even when the ID is already non-null. This also introduces **optimistic locking/LWT** into the framework's save path, which is **not free in performance**. We use `@Version` here to demonstrate accurate auditing with pre-assigned IDs; if an application does not want versioned writes, choose a suitable `isNew` strategy and test it separately.

Do not manually assign `version = 0L` on a new object when using a `null`-based wrapper version strategy, as that can cause the framework to treat it as an existing entity.

### 3.2. Repository

```java
package example.lifecycle;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderRecord, UUID> {
}
```

Repositories and `CassandraTemplate` executing appropriate entity save paths can trigger matching registered callbacks. **Do not assume raw driver `CqlSession.execute(...)` or `CqlTemplate.execute(...)` automatically passes through entity callbacks** — they operate at the CQL level.

## 4. BeforeConvertCallback: Normalizing Data Before Mapping

Suppose the application receives `status = " shipped "` yet also wants to store `status_normalized = "SHIPPED"` for consistent querying/display.

```java
package example.lifecycle;

import java.util.Locale;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.data.cassandra.core.mapping.event.BeforeConvertCallback;

@Component
@Order(50)
public final class OrderNormalizationCallback
        implements BeforeConvertCallback<OrderRecord> {

    @Override
    public OrderRecord onBeforeConvert(
            OrderRecord entity, CqlIdentifier tableName) {

        if (entity.getStatus() == null
                || entity.getStatus().isBlank()) {
            throw new IllegalArgumentException("Order status is required");
        }

        String normalized = entity.getStatus()
            .trim()
            .toUpperCase(Locale.ROOT);

        entity.setStatusNormalized(normalized);
        return entity;
    }
}
```

**Why is this callback suitable?** Because it runs before the entity is converted into a CQL statement. On write paths with mapping callbacks, the `status_normalized` value set here is read by the framework and included in the resulting mutation.

If you also want to store the normalized `status`, you can call `entity.setStatus(normalized)` here. However, clarify the API/domain contract first: do not arbitrarily overwrite user-submitted fields if preserving the raw input matters for auditing.

### 4.1. Good Uses of BeforeConvertCallback

- Computing a derived value from the entity's own fields, such as `statusNormalized`.
- Applying deterministic defaults when data is missing.
- Validating **entity invariants before mapping**.
- Normalizing formatting before columns are converted to Cassandra types.
- For immutable entities, returning a **new object containing the normalized values**, rather than trying to mutate final fields via reflection.

### 4.2. What Not to Put Here

- Reading another Cassandra row over the network to fill in "missing values."
- Sending emails, calling a payment service, or writing to a history table directly without idempotency.
- Automatically regenerating `orderId` on every save or retry.
- Assigning versions from the machine clock while bypassing `@Version`.
- Deciding access control purely from a self-reported client field.
- Extracting secrets/PII and writing them to logs.

Callbacks can run again when a service retries. **Keep them fast, deterministic, and as free of side effects as possible.**

### 4.3. Never Silently Mutate the Partition Key

If a callback changes `order_id` or a partition key component on an update, the framework may write to a **different partition** or fail due to mapping/logic errors. A "change order status" request must never turn into "create a new order under a different key."

If identifiers are needed, assign the ID once in the command/factory layer before saving. If a callback assigns IDs on creation, you must prove the ID is **stable across retries, resubscriptions, and serialization**; calling `UUID.randomUUID()` every time the callback runs can create duplicate business rows.

## 5. BeforeSaveCallback: Observing and Validating Before Execution

When `BeforeSaveCallback` runs, the statement has already been built from the entity. This is an appropriate place to **verify final invariants** or collect lightweight observability metadata.

```java
package example.lifecycle;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Statement;
import org.springframework.core.annotation.Order;
import org.springframework.data.cassandra.core.mapping.event.BeforeSaveCallback;
import org.springframework.stereotype.Component;

@Component
@Order(200)
public final class OrderBeforeSaveGuard
        implements BeforeSaveCallback<OrderRecord> {

    @Override
    public OrderRecord onBeforeSave(
            OrderRecord entity,
            CqlIdentifier tableName,
            Statement<?> statement) {

        if (entity.getOrderId() == null) {
            throw new IllegalStateException("Order key must not be null");
        }
        if (entity.getStatusNormalized() == null) {
            throw new IllegalStateException(
                "Status was not normalized before mapping");
        }

        if (!tableName.equals(CqlIdentifier.fromCql("orders_by_id"))) {
            throw new IllegalStateException("Unexpected target table");
        }

        // Observe only the statement type; do not log full CQL + values.
        String statementType = statement.getClass().getSimpleName();
        if (statementType.isBlank()) {
            throw new IllegalStateException("Missing statement metadata");
        }

        return entity;
    }
}
```

The `statementType` check illustrates that the statement **already exists at this point**, not a mandatory production policy. Check the actual statement types and bindings produced by your framework version; do not couple code tightly to internal implementation class names that may change.

### 5.1. Anti-Pattern: Editing a Field Expecting the Statement to Rebuild

```java
@Override
public OrderRecord onBeforeSave(
        OrderRecord entity,
        CqlIdentifier tableName,
        Statement<?> statement) {

    entity.setStatusNormalized("ARCHIVED"); // TOO LATE for the already-built mutation.
    return entity;
}
```

This is a **misuse example**, shown strictly to highlight ordering. Calling a setter in `BeforeSaveCallback` may mutate the in-memory object and propagate it to the caller, yet the already-built statement **is not automatically re-mapped by the framework** simply because the callback returned that object.

The consequence can be:

```text
statusNormalized value before mapping: "SHIPPED"
Built statement: status_normalized = "SHIPPED"
BeforeSaveCallback mutates entity: "ARCHIVED"
Executed CQL: still writes "SHIPPED"
Java object in memory: may show "ARCHIVED"
→ In-memory object state and DB state DO NOT match.
```

**Fix:** Move data-mutation logic into `BeforeConvertCallback` or the service layer prior to save. Keep `BeforeSaveCallback` strictly for inspection/validation.

### 5.2. Should You Mutate Statement<?> Directly?

Do not treat this as a standard API for arbitrarily patching CQL statement contents:

- Modern Java driver Statement APIs generally use methods returning a **new statement copy** rather than mutating in place.
- `BeforeSaveCallback` returns `T entity`, **not a new `Statement<?>`** for the framework to swap in.
- Even if a specific implementation/version exposes partial mutable state, logic relying on that detail is brittle across upgrades.
- Changes to CQL, TTL, or consistency belong in **supported statement/query options or explicit CQL paths**, rather than hidden callback mutations.

Recent API documentation emphasizes **inspecting the statement**. To control what is actually written, prefer **BeforeConvert**, appropriate converters/mappings, or CQL statements built through supported APIs.

## 6. At Which Stage Does Spring Data Cassandra Auditing Run?

Spring Data provides an **auditing** mechanism to assign metadata when entities are created or modified, such as:

- `@CreatedDate` — creation timestamp.
- `@LastModifiedDate` — modification timestamp.
- `@CreatedBy` — creating actor.
- `@LastModifiedBy` — modifying actor.

For Cassandra, auditing is integrated via **`AuditingEntityCallback`**, which runs during the **BeforeConvert** phase so auditing values can subsequently be mapped into the statement.

In official documentation, the auditing callback has **order 100**. Custom callbacks without an explicit order typically run at **`Ordered.LOWEST_PRECEDENCE`**; avoid inadvertently writing logic that depends on auditing while assuming it runs beforehand.

### 6.1. Ordering When Multiple BeforeConvertCallbacks Exist

Example declarations:

```java
@Component
@Order(50)
class NormalizeBeforeAuditing implements BeforeConvertCallback<OrderRecord> {
    @Override
    public OrderRecord onBeforeConvert(
            OrderRecord entity, CqlIdentifier tableName) {
        // Runs earlier than auditing order 100 in this configuration.
        return entity;
    }
}
```

And:

```java
@Component
@Order(200)
class CheckAfterAuditing implements BeforeConvertCallback<OrderRecord> {
    @Override
    public OrderRecord onBeforeConvert(
            OrderRecord entity, CqlIdentifier tableName) {
        // Can observe auditing fields already populated
        // if auditing is enabled and the entity is valid.
        return entity;
    }
}
```

Conceptual sequence:

```text
BeforeConvert @Order(50)    -> Normalize data
Auditing callback order 100 -> Populate auditing metadata
BeforeConvert @Order(200)   -> Validate auditing/invariants
Mapping                     -> Build Statement
BeforeSave @Order(200)      -> Inspect statement, fail-fast if needed
Execute                     -> Cassandra
```

**`@Order(200)` on a `BeforeSaveCallback` does not share the "BeforeConvert queue."** The two callback types operate at distinct checkpoints; order values apply only within their respective callback groups.

Never depend on the relative order of two callbacks sharing the **same order** when one relies on the other. Assign explicit order values or combine related logic into one callback.

### 6.2. Auditing Is Not the Absolute Source of Truth for Business Actions

`@CreatedDate`/`@LastModifiedDate` and `@CreatedBy`/`@LastModifiedBy` record **metadata from writes routed through Spring Data**, not a complete history of every event in the cluster:

- Raw CQL, driver calls, or external writers outside Spring Data bypass callbacks.
- A mutation may be retried after a timeout and regenerate metadata.
- Multiple access tables/projections do not automatically share the same auditing metadata.
- Cassandra's write timestamp and the entity's `updated_at` are two distinct concepts.
- A user modifying state externally may not match the principal/actor known to the application context.

If you need an **immutable audit trail** or compliance-grade history, design a dedicated event/history table and persistence protocol; do not treat the four auditing annotations as a complete event ledger.

## 7. Properly Enabling Auditing in Spring

Imperative configuration:

```java
package example.lifecycle;

import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;
import org.springframework.data.domain.AuditorAware;

@Configuration
@EnableCassandraAuditing
public class CassandraAuditConfig {

    @Bean
    AuditorAware<String> auditorAware() {
        // Demo background worker: uses a fixed actor with a clear origin.
        // Production must extract the authenticated principal.
        return () -> Optional.of("system-worker");
    }
}
```

When auditing is enabled and entity metadata matches, Spring Data can assign audit fields during `BeforeConvert`.

**You do not need to implement `AuditorAware` if you only track created/modified dates**, but you do need an appropriate provider when tracking users/actors. If multiple `AuditorAware` beans exist, specify `auditorAwareRef` or ensure a single unambiguous configuration.

### 7.1. Configuring the Actor in Web Applications

Do not hardcode `"system-worker"` for every production request. Extract the actor from an **authenticated** identity/principal:

- HTTP requests: actor from `SecurityContext` or a verified authentication mechanism.
- Message consumers: actor from verified/signed/ACL-checked event metadata.
- Scheduled jobs: explicit scoped system actor such as `"maintenance-job"`.
- Multi-tenant apps: tenant ID must be authorized independently, never trusted blindly from request payloads.

Do not trust client-supplied `createdBy`/`updatedBy` fields as the "source of truth" when server-side callbacks/auditing are responsible for identifying the actor.

### 7.2. @CreatedDate Depends on New-Entity Detection

Spring Data uses an entity-state detection mechanism to identify new entities. With a pre-assigned ID:

```java
OrderRecord row = new OrderRecord();
row.setOrderId(UUID.randomUUID());
row.setStatus("NEW");
// version of @Version Long is still null.
repository.save(row);
```

`@Version Long` being `null` generally signals to the framework that the entity is **new** on save, even when the UUID is already set. Auditing on creation will handle created metadata accordingly. Remember that optimistic locking uses LWT on versioned save paths, incurring higher write cost.

Without `@Version` or `Persistable`, a non-null ID may cause the framework to **treat the entity as existing**, preventing `@CreatedDate` from being populated as expected. Do not work around this by setting `createdDate` in `BeforeSaveCallback`; fix your newness-detection strategy or move field initialization before mapping.

## 8. BeforeConvert and BeforeSave with Mutable/Immutable Entities

The examples above use setters (mutable entities). However, many domain models use immutable values.

### 8.1. Mutable Entity

```java
@Override
public OrderRecord onBeforeConvert(
        OrderRecord entity, CqlIdentifier tableName) {
    entity.setStatusNormalized(
        entity.getStatus().trim().toUpperCase(Locale.ROOT)
    );
    return entity;
}
```

With a mutable entity, the callback can mutate the instance itself and return it. Still, ensure the same instance is **not mutated concurrently by multiple threads**, especially in async or reactive code.

### 8.2. Immutable Entity: Returning a New Object Before Mapping

Example using a Java record to illustrate immutable domain values:

```java
public record ImmutableOrder(
    java.util.UUID id,
    String status,
    String normalizedStatus
) {
    public ImmutableOrder withNormalizedStatus(String value) {
        return new ImmutableOrder(id, status, value);
    }
}
```

Callback logic:

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import org.springframework.data.cassandra.core.mapping.event.BeforeConvertCallback;

public class ImmutableOrderNormalizer
        implements BeforeConvertCallback<ImmutableOrder> {

    @Override
    public ImmutableOrder onBeforeConvert(
            ImmutableOrder entity, CqlIdentifier tableName) {

        String normalized = entity.status()
            .trim()
            .toUpperCase(java.util.Locale.ROOT);

        return entity.withNormalizedStatus(normalized);
    }
}
```

This is a **Java example demonstrating the pattern of returning a new object**, not a complete persisted entity. When applying it to Cassandra, you must add mapping metadata for immutable/record types, constructor binding, keys, converters, and unit/integration tests.

Never return an object of a type other than `T` or `null` expecting the framework to guess the next domain entity.

### 8.3. Avoiding "Java Changed Yet DB Stayed Old"

With immutable entities, a common mistake is using `BeforeSaveCallback` to create and return a copy with the new status without realizing the statement still contains data from the old instance. **Every field to be persisted must be finalized before the mapping step.**

## 9. Lifecycle Events and EntityCallbacks Are Not the Same

Spring Data Cassandra includes **ApplicationEvents** like `BeforeSaveEvent` and the `AbstractCassandraEventListener`. These differ from **EntityCallbacks**.

| Criterion | ApplicationEvent / Listener | EntityCallback |
| --- | --- | --- |
| Mechanism | Spring `ApplicationEventMulticaster`. | Entity callback infrastructure. |
| Goal | Lifecycle observation; internal event-driven integration. | Intercept/transform entities at defined checkpoints. |
| Ordering | Depends on event multicaster and listeners. | Ordered via `@Order`/`Ordered`. |
| Async multicaster | Can run listeners on another thread; hard to guarantee timely entity mutation. | Integrated into processing chain, with separate sync/reactive paths. |
| Immutable entities | Event-based mutation is awkward. | Callbacks can return a new object. |
| Recommendation when changing persisted values | Not the primary choice. | **`BeforeConvertCallback`**. |

In Spring Data Cassandra, lifecycle events can be published **before callbacks** at relevant checkpoints; do not rely on event listeners racing against callbacks to overwrite data.

If a team already has an `AbstractCassandraEventListener.onBeforeSave(...)` and adds a `BeforeSaveCallback`, recognize both exist and test the exact behavior on your framework version. Do not confuse a listener's `onBeforeSave` method name with the **`BeforeSaveCallback<T>`** interface.

### 9.1. Does Disabling ApplicationEvents Mean No Callbacks?

No. They are separate mechanisms. Configuration that disables template lifecycle events **must not be assumed** to disable all entity callbacks/auditing, or vice versa. Verify the exact persistence path and configuration on your running version.

If code invokes raw driver `CqlSession.execute`, it bypasses both Spring Data mapping events and callbacks; this is why auditing cannot be viewed as a global mechanism enforced across every CQL writer.

## 10. Synchronous and Reactive Callbacks Are Separate Interface Families

Spring Data Cassandra supports both imperative and reactive APIs. **Synchronous APIs invoke synchronous callbacks; reactive APIs invoke reactive callbacks.**

| Persistence Path | Appropriate Interface |
| --- | --- |
| `CassandraRepository.save` / `CassandraTemplate.insert/update` | `BeforeConvertCallback<T>`, `BeforeSaveCallback<T>` |
| `ReactiveCassandraRepository.save` / `ReactiveCassandraTemplate` | `ReactiveBeforeConvertCallback<T>`, `ReactiveBeforeSaveCallback<T>` |
| `CqlTemplate.execute` | Does not automatically pass through entity mapping callbacks. |
| `CqlSession.execute/executeAsync` | Does not automatically pass through entity mapping callbacks. |

### 10.1. ReactiveBeforeConvertCallback

```java
package example.lifecycle;

import java.util.Locale;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import org.reactivestreams.Publisher;
import org.springframework.data.cassandra.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class ReactiveOrderNormalize
        implements ReactiveBeforeConvertCallback<OrderRecord> {

    @Override
    public Publisher<OrderRecord> onBeforeConvert(
            OrderRecord entity, CqlIdentifier tableName) {

        return Mono.fromSupplier(() -> {
            if (entity.getStatus() == null) {
                throw new IllegalArgumentException("Missing status");
            }

            entity.setStatusNormalized(entity.getStatus()
                .trim()
                .toUpperCase(Locale.ROOT));

            return entity;
        });
    }
}
```

A reactive callback returns `Publisher<T>`; here `Mono.fromSupplier` defers execution until the framework subscribes. Never return `null` instead of a publisher, or return an empty `Mono` when the contract requires emitting the entity to continue saving.

### 10.2. ReactiveBeforeSaveCallback

```java
package example.lifecycle;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Statement;
import org.reactivestreams.Publisher;
import org.springframework.data.cassandra.core.mapping.event.ReactiveBeforeSaveCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class ReactiveOrderBeforeSave
        implements ReactiveBeforeSaveCallback<OrderRecord> {

    @Override
    public Publisher<OrderRecord> onBeforeSave(
            OrderRecord entity,
            CqlIdentifier tableName,
            Statement<?> statement) {

        return Mono.fromSupplier(() -> {
            if (entity.getStatusNormalized() == null) {
                throw new IllegalStateException(
                    "Missing normalized status before execution");
            }
            return entity;
        });
    }
}
```

**Do not modify a mapped field here assuming the reactive driver statement will rebuild.** The pre/post-mapping rule remains identical in reactive APIs.

### 10.3. Do Not Mix Sync and Reactive Callbacks Expecting Both to Run

An application using both `CassandraTemplate` and `ReactiveCassandraTemplate` must:

- Register both callback families if the same rules must apply to both paths.
- Extract pure logic like `normalizeStatus(...)` into a shared function to prevent business drift.
- Test **both persistence paths separately** rather than testing a blocking repository and assuming the reactive callback works.
- Never call `block()` inside a reactive callback to wait on CQL/HTTP; doing so can stall reactive threads.

### 10.4. Reactive Auditing

To enable reactive auditing, use `@EnableReactiveCassandraAuditing` and an appropriate `ReactiveAuditorAware<?>` provider. Minimal example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableReactiveCassandraAuditing;
import org.springframework.data.domain.ReactiveAuditorAware;
import reactor.core.publisher.Mono;

@Configuration
@EnableReactiveCassandraAuditing
public class ReactiveCassandraAuditConfig {

    @Bean
    ReactiveAuditorAware<String> reactiveAuditorAware() {
        return () -> Mono.just("system-worker");
    }
}
```

This is only an **actor for a test worker**. In WebFlux, the real actor typically must be retrieved from the Reactor context or configured reactive security; do not assume `ThreadLocal`/MDC from an HTTP thread follows every callback.

If the same application enables both sync and reactive auditing, verify bean configurations, auditor providers, and exact persistence paths to avoid wrong metadata sources.

## 11. Nulls, Validation, and Partial Updates: Proceed with Caution

Suppose a REST PATCH only updates `status`, yet the DTO accidentally has `amount = null`. If the service constructs a full entity and calls `repository.save(entity)`, mapping may overwrite extra fields or create tombstones by writing `null`, depending on the API and settings.

A `BeforeConvertCallback` **cannot tell for sure which fields the user intended to send** if the API layer erased the distinction between:

- **Absent**: field did not appear in the PATCH payload.
- **Null**: client explicitly wants to clear the value.
- **Present value**: client wants to write a new value.

Do not "fix" all nulls inside a callback by querying existing DB values, because:

1. It introduces a non-atomic read–modify–write cycle.
2. It races with concurrent writers.
3. It can break deletion semantics.
4. It makes callbacks blocking and hard to retry safely.

### 11.1. Better: Dedicated Commands and Explicit CQL

```java
public record ChangeOrderStatus(
    java.util.UUID orderId,
    String nextStatus
) {}
```

The service can use `CqlTemplate` with a statement:

```sql
UPDATE commerce.orders_by_id
SET status = ?, status_normalized = ?
WHERE order_id = ?;
```

However, **raw CQL will not run `BeforeConvertCallback`**. If the same normalization rule is required, the service must call a **shared pure function** before binding the statement.

Separate concerns clearly:

- Domain rules that must hold for **every writer** → belong in service/domain/validation layers and schema/protocol design.
- Logic supporting the **entity mapping path** → can live in callbacks.
- Logic that **must prevent concurrent overwrites** → use `@Version`/LWT, never treat callbacks as transaction locks.

## 12. Callbacks Do Not Alter Cassandra Rules for Consistency, TTL, and LWT

### 12.1. Consistency

Even after callbacks run, the mutation still must satisfy the consistency level chosen by the Cassandra statement/driver, such as `LOCAL_QUORUM` for the appropriate RF/topology. Callbacks have no visibility into whether all replicas have converged.

Do not attempt to change CL inside `BeforeSaveCallback` by expecting direct statement mutation; configure statement options on supported APIs or use explicit Java driver CQL paths.

### 12.2. TTL

When rewriting one or more columns, the TTL of **written values** can change. If a callback normalizes one value and the framework re-maps the entire entity, other columns may also be included in the mutation depending on the operation and mapping settings.

Example:

```sql
UPDATE commerce.orders_by_id USING TTL 3600
SET status = 'SHIPPED'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

This statement writes only `status` with a 3600-second TTL; callbacks do not independently decide TTLs for other columns. Conversely, an entity-level save can have a broader write scope—inspect the generated CQL.

**Do not** modify `createdAt` inside `BeforeSaveCallback` expecting the `created_at` column already inside a prepared statement to change along with it.

### 12.3. Optimistic Locking

When an entity uses `@Version`, Spring Data can use LWT to guard writes against stale entities. Callbacks do not turn a plain `UPDATE` into `UPDATE ... IF version=?` if the save path does not use the optimistic protocol.

```sql
UPDATE commerce.orders_by_id
SET status = 'SHIPPED', version = 3
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 2;
```

If the condition is not satisfied, **the callback may already have run while the mutation was not applied**. Thus side effects inside a callback can occur **even though the DB did not change** — a major reason never to send emails or webhooks directly from callbacks.

## 13. Exceptions, Retries, and Side Effects: Callbacks Can Re-Run

Consider a request:

```text
BeforeConvertCallback normalized → Mapping → BeforeSaveCallback
→ Cassandra receives mutation → response lost → client timeout
→ Service retries → callbacks run again
```

What can happen:

- The first attempt **succeeded**, yet the client timed out.
- The retry writes again or hits an optimistic conflict.
- `@LastModifiedDate` gets assigned a new timestamp.
- If a callback sends email, the email is sent **twice**.
- If a callback generates a new UUID, an extra row may be created.
- If a callback updates a TTL/time-based field with `Instant.now()`, the retry may extend data lifetime.

### 13.1. Guidelines for Safe Callback Design

1. **Deterministic** for the same entity and acceptable context.
2. **Idempotent** whenever retries are possible.
3. **No external non-DB side effects** without a guaranteed persistence protocol.
4. Never call `repository.save` on another entity from inside a callback — this easily causes recursion, hidden queries, and circular dependencies.
5. Do not swallow errors; failed validation should throw a clear exception **before sending CQL**.
6. Never treat a callback invocation as proof Cassandra committed.

### 13.2. What Does Throwing an Exception in BeforeSave Mean?

If `onBeforeSave` throws an exception in normal execution flow, the intended write operation **has not yet been sent by the subsequent execute step**. Even so, do not assume the entire preceding workflow had no side effects: earlier callbacks/lifecycle events may have run, and other CQL requests may already have been dispatched independently.

Avoid:

```java
// Anti-pattern: catching every error and pretending save succeeded.
try {
    repository.save(row);
} catch (Exception ignored) {
    return row;
}
```

If callback validation fails, report the error; if Cassandra times out, distinguish an **unknown outcome** from an LWT condition failure and reconcile by primary key/version.

## 14. Auditing and Distributed Data: Explicit Limitations

Auditing metadata in a row represents the **current state of the record**, not an **immutable event stream**.

Example current row:

```json
{
  "orderId": "11111111-1111-1111-1111-111111111111",
  "status": "SHIPPED",
  "createdBy": "web-user-17",
  "updatedBy": "worker-2",
  "createdAt": "2026-11-25T08:00:00Z",
  "updatedAt": "2026-11-25T09:15:00Z"
}
```

From this row alone, you **cannot reconstruct** the transitions `CREATED → PAID → PACKED → SHIPPED`, who approved each step, or which events were replayed. If the application requires historical auditing, you need:

- A history table designed with clear **queries and partition keys**.
- Event IDs/operation IDs for deduplication.
- Versions and LWT conditions if overwrites must be prevented.
- Retention/TTL, edit/delete, and access-control policies.
- Reconciliation workflows when current state and history diverge.
- Rules protecting personal data inside audit payloads.

Do not use `BeforeSaveCallback` to sneak in an `INSERT` to a history table assuming **both tables are written atomically**. If the parent save fails or hits a CAS conflict, the event may already be written, causing history to reflect an operation that **was never actually accepted**.

## 15. Integration Testing: Values Changed in BeforeConvert Must Reach the DB

Mocking `OrderNormalizationCallback` directly proves only that your Java method works, **not** that Spring Data registered the callback and mapped the value properly.

An integration test must verify:

1. The Spring context loads callback beans and auditing configuration.
2. The CQL table exists and column mappings match.
3. The entity has a new ID and `version == null` per the chosen strategy.
4. Persistence uses an **entity-level** repository/template rather than raw driver writes.
5. Data is read back from Cassandra via repository or CQL.
6. `status_normalized` is genuinely persisted and audit dates are reasonable.
7. Where needed, callback ordering is measured/proven.

### 15.1. JUnit 5 with CassandraRepository

```java
package example.lifecycle;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderLifecycleIntegrationTest {

    @Autowired
    OrderRepository repository;

    @Test
    void beforeConvertNormalizesValueBeforeItIsPersisted() {
        OrderRecord row = new OrderRecord();
        row.setOrderId(UUID.randomUUID());
        row.setTenantId("shop-42");
        row.setStatus(" shipped ");
        row.setAmount(new BigDecimal("250000.00"));

        // @Version Long = null helps the framework recognize this as a new entity.
        assertNull(row.getVersion());

        OrderRecord saved = repository.save(row);
        OrderRecord loaded = repository.findById(saved.getOrderId())
            .orElseThrow();

        assertEquals("SHIPPED", loaded.getStatusNormalized());
        assertEquals(" shipped ", loaded.getStatus());
        assertNotNull(loaded.getCreatedAt());
        assertNotNull(loaded.getUpdatedAt());

        assertNotNull(loaded.getVersion());
    }
}
```

Preconditions:

- `@EnableCassandraAuditing` is enabled with proper bean configuration.
- `OrderNormalizationCallback` and `OrderBeforeSaveGuard` are component-scanned.
- Keyspace/schema `commerce.orders_by_id` exists; table and column names match mapping.
- `CqlSession` targets the `commerce` keyspace (or equivalent configured mapping).
- No other writer uses the same UUID, and dependencies have compatible versions.
- Auditing sets timestamps according to Spring Data configuration.

**If the test fails because the callback was never called**, check whether `CassandraTemplate` was instantiated manually outside the `ApplicationContext`, whether callback beans missed component scanning, or whether raw `CqlTemplate` was used. Never "fix" it with `Thread.sleep` or by calling the callback manually inside the test and claiming integration passed.

### 15.2. Test Confirming BeforeSave Is Too Late to Mutate Mapped Fields

Do not register an intentionally broken callback in production just to prove this error. In an isolated test profile you can:

- Exclude/disable any broken production mutation callback.
- Register a `BeforeSaveCallback` that only changes `statusNormalized` from `"SHIPPED"` to `"NOT_PERSISTED"`.
- Save the entity via the template.
- Read back with a **fresh query** and confirm CQL still wrote the pre-mapped value rather than the post-mapping edit.

Test conclusions must rely on the actual DB row, not just `assertEquals` on the returned Java object.

Note that exact behavior on the returned Java entity instance can differ between immutable and mutable mappings. **The key invariant is that an already-built statement does not rebuild itself from a setter inside BeforeSave.**

## 16. Testing Callback Order and Auditing

### 16.1. Distinguishing Callback Invocations from Commit Outcomes

A callback can increment a counter for observation:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.core.annotation.Order;
import org.springframework.data.cassandra.core.mapping.event.BeforeConvertCallback;
import com.datastax.oss.driver.api.core.CqlIdentifier;

@Order(50)
class CountingBeforeConvert implements BeforeConvertCallback<OrderRecord> {

    private final AtomicInteger invocations = new AtomicInteger();

    @Override
    public OrderRecord onBeforeConvert(
            OrderRecord entity, CqlIdentifier tableName) {
        invocations.incrementAndGet();
        return entity;
    }

    int getInvocations() {
        return invocations.get();
    }
}
```

In a test profile, one `repository.save` typically invokes the callback on matching mapping paths. However, the counter only reflects **how many times the callback ran**, not how many mutations committed. Retries, failed saves, or other methods can cause invocation counts and persisted row counts to diverge.

### 16.2. Testing Auditing Order with Multiple Callbacks

To verify that `createdAt` populated by auditing is available to another callback:

```java
@Component
@Order(200)
class AuditFieldsGuard
        implements BeforeConvertCallback<OrderRecord> {

    @Override
    public OrderRecord onBeforeConvert(
            OrderRecord entity, CqlIdentifier tableName) {
        // When auditing is enabled and the entity is detected as new,
        // createdAt is expected to be set by AuditingEntityCallback (order 100).
        if (entity.getCreatedAt() == null) {
            throw new IllegalStateException("createdAt not initialized");
        }
        return entity;
    }
}
```

This example is **conditional**. If the application disables auditing, omits `@CreatedDate`, or saves legacy records with a different newness-detection state, the guard could reject saves. Use it only when this invariant is **guaranteed by the system**.

### 16.3. Additional Test Cases

| Case | Expectation |
| --- | --- |
| Status with spaces/lowercase | `BeforeConvert` normalizes the persisted value. |
| Null status | Validation fails before sending CQL. |
| New entity with pre-assigned UUID | Auditing recognizes "new" via `@Version Long=null` or chosen `isNew` strategy. |
| Entity update with stale version | LWT/optimistic conflict; callback may have run yet DB is not overwritten. |
| Raw CQL update | Entity callbacks are **not** called; data must be normalized explicitly if needed. |
| Reactive repository save | Runs **`ReactiveBeforeConvert`/`ReactiveBeforeSave`**, not synchronous callbacks. |
| Save retried after timeout | No duplicate events/IDs or uncontrolled side effects. |
| Immutable entity | Callback returning a new object is mapped accurately. |
| Multi-tenant | Table name/tenant authorization and principal are not taken from untrusted data. |

## 17. Testing Reactive Callbacks with StepVerifier

With a dedicated `ReactiveCassandraRepository<OrderRecord, UUID>` in a reactive environment:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveOrderRepository
        extends ReactiveCassandraRepository<OrderRecord, UUID> {
}
```

Integration test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveOrderLifecycleIntegrationTest {

    @Autowired
    ReactiveOrderRepository repository;

    @Test
    void reactiveBeforeConvertRunsWhenSaveIsSubscribed() {
        OrderRecord row = new OrderRecord();
        row.setOrderId(UUID.randomUUID());
        row.setTenantId("shop-42");
        row.setStatus(" packed ");
        row.setAmount(new BigDecimal("10000.00"));

        var pipeline = repository.save(row)
            .flatMap(saved -> repository.findById(saved.getOrderId()));

        StepVerifier.create(pipeline)
            .assertNext(loaded ->
                assertEquals("PACKED", loaded.getStatusNormalized()))
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
```

**Timing explanation:**

- With a cold reactive repository publisher, creating the `pipeline` variable does not mean CQL has executed.
- `StepVerifier.verify(...)` performs subscription and awaits signals.
- `ReactiveBeforeConvertCallback` executes inside the processing chain at the appropriate stage and can return `Mono<OrderRecord>`.
- Never call `block()` inside a reactive callback.
- Registering only synchronous `BeforeConvertCallback` does not automatically run it on reactive APIs.

Use an appropriate reactive profile/context when both imperative and reactive repositories coexist; never assume both auditing setups are active and working merely because annotations exist on the entity.

## 18. Common Errors and Fixes Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Status changed in `BeforeSave` yet DB stays unchanged | Statement already mapped before callback. | Move logic to `BeforeConvert`. |
| `BeforeConvert` is never called | Callback is not a Spring bean or code uses raw CQL. | Check component scanning, context/template API. |
| Auditing dates are not saved | Auditing not enabled, wrong annotation, or new detection. | Enable auditing; check ID/version/`Persistable`. |
| `@CreatedDate` not set when UUID already exists | Entity treated as existing when checking ID alone. | `@Version Long` or `Persistable.isNew` per design. |
| Callback sees null audit fields | Ordered before `AuditingEntityCallback` or auditing off. | Set appropriate `@Order`; test full lifecycle. |
| `createdBy` is always `system-worker` | Demo `AuditorAware` left in production. | Provide authenticated principal and distinguish system actors. |
| Callback runs multiple times | Retries, multiple saves, or reactive resubscription. | Keep callbacks deterministic and idempotent. |
| LWT conflict occurs yet email already sent | Side effect executed in callback before commit. | Move to outbox/workflow with idempotency. |
| Callback changes partition key | Key becomes inconsistent, potentially creating new rows. | Keep IDs stable across lifecycle and retries. |
| Reactive save ignores sync callback | Sync and reactive use separate interfaces. | Register `ReactiveBeforeConvertCallback`. |
| `BeforeSaveCallback` edits statement with no effect | Statements are immutable/callback doesn't return new statement. | Use appropriate options/mapping/CQL APIs. |
| Blocking callback slows down API | Query/HTTP call inside callback. | Move out to service/workflow; use async reactive if needed. |
| Java state differs from DB | Entity mutated after mapping. | Mutate in `BeforeConvert` and assert DB row. |
| Validation turns null into wrong value | Callback cannot distinguish PATCH absent vs. null. | Use command DTOs separating absent/null and partial CQL. |
| Current row only has `updatedBy`, no history | Auditing fields are not an event log. | Build separate history/outbox/projection if needed. |
| Timeout leaves two records | ID regenerated or non-idempotent retry. | Stable IDs, idempotency, read reconciliation. |
| TTL changes unexpectedly | Entity save rewrites multiple cells or default TTL applies. | Inspect generated CQL and per-column TTLs. |

## 19. Checklist Before Using Both Callbacks

1. **What is the actual persistence path?** Repository, `CassandraTemplate`, `ReactiveTemplate`, or raw CQL?
2. **Does data need to change before or after mapping?** If it must persist, choose `BeforeConvert`.
3. **Is the callback's generic type `T` accurate?** Specific root entity or broad `Object`?
4. **Is the callback a Spring bean in the right `ApplicationContext`?**
5. **Is auditing enabled with the right `AuditorAware`/`ReactiveAuditorAware`?**
6. **Does `@Order` conflict with auditing (order 100)?**
7. **Do ID/version settings cause new vs. existing misdetection?**
8. **Does any callback modify the partition key or version?** If so, why?
9. **For immutable entities, does returning a copy map properly?**
10. **Does the callback make network calls, block, send email, or write to another DB?** Avoid doing so.
11. **Could retries, timeouts, or CAS conflicts trigger duplicate side effects?**
12. **Do raw CQL writers enforce the same domain invariants?**
13. **Are Cassandra TTL, consistency, and partial updates handled properly?**
14. **Have you tested with database readback rather than checking only Java objects?**
15. **If reactive, who subscribes and does the callback emit the entity in its `Publisher`?**

## 20. Scenario Exercises

**Exercise 1 — Value Changed Too Late.** A `BeforeSaveCallback` changes `entity.statusNormalized` from `NEW` to `PAID`. Why might the DB still record `NEW`? Where should you fix it?

**Exercise 2 — Choosing a Callback.** You need to trim and uppercase a status before writing a row; do you choose `BeforeConvertCallback` or `BeforeSaveCallback`?

**Exercise 3 — Inspecting Statements.** You need to log the statement type/CQL shape without logging PII. Which callback receives a `Statement<?>` parameter, and what should you avoid logging?

**Exercise 4 — Auditing Order.** A callback with `@Order(50)` reads `entity.createdAt` and sees `null`. Why? Write the proper ordering position to read metadata after auditing.

**Exercise 5 — Pre-Assigned UUID.** An entity has a newly generated ID without `@Version` or `Persistable`, and `@CreatedDate` does not appear. Why does the new-entity detection mechanism matter?

**Exercise 6 — Reactive APIs.** An application uses `ReactiveCassandraTemplate` yet only registers a synchronous `BeforeConvertCallback`. Can you expect it to run automatically?

**Exercise 7 — Retries.** A callback calls `UUID.randomUUID()` on creation and sends an email inside `onBeforeSave`. A write times out and the service retries. What consequences can occur?

**Exercise 8 — Raw CQL.** A worker runs `CqlTemplate.execute("UPDATE ...")`. Are `@LastModifiedDate` and normalization callbacks guaranteed to run?

**Exercise 9 — Immutable Entities.** A callback needs to update a value in a Java record. Should it mutate a final field or create and return a new record, and at which checkpoint?

**Exercise 10 — Version Conflict.** `BeforeConvertCallback` ran, and then the `@Version` save hit an optimistic locking conflict. Can you infer that the callback equals a committed business event?

**Exercise 11 — PATCH Nulls.** A request contains only `status` while the mapped entity has `amount=null`. Should you write a callback that queries the DB to backfill `amount`? What is a safer design?

**Exercise 12 — Auditing vs. History.** A table has `createdBy`, `updatedBy`, and dates. Can it serve as a complete audit trail of every state transition?

### Answer Hints

1. Mapping already created the statement before `BeforeSave`; mutating the entity does not regenerate the statement. Use `BeforeConvert` or service logic prior to mapping.
2. `BeforeConvert`, because the new value must be present in the generated mutation.
3. `BeforeSave` receives `Statement<?>`; avoid logging full queries with bound values, tokens, PII, and secrets.
4. The auditing callback typically has order 100, so an order-50 callback runs beforehand; use a `BeforeConvert` with order > 100 while auditing is enabled.
5. Spring Data may treat a non-null ID as "not new"; use `@Version Long=null` or `Persistable.isNew` appropriately and test against your schema.
6. Not by default. Reactive APIs use `ReactiveBeforeConvertCallback`/`ReactiveBeforeSaveCallback`.
7. The ID can change creating multiple rows; emails may send twice even when DB writes fail/time out; you need stable IDs, idempotency, and durable side-effect workflows.
8. No. Raw CQL bypasses entity mapping callbacks/auditing; share explicit domain logic instead.
9. Return a new immutable object **from `BeforeConvert`** so the mapper picks up the updated values.
10. No. Callbacks run before CQL execution; LWT can reject the mutation. Business commits must confirm the execution outcome.
11. Never hide read–modify–write inside a callback. Use a PATCH command/partial CQL distinguishing absent vs. null, plus version CAS if needed.
12. No. These represent only the latest state metadata, not an immutable event history.

**Key takeaway:** In Spring Data Cassandra, **`BeforeConvertCallback` modifies data before mapping**, allowing it to affect persisted values. **`BeforeSaveCallback` runs after the statement has already been built**, making it suitable for inspection/observation while **not automatically updating CQL when only the entity changes**. Auditing belongs to the BeforeConvert phase with its own ordering; synchronous and reactive callbacks are distinct interface families. Never treat callbacks as transactions, safe places for side effects, or concurrency controls. Verify behavior with integration tests that read data back from Cassandra, keep IDs/versions stable, and handle timeouts and LWT according to their true semantics.

### Official References

- [Spring Data Cassandra — Lifecycle Events and Entity Callbacks](https://docs.spring.io/spring-data/cassandra/reference/cassandra/events.html)
- [Spring Data Cassandra — BeforeConvertCallback API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/mapping/event/BeforeConvertCallback.html)
- [Spring Data Cassandra — BeforeSaveCallback API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/mapping/event/BeforeSaveCallback.html)
- [Spring Data Cassandra — Auditing Configuration](https://docs.spring.io/spring-data/cassandra/reference/cassandra/auditing.html)
- [Spring Data Commons — Auditing fundamentals](https://docs.spring.io/spring-data/commons/reference/auditing.html)
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/mapping.html)
- [Apache Cassandra — CQL DML](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
