# Callback Ordering and Keeping Logic Easy to Test

When persisting an entity with **Spring Data Cassandra**, an application sometimes needs to normalize data, populate creator/modifier metadata, validate a rule, and then write to Cassandra. After writing or reading, the application might also record metrics, log events, or pass data to another layer. These tasks are commonly placed in **entity lifecycle callbacks**, **Spring application event listeners**, or **auditing** configurations.

The challenge is that these hooks do not run at the same time. Specifically:

- **`BeforeConvertCallback`** runs **before the entity is converted into a CQL `Statement`**, so it can alter fields that will be mapped to the database.
- **`AuditingEntityCallback`** runs in the **`BeforeConvert` phase at order 100**; it populates auditing fields such as `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy`.
- **`BeforeSaveCallback`** runs **after the `Statement` has already been constructed**; modifying an entity field here **does not automatically update values already placed in the statement**.
- **`AfterSaveEvent`**, **`AfterLoadEvent`**, and **`AfterConvertEvent`** are Cassandra mapping **application events**, not `AfterSaveCallback`/`AfterLoadCallback` interfaces sharing the `EntityCallback` contract.
- The ordering of **entity callbacks** can be controlled with `@Order` or `Ordered`. Conversely, **application events** may be dispatched asynchronously; they are not a suitable place to depend on deterministic ordering for entity transformations.

This lesson belongs to the **Entity Lifecycle and Auditing** chapter of the **SPRING_DATA_CASSANDRA** module: accessing Apache Cassandra using entity mapping, repositories, `CassandraTemplate`, and CQL; designing tables around queries, partition keys, consistency, paging, and distributed-model performance. The main goal is not merely memorizing callback order, but knowing **where to place logic so it can be unit-tested directly**, avoiding implicit framework coupling or uncontrollable side effects.

Examples use **Spring Data Cassandra 4.5.x**, **Java 17+**, compatible Spring Boot 3.x, and Apache Cassandra in a lab keyspace. Code follows Spring Data Cassandra contracts; verify your actual dependency versions before copying into an older project.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **entity callbacks**, **mapping event listeners**, and **auditing infrastructure** in Spring Data Cassandra.
2. Diagram the main write order: **BeforeConvert → auditing → mapping/Statement → BeforeSave → CQL execute → AfterSave event**.
3. Understand the meaning of **`@Order(50)`**, auditing **order 100**, `@Order(200)`, and `Ordered.LOWEST_PRECEDENCE`.
4. Place operations that **modify fields to be persisted** in `BeforeConvertCallback`, never in `BeforeSaveCallback`.
5. Use `BeforeSaveCallback` to inspect or observe the **already-built** statement, avoiding treating it as a second mapping opportunity.
6. Distinguish the read flow **AfterLoadEvent → Row-to-entity conversion → AfterConvertEvent** and deletion events.
7. Configure `@EnableCassandraAuditing` with `AuditorAware` and use audit annotations on entities.
8. Explain why `@Version` or **`isNew`** detection affects `@CreatedDate` and `@LastModifiedDate`.
9. Write **pure functions** for business rules, keeping callbacks as thin adapters without hiding repository or network calls inside them.
10. Use **`ReactiveBeforeConvertCallback`** and **`ReactiveBeforeSaveCallback`** properly on reactive paths.
11. Unit-test logic with JUnit without Cassandra, then verify mapping, callbacks, and auditing via integration tests against real Cassandra.
12. State the limitations: raw CQL bypasses the entity lifecycle; callbacks do not create distributed transactions; and post-save events are not a reliable outbox.

## 2. Three Distinct Hook Mechanisms

| Mechanism | Registration | Strength | Watch Out For |
|---|---|---|---|
| **`EntityCallback<T>`** | Beans implementing `BeforeConvertCallback<T>`, `BeforeSaveCallback<T>` | Explicit checkpoints; returns new or modified entity; sequential by order | Must use the right phase and type |
| **`AuditingEntityCallback`** | `@EnableCassandraAuditing`, audit annotations | Auto-populates author/timestamps on entity writes | Depends on state detection, auditor/date providers, and write path |
| **`ApplicationEvent`** | `AbstractCassandraEventListener<T>` or `ApplicationListener` | Observes save/delete/load/convert | Event multicaster may be async; lacks callback chain guarantees |
| **Domain service** | Plain Java methods | Clear place for invariants, authorization, workflows | Service must invoke in order and handle concurrency |
| **Raw CQL/driver** | `CqlTemplate`/`CqlSession` | Direct control over CQL and options | Does not automatically run entity mapper callbacks or auditing |

### 2.1. Why Prefer EntityCallback When Modifying an Entity?

Spring Data defines `EntityCallback` as an ordered extension point **deterministic within the processing chain**. A callback receives an entity and **returns** an entity (or a Publisher of the entity on reactive paths). The returned value becomes the input to the next step.

`ApplicationEvent` depends on `ApplicationEventMulticaster`. If the multicaster uses an asynchronous `TaskExecutor`, event listeners may execute on another thread, even after the rest of the save progresses. Therefore, **never use an event listener to guarantee field normalization right before statement construction**.

### 2.2. Distinguishing Hook Types by Exact Name

In Spring Data Cassandra 4.5, the prominent store-specific entity callbacks are:

- **`BeforeConvertCallback<T>`**
- **`BeforeSaveCallback<T>`**
- **`ReactiveBeforeConvertCallback<T>`**
- **`ReactiveBeforeSaveCallback<T>`**
- **`AuditingEntityCallback`** / **`ReactiveAuditingEntityCallback`**, registered by the framework when auditing is enabled.

Meanwhile, **`AfterSaveEvent<T>`**, **`AfterLoadEvent<T>`**, **`AfterConvertEvent<T>`**, **`BeforeDeleteEvent<T>`**, and **`AfterDeleteEvent<T>`** belong to **mapping events**. Do not invent an `AfterSaveCallback<T>` interface assuming Cassandra 4.5 will invoke it automatically.

### 2.3. Root-Entity Limitation

Cassandra lifecycle event documentation states that **mapping events are emitted for root-level types**. Complex objects nested inside properties of an aggregate root **do not automatically receive separate mapping events** per element.

Example:

```java
@Table("orders_by_id")
class Order {
    @PrimaryKey
    UUID id;

    // A nested value object is not an independent root event by default.
    Address shippingAddress;
}
```

If `shippingAddress` needs normalization, use a pure function processing the value object within **Order**'s flow, or an appropriate converter/mapping strategy, rather than waiting for an independent event for `Address`.

## 3. Write Path Ordering Diagram

### 3.1. Major Checkpoints

Along `CassandraTemplate.insert(entity)` / `update(entity)` or repository operations using the corresponding mapping path:

```mermaid
flowchart TD
    A["Entity from service"] --> B["BeforeConvertCallback - lower order first"]
    B --> C["AuditingEntityCallback - order 100"]
    C --> D["BeforeConvertCallback - higher order later"]
    D --> E["Map entity into CQL Statement"]
    E --> F["BeforeSaveEvent via ApplicationEventMulticaster"]
    F --> G["BeforeSaveCallback - Statement already exists"]
    G --> H["Cassandra executes INSERT/UPDATE"]
    H --> I["AfterSaveEvent"]
    I --> J["Service receives result"]
```

This diagram shows the **conceptual sequence of checkpoints** on the synchronous mapping path; actual **`ApplicationEvent`** handler timing can differ if the multicaster is configured asynchronously. Never treat it as a thread guarantee or system-wide transaction.

### 3.2. Table: "When Can a Field Still Be Persisted?"

| Stage | CQL Statement Built? | Does Editing a Java Field Enter the Built Statement? | Used For |
|---|---|---|---|
| Service before `save` | **Not yet** | **Yes**, when mapper reads state afterward | Business invariants, validation, commands |
| **`BeforeConvertCallback`** | **Not yet** | **Yes** | Normalization, defaults, derived persisted fields |
| **`AuditingEntityCallback`** | **Not yet** | **Yes** | Created/modified metadata |
| Mapping builds statement | **Building now** | Captures field snapshot into statement | Converter/mapping |
| **`BeforeSaveEvent`** | **Yes** | **Do not assume** | Observation, metrics |
| **`BeforeSaveCallback`** | **Yes** | **No** (if only mutating entity) | Inspect statement, observer |
| Cassandra execute | **Yes** | No longer affects current statement | Database write |
| **`AfterSaveEvent`** | Dispatched/received write outcome | Mutating object is not a new write | Telemetry, non-atomic internal notifications |

