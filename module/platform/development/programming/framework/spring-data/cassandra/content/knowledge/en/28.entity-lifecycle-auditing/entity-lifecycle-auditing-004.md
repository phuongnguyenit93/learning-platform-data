# Modifying Entities Before Conversion and Adjusting Statements Before Write in Spring Data Cassandra

## 1. The Problem: A Valid Java Change May Not Reach Cassandra

A Spring Boot application uses **Spring Data Cassandra** to persist orders. Before each write, the team wants to:

- Normalize `state`, for example converting `" created "` to `"CREATED"`.
- Populate audit fields such as `createdAt`, `updatedAt`, and the actor.
- Write certain records with a custom TTL or explicit consistency level.
- Inspect the final CQL query before sending it to the cluster.

One developer calls `entity.setState("CREATED")` inside a `BeforeSaveCallback`, expecting the new value to be persisted. In Spring Data Cassandra, however, **`BeforeSaveCallback` runs after the entity has already been converted into a CQL `Statement`**. Mutating the entity at that point **does not automatically update the already-built statement**.

That is why you must distinguish two stages:

1. **Before conversion**: modify entity data so the mapper uses the updated values when building the statement.
2. **After conversion, before write**: observe/inspect the constructed statement; to alter CQL or execution options, use an API capable of configuring or replacing the statement rather than mutating the already-mapped entity.

This lesson belongs to the **Entity Lifecycle and Auditing** chapter of the **SPRING_DATA_CASSANDRA** module. Its scope covers entity mapping, repositories, `CassandraTemplate`, and CQL queries when accessing Apache Cassandra alongside query-driven table design, partition keys, consistency levels, paging, and distributed performance.

**Objectives:**

1. Describe the sequence `BeforeConvertCallback` → entity-to-statement conversion → `BeforeSaveCallback` → database write.
2. Write callbacks that modify and validate entities **before the converter reads properties**.
3. Explain why mutating an entity inside `BeforeSaveCallback` does not guarantee changes in the statement.
4. Choose `InsertOptions`, `UpdateOptions`, Java driver statements, or custom gateways when needing TTL, consistency, timeouts, or conditional CQL.
5. Distinguish entity callbacks from lifecycle `ApplicationEvent`s, default auditing, and reactive callbacks.
6. Test what is actually persisted in Cassandra rather than only inspecting the Java object returned by `save(...)`.

## 2. Write Pipeline Diagram: Interception Points Before and After Conversion

For an entity write path managed by Spring Data Cassandra, the conceptual flow is:

~~~mermaid
flowchart TD
    A[Service calls repository.save or CassandraTemplate.insert/update] --> B[BeforeConvert event and EntityCallback]
    B --> C[Auditing callback and ordered callbacks]
    C --> D[Converter maps entity into CQL Statement]
    D --> E[BeforeSave event and BeforeSaveCallback]
    E --> F[Spring Data executes statement via Cassandra driver]
    F --> G[Replicas process per CQL and consistency]
    G --> H[AfterSave event / return result]
~~~

This is a **logical diagram**; exact ordering across individual events, callbacks, and auditing depends on configuration, `Ordered`, and the Spring Data version. Two milestones are essential to grasp:

- `BeforeConvertCallback` runs **before** the mapper builds the `INSERT` or `UPDATE` statement.
- `BeforeSaveCallback` receives the **already-built statement**, so editing the entity here **does not re-run the converter** simply because the callback returns the entity.

| Milestone | Main Inputs | Return Value | Affects Upcoming CQL Execution |
| --- | --- | --- | --- |
| `BeforeConvertCallback<T>` | Entity, `CqlIdentifier tableName` | Entity of same type, possibly a new instance | **Yes**: mapper builds the statement after the callback |
| Auditing callback | Entity and mapping metadata | Entity with audit info | **Yes**, when executed before conversion |
| Entity-to-statement conversion | Processed entity | CQL `Statement<?>` | Determines columns, values, and mutation structure |
| `BeforeSaveCallback<T>` | Entity, table name, `Statement<?>` | Entity | **Does not automatically** reflect new entity edits in the built statement |
| Java driver execution | Finalized statement | `ResultSet` or async result | CQL sent to Cassandra |

**There is no "automatic transaction wrapping all callbacks."** If a callback issues extra CQL statements or calls an external service, those operations do not commit or roll back atomically with the primary mutation.

## 3. Illustrative Schema and Query-Driven Table Boundaries

Suppose an API needs to look up orders by `order_id`:

~~~sql
-- app_ks is a keyspace created with environment-appropriate replication.
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    note text,
    created_at timestamp,
    updated_at timestamp,
    created_by text,
    updated_by text
);
~~~

| Column | Role | Typically Related Callback/Auditing |
| --- | --- | --- |
| `order_id` | Primary key and partition key | Must remain stable before writing |
| `customer_id` | Regular column | Does not automatically become a customer lookup key |
| `state` | Regular column | Normalized and validated before conversion |
| `note` | Regular column | Distinguish null, UNSET, and concrete values |
| `created_at` | Regular column | `@CreatedDate` |
| `updated_at` | Regular column | `@LastModifiedDate` |
| `created_by` | Regular column | `@CreatedBy` |
| `updated_by` | Regular column | `@LastModifiedBy` |

A valid lookup query by key:

~~~sql
SELECT order_id, state, created_at, updated_at
FROM app_ks.orders_by_id
WHERE order_id = ?;
~~~

**Callbacks do not change Cassandra's rules:** if the application must list orders by customer or time range, you must design a query table for that access pattern or an appropriately evaluated index. Never use lifecycle callbacks to silently fire broad scan queries.

## 4. Entity Mapped with Spring Data Cassandra

Example mutable entity illustrating callback effects:

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRow {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("state")
    private String state;

    @Column("note")
    private String note;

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

    protected OrderRow() {}

    public OrderRow(UUID orderId, UUID customerId,
                    String state, String note) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.state = state;
        this.note = note;
    }

    public UUID getOrderId() { return orderId; }
    public UUID getCustomerId() { return customerId; }
    public String getState() { return state; }
    public String getNote() { return note; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getUpdatedBy() { return updatedBy; }

    public void setState(String state) { this.state = state; }
    public void setNote(String note) { this.note = note; }
}
~~~

This example intentionally omits setting `createdAt` or `updatedAt` in the constructor: the lesson uses auditing callbacks to populate them.

**Prerequisites to work properly:**

- Spring Data Cassandra and driver versions compatible with the project's Spring Boot version.
- Properly configured `CqlSession` and keyspace; the `orders_by_id` table name matches the schema in the active keyspace.
- Auditing must be enabled for timestamp/actor annotations to take effect.
- When testing immutable entities, use constructors/copy methods supported by the converter rather than relying on nonexistent setters.

## 5. BeforeConvertCallback: Modifying Entities Before Statement Creation

Spring Data Cassandra defines the callback:

~~~java
package org.springframework.data.cassandra.core.mapping.event;

// Abbreviated API signature for explanation, not code to declare yourself:
public interface BeforeConvertCallback<T> {
    T onBeforeConvert(T entity, CqlIdentifier tableName);
}
~~~

Note that this is an **illustrative signature**; the actual library interface extends `EntityCallback<T>`. In Spring Data Cassandra using Java driver 4.x, `CqlIdentifier` resides in `com.datastax.oss.driver.api.core`.

### 5.1. Writing a State-Normalization Callback

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import org.springframework.core.annotation.Order;
import org.springframework.data.cassandra.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(50)
public final class NormalizeOrderBeforeConvert
        implements BeforeConvertCallback<OrderRow> {

    private static final Set<String> VALID_STATES =
        Set.of("CREATED", "PAID", "CANCELLED");

    @Override
    public OrderRow onBeforeConvert(
            OrderRow entity, CqlIdentifier tableName) {
        Objects.requireNonNull(entity, "entity");
        Objects.requireNonNull(entity.getOrderId(), "orderId");

        String normalized = Objects.requireNonNull(
            entity.getState(), "state")
            .strip()
            .toUpperCase(Locale.ROOT);

        if (!VALID_STATES.contains(normalized)) {
            throw new IllegalArgumentException(
                "Unknown state: " + normalized);
        }

        entity.setState(normalized);
        return entity;
    }
}
~~~

**What this means:**

1. The bean is registered in `ApplicationContext` via `@Component`.
2. The generic type `BeforeConvertCallback<OrderRow>` scopes the callback to the matching domain type.
3. The converter receives the **returned entity** and reads the normalized `state`.
4. `@Order(50)` establishes relative ordering against other ordered entity callbacks; Spring Data Cassandra auditing typically uses order `100`.
5. The callback returns an **entity**, not a `Statement`.

If you call:

~~~java
OrderRow order = new OrderRow(
    orderId, customerId, " created ", null);

repository.save(order);
~~~

then along a Spring Data-managed entity save path, the callback normalizes the value before the converter constructs CQL, so **the `state` column is sent as `"CREATED"`**, assuming no later callback overrides it.

**Do not use callbacks to secretly perform business state transitions** like `PAID → CANCELLED`. Format normalization or structural validation belongs here; race conditions must be guarded inside Cassandra when multiple writers can update the same row.

### 5.2. When Does the Callback Run?

The callback is integrated into the entity write paths of `CassandraTemplate` and repositories. With direct CQL queries via `CqlSession.execute(...)`, you **bypass the entity converter**, so this callback is not automatically invoked.

Do not assume every modifying `@Query` method, bulk update, raw CQL statement, or batch automatically fires the same lifecycle callbacks. An API name containing "save" or "update" is not proof; test the exact write path in your framework version.

## 6. Immutable Entities: Return a New Instance Instead of Forcing Setters

For immutable objects, a callback can **return a new instance** for the mapper to convert instead of mutating in place. Conceptual example:

~~~java
// Illustrative immutable type with withState(String) returning a new copy.
@Override
public ImmutableOrder onBeforeConvert(
        ImmutableOrder entity, CqlIdentifier tableName) {
    String next = entity.state()
        .strip()
        .toUpperCase(Locale.ROOT);
    return entity.withState(next);
}
~~~

Here `ImmutableOrder` and `withState` are **application-defined types/helpers**, not built-in Spring Data classes. The key points are:

- No in-place mutation of the entity is required.
- The callback returns the instance carrying new data **before mapping**.
- The converter must know how to map the immutable entity, its constructor, and its properties.
- Never share a mutable object across multiple reactive subscriptions and mutate it from callbacks.

When using Java `record`s or constructor binding, verify that your Spring Data Cassandra version supports the chosen mapping and can update audit fields via copy/constructor methods. Never write a callback returning an unrelated type expecting the mapper to ignore the generic contract.

## 7. Automatic Auditing Also Happens Before Conversion

Spring Data Cassandra supports auditing for these annotations:

| Annotation | Typical Field | Meaning |
| --- | --- | --- |
| `@CreatedDate` | `Instant createdAt` | Timestamp when the entity is determined to be new |
| `@LastModifiedDate` | `Instant updatedAt` | Timestamp when the entity is marked modified |
| `@CreatedBy` | `String createdBy` | Creating actor |
| `@LastModifiedBy` | `String updatedBy` | Most recent modifying actor |

To enable synchronous auditing:

~~~java
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration(proxyBeanMethods = false)
@EnableCassandraAuditing
public class CassandraAuditingConfig {

    @Bean
    AuditorAware<String> auditorAware() {
        // Demo: production must resolve the actor from a trusted context.
        return () -> Optional.of("order-service");
    }
}
~~~

The auditing callback is registered by the framework and participates in **before-convert processing**. Thus, when the converter builds the `Statement`, audit properties can already be populated.

**Limitations to keep in mind:**