### 3.3. What Happens If Normalization Is Placed in the Wrong Phase?

**Wrong:**

```java
@Component
class WrongStatusCallback implements BeforeSaveCallback<AuditOrder> {

    @Override
    public AuditOrder onBeforeSave(
        AuditOrder entity,
        CqlIdentifier tableName,
        Statement<?> statement
    ) {
        entity.setStatus("PAID"); // Too late to alter the already-built Statement.
        return entity;
    }
}
```

If the service passes an entity with `status="PENDING"`, the CQL statement was already prepared with `PENDING` before this callback runs. The Java object after the callback may hold `PAID`, yet the Cassandra row still receives the value from the **old statement**.

**Right:** change values that must be persisted in the service before calling save or inside **`BeforeConvertCallback`**. Never rely on mutating an immutable `Statement<?>` in ways without a clear contract.

### 3.4. Data Does Not Wait for the Whole System

Callbacks are ordered within **one mapping operation**; they do not create an atomic transaction across:

```text
Cassandra INSERT
Kafka publish
Send email
Charge payment
```

If a step outside Cassandra fails, there is no automatic SQL-style rollback across all steps. You need idempotency, outbox/CDC, retries, and reconciliation by design. Never put mandatory I/O side effects inside a callback claiming they are transactionally protected.

## 4. @Order and Auditing Running at Position 100

### 4.1. Ordering Rules

Spring Framework uses **`@Order`** or the **`Ordered`** interface to sort related entity callbacks:

- **Lower numbers run first**.
- **`@Order(50)` runs before auditing's order 100**.
- **`@Order(200)` runs after auditing's order 100**.
- Callbacks without an explicit order default to **`Ordered.LOWEST_PRECEDENCE`** (typically running after explicitly ordered callbacks).
- If two callbacks share the **same order**, never rely on class name, bean declaration order, or classpath order for business sequencing.

Spring Data Cassandra 4.5 documents:

```text
BeforeConvertCallback<T>      Ordered.LOWEST_PRECEDENCE
AuditingEntityCallback        order 100
BeforeSaveCallback<T>         Ordered.LOWEST_PRECEDENCE
```

Orders only **compare callbacks at the same checkpoint**: `BeforeConvertCallback` is at a different checkpoint from `BeforeSaveCallback`; a `BeforeSaveCallback @Order(1)` **cannot run before a `BeforeConvertCallback @Order(999)`**.

### 4.2. Illustrative Configuration

```java
@Order(50)
@Component
class NormalizeOrderCallback
        implements BeforeConvertCallback<AuditOrder> {
    // ...
}

@Order(200)
@Component
class PostAuditGuardCallback
        implements BeforeConvertCallback<AuditOrder> {
    // ...
}

@Order(300)
@Component
class StatementObservationCallback
        implements BeforeSaveCallback<AuditOrder> {
    // ...
}
```

During a single entity save:

```text
BeforeConvert @Order(50)
  -> AuditingEntityCallback (100)
  -> BeforeConvert @Order(200)
  -> build Statement
  -> BeforeSaveCallback @Order(300)
  -> execute
```

**Do not use `@Order(100)` for custom callbacks if you need clear before/after auditing ordering.** Pick well-spaced numbers like 50/200 and document the reason in comments.

### 4.3. Cases Depending on Audit Values

If a validation callback must inspect `@LastModifiedDate` **after auditing populates it**, it should run at **`BeforeConvert @Order(200)`**. If you put `@Order(50)` and assert `updatedAt != null`, a new entity will not yet have its date set by auditing, failing even though auditing is configured properly.

Conversely, if normalization must happen **before** auditing inspects the entity, `@Order(50)` is the clear choice. Still, critical business rules should be checked in the service before persistence begins; callbacks should stay small infrastructure adapters.

## 5. Creating the Test Table and Audited Entity

### 5.1. Keyspace/Table

Run in a test Cassandra cluster:

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_audit_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_audit_lab.audit_orders_by_id (
    order_id uuid PRIMARY KEY,
    status text,
    status_key text,
    created_at timestamp,
    updated_at timestamp,
    created_by text,
    updated_by text,
    version bigint
);
```

**Note:** `SimpleStrategy` with replication factor 1 is a lab-only setup. Multi-datacenter production requires `NetworkTopologyStrategy`, appropriate RF, consistency, and planned migrations.

Primary read path:

```sql
SELECT order_id, status, status_key,
       created_at, updated_at, created_by, updated_by, version
FROM sdc_audit_lab.audit_orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Reads target **partition key `order_id`**. Auditing adds no indexing or query capabilities and does not turn `WHERE created_by = ?` full-table scans into efficient queries.

### 5.2. AuditOrder.java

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

@Table("audit_orders_by_id")
public class AuditOrder {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("status_key")
    private String statusKey;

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

    public AuditOrder() {}