- `@CreatedDate` is not proof that the row never previously existed in Cassandra.
- Detecting whether an **entity is new or existing** depends on Spring Data's newness/ID detection strategy and mapping.
- Do not infer from `@LastModifiedDate` that every statement carries a matching **Cassandra write timestamp** or CAS protection.
- `createdBy`/`updatedBy` are accurate only if `AuditorAware` genuinely reflects the request's principal/actor rather than a fixed demo string.
- Auditing represents **metadata on the current record**, not an immutable event log or audit trail.

### 7.1. Ordering Relative to Custom Callbacks

According to Spring Data Cassandra documentation, the auditing callback usually runs at order `100`, while custom callbacks without an explicit order typically default to `Ordered.LOWEST_PRECEDENCE`. If logic needs to run **before** auditing, use `@Order(50)`; if it needs to inspect already-populated audit values **before conversion**, register a callback with an appropriate order greater than `100`.

However, avoid assigning two callbacks the exact same order and relying on arbitrary execution sequence. If both auditing and a custom callback touch a property, **establish a single owner** and verify the final persisted value with integration tests.

### 7.2. Actors in Reactive Applications

When using reactive repositories/templates, auditing has a separate configuration path:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableReactiveCassandraAuditing;
import org.springframework.data.domain.ReactiveAuditorAware;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
@EnableReactiveCassandraAuditing
public class ReactiveCassandraAuditingConfig {
    // Register ReactiveAuditorAware<String> in reactive applications.
}
~~~

With reactive auditing, the actor can come from **Reactor Context / SecurityContext** per your application's security design. Never rely on a plain `ThreadLocal` as though the entire reactive chain stays on a single thread. Register a proper `ReactiveAuditorAware` bean in JavaConfig and verify principal propagation.

## 8. BeforeSaveCallback: Inspecting the Statement After Mapping

Spring Data Cassandra provides the callback:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Statement;
import org.springframework.data.cassandra.core.mapping.event.BeforeSaveCallback;
import org.springframework.stereotype.Component;

@Component
public final class InspectOrderBeforeSave
        implements BeforeSaveCallback<OrderRow> {

    @Override
    public OrderRow onBeforeSave(
            OrderRow entity,
            CqlIdentifier tableName,
            Statement<?> statement) {

        if (entity.getOrderId() == null) {
            throw new IllegalArgumentException(
                "Missing orderId before save");
        }

        // Inspect metadata; do not log sensitive field contents.
        String statementType =
            statement.getClass().getSimpleName();

        if (statementType.isBlank()) {
            throw new IllegalStateException(
                "Unexpected statement type");
        }

        return entity;
    }
}
~~~

**Why does this callback differ from `BeforeConvertCallback`?**

- Its third parameter is the **`Statement<?>` already constructed by the converter**.
- The callback fits **observation, late validation, or enriching the returned object** where appropriate.
- It **does not provide a `Statement` return type** to replace the built statement.
- Calling `entity.setState(...)` inside this callback **does not automatically inject the new value into the statement**, because mapping has already finished.

This distinction matters especially when placing **auditing, masking, or derived-column calculations** at the wrong lifecycle point.

## 9. Classic Mistake: Mutating the Entity in BeforeSave Leaves Persisted Data Stale

Suppose an entity starts with `state = CREATED`. A developer writes:

~~~java
@Component
public class IncorrectLateUpdate
        implements BeforeSaveCallback<OrderRow> {

    @Override
    public OrderRow onBeforeSave(
            OrderRow entity, CqlIdentifier table,
            Statement<?> statement) {
        entity.setState("PAID");
        return entity;
    }
}
~~~

**This is an illustrative anti-pattern, not a callback to register in production.** Suppose the converter already built CQL with `state = CREATED`:

~~~text
T0: Java object: state = CREATED
T1: BeforeConvert -> state unchanged
T2: Converter builds INSERT/UPDATE containing state = CREATED
T3: BeforeSave -> entity.setState(PAID)
T4: Driver sends the statement built at T2
T5: Read back from Cassandra -> may still see CREATED
    even though the returned Java object holds PAID.
~~~

This divergence between the **in-JVM object** and the **dispatched mutation** creates a subtle bug if tests only assert:

~~~java
OrderRow result = repository.save(entity);
assertEquals("PAID", result.getState());
~~~

This test **does not prove** the persisted column is `PAID`. To verify persistence, read back from Cassandra with an independent query or inspect the statement and bound values.

### 9.1. The Proper Fix

Move the `state` modification into `BeforeConvertCallback` or the service layer **before calling the repository/template**, letting the converter build the statement from the prepared value.

If the goal is to **add a CQL condition like `IF version = ?`**, mutating entity fields is not enough: you need a **write API with explicit conditional write support**.

If the goal is to **change consistency/TTL/tracing on the query**, use **write options or statement builders** rather than hoping a callback receiving `Statement<?>` can swap out the statement object.

## 10. Java Driver 4.x Statements Are Immutable

A major reason why "editing the statement directly inside BeforeSave" fails easily: **statement objects in Java driver 4.x are designed to be immutable**.

Example:

~~~java
BoundStatement bound = prepared.bind(orderId, "CREATED");

// WRONG: the returned value is ignored.
bound.setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(bound);
~~~

This code **does not ensure** the executed bound statement uses the new CL, because `setConsistencyLevel(...)` returns **a new instance**.

Correct approach:

~~~java
BoundStatement bound = prepared.bind(orderId, "CREATED")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(Duration.ofSeconds(2));

session.execute(bound);
~~~

Or:

~~~java
bound = bound.setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM);
session.execute(bound);
~~~

**Connection to callbacks:** `BeforeSaveCallback.onBeforeSave(...)` receives `Statement<?>` but returns **the entity**. If a callback calls `statement.setConsistencyLevel(...)` and has **no way to hand the new statement back to the executor**, the pending mutation **does not automatically pick up the new object**. Never assume casting or reassigning a local variable replaces the statement inside `CassandraTemplate`.

## 11. Adjusting Writes with InsertOptions and UpdateOptions

For entity writes managed by Spring Data Cassandra, use the official **write options** when you need to configure TTL, regular/serial consistency, timeout, tracing, or supported conditions.