    public AuditOrder(UUID orderId, String status) {
        this.orderId = orderId;
        this.status = status;
        this.version = null; // New entity; framework manages the version.
    }

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public String getStatusKey() { return statusKey; }
    public void setStatusKey(String value) { statusKey = value; }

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

### 5.3. Why Does the Example Include @Version?

A frequent pitfall when testing auditing is **pre-assigning a UUID before insert**, because the framework relies on `isNew` to distinguish created vs. modified. If an entity has a non-null ID without a clear newness signal, auditing may **treat it as an existing entity**, skipping `@CreatedDate`/`@CreatedBy` population.

The example uses **`@Version Long`**:

- New entity: `version == null`, signaling **new** to Spring Data.
- Inserts along the versioned entity path use **LWT/`IF NOT EXISTS`**; the initial version is **0** per module semantics.
- Successful updates increment version **0 → 1 → 2...**.
- Optimistic locking adds **Paxos/LWT** cost; **do not** add `@Version` to every table merely for auditing convenience if the workload does not need CAS.

In projects that do not want LWT, design **state detection** explicitly via `Persistable`/custom entity state or a verified lifecycle strategy, and test create vs. modify with pre-assigned IDs. **Never assign `version=0L` before inserting** when using a wrapper version to identify new entities.

### 5.4. Auditing Is Not an Immutable Audit Log

Columns `created_at`, `updated_at`, `created_by`, and `updated_by` in this table show **current metadata**. On updates, `updated_at`/`updated_by` are typically overwritten.

They **do not** store every historical change or suffice to prove who did what over time. If the system requires an immutable audit trail, build separate append-only events, logs/CDC, retention, access controls, and integrity verification.

## 6. Extracting Business Rules into Pure Functions

To keep callbacks easy to test, core logic should live in **pure functions**: identical inputs produce identical outputs, with zero dependencies on `ApplicationContext`, system clocks, databases, or external services.

### 6.1. A Simple Normalization Policy

```java
import java.util.Locale;
import java.util.Set;

public final class OrderStatusPolicy {

    private static final Set<String> ALLOWED =
        Set.of("CREATED", "PAID", "SHIPPED", "CANCELLED");

    private OrderStatusPolicy() {}

    public static String normalize(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("status is required");
        }

        String normalized = raw.strip().toUpperCase(Locale.ROOT);

        if (!ALLOWED.contains(normalized)) {
            throw new IllegalArgumentException(
                "Unsupported status: " + normalized
            );
        }
        return normalized;
    }

    public static boolean canTransition(
        String current, String next
    ) {
        String from = normalize(current);
        String to = normalize(next);

        return switch (from) {
            case "CREATED" -> to.equals("PAID")
                           || to.equals("CANCELLED");
            case "PAID" -> to.equals("SHIPPED");
            case "SHIPPED", "CANCELLED" -> false;
            default -> false;
        };
    }
}
```

`normalize` makes no Cassandra calls, reads no `SecurityContext`, does not call `Instant.now()`, and mutates no global state. `canTransition` expresses part of a domain invariant.

### 6.2. Where to Call These Functions

- **`normalize`** can be called in the service **and** in `BeforeConvertCallback` to keep write paths consistent.
- **`canTransition`** should be invoked by the service at the command boundary, where **current state and expected version** are available; never put "read state then decide" inside a callback, since callbacks have no transaction.
- When concurrency protection is needed, use **`@Version`/LWT** in the repository or CQL `IF`; pure Java checks alone cannot prevent races between two concurrent requests.

**Principle:** domain logic is tested via `OrderStatusPolicyTest`; the callback is just a thin adapter invoking that function at the right mapping checkpoint.

### 6.3. Why Never Inject a Repository into a Callback?

A callback like:

```java
// Anti-pattern: circular dependency and hidden I/O.
@Override
public AuditOrder onBeforeConvert(AuditOrder entity, CqlIdentifier table) {
    AuditOrder previous = repository.findById(entity.getOrderId())
        .orElse(null);

    // ... business rules, network calls, extra writes here ...
    return entity;
}
```

carries serious risks:

- **N+1 reads**: saving a batch/list of entities can trigger many hidden queries.
- **Re-entrancy/circular writes** if the callback invokes `save` again.
- **Race conditions**: reading in a callback and writing afterward **is not CAS**.
- **Hard unit testing**: forces mocking multiple layers just to test normalization.
- **Hidden latency and side effects**, making tracing difficult.
- **Reactive deadlocks/blocking** if calling an imperative repository inside a reactive callback.

Instead, have the **domain service perform reads, validation, and transitions**, then save consistently; callbacks only normalize already-determined values.

## 7. BeforeConvertCallback: Modifying Persisted Fields Before Statement Creation

### 7.1. NormalizeOrderCallback.java

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;

import org.springframework.core.annotation.Order;
import org.springframework.data.cassandra.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(50) // Before AuditingEntityCallback (order 100).
public class NormalizeOrderCallback
        implements BeforeConvertCallback<AuditOrder> {

    @Override
    public AuditOrder onBeforeConvert(
        AuditOrder entity, CqlIdentifier tableName
    ) {
        String canonical =
            OrderStatusPolicy.normalize(entity.getStatus());

        entity.setStatus(canonical);
        entity.setStatusKey(canonical);

        return entity;
    }
}
```

At this point, **the CQL Statement has not yet been constructed**, so the mapper reads the normalized values:

```text
Input:              status="  paid "
BeforeConvert:      status="PAID", status_key="PAID"
Auditing:           created_at/updated_at, created_by/updated_by
Statement mapping:  these values are placed into the CQL mutation
```

This example uses a **mutable entity**, yet the callback API can also **return a new entity** for immutable aggregates. Never mutate an object and **forget to return it**: the framework passes the returned value down the pipeline.

### 7.2. @Order(50) Targets the Right Phase

Because `@Order(50)` is lower than auditing's order 100:

- Normalization runs **before auditing**.
- Auditing assigns metadata afterward.
- CQL mapping runs once both normalization and auditing finish.

If normalization is independent of audit fields, the exact 50/100 order does not affect correctness. Still, declaring an explicit order documents the **design intent** and avoids surprises when more callbacks are added.

### 7.3. Never Arbitrarily Mutate the Partition Key

If a callback modifies `orderId`/partition key after the service has resolved the URL/business ID, the mutation may write to a **different row** than intended. Therefore:

- Generate and validate IDs in the service/command layer before saving.
- Never generate a new random partition key on every callback invocation.
- Never compute time-series buckets using a clock different from the request's key.
- Never alter `@Version` inside a callback.
- Never overwrite access-control scope fields with unverified client values.

Normalizing a **regular column** like `statusKey` is far safer than altering primary keys inside lifecycle hooks.

## 8. AuditingEntityCallback: Created/Modified Metadata at Order 100

### 8.1. Enabling Imperative Auditing

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;
import org.springframework.data.domain.AuditorAware;

@Configuration(proxyBeanMethods = false)
@EnableCassandraAuditing(
    auditorAwareRef = "labAuditorAware",
    modifyOnCreate = true
)
public class CassandraAuditConfiguration {

    @Bean
    AuditorAware<String> labAuditorAware() {
        // For lab/test environments only.
        return () -> Optional.of("lab-user");
    }
}
```

With this bean/config active at runtime, auditing can populate:

- `@CreatedDate` into `created_at` when the framework determines the entity is created.
- `@LastModifiedDate` into `updated_at` on creation or update depending on `modifyOnCreate`.
- `@CreatedBy` into `created_by`.
- `@LastModifiedBy` into `updated_by`.

In **Spring Data Cassandra 4.5**, `@EnableCassandraAuditing` supports `auditorAwareRef`, `dateTimeProviderRef`, `modifyOnCreate`, and `setDates`. By default, `setDates=true` and `modifyOnCreate=true`.

### 8.2. AuditorAware in Real Applications

The `() -> Optional.of("lab-user")` bean is only for tests. In real applications, `AuditorAware` must obtain identity from a **trusted security context** or batch job policy; never trust client-submitted `createdBy` values without verification.

Common conventions:

| Context | Suggested Auditor |
|---|---|
| Authenticated HTTP request | Server-verified principal ID |
| Scheduled job | Dedicated service account identifier |
| Data migration | Migration actor/version |
| No principal | `Optional.empty()` or an explicitly designed default policy |
| Reactive WebFlux | `ReactiveAuditorAware` reading from Reactor/security context |

If multiple `AuditorAware` beans exist, specify `auditorAwareRef` to choose the right one. Never let two auditing configurations compete over the same entity type without verifying their effect.

### 8.3. Creating and Updating an Entity

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface AuditOrderRepository
        extends CassandraRepository<AuditOrder, UUID> {
}
```

Saving via repository:

```java
AuditOrder created = repository.save(
    new AuditOrder(UUID.randomUUID(), "  created ")
);

// After successful save with proper new-entity detection:
created.getStatus();      // CREATED
created.getStatusKey();   // CREATED
created.getCreatedAt();   // populated value
created.getUpdatedAt();   // populated if modifyOnCreate=true
created.getCreatedBy();   // lab-user
created.getUpdatedBy();   // lab-user
created.getVersion();     // 0 with @Version Long in matching flow
```

On update, the service mutates `status` first and then saves:

```java
AuditOrder current = repository.findById(id).orElseThrow();

if (!OrderStatusPolicy.canTransition(
    current.getStatus(), "PAID"
)) {
    throw new IllegalStateException("Invalid status transition");
}

current.setStatus(" paid ");
AuditOrder paid = repository.save(current);

// Auditing will update updatedAt / updatedBy;
// @Version will use CAS to reject stale writes if version changed.
```

Use the **entity returned by save**, especially for immutable types, to inspect framework-assigned values. `CreatedDate` means "creation time recorded by auditing," not an exact cluster-wide commit instant in a distributed database.

### 8.4. Auditing and Conversion Order Has Direct Impact

`AuditingEntityCallback` runs **before statement mapping**, so `createdAt`/`updatedAt` are attached to the entity in time to enter the mutation.

If you write a `BeforeSaveCallback` setting `updatedAt=Instant.now()` **after** mapping, you may see the Java object updated while Cassandra still writes the earlier auditing timestamp. Let auditing handle its own role, or set timestamps in the service/`BeforeConvert` when not using auditing.

### 8.5. Auditing Is Not Cassandra's Server Timestamp

The `updated_at timestamp` column is **business data**; it differs from the **write timestamp** used for last-write-wins:

| Value | Unit | Who Generates It? |
|---|---|---|
| `updated_at` via `@LastModifiedDate` | CQL timestamp, millisecond | Spring Data auditing / `DateTimeProvider` |
| `WRITETIME(status)` | Microsecond | Driver/server write timestamp of the mutation |
| `USING TTL 120` | Second | CQL/write options |
| `@Version Long` | Logical revision number | Spring Data optimistic locking |

Never use `updated_at` as a replacement for CAS/`@Version` when concurrent write protection is required.

## 9. BeforeConvert @Order(200): Running After Auditing

### 9.1. PostAuditGuardCallback.java

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;

import org.springframework.core.annotation.Order;
import org.springframework.data.cassandra.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(200) // After auditing (order 100), still before Statement mapping.
public class PostAuditGuardCallback
        implements BeforeConvertCallback<AuditOrder> {

    @Override
    public AuditOrder onBeforeConvert(
        AuditOrder entity, CqlIdentifier tableName
    ) {
        if (entity.getUpdatedAt() == null) {
            throw new IllegalStateException(
                "Missing auditing updatedAt before statement mapping"
            );
        }

        return entity;
    }
}
```

In a lab with `modifyOnCreate=true`/`setDates=true`, this validator sees `updatedAt` after auditing sets it.

**Do not apply this guard blindly to every project**: auditing might be disabled, `setDates=false`, a different timestamp mapping might be used, or an entity might have no audit metadata. The real point of this example is proving **order 200 can inspect order 100's output** within the same checkpoint.

### 9.2. Is Placing a Callback After Auditing Mandatory?

No. If normalizing `statusKey` does not depend on audit metadata, your callback can run before or after order 100 and yield the exact same outcome. Impose explicit ordering only when a **real data dependency** exists, and prove it with tests.

### 9.3. Halting the Write When a Callback Fails

If a `BeforeConvertCallback` throws an exception, Spring Data stops processing at that callback and propagates the error to the caller. No `Statement` has been constructed by that mapping path yet, so this request **has not dispatched the current mutation**.

Do not overgeneralize this into a full-service rollback. If the service already dispatched **other** mutations before calling this save, they do not automatically roll back. Verify behavior at the exact operation boundary.

## 10. BeforeSaveCallback: Inspection After Statement Exists

### 10.1. StatementObservationCallback.java

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Statement;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.annotation.Order;
import org.springframework.data.cassandra.core.mapping.event.BeforeSaveCallback;
import org.springframework.stereotype.Component;

@Component
@Order(300)
public class StatementObservationCallback
        implements BeforeSaveCallback<AuditOrder> {

    private static final Logger log =
        LoggerFactory.getLogger(StatementObservationCallback.class);

    @Override
    public AuditOrder onBeforeSave(
        AuditOrder entity,
        CqlIdentifier tableName,
        Statement<?> statement
    ) {
        // Observe prepared metadata only; do not mutate the entity.
        log.debug(
            "Preparing Cassandra save for table {}, versioned={}",
            tableName.asInternal(),
            entity.getVersion() != null
        );

        return entity;
    }
}
```

**Why not log the entire statement?** CQL and bound values can contain sensitive data such as usernames, order contents, or tokens. Log **operation types, table names, and sanitized correlation IDs** rather than dumping entire payloads.

### 10.2. Validating an Invariant in BeforeSave?

If a check only needs to inspect the statement/entity at this phase and **fail fast before execution**, a callback can serve as an infrastructure guard. However, business rules belong in **domain services/pure functions**, where inputs, permissions, and `expectedVersion` are explicit.

`BeforeSaveCallback` fits **inspection**, not editing persisted fields. Anything that must change the statement belongs before conversion or in an appropriate statement-builder API—never mutate fields expecting mapping to re-run.

### 10.3. Testable Counterexample

Suppose an object has:

```text
status = CREATED
```

A `BeforeSave` callback executes:

```java
entity.setStatus("PAID");
return entity;
```

The statement was already built from `CREATED`. After execution, Cassandra can persist **CREATED**, even though the Java object may now show **PAID**.

Never use `entity.getStatus()` **after `BeforeSave`** as your sole proof of the persisted value. To be certain, read the row back in an integration test and assert `status`.

## 11. Mapping Events: Save, Delete, Load, and Convert

### 11.1. Events Published by Spring Data Cassandra

| Event | Conceptual Timing | Safe Usage |
|---|---|---|
| **`BeforeSaveEvent`** | After building Statement, before CQL write | Diagnostics/metrics; avoid mutating entity expecting persistence |
| **`AfterSaveEvent`** | After entity write completes on template path | Metrics/observation; not a transactional outbox |
| **`BeforeDeleteEvent`** | Before deleting entity via template | Diagnostics, preliminary checks already done in service |
| **`AfterDeleteEvent`** | After deleting via template | Telemetry; tombstones/disk compaction remain separate |
| **`AfterLoadEvent`** | After receiving each driver Row from SELECT, before POJO conversion | Read observation, Row-level diagnostics |
| **`AfterConvertEvent`** | After mapping Row to Java entity | Observe mapped entity; do not unconditionally alter business state |

There is no store-specific **`AfterLoadCallback`** or **`AfterSaveCallback`** parallel to `BeforeConvertCallback` in Spring Data Cassandra 4.5's supported entity callbacks list. Event names are not permission to invent fake callback interfaces.

### 11.2. Listener Example

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.cassandra.core.mapping.event.AbstractCassandraEventListener;
import org.springframework.data.cassandra.core.mapping.event.AfterConvertEvent;
import org.springframework.data.cassandra.core.mapping.event.AfterSaveEvent;
import org.springframework.stereotype.Component;

@Component
public class AuditOrderEventListener
        extends AbstractCassandraEventListener<AuditOrder> {

    private static final Logger log =
        LoggerFactory.getLogger(AuditOrderEventListener.class);

    @Override
    public void onAfterSave(AfterSaveEvent<AuditOrder> event) {
        log.debug("AuditOrder save event observed");
    }

    @Override
    public void onAfterConvert(AfterConvertEvent<AuditOrder> event) {
        log.trace("AuditOrder conversion event observed");
    }
}
```

Log events only **by category** without querying back into Cassandra inside per-row handlers. Remember listeners can fire thousands of times on large queries; **per-Row logging or network I/O** can severely impact p95/p99 latency.

### 11.3. AfterLoad Before AfterConvert

Typical read flow of `CassandraTemplate.select(...)`:

```mermaid
flowchart LR
    A["Cassandra returns Row"] --> B["AfterLoadEvent"]
    B --> C["Map Row -> POJO"]
    C --> D["AfterConvertEvent"]
    D --> E["Return entity to service"]
```

`AfterLoadEvent` sees the moment **the Row has been fetched yet not yet mapped into an entity**; `AfterConvertEvent` occurs **after conversion**. Neither event changes database state, and neither should be used for "lazy write-back" on every read.

### 11.4. Asynchronous Events

Spring's `ApplicationEventMulticaster` can be configured with a `TaskExecutor`. With async dispatch:

- `onAfterSave` may run after the service has already returned its result.
- Event handlers may execute on another thread without the same `ThreadLocal`/security context.
- Ordering between two event handlers is no longer a reliable basis for invariants.
- Exceptions in async event listeners are not necessarily propagated like exceptions from the original save command.
- If a handler sends emails or external messages, they can be lost or duplicated during process restarts.

To **modify entities** in deterministic order, use `EntityCallback`. To **perform guaranteed external work**, use dedicated workflows, outboxes, and retries.

### 11.5. Mapping Events Have a Cost

Cassandra documentation warns that lifecycle events can shift performance profiles when reading many rows. If a query reads 100,000 rows and each row fires `AfterLoadEvent` and `AfterConvertEvent`, handler invocation volume becomes huge.

Prefer **aggregated** metrics at the service/query layer, sampling, restrained log levels, and reasonable row/page limits. Never enable DEBUG logging across all production mapping events and then blame the driver for slowness.

## 12. Synchronous and Reactive Callbacks Are Separate Paths

### 12.1. Do Not Expect Synchronous Callbacks on Reactive Paths

Spring Data separates APIs by execution model: **imperative operations invoke synchronous callbacks**, whereas **reactive operations invoke reactive callbacks** per official documentation.

A bean implementing `BeforeConvertCallback<AuditOrder>` **does not share the contract** of `ReactiveBeforeConvertCallback<AuditOrder>` for reactive templates. If an application has both synchronous and reactive DAOs, define explicitly which hooks apply to each path.

### 12.2. ReactiveBeforeConvertCallback

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;

import org.reactivestreams.Publisher;
import org.springframework.core.annotation.Order;
import org.springframework.data.cassandra.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
@Order(50)
public class ReactiveNormalizeOrderCallback
        implements ReactiveBeforeConvertCallback<AuditOrder> {

    @Override
    public Publisher<AuditOrder> onBeforeConvert(
        AuditOrder entity, CqlIdentifier tableName
    ) {
        return Mono.fromSupplier(() -> {
            String normalized =
                OrderStatusPolicy.normalize(entity.getStatus());
            entity.setStatus(normalized);
            entity.setStatusKey(normalized);
            return entity;
        });
    }
}
```

`Mono.fromSupplier(...)` executes only upon subscription. The callback never calls `block()` or `subscribe()` manually; Spring Data's reactive infrastructure composes the `Publisher` into the save chain.

### 12.3. ReactiveBeforeSaveCallback

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Statement;

import org.reactivestreams.Publisher;
import org.springframework.data.cassandra.core.mapping.event.ReactiveBeforeSaveCallback;

import reactor.core.publisher.Mono;

public class ReactiveStatementObserver
        implements ReactiveBeforeSaveCallback<AuditOrder> {

    @Override
    public Publisher<AuditOrder> onBeforeSave(
        AuditOrder entity,
        CqlIdentifier tableName,
        Statement<?> statement
    ) {
        // Return the entity; do not use this step to modify persisted fields.
        return Mono.just(entity);
    }
}
```

This bean must be registered (`@Component` or `@Bean`) to become active. Crucially, a `Publisher<AuditOrder>` is returned—not `void` and not a nested `subscribe()`.

### 12.4. Enabling Reactive Auditing

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.data.cassandra.config.EnableReactiveCassandraAuditing;
import org.springframework.data.domain.ReactiveAuditorAware;

import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
@EnableReactiveCassandraAuditing(
    auditorAwareRef = "reactiveLabAuditor"
)
public class ReactiveAuditConfiguration {