Example using `CassandraTemplate` (or `CassandraOperations`) with `InsertOptions`:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.time.Duration;
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.InsertOptions;

public final class OrderWriteService {
    private final CassandraOperations operations;

    public OrderWriteService(CassandraOperations operations) {
        this.operations = operations;
    }

    public void insertTemporary(OrderRow order) {
        InsertOptions options = InsertOptions.builder()
            .ttl(Duration.ofHours(1))
            .consistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();

        operations.insert(order, options);
    }
}
~~~

**Why is this the right place to "adjust the statement before write"?**

- `InsertOptions` is supplied **before the template finishes executing the mutation**.
- The template handles building CQL/statements aligned with the mapping and options.
- TTL and CL are declared **explicitly in the write API**, rather than trying to modify the entity too late.

**Understand TTL accurately:** TTL applies to the written cells/mutations under Cassandra's rules, not as a "JVM timer deleting the object." When an entity has multiple columns, written columns are affected per write options and schema; inspect null fields, default TTLs, and data types carefully.

### 11.1. UpdateOptions and Update-Only

~~~java
import org.springframework.data.cassandra.core.UpdateOptions;

UpdateOptions options = UpdateOptions.builder()
    .consistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM)
    .timeout(Duration.ofSeconds(2))
    .build();

operations.update(order, options);
~~~

This snippet assumes `operations` and `order` are in scope with matching imports. `UpdateOptions` may carry additional options like TTL or `IF EXISTS` depending on your API version.

**Note:** A standard Cassandra `UPDATE` has upsert semantics; if the business requires update-only behavior, use an API or CQL with valid `IF EXISTS`, and **check the conditional outcome properly**. Never treat a returned entity/object from an update method as proof every CAS condition passed without verifying the contract.

### 11.2. Never Silently Alter Routing/Keyspace Inside Callbacks

If the same entity is written to multiple keyspaces, or tenants use separate tables, configure **explicit write paths**, sessions, and options. Do not try to swap table names or partition keys post-conversion by casting and mutating a statement object.

Every Cassandra table has its own partition key and replication rules. A wrong keyspace cannot be fixed by a callback that merely "sees the table name" and logs a warning.

## 12. When You Need IF, USING TTL, or Custom CQL: Use an Explicit Gateway

Some adjustments go beyond a single entity property:

- Adding `IF state = ?` or `IF version = ?` to prevent lost updates.
- Tailoring a PATCH update's column set across **KEEP/CLEAR/SET** states.
- Applying `USING TTL` to specific columns.
- Selecting dedicated regular/serial consistency levels or executing a conditional batch.
- Reading `ResultSet.wasApplied()` directly.

In these cases, a **custom repository fragment** or gateway using `CqlSession` is far cleaner than stuffing logic into lifecycle callbacks.

### 12.1. Example Preparing UPDATE and Setting CL Before Execution

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;

public final class OrderStateGateway {
    private final CqlSession session;
    private final PreparedStatement updateIfState;

    public OrderStateGateway(CqlSession session) {
        this.session = session;
        this.updateIfState = session.prepare(
            "UPDATE app_ks.orders_by_id " +
            "SET state = ?, updated_at = ? " +
            "WHERE order_id = ? " +
            "IF state = ?"
        );
    }

    public boolean changeState(
            UUID orderId, String expected,
            String next, Instant now) {
        BoundStatement bound = updateIfState.bind(
                next, now, orderId, expected)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_SERIAL);

        return session.execute(bound).wasApplied();
    }
}
~~~

Here the gateway constructs a conditional statement directly; `wasApplied()` is the CAS flag. **This path does not automatically invoke `BeforeConvertCallback`/`BeforeSaveCallback` for the entity**, because it bypasses entity mapping. To share the same normalization rules, **call an explicit domain/shared normalizer** instead of relying on callbacks that run only in repositories/templates.

Choosing `LOCAL_QUORUM`/`LOCAL_SERIAL` illustrates an appropriate topology; in multi-DC clusters, evaluate consensus scope and read-after-write semantics. Never assume one LWT protects unrelated tables or partitions.

### 12.2. Statement Options Do Not Replace Business Rules

`setConsistencyLevel(LOCAL_QUORUM)` enforces appropriate replica acknowledgments but **does not prevent overwrites** without an `IF` condition. `setTimeout(...)` adjusts only the wait window; a timeout never proves the mutation did not occur.

**Business invariants** and **execution options** are two distinct decisions. Place both in API layers with clear contracts.

## 13. How Do Lifecycle ApplicationEvents and EntityCallbacks Differ?

Spring Data Cassandra also supports lifecycle events, typically via `AbstractCassandraEventListener<T>`, alongside entity callbacks:

~~~java
import org.springframework.data.cassandra.core.mapping.event.AbstractCassandraEventListener;
import org.springframework.data.cassandra.core.mapping.event.BeforeSaveEvent;
import org.springframework.stereotype.Component;

@Component
public class OrderLifecycleListener
        extends AbstractCassandraEventListener<OrderRow> {
    @Override
    public void onBeforeSave(BeforeSaveEvent<OrderRow> event) {
        // Typically used only to inspect or observe metadata.
        // Do not assume mutating the entity here rebuilds the statement.
    }
}
~~~

This example deliberately only observes without executing extra queries. `BeforeSaveEvent` is also emitted **after the converter builds the statement**, so the "mutating entity too late" issue still applies.

### 13.1. Comparing the Two Mechanisms

| Criterion | `ApplicationEvent` / Listener | `EntityCallback` |
| --- | --- | --- |
| Mechanism | Event publication / multicaster | Callback at defined checkpoints |
| Mutating entity and returning new instance | Not the core contract | **Yes**, it is the callback's return value |
| Ordering in reactive pipelines | Async multicaster can make order unpredictable | Dedicated reactive callbacks integrated into the chain |
| Fit for immutable entities | Awkward if trying to mutate old object | Returning a new entity fits naturally |
| Timing of `BeforeSave` | After conversion | After conversion |
| Recommended for modifying data pre-mapping | Not the preferred option | **`BeforeConvertCallback`** |

If `ApplicationEventMulticaster` is configured with an asynchronous executor, listeners may run on a different thread. Therefore, never use an event handler to **guarantee synchronous entity edits before a write**, as the statement may already be built or the request may already be proceeding.

**Entity callbacks** are designed by Spring Data as clear data-interception points; events remain useful for certain observation needs, yet must not be confused with transactions or outboxes.

### 13.2. Other Lifecycle Events

Common milestones:

- `BeforeConvert`: before converting the entity into a statement.
- `BeforeSave`: statement built, right before execution.
- `AfterSave`: after saving via template per contract.
- `AfterLoad`: after retrieving a `Row` from Cassandra.
- `AfterConvert`: after mapping a `Row` into an entity.
- `BeforeDelete`/`AfterDelete`: before/after template-managed deletes.

There is no guarantee that **every raw CQL SELECT, batch, or `@Query`** fires every one of these events. Verify against the exact API and version you call.

## 14. ReactiveBeforeConvert and ReactiveBeforeSave

Reactive Spring Data Cassandra provides dedicated callbacks:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import org.reactivestreams.Publisher;
import org.springframework.data.cassandra.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public final class ReactiveOrderNormalize
        implements ReactiveBeforeConvertCallback<OrderRow> {

    @Override
    public Publisher<OrderRow> onBeforeConvert(
            OrderRow entity, CqlIdentifier tableName) {
        return Mono.fromSupplier(() -> {
            String state = entity.getState()
                .strip().toUpperCase(java.util.Locale.ROOT);
            entity.setState(state);
            return entity;
        });
    }
}
~~~

**Meaning:** a reactive callback returns a `Publisher<OrderRow>`; the emitted value is used in the pipeline **before conversion**. It should never run blocking I/O such as `Future.get()` or synchronous JDBC on the event loop.

Reactive `BeforeSaveCallback` has the corresponding signature:

~~~java
// Abbreviated signature for explanation:
Publisher<T> onBeforeSave(
    T entity, CqlIdentifier tableName, Statement<?> statement);
~~~

It still runs **after conversion**, so mutating the entity without properly replacing the statement still fails to put new values into the already-built mutation.

**Important registration note:** Spring Data distinguishes synchronous and reactive callbacks. If an application uses both, register the matching callback type for each write path; a synchronous `BeforeConvertCallback` does not automatically stand in for `ReactiveBeforeConvertCallback`.

### 14.1. Avoid Side Effects in Reactive Callbacks

If a reactive save is resubscribed due to retries, the callback can run again. Therefore:

- Do not generate a fresh `UUID.randomUUID()` for a new business event on every callback run if the command must be idempotent.
- Do not send emails or notifications to external systems inside `ReactiveBeforeConvertCallback`.
- Do not close a shared `CqlSession` when a subscription cancels.
- Do not assume cancellation guarantees Cassandra never executed the CQL.

Callbacks should be **deterministic, fast, and free of side effects**. Tasks requiring durable handoffs belong in dedicated workflows.

## 15. Callbacks Target Root Entities, Not Recursively Every Child Object

Spring Data Cassandra defines lifecycle events around **root-level types**. A UDT or complex property nested inside an aggregate root **does not automatically** receive independent events like a standalone aggregate.

Suppose an entity has:

~~~java
@Table("orders_by_id")
class OrderWithAddress {
    @PrimaryKey("order_id")
    UUID orderId;

    @Column("shipping_address")
    ShippingAddress address;
}
~~~

`ShippingAddress` is a hypothetical domain type mapped to a UDT per application configuration; the example simply illustrates aggregate relationships. Do not assume `BeforeConvertCallback<ShippingAddress>` will run when saving `OrderWithAddress`.

If the address needs normalization:

1. Normalize in the **domain/service layer** before saving; or
2. Normalize inside `BeforeConvertCallback<OrderWithAddress>` and return the aggregate with the validated address; or
3. Use an explicitly configured converter/type mapping when the responsibility is type conversion.

Proper design requires checking callback/UDT behavior in the exact **Spring Data version** in use.

## 16. Choosing the Right Place for Each Kind of Change

| Requirement | Appropriate Place | Why? |
| --- | --- | --- |
| Normalize `state`, trim whitespace | Domain service or `BeforeConvertCallback` | Mapper uses the normalized data |
| Populate `createdAt`/`updatedAt`, actor | Enabled auditing callback | Runs at a pre-conversion checkpoint |
| Validate required IDs/fields | Service/domain + `BeforeConvertCallback` | Fails before sending CQL |
| Inspect generated statement type | `BeforeSaveCallback` | Has access to `Statement<?>` |
| TTL for a specific insert | `InsertOptions` or CQL `USING TTL` | Must alter mutation construction/execution |
| Per-write consistency/timeout | Write options or bound statement | Execution attribute, not entity property |
| Update only if version still equals N | Conditional CQL/LWT or verified optimistic locking | Enforced server-side, not just Java validation |
| PATCH updating only a subset of columns | Selective update or valid UNSET binding | Avoids touching unintended fields |
| Emit events to external systems | Durable outbox/command workflow | Callbacks offer no cross-system atomicity |
| Dynamic keyspace/table switching | Explicit session/mapping/gateway architecture | Never secretly mutate statements post-converter |
| Log mapping activity | Safe callbacks/events or metrics | Avoid logging sensitive payloads |

**Decision rule:** if a change concerns **column values**, perform it **before conversion**. If it concerns **CQL/execution policy**, configure it on the **statement builder/execution API**. If it concerns **multi-step business logic**, place it in a **service/workflow** with idempotency and recovery.

## 17. Callbacks Do Not Replace Consistency or Optimistic Locking

Suppose a callback normalizes `state` and sets `updatedAt`. Two workers read the same old order version and both call `save(...)`:

~~~text
Worker A reads: state=CREATED
Worker B reads: state=CREATED

A: BeforeConvert normalizes -> saves PAID
B: BeforeConvert normalizes -> saves CANCELLED

Both writes can succeed without conditions.
Final value depends on Cassandra/timestamp rules.
~~~

**Never** treat a pre-write callback as a **mutex** or **transactional check-and-set**. An invariant like "pay only if not yet cancelled" requires a conditional mutation:

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID', updated_at = ?
WHERE order_id = ?
IF state = 'CREATED';
~~~

Here LWT lets Cassandra evaluate the condition at write time via Paxos. When executed via the driver, check `ResultSet.wasApplied()` for `true`/`false`; when using a Spring Data API, verify its return contract for your version.

### 17.1. Callbacks Can Run Even When the Final Write Fails

A `BeforeConvertCallback` or `BeforeSaveCallback` may run, and then:

- CQL is rejected due to schema or server validation.
- LWT returns `[applied] = false`.
- Insufficient replicas are available to meet CL.
- The client times out, leaving mutation status uncertain.
- A reactive subscription is cancelled.

Consequently, **never write an "order paid successfully" audit event to another system inside a before callback**. Callbacks represent intent and preparation, not a committed decision.

### 17.2. Audit Timestamps and Write Timestamps

`@LastModifiedDate` stores a **business timestamp property**. Cassandra also maintains internal **write timestamps** for cell reconciliation, and each mutation can carry a TTL. Never assume these three values are always equal or reset by the same mechanism.

~~~sql
SELECT state, updated_at,
       WRITETIME(state),
       TTL(state)
FROM app_ks.orders_by_id
WHERE order_id = ?;
~~~

`WRITETIME(state)` and `TTL(state)` have applicability rules based on column type and Cassandra version. `updated_at` is application/auditing-supplied data; **it is not Cassandra's write timestamp**.

A callback attempting to update `updated_at` after conversion can make the Java object look "newer" while the statement still writes the old timestamp—a data bug, not merely a display issue.

## 18. Null, UNSET, and Mapping Side Effects

A PATCH API updating only `note` must not automatically clear `state` or refresh TTLs on other columns.

| Input | Intent | Expected Effect When CQL/Binding Is Built Correctly |
| --- | --- | --- |
| Field omitted | KEEP | Emit no mutation for the column |
| Field sent as `null` | CLEAR | Write deletion/tombstone if defined by contract |
| Field has value | SET | Write a new version of the cell |

Spring Data Cassandra mapping provides options for null properties, yet **a `null` Java field does not by itself tell you whether the field was absent in PATCH or meant to be cleared**. Therefore:

- Model KEEP/CLEAR/SET explicitly in DTOs/services instead of bulk-editing null fields in `BeforeConvertCallback`.
- With explicit CQL, use `BoundStatement.unset(...)` for skipped columns, `setToNull(...)` for cleared columns, and value setters for updated columns, **at supported bind positions**.
- Never UNSET a partition key in `WHERE`.
- Do not load an old entity snapshot and `save(...)` the entire object expecting untouched columns' values or TTLs to stay unaffected.

When tailoring statements for a PATCH, an application-controlled **selective update** is much clearer than a callback trying to patch the object post-mapping.

## 19. Testing: Assert Persisted CQL Data, Not Only Callback Invocation

### 19.1. BeforeConvert Unit Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.datastax.oss.driver.api.core.CqlIdentifier;
import java.util.UUID;
import org.junit.jupiter.api.Test;

@Test
void normalizesStateBeforeConversion() {
    OrderRow input = new OrderRow(
        UUID.randomUUID(), UUID.randomUUID(),
        " created ", null);

    NormalizeOrderBeforeConvert callback =
        new NormalizeOrderBeforeConvert();

    OrderRow result = callback.onBeforeConvert(
        input, CqlIdentifier.fromCql("orders_by_id"));

    assertEquals("CREATED", result.getState());
}
~~~

This unit test verifies **callback logic**, without proving Spring actually invokes the callback inside the application's entity mapping pipeline.

### 19.2. Integration Test Against Real Cassandra

Prepare a Spring context with the repository/template, auditing config, and registered callbacks; ensure the lesson's keyspace/table exists on the test Cassandra instance. A guiding test:

~~~java
@Test
void mappedInsertPersistsNormalizedState() {
    UUID id = UUID.randomUUID();
    OrderRow original = new OrderRow(
        id, UUID.randomUUID(), " created ", "note");

    operations.insert(original);

    PreparedStatement select = session.prepare(
        "SELECT state, created_at, updated_at " +
        "FROM app_ks.orders_by_id WHERE order_id = ?");

    Row persisted = session.execute(select.bind(id)).one();

    assertNotNull(persisted);
    assertEquals("CREATED", persisted.getString("state"));
    // Verify audit fields separately per the new/existing entity detection policy.
}
~~~

This test requires JUnit 5 imports, `UUID`, driver `PreparedStatement`/`Row`, and `CassandraOperations operations` / `CqlSession session` fixtures. Assert `created_at` non-null **only after** configuring and verifying that the entity is detected as *new* (e.g., via an appropriate newness strategy or `Persistable`). Pre-assigned UUID IDs can cause some newness strategies to treat the entity as *existing*. Merely enabling auditing does not guarantee `@CreatedDate` is populated on every write path. Use real Cassandra or Testcontainers matching your target version; **never run tests against production**.

**Why is this test important?** It reads CQL data back via the driver instead of relying solely on the Java object returned by `operations.insert(...)`.

### 19.3. Testing "BeforeSave Mutates the Entity Too Late"

In an **isolated test context**, register only `IncorrectLateUpdate` from section 9:

1. Save an entity with `state = CREATED`.
2. Let `BeforeSaveCallback` mutate the object to `PAID`.
3. Read `state` back from Cassandra using an explicit `SELECT`.
4. Verify the persisted value **did not automatically change** just because the entity was mutated after statement creation.
5. Never deploy this anti-pattern callback to production or mix it with the real normalization callback in tests where confusion can occur.