    @Bean
    ReactiveAuditorAware<String> reactiveLabAuditor() {
        return () -> Mono.just("lab-reactive-user");
    }
}
```

In production WebFlux apps, read the principal from **Reactor Context / `ReactiveSecurityContextHolder`** with proper authorization instead of relying on imperative `ThreadLocal`. Never treat `SecurityContextHolder.getContext()` as a reliable auditor source inside reactive flows that can switch threads.

### 12.5. Using StepVerifier to Test Reactive Chains

```java
StepVerifier.create(reactiveRepository.save(order))
    .assertNext(saved -> {
        assertThat(saved.getStatus()).isEqualTo("CREATED");
        assertThat(saved.getCreatedAt()).isNotNull();
    })
    .verifyComplete();
```

This is a **fragment** assuming `reactiveRepository`, `order`, `StepVerifier`, and AssertJ are imported/configured. A `Publisher` executes only when subscribed; `StepVerifier` triggers the save and asserts the result.

**Do not enable both auditing mechanisms simultaneously in a complex application context without testing each sync/reactive path explicitly.** Share normalization rules by reusing **`OrderStatusPolicy.normalize`** across both callbacks rather than duplicating business logic.

## 13. Which Data Paths Trigger Callbacks and Which Can Bypass Them?

| Write/Read Path | Passes Through Mapping Lifecycle? | How to Be Certain |
|---|---|---|
| `CassandraTemplate.insert(entity)` | **Yes**, for supported entity operations | Integration-test auditing and normalization |
| `CassandraTemplate.update(entity)` | **Yes** | Test output and version if present |
| `CassandraRepository.save(entity)` | **Yes**, via matching mapping infrastructure | Test against real repository |
| `ReactiveCassandraTemplate.insert(entity)` | **Yes**, with reactive callbacks | `StepVerifier` + Cassandra test |
| `CqlTemplate.execute("INSERT ...")` | **Does not auto-invoke entity callbacks** | Supply metadata/validation in CQL/service |
| Java driver `CqlSession.execute(statement)` | **No** | Write all required fields in CQL |
| CQL from `cqlsh`/ETL/external apps | **No** | Shared contract/migrations across all writers |
| Raw `Row` queries via `CqlTemplate` | **Does not pass through entity converter** | Custom mapping/observers |
| Bulk/batch APIs, entity-less query updates/deletes | **Do not assume** full single-entity hooks | Test each actual overload/path |

### 13.1. Data Can Bypass Auditing When Using Raw CQL

Suppose a project defines audit fields in `AuditOrder`, yet a job runs:

```sql
UPDATE sdc_audit_lab.audit_orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

This job **does not go through Java's `AuditingEntityCallback`**. `status` changes while `updated_at`/`updated_by` may remain stale. That is not a callback bug: raw CQL executed **outside the mapping lifecycle**.

If metadata must stay consistent across every writer, enforce one of:

- All writes pass through the same service/version-aware path; or
- Every CQL writer sets audit fields explicitly; or
- An event/CDC pipeline records history under a clear contract.

### 13.2. Repositories Do Not Create Implicit SQL Transactions

`repository.save` with `@Version` can use **LWT** to check versions, yet it never turns a sequence like:

```text
save order
send event
update customer projection
```

into an ACID transaction spanning multiple tables, partitions, and systems. Callbacks **do not** alter Cassandra's isolation or atomicity boundaries.

### 13.3. When Can a Callback Run Multiple Times?

Within an application flow:

- Save is retried after a timeout.
- Controllers/services save the same entity multiple times.
- Users submit two equivalent HTTP requests.
- Reactive publishers are subscribed multiple times without proper lifecycle sharing.

Hence callbacks must be **idempotent and fast**. Calling `normalize("  paid  ")` repeatedly still yields `PAID`; "sending an email after save" multiple times can send duplicates without an idempotency key.

## 14. Unit Testing: No Cassandra Needed for Business Rules

### 14.1. Testing the Normalization Function

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class OrderStatusPolicyTest {

    @Test
    void normalizesStatusDeterministically() {
        assertThat(OrderStatusPolicy.normalize(" paid "))
            .isEqualTo("PAID");

        assertThat(OrderStatusPolicy.normalize("paid"))
            .isEqualTo("PAID");

        assertThat(OrderStatusPolicy.normalize("PAID"))
            .isEqualTo("PAID");
    }

    @Test
    void rejectsUnsupportedStatus() {
        assertThatThrownBy(
            () -> OrderStatusPolicy.normalize("UNKNOWN")
        ).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void checksAllowedTransitions() {
        assertThat(OrderStatusPolicy.canTransition(
            "CREATED", "PAID"
        )).isTrue();

        assertThat(OrderStatusPolicy.canTransition(
            "PAID", "CANCELLED"
        )).isFalse();
    }
}
```

This test:

- Does not start Spring.
- Needs no Mockito.
- Needs no Cassandra.
- Depends on no real clock, `ThreadLocal`, or `AuditorAware`.
- Verifies exact **business rules**, not incidental framework wiring.

### 14.2. Testing the Callback Adapter Directly

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import org.junit.jupiter.api.Test;

class NormalizeOrderCallbackTest {

    @Test
    void normalizesBeforeMapping() {
        AuditOrder entity = new AuditOrder(
            UUID.randomUUID(), "  created  "
        );

        AuditOrder output = new NormalizeOrderCallback()
            .onBeforeConvert(
                entity,
                CqlIdentifier.fromCql("audit_orders_by_id")
            );

        assertThat(output.getStatus()).isEqualTo("CREATED");
        assertThat(output.getStatusKey()).isEqualTo("CREATED");
    }
}
```

This test proves the callback **calls the pure function properly**, not that the framework **registered the bean**, **respected `@Order`**, **built a CQL statement**, or **persisted a row**. Those belong to integration tests.

### 14.3. Testing Callback Failure

```java
@Test
void badStatusFailsFast() {
    AuditOrder invalid = new AuditOrder(
        UUID.randomUUID(), "SOMETHING_ELSE"
    );

    assertThatThrownBy(
        () -> new NormalizeOrderCallback().onBeforeConvert(
            invalid,
            CqlIdentifier.fromCql("audit_orders_by_id")
        )
    ).isInstanceOf(IllegalArgumentException.class);
}
```

Here the error occurs **before mapping** when the callback runs. It is not a rollback test, since no database mutation occurs in this unit test.

## 15. Integration Testing: Proving Callback Ordering and Persistence

### 15.1. Integration Test Goals

Requires a real test Cassandra instance, the `sdc_audit_lab.audit_orders_by_id` schema from section 5, and a Spring context with:

- `NormalizeOrderCallback @Order(50)` bean.
- Auditing enabled via `@EnableCassandraAuditing` and `AuditorAware`.
- `PostAuditGuardCallback @Order(200)` bean.
- `StatementObservationCallback` bean (optional).
- `AuditOrderRepository`.

After saving:

- `status` and `status_key` are normalized.
- Audit columns are assigned **before Statement mapping**.
- `PostAuditGuardCallback` throws no exception because `updatedAt` is already set.
- The row read back from Cassandra matches the persisted values.
- On a successful update, `version` increments while `created_at` preserves creation metadata.

### 15.2. JUnit 5 + Spring Boot Test

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class AuditOrderLifecycleIT {

    @Autowired
    AuditOrderRepository repository;

    @Test
    void beforeConvertAndAuditingPersistInExpectedOrder() {
        UUID id = UUID.randomUUID();
        AuditOrder input = new AuditOrder(id, " created ");

        assertThat(input.getVersion()).isNull();

        AuditOrder inserted = repository.save(input);
        AuditOrder fromDb = repository.findById(id).orElseThrow();

        assertThat(fromDb.getStatus()).isEqualTo("CREATED");
        assertThat(fromDb.getStatusKey()).isEqualTo("CREATED");
        assertThat(fromDb.getCreatedAt()).isNotNull();
        assertThat(fromDb.getUpdatedAt()).isNotNull();
        assertThat(fromDb.getCreatedBy()).isEqualTo("lab-user");
        assertThat(fromDb.getUpdatedBy()).isEqualTo("lab-user");
        assertThat(fromDb.getVersion()).isEqualTo(0L);

        Instant originalCreatedAt = fromDb.getCreatedAt();

        fromDb.setStatus(" paid ");
        AuditOrder paid = repository.save(fromDb);
        AuditOrder reloaded = repository.findById(id).orElseThrow();

        assertThat(reloaded.getStatus()).isEqualTo("PAID");
        assertThat(reloaded.getStatusKey()).isEqualTo("PAID");
        assertThat(reloaded.getCreatedAt())
            .isEqualTo(originalCreatedAt);
        assertThat(reloaded.getUpdatedAt())
            .isNotNull();
        assertThat(reloaded.getVersion()).isEqualTo(1L);
    }
}
```

**Note:** `inserted`/`paid` execute the operations here; the test intentionally **reads back from the DB** instead of asserting only Java objects, because a `BeforeSave` mistake can leave **the Java object right while the statement writes wrong data**.

Expecting `version=0→1` depends on `@Version Long` and a version-aware repository path as shown. If a stack or configuration disables LWT/version mapping, the test immediately exposes that the contract differs from assumptions.

### 15.3. Should You Assert That Timestamps Strictly Increase?

Avoid fragile `updatedAtAfter.isAfter(updatedAtBefore)` assertions in fast tests: Cassandra `timestamp` has **millisecond** resolution, so two consecutive operations may fall in the same millisecond.

You can assert:

```java
assertThat(reloaded.getUpdatedAt())
    .isAfterOrEqualTo(fromDb.getUpdatedAt());
```

If you need to test **exact** time progression, configure an injectable `DateTimeProvider`/`Clock` in tests instead of `Thread.sleep(1000)`, which makes suites slow and flaky. Also define the contract clearly: "audit time" is when Spring Data prepares the mutation, not an absolute cluster commit instant.

### 15.4. Testing Real Ordering, Not Just @Order Annotations

The integration test above verifies:

1. `@Order(50)` normalization ran before mapping.
2. Auditing order 100 assigned `updatedAt` beforehand.
3. `PostAuditGuardCallback @Order(200)` saw `updatedAt` and allowed the save to proceed.
4. The Cassandra row contains normalized + auditing fields.

This **behavioral test** is far stronger than checking whether an `@Order` annotation exists on a class. If a refactor changes order 200 to 50, the guard fails on new entities, immediately catching the ordering regression.

### 15.5. Why Mocking the Repository Is Insufficient

A Mockito mock of `AuditOrderRepository.save(...)` will never:

- Build a CQL statement from the entity.
- Invoke `AuditingEntityCallback` at the right checkpoint.
- Apply `@Order` across Spring beans in the mapping pipeline.
- Execute conditional inserts/updates for `@Version`.
- Persist real rows or emit template mapping events.

Thus, **unit tests** for pure rules/individual callbacks and **integration tests** for framework ordering/persistence complement each other rather than replacing one another.

## 16. Where to Put Logic for Easy Testing and Operations

| Logic Type | Where to Start | Why |
|---|---|---|
| String normalization / defaults | Pure function called by service or `BeforeConvert` | Deterministic, fast to test, persists in the right phase |
| Business transition checks | Domain service / pure policy + CAS if needed | Has current state, permissions, and `expectedVersion` |
| Creator/modifier and modification time | Spring Data auditing | Standard infrastructure, avoids code duplication |
| Validate audit metadata **after** auditing | `BeforeConvert @Order(200)` if genuinely needed | Sees output of order 100 callback |
| Inspect mapped CQL Statement | `BeforeSaveCallback` | Does not alter persisted fields |
| Measure read row count / query latency | DAO/service metrics, sampled events | Avoids heavy per-row event overhead |
| Write immutable audit trail | Event log/CDC/outbox with idempotency | Does not depend on in-process event listeners |
| Send email / process payment | Separate workflow after command result is certain | Ensures clear retries and compensation |
| Partition-key-scoped queries | Repository/`CqlTemplate`/DAO | Callbacks cannot fix schema or query patterns |
| Concurrency control | Purpose-built `@Version`/LWT/sequence | Callbacks are not distributed locks |

### 16.1. A Service with Clean Separation of Concerns

```java
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class OrderStatusCommandService {

    private final AuditOrderRepository repository;

    public OrderStatusCommandService(
        AuditOrderRepository repository
    ) {
        this.repository = repository;
    }

    public AuditOrder markPaid(UUID id, long expectedVersion) {
        AuditOrder current = repository.findById(id)
            .orElseThrow();

        // Preconditions from API + domain rule.
        if (!java.util.Objects.equals(
            current.getVersion(), expectedVersion
        )) {
            throw new IllegalStateException("Stale client version");
        }

        if (!OrderStatusPolicy.canTransition(
            current.getStatus(), "PAID"
        )) {
            throw new IllegalStateException("Transition not allowed");
        }

        current.setStatus("paid");

        // Callback will normalize; auditing will update metadata.
        // @Version still checks races between SELECT and save.
        return repository.save(current);
    }
}
```

Division of labor:

- Service: loads current state, checks expected version and transition rules.
- Pure policy: normalizes and validates transitions.
- BeforeConvert: normalizes regular columns prior to mapping.
- Auditing: populates create/update metadata.
- Repository/`@Version`: enforces CAS on write.
- Metrics/logs: observe externally or at appropriate callbacks.

**Do not turn an entire service into one giant `BeforeSaveCallback`.** Doing so tangles lifecycle hooks, business logic, networking, error handling, and persistence state together, making debugging painful.

## 17. Common Failure Modes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Java object updates yet DB keeps old value | Mutating entity in **`BeforeSaveCallback`** after mapping | Move to `BeforeConvertCallback` or service |
| `@CreatedDate` is null despite successful insert | Auditing disabled, or state detection treats entity as existing | Check `@EnableCassandraAuditing`, `@Version`/`isNew`, and tests |
| `@LastModifiedDate` is null on create | `modifyOnCreate=false` or `setDates=false` | Verify auditing flags and contract |
| Callback never runs | Bean not scanned, wrong generic type, or raw CQL used | Register bean; test matching repository/template path |
| Sync callback ignored in reactive DAO | Wrong callback API | Implement `ReactiveBeforeConvertCallback`/`ReactiveBeforeSaveCallback` |
| Auditing misses user in WebFlux | Using imperative `ThreadLocal` instead of Reactor context | Use `ReactiveAuditorAware` wired to reactive security context |
| Callback runs out of expected order | Missing `@Order` or two beans share same order | Assign distinct orders and test behavior |
| Post-audit guard sees null `updatedAt` | Ordered before 100 or auditing disabled | Use `@Order(200)`, enable auditing, test configuration |
| `AfterSave` event never fires | Raw CQL/driver path or event emission disabled | Do not rely on events for business-critical workflows |
| Event fires multiple times | Retries, resubscriptions, or multiple writers | Idempotency and deduplication |
| Email sent even though DB state is unexpected | Side effect in callback/event before confirmed outcome | Outbox/workflow and reconciliation |
| Read query slows down with lifecycle events enabled | Listener processes every row or logs heavily | Sampling, DAO metrics, query bounds |
| Callback causes N+1 queries | Injecting repository and querying in `onBeforeConvert` | Move reads/validation into service |
| Entity with pre-save UUID treated as existing | State detection relies on non-null ID | Use `Persistable`/`@Version`/proper newness contract |
| `@Version` does not increment after raw UPDATE | Raw CQL bypasses entity mapper | Enforce CAS/version across every writer |
| Tests pass yet production lacks audit fields | Tests only mocked `save`, never ran against Cassandra | Integration tests reading real rows back |
| Async event handler loses context | `ApplicationEventMulticaster` runs on another thread | Avoid `ThreadLocal`; pass explicit messaging context |
| Pre-save callback changes primary key | Hidden side effect, wrong partition/bucket | Keep key generation at the command boundary |
| All writes become slow | Excessive callbacks/events, unnecessary `@Version` LWT | Profile and choose right abstractions and invariants |

### 17.1. Ordered Debugging Checklist

1. Identify whether the **call path** is entity repository/template or raw `CqlSession`/CQL.
2. Verify the callback lives in `org.springframework.data.cassandra.core.mapping.event`.
3. Confirm the callback is a **Spring bean** with the exact generic entity type.
4. Check the checkpoint: **BeforeConvert is before Statement**, **BeforeSave is after Statement**.
5. List `@Order`/`Ordered` values within the same checkpoint, especially auditing order 100.
6. Check `@EnableCassandraAuditing`, `AuditorAware`/`ReactiveAuditorAware`, and `isNew` detection.
7. Confirm the entity has complete partition/clustering keys, `@Version`, and schema-matching audit columns.
8. Query the **actual row** after saving instead of trusting only the Java object.
9. If events are missing or out of order, inspect multicaster sync/async configuration.
10. Measure latency/counters if listeners run for thousands of rows.
11. Keep unit tests for pure policies and integration tests for lifecycle behavior.
12. For concurrency issues, inspect write timestamps, LWT, and retries before blaming callback order without evidence.

## 18. Practice Exercises

### Exercise 1 — Choosing the Right Checkpoint

A requirement trims `status` and stores an uppercase `status_key` on the same record. Should this go in `BeforeConvertCallback` or `BeforeSaveCallback`?

**Answer:** `BeforeConvertCallback`, because the statement has not been built yet; entity changes will be mapped.

### Exercise 2 — Auditing Order 100

Given three callbacks:

```text
A: BeforeConvert @Order(200)
B: BeforeConvert @Order(50)
C: AuditingEntityCallback order 100
```

What is the execution order?

**Answer:** **B → C → A**. `BeforeSaveCallback` is at a different checkpoint and does not interleave with BeforeConvert steps.

### Exercise 3 — Two Callbacks with the Same Order

A and B are both `BeforeConvertCallback<AuditOrder> @Order(200)`, and B needs A's output.

**Question:** Is it safe to rely on class name ordering?

**Answer:** No. Give A and B **distinct orders** or merge dependent logic into one tested pure callback.

### Exercise 4 — Fixing Broken Code

```java
class LateMutation implements BeforeSaveCallback<AuditOrder> {
    public AuditOrder onBeforeSave(
        AuditOrder e, CqlIdentifier t, Statement<?> s
    ) {
        e.setStatus("PAID");
        return e;
    }
}
```

**Task:** Explain why the DB may fail to record `PAID`, then move the logic to `BeforeConvertCallback` or the service.

### Exercise 5 — CreatedDate Is Null

An entity gets its UUID from the client/service before `save`; auditing does not populate `createdAt`.

**Task:** Check `@EnableCassandraAuditing` and new-entity detection; try `null` `@Version Long` or a proper `Persistable.isNew` strategy rather than overwriting timestamps manually.

### Exercise 6 — Pure Functions and Unit Tests

Write unit tests verifying `OrderStatusPolicy.normalize(" paid ") == "PAID"`, `normalize("UNKNOWN")` throws, and `canTransition("PAID","CANCELLED") == false` without Spring or Cassandra.

### Exercise 7 — Event Listeners and Callbacks

A developer uses `AfterSaveEvent` to call an external payment service assuming "if payment fails, Cassandra will roll back."

**Question:** What is wrong?

**Answer:** The Cassandra write has already completed or is governed by its own contract; events do not create cross-system transactions. You need workflows, idempotency, and compensation.

### Exercise 8 — Read Events

A query reads 10,000 rows via template, and an `onAfterLoad` listener sends an HTTP request per row.

**Question:** What are the risks?

**Answer:** Severe latency/side effects, instability, rate limiting, and wasted work. Switch to aggregated metrics or a separate pipeline.

### Exercise 9 — Reactive Path

A callback implements only `BeforeConvertCallback` while the system uses `ReactiveCassandraTemplate`.

**Task:** Write a `ReactiveBeforeConvertCallback` returning `Publisher<AuditOrder>` via `Mono.just(entity)` or `Mono.fromSupplier`; never call `block()`.

### Exercise 10 — Auditing Security Context

A WebFlux app reads the auditor from a default `ThreadLocal`.

**Question:** Why can this fail?

**Answer:** Reactive pipelines can switch threads; use `ReactiveAuditorAware` backed by Reactor/security context.

### Exercise 11 — Real Integration Test

Create an order with `status=" created "` and `version=null`, call `repository.save`, and read back:

- `status="CREATED"`
- `status_key="CREATED"`
- `created_at`/`updated_at` non-null
- `created_by`/`updated_by="lab-user"`
- version 0

Then update to `PAID` and verify version 1. Why must you read back from Cassandra instead of asserting only the Java object after callbacks?

### Exercise 12 — Preventing Lost Updates

Two requests both read version 0. One saves, and the other submits stale state. Does a normalization callback automatically prevent lost updates?

**Answer:** No. You need `@Version`/LWT and domain policies, not just normalization.

### Exercise 13 — Raw CQL

An ETL job executes `UPDATE audit_orders_by_id SET status = ... WHERE order_id = ...` and skips `updated_at`.

**Question:** Why did Spring auditing not run?

**Answer:** Raw CQL bypasses the Spring Data entity lifecycle. Contracts must be aligned across all writers.

### Exercise 14 — Turning a Bloated Callback Back into a Service

A 300-line callback calls a repository, checks payment, sends email, and edits three fields. Split it into:

1. Pure validation/normalization.
2. Service orchestration with explicit dependencies.
3. Thin `BeforeConvert` adapter where needed.
4. Auditing infrastructure.
5. Outbox/idempotent workflow for side effects.

### Exercise 15 — Async Event Multicaster

When `ApplicationEventMulticaster` runs asynchronously, can you assume `onAfterSave` finished before the HTTP response is sent?

**Answer:** No. Use events for observation; if a side effect must finish reliably, design an explicit contract and test it rather than relying on implicit timing.

## 19. Self-Check Questions

1. **Does `BeforeConvertCallback` run before or after creating the CQL Statement?** Before.
2. **Does `BeforeSaveCallback` run before or after creating the Statement?** After.
3. **Does mutating an entity in `BeforeSaveCallback` automatically update values in the already-built Statement?** No.
4. **Which EntityCallback does Cassandra auditing use?** `AuditingEntityCallback` / `ReactiveAuditingEntityCallback` in the `BeforeConvert` phase.
5. **What is the auditing order per Spring Data Cassandra documentation?** **100**.
6. **When does `@Order(50)` run relative to auditing?** Before.
7. **When does `@Order(200)` run relative to auditing?** After.
8. **Does a smaller `@Order` number run earlier or later?** Earlier.
9. **Should you rely on class names when two callbacks share the same order?** No.
10. **Does `@Order(1) BeforeSave` run before `@Order(200) BeforeConvert`?** No; they are different checkpoints.
11. **What does Cassandra's `BeforeSaveCallback` receive besides the entity?** `CqlIdentifier` and `Statement<?>`.
12. **Is `AfterSaveEvent` an `AfterSaveCallback` interface?** No.
13. **Does `AfterLoadEvent` occur before or after entity conversion?** Before.
14. **When does `AfterConvertEvent` occur?** After a `Row` is converted into a POJO.
15. **Do mapping events fire independently for every embedded nested object?** Not by default; root-level only.
16. **What does `@EnableCassandraAuditing` do?** Enables imperative auditing infrastructure.
17. **Which annotation enables reactive auditing?** `@EnableReactiveCassandraAuditing`.
18. **Which interface does an imperative auditor implement?** `AuditorAware<T>`.
19. **Which interface does a reactive auditor implement?** `ReactiveAuditorAware<T>`.
20. **What do `@CreatedDate` and `@LastModifiedDate` require beyond the annotations?** Auditing enabled, state detection, and matching mapping/schema.
21. **How can `@Version Long=null` help on creation?** Helps identify a new entity while enabling LWT optimistic locking.
22. **Should `BeforeConvert` call a repository to check transitions?** Usually no; move that to the service and CAS if needed.
23. **Does a synchronous callback automatically stand in for a reactive callback?** No.
24. **Should a reactive callback call `block()`?** No.
25. **Once a `Publisher` is created, has the reactive callback definitely run?** No; subscription is required.
26. **Does raw CQL via `CqlSession` automatically invoke auditing callbacks?** No.
27. **What is the impact of an async `ApplicationEventMulticaster`?** Handlers may run on different threads/times with no business ordering guarantees.
28. **Do callbacks create transactions across Cassandra and Kafka?** No.
29. **Why extract pure functions?** Deterministic, fast to test, reusable, framework-independent.
30. **Does a callback unit test prove the persisted statement is right?** No; integration tests reading back from Cassandra are needed.
31. **Is `@LastModifiedDate` a CQL write timestamp?** No; it is a regular timestamp column.
32. **Should you log every Row in `onAfterLoad` for millions of rows?** No; severe overhead and data-exposure risk.
33. **When a callback throws an exception, do prior mutations in the service automatically roll back?** No.
34. **Can retries invoke callbacks multiple times?** Yes.
35. **Is a complete audit trail guaranteed solely by `@CreatedBy`/`@LastModifiedBy`?** No; a separate immutable history is needed.

## 20. Summary

- **The lesson of callback ordering** is understanding **checkpoints**, not merely memorizing method names.
- **`BeforeConvertCallback`** is the place to modify persisted fields because it runs **before CQL Statement mapping**.
- **Auditing at order 100** runs in the `BeforeConvert` phase; use **`@Order(50)`** before auditing and **`@Order(200)`** after auditing when a genuine data dependency exists. Lower order runs first within the same checkpoint.
- **`BeforeSaveCallback`** receives the already-built `Statement<?>`; editing the entity here **does not re-run statement mapping**. Suitable for inspection/diagnostics, not editing regular columns to persist.
- **`AfterSaveEvent`, `AfterLoadEvent`, and `AfterConvertEvent`** are **mapping events**, not `EntityCallback`s of the same names. Events may be affected by async multicasters and target root-level entities per contract.
- **`@EnableCassandraAuditing`** with `AuditorAware` activates `@CreatedBy`/`@CreatedDate`/`@LastModifiedBy`/`@LastModifiedDate` metadata. Understand **`isNew`** and `@Version` when entities have pre-assigned UUIDs.
- **Business logic belongs in pure functions and domain services**, with callbacks as thin adapters; avoid network I/O, repository calls, sending emails/payments, and mutating partition keys inside lifecycle hooks.
- Synchronous and reactive callback paths are **two separate APIs**; reactive uses `ReactiveBeforeConvertCallback`/`ReactiveBeforeSaveCallback` and `ReactiveAuditorAware`.
- **Test in two layers**: unit-test pure rules/callbacks directly; integration-test against Spring Data and real Cassandra, **reading rows back** to prove values persisted and callback ordering worked.
- Auditing callbacks **do not replace** partition-aware CQL, LWT, idempotency, transactional workflows, or immutable audit trails.

## References

1. [Spring Data Cassandra 4.5 — Lifecycle Events & Entity Callbacks](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/events.html): checkpoint ordering, `@Order`, auditing order 100, listener events, and root-entity scope.
2. [Spring Data Cassandra 4.5 — Auditing Configuration](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/auditing.html): `@EnableCassandraAuditing`, `@EnableReactiveCassandraAuditing`, `AuditorAware`, and `ReactiveAuditorAware`.
3. [Spring Data Cassandra 4.5 — BeforeConvertCallback JavaDoc](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/mapping/event/BeforeConvertCallback.html): hook before converting entity into a CQL Statement.
4. [Spring Data Cassandra 4.5 — BeforeSaveCallback JavaDoc](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/mapping/event/BeforeSaveCallback.html): post-mapping callback, signature `(T, CqlIdentifier, Statement<?>)`.
5. [Spring Data Cassandra 4.5 — ReactiveBeforeConvertCallback JavaDoc](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/mapping/event/ReactiveBeforeConvertCallback.html): `Publisher<T> onBeforeConvert(...)`.
6. [Spring Data Cassandra 4.5 — ReactiveBeforeSaveCallback JavaDoc](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/mapping/event/ReactiveBeforeSaveCallback.html): `Publisher<T> onBeforeSave(...)`.
7. [Spring Data Cassandra 4.5 — AuditingEntityCallback JavaDoc](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/mapping/event/AuditingEntityCallback.html): auditing implemented as a BeforeConvert callback.
8. [Spring Data Cassandra 4.5 — AbstractCassandraEventListener JavaDoc](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/mapping/event/AbstractCassandraEventListener.html): `onBeforeSave`, `onAfterSave`, `onBeforeDelete`, `onAfterDelete`, `onAfterLoad`, and `onAfterConvert`.
9. [Spring Data Cassandra 4.5 — EnableCassandraAuditing JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/config/EnableCassandraAuditing.html): `setDates`, `modifyOnCreate`, `auditorAwareRef`, and `dateTimeProviderRef`.
10. [Spring Data Commons 3.5 — Auditing](https://docs.spring.io/spring-data/cassandra/reference/data-commons/3.5/auditing.html): `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, `@LastModifiedDate`, and auditor metadata.
11. [Spring Data Commons — EntityCallback API](https://docs.spring.io/spring-data/cassandra/reference/data-commons/api/java/org/springframework/data/mapping/callback/EntityCallback.html): generic type filtering, ordering, exception handling, and entity return.
12. [Spring Data Commons — Entity State Detection](https://docs.spring.io/spring-data/cassandra/reference/repositories/core-concepts.html): `isNew` detection, `@Version`, and `Persistable`.
13. [Spring Data Cassandra 4.5 — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/template.html): entity operations, auditing/versioned writes, and mapping.
14. [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): partition keys/access patterns; lifecycle hooks do not alter query-first design.