Not every framework version shares identical post-save Java object lifecycle details, yet **the boundary where the statement is built** should always be verified against your exact version.

### 19.4. Testing Write Options

1. Execute `operations.insert(order, InsertOptions.builder().ttl(Duration.ofSeconds(120))...build())` on a test row.
2. Query `TTL(state)` and `WRITETIME(state)`; confirm the write carries a distinct TTL and timestamp.
3. Compare against an insert without TTL on another row rather than trusting a single JVM-side number.
4. Verify CL/timeout/tracing options take effect via statement metadata or operational tests.
5. For conditional writes, assert `[applied] = true/false` through an API with a clear contract.
6. Never assume a timeout after a mutation means the write definitely did not happen.

## 20. Reactive and Callback Ordering: Test the Order, Never Guess

A reactive test can use `StepVerifier` to check a `ReactiveBeforeConvertCallback`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void reactiveCallbackEmitsModifiedEntity() {
    OrderRow input = new OrderRow(
        UUID.randomUUID(), UUID.randomUUID(),
        " created ", null);

    ReactiveOrderNormalize callback =
        new ReactiveOrderNormalize();

    StepVerifier.create(Mono.from(
        callback.onBeforeConvert(
            input, CqlIdentifier.fromCql("orders_by_id"))))
        .assertNext(value ->
            assertEquals("CREATED", value.getState()))
        .verifyComplete();
}
~~~

This test verifies the `Publisher` from the callback; an integration test with `ReactiveCassandraTemplate`/repository is still required to prove the **real write path** invokes the reactive callback and persists data.

Additional checks to test:

- Callback A at order 50, auditing at order 100, callback B at order 200; verify the final value **before conversion**.
- One callback throws an exception: does execution halt **without sending a statement**?
- Reactive callback returns `Mono.error(...)`: does the caller receive the error properly?
- A publisher is subscribed twice: does the callback run again? Are there non-idempotent side effects?
- Does a callback registered only for `OrderRow` avoid running on unrelated entity types?
- Does raw `CqlSession.execute(...)` bypass entity callbacks as expected?

## 21. Common Anti-Patterns

| Mistake | Consequence | Replace With |
| --- | --- | --- |
| Mutating an entity field in `BeforeSaveCallback` expecting persistence | Statement is already built; CQL does not reflect the edit | `BeforeConvertCallback` or edit before save |
| Ignoring the return value of `Statement.setConsistencyLevel(...)` | Driver 4.x uses immutable statements; change is lost | Chain or reassign the returned statement |
| Using async listeners to alter data before persistence | No reliable synchronous checkpoint | Appropriate entity callback |
| Setting audit actor to a fixed demo string in production | Cannot trace real users | `AuditorAware`/`ReactiveAuditorAware` from trusted source |
| Treating `@CreatedDate` as a complete audit history | Holds only snapshot metadata | Dedicated event log / audit history |
| Treating `@LastModifiedDate` as Cassandra's write timestamp | Confuses business time with cell reconciliation metadata | Distinguish `updated_at` and `WRITETIME` |
| Using callbacks to check state then perform unconditional `save` | Read-then-write race condition | LWT `IF version/state = ?` |
| Sending emails from callbacks after save | No cross-system transactions; callbacks may re-run | Durable outbox/workflow |
| Expecting every `@Query`/raw CQL to fire lifecycle callbacks | CQL paths can bypass mapping | Normalize/validate in service or gateway |
| Letting callbacks change partition keys post-statement creation | Statement may target old or wrong key | Assign stable PK before mapping |
| Sharing a mutable entity across multiple subscriptions | Race conditions between callbacks/threads | Separate instances or immutable copies |
| Confusing Java `null` with UNSET | Unintended tombstones or overwrites | Tri-state PATCH + selective update |
| Setting TTL/CL by mutating objects in callbacks | Options are not entity fields | `InsertOptions`, `UpdateOptions`, bound statements |
| Asserting only the object returned from `save` | May not match persisted DB data | Independent query from Cassandra |
| Assuming timeout means callbacks didn't run or write didn't happen | Uncertain outcome | Idempotency, reconciliation, policy-driven retries |

## 22. Monitoring, Security, and Performance

Callbacks typically execute on **every entity write of the registered domain type**. A callback taking tens of milliseconds or issuing an extra SELECT can directly impact latency and cluster load at high throughput.

Guidelines:

1. **Favor pure transformations/validations:** normalize strings, verify invariants, return new entities when needed.
2. **Avoid I/O inside callbacks:** never query Cassandra to "confirm state" and then write as if that were CAS.
3. **Avoid non-idempotent side effects:** emails, messages, and payment charges do not belong in before-callbacks.
4. **Never log PII:** `Statement`s, entities, and bound values can contain sensitive data. Emit metrics by table, operation, latency, and error type; avoid logging raw payloads.
5. **Manage ordering:** use explicit `@Order`/`Ordered`; never place order-dependent logic on callbacks with equal precedence.
6. **Control callback scope:** register typed classes rather than untyped lambdas when an application has many entities.
7. **Measure latency percentiles:** p95/p99 of save paths, callback error counts, Cassandra timeouts, LWT conflicts, and queries per request.
8. **Never close `CqlSession` per request:** session beans are long-lived and managed by Spring.
9. **Stick to query-first modeling:** callbacks cannot fix a table with the wrong partition key, oversized partitions, or unsupported filter queries.

### 22.1. Observability Checklist

| Signal | Question to Verify |
| --- | --- |
| Callback invocation count | Does it run the expected number of times for the right entity? |
| Failed validation | Does it block the mutation before CQL is sent? |
| Statement type/table | Did the converter pick the right table and operation? |
| Auditing values | Are `created_at`/`updated_at`/actors actually persisted? |
| TTL and write consistency | Are options applied to the executed statement? |
| Reactive cancellation/retry | Are callbacks repeating with unexpected side effects? |
| WriteTimeout/Unavailable | Is there an unknown-outcome handling and idempotency workflow? |
| CQL count/partition access | Do callbacks introduce extra queries or scans? |

## 23. Comprehensive Hands-On Lab

**Prompt:** Build a Spring Boot API to create and update orders. Requirements: `state` must be normalized, auditing fields auto-populated, certain inserts given custom TTL/CL, and transitions from `CREATED` to `PAID` guarded conditionally in Cassandra.

Steps:

1. Create a test keyspace with appropriate replication; create `orders_by_id` per the lesson's schema.
2. Create `OrderRow` with `@Table`, `@PrimaryKey`, `@Column`, `@CreatedDate`, and `@LastModifiedDate`.
3. Enable `@EnableCassandraAuditing` and a test/demo-only `AuditorAware<String>`.
4. Register `NormalizeOrderBeforeConvert` to normalize `" created "` into `"CREATED"`.
5. Insert an entity via `CassandraTemplate.insert(...)`; query directly from Cassandra and assert the normalized value.
6. Register a `BeforeSaveCallback<OrderRow>` that only inspects `tableName`/statement type; verify it runs **after the converter**.
7. In an isolated test context, try mutating `state` in `BeforeSave`; compare the Java entity with the value read back from Cassandra.
8. Insert another entity with `InsertOptions` specifying TTL and `LOCAL_QUORUM`; query `TTL(state)` to verify the mutation.
9. Implement `OrderStateGateway` using prepared CQL `IF state = 'CREATED'` and `wasApplied()`.
10. Send two competing requests transitioning `CREATED` to two different states; verify true/false results without relying on callbacks as locks.
11. Add a reactive `ReactiveBeforeConvertCallback` and `StepVerifier` test checking that the callback emits the updated entity.
12. Try raw `CqlSession.execute(...)` and record that it **does not invoke entity callbacks** like template paths do.
13. Simulate a timeout and distinguish an uncertain state from LWT `[applied] = false`.
14. Measure callback latency and actual CQL request count; confirm no hidden database queries occur inside the normalizer.
15. Write a report identifying **where the entity is modified**, **where the statement is inspected**, **where statement options are configured**, and **where server-side invariants are enforced**.

**Completion criteria:** you accurately explain why modifying data in `BeforeConvert` enters the statement while modifying entities in `BeforeSave` does not automatically update the statement; use proper write options/gateway APIs for execution policies; and distinguish auditing metadata from business atomicity.

## 24. Self-Check Questions

1. At what point in the pipeline do `BeforeConvertCallback` and `BeforeSaveCallback` differ?
2. If a callback needs to normalize `state` to persist into Cassandra, which hook should you choose?
3. Why does mutating a Java object in `BeforeSave` not necessarily change the database value?
4. What is the `Statement<?>` parameter in `BeforeSaveCallback` used for?
5. Why can't a callback simply return a different `Statement` from `onBeforeSave`?
6. Does Java driver 4.x treat `BoundStatement.setConsistencyLevel(...)` as mutable or immutable?
7. If you call `setConsistencyLevel(...)` and ignore its return value, what is the risk?
8. When different use cases require different TTLs and CLs, which Spring Data Cassandra APIs should you use?
9. What do `InsertOptions` and `UpdateOptions` adjust during a write?
10. When you want `IF version = ?`, why is merely editing the entity before save insufficient?
11. What are the roles of `@CreatedDate` and `@LastModifiedDate`?
12. At which stage relative to conversion is the auditing callback invoked?
13. Where do `@CreatedBy` and `@LastModifiedBy` obtain the actor when auditing is properly configured?
14. Why must you verify newness detection when using auditing?
15. Does `@LastModifiedDate` automatically control Cassandra's write timestamp?
16. When an immutable entity has no setters, what can a callback return?
17. How does lifecycle `ApplicationEvent` differ from `EntityCallback` in ordering and ability to return an entity?
18. Why should an async event multicaster not be used to modify data that determines a mutation?
19. Does a raw CQL path via `CqlSession` invoke Spring Data entity callbacks?
20. Can a reactive callback rely on `ThreadLocal` as a universally accurate way to fetch the actor?
21. Why must you not send emails from `BeforeSaveCallback` treating it as post-commit?
22. How does a callback unit test differ from an integration test reading data back?
23. When LWT returns false or a timeout occurs after a callback, does audit data mean "committed successfully"?
24. Why does a state-normalizing callback not solve a check-then-act race between two writers?
25. Why must UNSET/NULL/PATCH have an explicit contract instead of treating every Java null as KEEP?
26. Which metrics help detect callbacks adding extra load or inflating p99 write latency?

## 25. Reference Links and Conclusion

API details follow official Spring Data Cassandra and Java driver documentation, so always check **your project's actual dependency versions** before copying examples:

- [Spring Data Cassandra — Lifecycle Events and Entity Callbacks](https://docs.spring.io/spring-data/cassandra/reference/cassandra/events.html)
- [Spring Data Cassandra — Auditing Configuration](https://docs.spring.io/spring-data/cassandra/reference/cassandra/auditing.html)
- [Spring Data Cassandra — BeforeConvertCallback API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/mapping/event/BeforeConvertCallback.html)
- [Spring Data Cassandra — BeforeSaveCallback API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/mapping/event/BeforeSaveCallback.html)
- [Java Driver 4 — Statement Immutability](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/)

**Key takeaway:** In **Spring Data Cassandra**, **`BeforeConvertCallback`** is the place to modify entities **before the converter generates the CQL statement**; changes are reflected in the write command. **`BeforeSaveCallback`** runs **after conversion**, making it suitable for inspecting the statement/entity while **not automatically injecting late entity changes into the already-built statement**. To alter TTL, consistency, or conditional CQL, use **`InsertOptions`/`UpdateOptions` or statements/gateways built prior to execution**, remembering that driver 4.x uses immutable statements. Auditing adds metadata at the proper checkpoint, yet never replaces **LWT/CAS**, idempotency, partition key design, paging, or distributed recovery workflows.
