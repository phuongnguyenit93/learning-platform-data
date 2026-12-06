# Interceptor, Event Listener, and When Hibernate-Specific Mechanisms Are Needed

When a Java application uses JPA/Hibernate, operations such as `persist()`, `find()`, field mutations, `flush()`, `remove()`, and `commit()` are not merely SQL calls. Hibernate also manages entity lifecycles, dirty checking, cascading, the persistence context, SQL action ordering, and many internal event types. Sometimes an application needs to **observe or intervene** at specific points in that flow.

Examples:

- Assigning audit metadata such as creation time, modification time, or actor.
- Tracking which entities are INSERTed/UPDATEd/DELETEd.
- Checking a technical condition when Hibernate prepares to write an entity.
- Collecting metrics on ORM operations.
- Integrating an extension mechanism into Hibernate at the `SessionFactory` level.
- Receiving events when collections change, whereas JPA callbacks only provide entity-level lifecycle hooks.
- Coordinating a module like Hibernate Envers or a custom extension with Hibernate's event groups.

Several mechanisms sound similar but differ significantly:

1. **Jakarta Persistence lifecycle callbacks**: `@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, `@PreRemove`, `@PostRemove`, `@PostLoad`, and `@EntityListeners`. This is the portable option, suitable when working only with a single entity.
2. **Hibernate `Interceptor`**: a Hibernate-specific API for observing and, in permitted callbacks, modifying entity state arrays before writing or after reading.
3. **Hibernate event listener SPI**: registering callbacks for each `EventType`, such as `PRE_INSERT`, `POST_UPDATE`, `PRE_COLLECTION_UPDATE`, `PERSIST`, `FLUSH`. This mechanism can intervene deeply in the internal processing chain.
4. **Other specialized extensions**: `StatementInspector`, `AttributeConverter`, Envers, Hibernate filters, custom types, transaction synchronization, database constraints, and transactional outbox.

**Selection principle:** use the mechanism with the least Hibernate dependency that still expresses the requirement. Do not write a low-level event listener just to assign `createdAt`, and certainly do not use `@PostPersist` to send a non-rollbackable notification to another system while assuming the transaction committed.

This lesson presents the contract and execution timing of each mechanism, how to register them, how to safely mutate state, transaction/reentrancy limitations, when to use Hibernate SPI, and alternatives when business guarantees are required.

---

## 1. An Entity Model to Compare Hooks

Suppose an order management system:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal total;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(String number, BigDecimal total) {
        this.orderNumber = number;
        this.total = total;
        this.status = OrderStatus.DRAFT;
    }

    public void markPaid() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only DRAFT can become PAID");
        }
        status = OrderStatus.PAID;
    }

    public Long getId() { return id; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
}

enum OrderStatus {
    DRAFT, PAID, CANCELLED
}
```

Each example below **does not simultaneously require using all mechanisms**. We illustrate JPA callbacks, `Interceptor`, and event listeners in turn to choose the appropriate approach.

A workflow:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

PurchaseOrder order =
    new PurchaseOrder("PO-001", new BigDecimal("250.00"));

em.persist(order);
order.markPaid();

em.flush();
tx.commit();
```

Things to remember:

- `persist()` transitions a new entity to managed state; INSERT may be scheduled to run at flush or executed early depending on the ID generator.
- An entity is only UPDATEd if Hibernate determines state changed and needs writing.
- `flush()` synchronizes pending actions to the database within the transaction.
- `commit()` confirms the transaction; **flush before commit does not mean already committed**.
- Callbacks may be invoked during the `persist`, dirty checking/flush, or SQL execution stage, depending on the hook type.

## 2. Diagram of Extension Point Layers

```text
Application service / domain model
           |
           v
JPA EntityManager / Hibernate Session
           |
           +---- JPA lifecycle callbacks
           |       @PrePersist / @PreUpdate / @PostLoad ...
           |
           +---- Hibernate Interceptor
           |       onPersist / onFlushDirty / onLoad ...
           |
           +---- Hibernate event system
           |       PERSIST / PRE_INSERT / POST_INSERT
           |       PRE_UPDATE / POST_UPDATE / collections ...
           |
           +---- ActionQueue / SQL generation
           |       INSERT / UPDATE / DELETE
           |
           +---- StatementInspector
           |       Inspect SQL text before preparation
           |
           v
        JDBC / Database
           |
           v
      Transaction commit / rollback
```

This diagram categorizes responsibilities and **does not promise an absolute invocation order across all JPA callbacks and Hibernate event hooks**. Detailed ordering depends on event type, entity lifecycle, cascade, flush mode, generator, Hibernate version, and other installed listeners.

In particular, **"Post" in `PostInsertEventListener` does not mean "post commit."** It usually means after the corresponding SQL INSERT operation. The transaction may still be open and roll back.

## 3. Choosing a Mechanism with a Quick Table

| Need | Typically Suitable Choice | Reason |
| --- | --- | --- |
| Assign `createdAt`, `updatedAt` for an entity | `@PrePersist`, `@PreUpdate`; or Hibernate timestamp generation | Fewer SPI dependencies |
| Normalize a field's value | Domain method, `AttributeConverter`, JPA callback depending on semantics | Avoids low-level state array handling |
| Enforce business rules when a command is called | Service/domain + Bean Validation + DB constraints | Has full business context |
| Observe state arrays before ORM INSERT/UPDATE | `Interceptor` | Provides `state`, `propertyNames`, `types` |
| Track a very specific Hibernate event | Event listener SPI | Has corresponding `EventType`/`Event` |
| Track collection membership changes | Collection event listener | JPA callbacks do not directly provide collection SPI |
| Record entity revision history | Hibernate Envers | Purpose-built audit solution |
| Inspect SQL text | `StatementInspector` | Correct extension point at the SQL layer |
| Change how a Java type is bound/mapped | `AttributeConverter`, BasicType/UserType | Type conversion differs from lifecycle events |
| Guarantee unique email | Database UNIQUE constraint | Protects all writers and concurrency |
| Send messages safely after DB commit | Transactional outbox + publisher | No lost events on process crash |
| Filter tenant/access permissions | Hibernate multi-tenancy/filter or query/security layer | Listeners do not replace authorization |
| Deeply alter the ORM processing chain | Hibernate event SPI/custom listener | Only when genuinely needed and covered by tests |

## 4. Jakarta Persistence Lifecycle Callbacks: The First Choice

Jakarta Persistence defines:

```java
@PrePersist
@PostPersist
@PreUpdate
@PostUpdate
@PreRemove
@PostRemove
@PostLoad
```

Example assigning timestamps on the entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @PrePersist
    public void onCreate() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    public void onUpdate() {
        updatedAt = Instant.now();
    }
}
```

This is a **condensed variant of the example entity**, not a snippet adding duplicate fields to the class presented in Section 1.

Advantages:

- Part of Jakarta Persistence, less lock-in than Hibernate SPI.
- Logic sits next to the entity/lifecycle being handled.
- No need to register an `Integrator` or understand `EventListenerRegistry` internals.
- Easy to test with a real transaction and flush.

Disadvantages:

- No `currentState`/`previousState` arrays from Hibernate.
- Does not cover JDBC operations outside ORM.
- No "after successful transaction commit" hook using `@PostPersist` alone.
- Unsuitable for resource-heavy actions, nested queries, or synchronous message publishing.

### 4.1. `@PreUpdate` Does Not Run When the Entity Is Unchanged

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
em.flush();
```

If the entity is not dirty, Hibernate normally does not issue an UPDATE, so `@PreUpdate` is not invoked merely because the application called `flush()`.

Do not use `@PreUpdate` as a mandatory "heartbeat" every time a request touches an entity.

### 4.2. `@PostPersist` Does Not Mean Commit

```text
persist/order INSERT
       |
       v
@PostPersist may run
       |
       v
Other SQL in the transaction
       |
       v
Transaction may ROLLBACK
```

If a callback sends an email or broker message immediately:

```java
@PostPersist
void onPersisted() {
    emailClient.send(...);
}
```

the email may have been sent even though the DB rolled back. A callback is not a transactional message delivery system.

### 4.3. `@PostLoad` Only Runs When the Entity Is Loaded/Hydrated

If `em.find()` returns an entity **already managed in L1**, Hibernate is not required to perform loading/hydration again, so do not use `@PostLoad` as a logging hook for **every `find` call**.

## 5. Separating Callbacks with `@EntityListeners`

When audit timestamps are used across multiple entities, a JPA listener can be created:

```java
public interface TimeStamped {
    void markCreated(Instant when);
    void markUpdated(Instant when);
}
```

```java
public class TimestampEntityListener {

    @PrePersist
    public void beforeInsert(Object entity) {
        if (entity instanceof TimeStamped stamped) {
            Instant now = Instant.now();
            stamped.markCreated(now);
            stamped.markUpdated(now);
        }
    }

    @PreUpdate
    public void beforeUpdate(Object entity) {
        if (entity instanceof TimeStamped stamped) {
            stamped.markUpdated(Instant.now());
        }
    }
}
```

```java
@EntityListeners(TimestampEntityListener.class)
@Entity
public class Invoice implements TimeStamped {
    // Fields, mappings, and implementations...
}
```

`TimeStamped` is an application interface; implementer methods must actually update the mapped persistent fields.

`@MappedSuperclass` can be used to share mappings and callbacks if multiple entities share the same contract.

### 5.1. Limitations of Standard Callbacks

Callbacks are not a good place to:

- Call `EntityManager` and execute complex queries.
- Access and lazily initialize collections/proxies unnecessarily.
- Modify multiple other entities.
- Create nested transactions.
- Send network requests requiring reliability.
- Execute business logic needing full request/authorization context.

Specific portable restrictions and rules follow the Jakarta Persistence spec; if a provider happens to permit complex operations inside a callback, do not treat that behavior as a portable contract.

## 6. What Is Hibernate `Interceptor`?

`org.hibernate.Interceptor` is a Hibernate-specific extension point. It allows an application to receive callbacks about entity and collection lifecycles, inspect, or in certain callbacks modify the **persistent state arrays** Hibernate is processing.

A general interface:

```java
import org.hibernate.Interceptor;

public class MyInterceptor implements Interceptor {
    // Override only the callbacks you need.
}
```

In modern Hibernate 6/7, many `Interceptor` methods have default implementations, so you can implement the interface directly and override few methods.

Some older documentation uses:

```java
extends EmptyInterceptor
```

or:

```java
onSave(...)
onDelete(...)
```

In Hibernate 6.6+, callbacks like `onSave`/`onDelete` have been marked deprecated; the newer API direction for stateful sessions is `onPersist`/`onRemove`. **Do not copy signatures from Hibernate 5 without checking the current version's Javadoc.**

### 6.1. What Can an Interceptor Be Used For?

- Observing an entity before it is persisted.
- Observing when Hibernate detects an entity is dirty at flush.
- Receiving state before it is injected into an entity on load.
- Receiving collection create/update/remove callbacks.
- Defining certain heuristics about transient/detached state.
- Tracking transaction begin/before completion/after completion at the Hibernate transaction facade level.

It is not a business event bus framework, does not automatically guarantee event delivery, and does not directly guard SQL statements executed by other applications.

## 7. `onPersist`: Inspecting State Before an Entity Is Persisted

Example without modifying state, only counting how many times Hibernate processes `PurchaseOrder` in the callback:

```java
import org.hibernate.Interceptor;
import org.hibernate.type.Type;

import java.util.concurrent.atomic.LongAdder;

public final class OrderCountingInterceptor
        implements Interceptor {

    private final LongAdder persistAttempts = new LongAdder();

    @Override
    public boolean onPersist(
            Object entity,
            Object id,
            Object[] state,
            String[] propertyNames,
            Type[] types
    ) {
        if (entity instanceof PurchaseOrder) {
            persistAttempts.increment();
        }

        return false; // State array not modified.
    }

    public long getPersistAttempts() {
        return persistAttempts.sum();
    }
}
```

Important points:

- `state[i]`, `propertyNames[i]`, `types[i]` refer to **the same persistent property**.
- The callback may occur before the actual SQL INSERT completes.
- `id` may not yet reflect the final generated identifier in all mappings/strategies.
- The counter measures **callback invocations**, not the number of committed rows.
- If a transaction rolls back, the counter does not decrement automatically.
- If the interceptor is shared across sessions, all mutable state must be thread-safe.

### 7.1. Why `return false`?

In callbacks like `onPersist`, the return value tells Hibernate **whether the interceptor modified the state array**:

- `false`: no state changes made by the interceptor.
- `true`: changes exist in the array that Hibernate needs to apply.

It is **not** an "allow/disallow INSERT" result. Do not confuse an Interceptor's boolean with the veto boolean in certain `Pre*EventListener`s.

## 8. `onFlushDirty`: Observing Changed Entities at Flush

Callback:

```java
@Override
public boolean onFlushDirty(
        Object entity,
        Object id,
        Object[] currentState,
        Object[] previousState,
        String[] propertyNames,
        Type[] types
) {
    // Inspect currentState/previousState.
    return false;
}
```

It is invoked when Hibernate detects a dirty object during flush according to the interceptor lifecycle.

An implementation observing the `status` property:

```java
import org.hibernate.Interceptor;
import org.hibernate.type.Type;

public final class StatusChangeInterceptor
        implements Interceptor {

    @Override
    public boolean onFlushDirty(
            Object entity,
            Object id,
            Object[] currentState,
            Object[] previousState,
            String[] propertyNames,
            Type[] types
    ) {
        if (!(entity instanceof PurchaseOrder)) {
            return false;
        }

        int index = indexOf(propertyNames, "status");
        if (index < 0) {
            return false;
        }

        Object before = previousState == null
            ? null
            : previousState[index];
        Object after = currentState[index];

        if (!java.util.Objects.equals(before, after)) {
            // Minimal technical log/metric here;
            // do not send network requests and do not call Session.
        }

        return false;
    }

    private static int indexOf(String[] names, String wanted) {
        for (int i = 0; i < names.length; i++) {
            if (wanted.equals(names[i])) return i;
        }
        return -1;
    }
}
```

Note:

- `previousState` can be null in some situations.
- Do not use hardcoded indices like `currentState[2]` without a clear mapping contract.
- Do not modify `previousState`; the Javadoc strongly advises against altering the previous snapshot.
- `onFlushDirty` does not guarantee a successful transaction commit.
- If you need to audit *only committed records*, a metric in a callback is not enough.

## 9. When You Need to Modify `state[]` in an Interceptor

Hibernate `onPersist` and `onFlushDirty` allow modifying values in state arrays and returning `true`, provided types and mappings are compatible.

Example for an `updatedAt` field:

```java
public final class UpdatedAtInterceptor
        implements org.hibernate.Interceptor {

    @Override
    public boolean onFlushDirty(
            Object entity,
            Object id,
            Object[] currentState,
            Object[] previousState,
            String[] propertyNames,
            org.hibernate.type.Type[] types
    ) {
        if (!(entity instanceof PurchaseOrder)) {
            return false;
        }

        for (int i = 0; i < propertyNames.length; i++) {
            if ("updatedAt".equals(propertyNames[i])) {
                currentState[i] = java.time.Instant.now();
                return true; // Modified currentState.
            }
        }
        return false;
    }
}
```

Under Hibernate's contract, the modified `currentState` is used during flush and propagated to the corresponding entity.

### 9.1. Should You Use an Interceptor Just to Set Timestamps?

Normally **no**. Choose one of the simpler approaches:

```java
@PrePersist
@PreUpdate
```

or Hibernate's timestamp generation feature:

```java
@CreationTimestamp
private Instant createdAt;

@UpdateTimestamp
private Instant updatedAt;
```

Hibernate's annotations are `org.hibernate.annotations.CreationTimestamp` and `UpdateTimestamp`; semantics (VM/DB source, timezone, timing) must be checked against your Hibernate version.

Use an Interceptor when there is a clear reason for cross-cutting behavior or when state arrays unavailable to JPA callbacks are needed. Do not build a complex interceptor just to avoid a few lines of `@PreUpdate`.

### 9.2. Avoid Conflicting Multiple Mechanisms

If the same `updatedAt` field is modified by:

- JPA `@PreUpdate`.
- `@UpdateTimestamp`.
- Interceptor `onFlushDirty`.
- Database trigger.

the result depends on multiple timings and can become unstable. Pick **one owner** for timestamp generation or define a specific contract/precedence and test it.

## 10. `onLoad` and State Before Hydrating the Entity

Signature:

```java
@Override
public boolean onLoad(
        Object entity,
        Object id,
        Object[] state,
        String[] propertyNames,
        org.hibernate.type.Type[] types
) {
    return false;
}
```

Hibernate invokes it at the stage where state is loaded before values are injected into the entity; per the Javadoc, `entity` may be an instance **whose field state is not yet fully initialized**.

Therefore, do not write:

```java
if (entity instanceof Customer customer) {
    customer.getAddress().getCity(); // May not be initialized/lazy.
}
```

inside `onLoad`.

If you need to process a scalar field before hydration, work with `state` and property metadata per the interceptor contract. If you only need to compute a transient property after loading, JPA `@PostLoad` may be simpler.

### 10.1. `onLoad` Is Not Guaranteed on Every `find()` Call

An entity already managed in L1 can be returned directly. A query may also return only DTOs/scalars. Thus `onLoad` is not a hook for every application read operation.

## 11. `onRemove`, Collection Hooks, and Other Callbacks

Notable methods:

```java
onRemove(entity, id, state, propertyNames, types)
onCollectionRecreate(collection, key)
onCollectionUpdate(collection, key)
onCollectionRemove(collection, key)

preFlush(iterator)
postFlush(iterator)

beforeTransactionCompletion(tx)
afterTransactionCompletion(tx)
```

Limitations:

- `onRemove` exists at the ORM lifecycle level and does not reflect raw SQL DELETEs/DB cascades.
- Collection callbacks refer to collection changes handled by Hibernate, and do not guarantee every physical relationship change triggers the same event.
- `preFlush` and `postFlush` are tied to flush; there can be multiple flushes in one transaction.
- Transaction callbacks may run for commit **or rollback**; check the status if needed.
- Do not call a `Session` from an Interceptor callback and do not perform lazy initialization per warnings in the Hibernate Javadoc.

### 11.1. `findDirty` Is Not a Place for Arbitrary Optimization

Interceptor has:

```java
int[] findDirty(
    Object entity,
    Object id,
    Object[] currentState,
    Object[] previousState,
    String[] propertyNames,
    Type[] types
)
```

Meaning of the return value:

- `null`: use Hibernate's default dirty checking.
- Empty array: asserts the entity is **not dirty** according to the callback.
- Array of property indices: asserts those corresponding properties are dirty.

An incorrect custom `findDirty` can cause Hibernate to **skip genuinely needed UPDATEs** or issue redundant UPDATEs. Most applications should leave the default; bytecode enhancement/dynamic update and ORM dirty checking already have dedicated mechanisms.

## 12. Scope of an Interceptor: One Session or One SessionFactory?

There are two important models.

**SessionFactory-scoped interceptor**:

```text
SessionFactory
  └─ Interceptor instance S (shared)
       ├─ Session A
       ├─ Session B
       └─ Session C
```

**Session-scoped interceptor**:

```text
SessionFactory
  ├─ Session A -> Interceptor A
  ├─ Session B -> Interceptor B
  └─ Session C -> Interceptor C
```

A shared interceptor can receive callbacks concurrently from multiple request threads/sessions. Do not store variables like `currentUserId` in instance fields unless designed to be thread-safe and properly scoped.

### 12.1. Configuring Interceptor via Properties

In modern Hibernate 6/7, these settings exist:

```properties
hibernate.session_factory.interceptor=com.example.persistence.OrderCountingInterceptor
```

and:

```properties
hibernate.session_factory.session_scoped_interceptor=com.example.persistence.OrderCountingInterceptor
```

- The shared setting can accept an instance/class/class name depending on bootstrap.
- Session-scoped accepts a class/class name or supplier to create a separate interceptor per Session.
- Avoid configuring both without determining precedence and expected behavior.
- Appropriate constructor/DI integration is needed so Hibernate can instantiate it.

In a Spring Boot application, the property can be passed via:

```properties
spring.jpa.properties.hibernate.session_factory.interceptor=\
com.example.persistence.OrderCountingInterceptor
```

This illustrates the property syntax in a `.properties` file; in practice, place it on **one line**, or use valid line continuation for the properties format.

### 12.2. Configuring via Hibernate `SessionFactoryBuilder`

When bootstrapping Hibernate directly:

```java
SessionFactory sessionFactory = metadata
    .getSessionFactoryBuilder()
    .applyInterceptor(new OrderCountingInterceptor())
    .build();
```

A per-session interceptor can be configured when opening a session via `SessionBuilder.interceptor(...)` if the use case requires session-level customization.

Do not mix multiple overlapping configuration methods unless you know which interceptor is actually active.

## 13. Why Does a Shared Interceptor Need to Be Thread-Safe?

Incorrect example:

```java
public class UnsafeInterceptor implements Interceptor {

    private Long currentOrderId;

    @Override
    public boolean onPersist(
            Object entity, Object id,
            Object[] state, String[] propertyNames, Type[] types
    ) {
        currentOrderId = (Long) id;
        return false;
    }
}
```

If one instance is used across multiple sessions:

```text
Thread A: currentOrderId = 100
Thread B: currentOrderId = 200
Thread A: reads currentOrderId -> 200 (wrong request)
```

Do not hold transaction/request context in mutable fields of a shared interceptor.

Options:

- Stateless logic.
- `Atomic`/`LongAdder` for aggregate technical counters.
- A per-Session interceptor instance when separate state is genuinely needed.
- Pass correlation/actor context through a mechanism with a clear lifecycle.
- Keep business context in the application service and use explicit arguments in domain methods.

`ThreadLocal` is not automatically safe in thread pools and asynchronous flows; if used, it must be cleaned up, and it still does not make transaction events more reliable.

## 14. What Is the Hibernate Event Listener SPI?

Besides `Interceptor`, Hibernate has an event system with its own event types:

```java
import org.hibernate.event.spi.EventType;
```

Important groups:

| Event Group | When Typically Involved |
| --- | --- |
| `PERSIST` | ORM handles persist/cascade request |
| `MERGE` | Handles merging detached state |
| `DELETE` | Handles remove/delete request |
| `PRE_INSERT` | Right before entity INSERT operation |
| `POST_INSERT` | After entity INSERT |
| `PRE_UPDATE` | Before entity SQL UPDATE |
| `POST_UPDATE` | After entity SQL UPDATE |
| `PRE_DELETE` | Before SQL DELETE |
| `POST_DELETE` | After SQL DELETE |
| `PRE_LOAD`, `POST_LOAD` | Entity loading phase |
| `FLUSH`, `AUTO_FLUSH`, `FLUSH_ENTITY` | Flush/dirty checking processing |
| `PRE_COLLECTION_RECREATE/UPDATE/REMOVE` | Collection operations before execution |
| `POST_COLLECTION_RECREATE/UPDATE/REMOVE` | Collection operations after execution |
| `POST_COMMIT_INSERT/UPDATE/DELETE` | Event groups related to transaction-completion hooks |

**Do not assume similarly named types share the same callback signature.** `PersistEventListener` is not the same as `PreInsertEventListener`; `PostInsertEventListener` is not `PostCommitInsertEventListener`.

## 15. When to Choose `PRE_INSERT` Over `PERSIST`?

Distinguish:

```text
em.persist(entity)
      |
      v
PERSIST event handling
      |
      v
Entity becomes managed / ActionQueue
      |
      v
Flush or early INSERT if generator requires
      |
      v
PRE_INSERT
      |
      v
JDBC INSERT
      |
      v
POST_INSERT
      |
      v
Transaction may continue then COMMIT/ROLLBACK
```

This is a conceptual flow; cascading and implementations may add more steps.

If you need to know **the application requested a persist**, `PERSIST` sits closer to the lifecycle operation.

If you need to observe **a SQL INSERT about to execute**, `PRE_INSERT` is the suitable hook.

If you need to observe **a SQL INSERT that has executed**, `POST_INSERT` is more suitable — though it still does not prove the transaction committed.

## 16. A Simple and Safe `PreInsertEventListener`

Example only collecting the number of INSERTs about to execute:

```java
package com.example.persistence;

import com.example.domain.PurchaseOrder;
import org.hibernate.event.spi.PreInsertEvent;
import org.hibernate.event.spi.PreInsertEventListener;

import java.util.concurrent.atomic.LongAdder;

public final class OrderPreInsertListener
        implements PreInsertEventListener {

    private final LongAdder observed = new LongAdder();

    @Override
    public boolean onPreInsert(PreInsertEvent event) {
        if (event.getEntity() instanceof PurchaseOrder) {
            observed.increment();
        }

        return false;
    }

    public long observedCount() {
        return observed.sum();
    }
}
```

Important point: `PreInsertEventListener.onPreInsert()` returns **`true` to veto the INSERT operation**, and `false` to allow continuation under the corresponding Hibernate contract.

This is the opposite of the boolean semantics of `Interceptor.onPersist()`, where `true` means **the state array was modified**.

### 16.1. Do Not Veto INSERT Just to "Skip Invalid Data"

Example:

```java
@Override
public boolean onPreInsert(PreInsertEvent event) {
    return isInvalid(event); // TRUE -> veto
}
```

can leave the entity lifecycle and object graph in a state different from what the application expects, because the application called `persist` yet the SQL was silently blocked at a very low layer.

For business validation, prefer:

- Domain method validation.
- Bean Validation.
- Database `NOT NULL`, `CHECK`, `UNIQUE`, FK.
- Application service rejection before `persist()`.

If event vetoing is a genuine requirement of a Hibernate extension, thoroughly test persistence context, flush order, cascades, generated IDs, and transaction behavior.

### 16.2. Listeners Also Do Not Count Committed Rows

A `PRE_INSERT` hook running and incrementing a counter does not mean the INSERT will commit. The DB may throw a constraint error; the transaction may roll back. The counter should be named `observedAttempts`, not `successfullyCommittedOrders`.

## 17. `PostInsertEventListener`: After SQL, Not Necessarily After Commit

A sample:

```java
package com.example.persistence;

import com.example.domain.PurchaseOrder;
import org.hibernate.event.spi.PostInsertEvent;
import org.hibernate.event.spi.PostInsertEventListener;

public final class OrderPostInsertListener
        implements PostInsertEventListener {

    @Override
    public void onPostInsert(PostInsertEvent event) {
        if (event.getEntity() instanceof PurchaseOrder order) {
            // Can record low-cost technical telemetry.
            // Do not publish business messages outside the DB here.
        }
    }
}
```

`requiresPostCommitHandling(EntityPersister)` has a default implementation on modern Hibernate versions; if an older version requires an override, consult the Javadoc of the deployed version.

`onPostInsert` is not an after-commit callback. The SQL has executed inside the transaction, but an error on a subsequent action can still roll back the transaction.

### 17.1. "INSERT Executed" Can Still Roll Back

```text
SQL INSERT order -> succeeds
POST_INSERT listener -> runs
SQL INSERT outbox? -> UNIQUE error
TRANSACTION ROLLBACK -> order is not committed
```

If the listener sent a message to Kafka/HTTP before rollback, external systems may believe an order exists that does not.

## 18. The `POST_COMMIT` Event Groups

Hibernate provides these groups:

```java
EventType.POST_COMMIT_INSERT
EventType.POST_COMMIT_UPDATE
EventType.POST_COMMIT_DELETE
```

and corresponding listener interfaces, such as `PostCommitInsertEventListener`. Callbacks/registration require checking the exact `onPostInsert`, `onPostInsertCommitFailed`, `requiresPostCommitHandling(...)` contracts of your Hibernate version.

This mechanism suits certain extensions needing transaction outcomes, but consider:

- Is there an appropriate Hibernate session/transaction?
- Are callbacks emitted for failed commits?
- Could callback logic run before a process crash?
- Is there a separate broker/network transaction?
- Where was the event persisted/made durable?
- Are there retries/idempotency if publishing fails?

**An internal post-commit hook is not a durable message queue.** It cannot guarantee delivery by itself if the JVM crashes right after DB commit or the broker loses connectivity.

## 19. Registering Listeners with `EventListenerRegistry`

Hibernate manages event handlers by `EventType`.

```java
import org.hibernate.event.service.spi.EventListenerRegistry;
import org.hibernate.event.spi.EventType;
```

Key operations:

```java
registry.appendListeners(
    EventType.PRE_INSERT,
    new OrderPreInsertListener()
);

registry.prependListeners(
    EventType.POST_INSERT,
    new OrderPostInsertListener()
);

// Can replace all listeners of a group:
registry.setListeners(EventType.PRE_INSERT, listener);
```

Differences:

| API | Meaning | Risk |
| --- | --- | --- |
| `appendListeners(type, listener)` | Add to the end of the group | Less intrusive, still requires understanding ordering |
| `prependListeners(type, listener)` | Add to the front of the group | Listener runs before other handlers |
| `setListeners(type, listener)` | **Replace** listeners in the group | Can remove critical default behavior |
| Duplication strategy | Defines how to identify/prevent duplicate listeners | Must be configured consistently |

### 19.1. Do Not Call `setListeners()` Just to Add One Listener

An event group may already contain default Hibernate listeners, Envers listeners, validation listeners, or other extensions. Replacing the group can break cascading, persistence behavior, or working integrations.

**Default to `appendListeners()`** when merely observing an event, and determine ordering if business logic requires it. Only replace default listeners when genuinely building a Hibernate engine integration and understanding the entire contract.

## 20. Registering via `Integrator`

A common and Hibernate-documented approach is using `org.hibernate.integrator.spi.Integrator`.

Example for a Hibernate 7.1-style API:

```java
package com.example.persistence;

import org.hibernate.boot.Metadata;
import org.hibernate.boot.spi.BootstrapContext;
import org.hibernate.engine.spi.SessionFactoryImplementor;
import org.hibernate.event.spi.EventType;
import org.hibernate.integrator.spi.Integrator;

public final class OrderEventIntegrator implements Integrator {

    @Override
    public void integrate(
            Metadata metadata,
            BootstrapContext bootstrapContext,
            SessionFactoryImplementor sessionFactory
    ) {
        var registry =
            sessionFactory.getEventListenerRegistry();

        registry.appendListeners(
            EventType.PRE_INSERT,
            new OrderPreInsertListener()
        );

        registry.appendListeners(
            EventType.POST_INSERT,
            new OrderPostInsertListener()
        );
    }
}
```

`Integrator` is invoked during `SessionFactory` bootstrap. Hibernate documentation notes that the `SessionFactory` instance passed in **has not finished initialization** when `integrate()` runs, so do not use it to execute arbitrary queries/business transactions.

In Hibernate 6.x variants, accessing `EventListenerRegistry` may go through the `SessionFactory` service registry. Pick the **right version's Javadoc**; the example code follows Hibernate 7.1 and modern APIs, not an adapter supporting every major release.

### 20.1. Java ServiceLoader

Create file:

```text
src/main/resources/META-INF/services/org.hibernate.integrator.spi.Integrator
```

The content is the fully qualified class name:

```text
com.example.persistence.OrderEventIntegrator
```

If there are multiple integrators, put one class name per line.

Conditions:

- The file is packaged into the runtime classpath/JAR.
- The class actually implements `Integrator`.
- The constructor can be instantiated by `ServiceLoader`.
- No classloader/module permission errors.
- Service descriptors are not lost due to merging/shading when packaging a fat JAR.

**Merely creating the Java class without ServiceLoader registration is usually not enough** for Hibernate to auto-discover the extension.

## 21. Spring Boot and Dependency Injection for Listeners

An `Integrator` instantiated by Hibernate `ServiceLoader` is not automatically an autowired Spring bean.

Example to avoid:

```java
public class OrderPreInsertListener
        implements PreInsertEventListener {

    @Autowired
    private MessagePublisher publisher; // Not guaranteed to be injected.
}
```

If the listener is instantiated directly with `new` inside the `Integrator`, Spring will not automatically inject this field.

Integration approaches:

- Keep listeners stateless and free of Spring service dependencies.
- Use Spring/Hibernate bootstrap customization supported by Spring Boot in that version to pass dependencies.
- Create a Spring-managed contributor/Integrator integration following standard lifecycle, without using a static `ApplicationContext` holder.
- Keep event publishing logic in the service layer rather than in listeners.
- Test within a **real Spring Boot application context**, not only a `new Listener()` unit test.

If there are multiple `EntityManagerFactory` instances, register listeners on the right factory to avoid running a listener on the wrong database/module.

### 21.1. Do Not Register Listeners After the Factory Is Serving Traffic

Event listeners are normally configured at bootstrap. Do not modify the event listener registry while Sessions are running to serve a request, as ordering/consistency/thread safety may not be guaranteed.

## 22. Event Ordering and Interaction with Other Listeners

Suppose `PRE_INSERT` has three listeners:

```text
Default Hibernate handler
Audit listener
Validation listener
```

Ordering can affect:
- State modified earlier.
- Whether an exception/veto occurs.
- Logging/metrics.
- Multiple extensions attempting to intervene together.

`prependListeners` and `appendListeners` express relative position within a group. However, do not rely on ordering **across different event groups** as an immutable contract unless documented and verified for your version.

If ordering must be handled, consider:
1. Consolidating related logic in a single service/domain operation.
2. Using listener ordering supported by the registry.
3. Avoiding multiple listeners modifying the same property.
4. Testing against the exact Hibernate version and active extensions.
5. Never replacing default listeners just to reorder an observer.

## 23. Avoiding Recursive Queries and Session Reentrancy

A dangerous mistake is using the Session itself from an event listener to `persist`, `flush`, `find`, or query another graph.

Example:

```java
@Override
public boolean onPreInsert(PreInsertEvent event) {
    // Do not do:
    // event.getSession().persist(new AuditLog(...));
    return false;
}
```

The event is occurring **inside flush/`ActionQueue` processing**. Re-entering the Session can:

- Cause nested flush/recursion.
- Mutate `ActionQueue` while it is being iterated.
- Lead to `ConcurrentModificationException` or inconsistent state.
- Create infinite event loops (`AuditLog` insert triggers `AuditLog` listener again).
- Cause hard-to-diagnose SQL ordering/constraint bugs.

The Hibernate `Interceptor` Javadoc specifically warns **not to call Session from an interceptor callback** and not to lazily initialize collections/proxies inside it. For the event SPI, even though `event.getSession()` exists, it should not be treated as a license for arbitrary ORM operations.

### 23.1. What If You Need to Write an Audit Row?

Generally better approaches:

- **Hibernate Envers** for supported revision auditing.
- **Service layer** calling `em.persist(order)` and `em.persist(auditEntry)` in the same transaction.
- **Transactional outbox** for domain events.
- **Database trigger** if you want to cover SQL from all writers.
- A specialized Hibernate SPI integration only when you have deep understanding of event processing and version-specific tests.

Do not turn a generic `PreInsertEventListener` into a "repository" capable of executing arbitrary business logic inside a callback.

## 24. Recording Audit History: Choose Envers or a Custom Listener?

Requirement: save before/after versions of `PurchaseOrder` each time data changes.

Hibernate Envers is designed for entity revision history:

```java
import org.hibernate.envers.Audited;

@Entity
@Audited
public class PurchaseOrder {
    @Id
    private Long id;
    // ...
}
```

Envers typically creates/requires audit tables such as `purchase_orders_AUD` and a revision metadata table per naming/configuration; schema migrations must be managed accordingly in migration-owned projects.

Advantages:
- Dedicated audit/revision structure.
- Integrates with Hibernate entity changes.
- Supports querying revision history via the Envers API.
- Avoids maintaining multiple custom event listeners for INSERT/UPDATE/DELETE.

Limitations:
- Does not automatically audit SQL UPDATEs from other processes outside Hibernate.
- Bulk HQL/native SQL can bypass the normal entity lifecycle.
- Requires understanding relation auditing, performance, retention, and DB schema.
- Does not replace a system-wide compliance audit/security event pipeline if non-ORM data sources exist.

If auditing **all writers** is required, database triggers/CDC may be needed, not just Envers.

## 25. Domain Events and Transactional Outbox

Requirement: when an order becomes PAID, the system must emit `OrderPaid` to the fulfillment service **only when the DB commits successfully**, with retries if the broker is temporarily unavailable.

Do not:

```java
@PostUpdate
void afterUpdate() {
    broker.publish(new OrderPaid(...));
}
```

Or:

```java
@Override
public void onPostUpdate(PostUpdateEvent event) {
    broker.publish(...);
}
```

Because if the transaction rolls back, the message may already have been sent. If only an after-commit callback is used, a process crash right after commit can lose the message.

### 25.1. Transactional Outbox Pattern

Within a single transaction:

```java
@Transactional
public void payOrder(Long orderId) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    order.markPaid();

    OutboxMessage message = OutboxMessage.orderPaid(
        orderId,
        java.util.UUID.randomUUID().toString()
    );

    entityManager.persist(message);
}
```

`OutboxMessage` is a separate entity containing:

```text
id / event_id
aggregate_type
aggregate_id
event_type
payload
created_at
published_at / delivery_status
```

When commit succeeds, **the order update and outbox insert** commit together. A background publisher reads unsent outbox records, publishes to the broker, and updates status, with retries and idempotency.

```text
Application transaction
    |
    +-- UPDATE purchase_orders (status = PAID)
    |
    +-- INSERT outbox (OrderPaid)
    |
    v
DB COMMIT
    |
    v
Outbox relay (retryable)
    |
    v
Message broker / consumer (idempotent)
```

### 25.2. Outbox Does Not Mean Automatic Exactly-Once Delivery

If the relay publishes successfully but crashes before marking `published_at`, the event may be published again.

The design needs:
- Unique event ID/idempotency key.
- Consumer deduplication.
- Retry and dead-letter strategy.
- Lag/backlog monitoring.
- Not deleting outbox records before confirmed durable delivery.
- Transaction/locking strategy for multiple relay workers.

Still, outbox is stronger than a standalone JPA/Hibernate post callback regarding event durability.

## 26. `@TransactionalEventListener` in Spring

Spring can invoke a handler after commit:

```java
@Component
public class OrderPaidHandler {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onOrderPaid(OrderPaid event) {
        // Side effect after commit.
    }
}
```

This is a Spring application event, **not a Hibernate `EventType`**.

Suitable for:
- In-process notifications not requiring high durability guarantees.
- Updating caches/application metrics after commit.
- Internal triggers that can be retried via a separate mechanism.

However, if the JVM crashes after DB commit and before the callback, the message can be lost. If the system must reliably notify another service, use outbox/CDC.

Additionally, an `AFTER_COMMIT` handler runs during transaction completion; resources may still be bound. If a new DB write is needed in the handler, configure a new appropriate transaction propagation rather than relying on the already-committed transaction.

## 27. Bulk HQL/JPQL/Native SQL Usually Bypass Per-Entity Callbacks

Bulk HQL example:

```java
int count = em.createQuery("""
    update PurchaseOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """)
    .setParameter("newStatus", OrderStatus.CANCELLED)
    .setParameter("oldStatus", OrderStatus.DRAFT)
    .executeUpdate();
```

This is a bulk mutation, **not loading each entity, calling setters, and dirty-checking like a Java loop**. Thus, do not expect `@PreUpdate`, `Interceptor.onFlushDirty`, or `PreUpdateEventListener` to run **for each affected row**.

Native SQL:

```java
em.createNativeQuery("""
    update purchase_orders
    set status = ?
    where status = ?
    """)
    .setParameter(1, "CANCELLED")
    .setParameter(2, "DRAFT")
    .executeUpdate();
```

is even further removed from the entity-by-entity lifecycle.

Database constraints and triggers can still apply per DBMS rules. Persistence Context entities already loaded may become stale after bulk DML, and cache synchronization must be checked per Hibernate/query spaces.

### 27.1. Why Is This a Serious Audit Trap?

If a system "audits all UPDATEs" solely via `@PreUpdate` or a Hibernate `PreUpdateEventListener`, a bulk UPDATE can alter thousands of rows without creating corresponding audit records.

Identify all write paths:
- Managed entity updates.
- Bulk HQL/JPQL.
- Native SQL.
- JDBC batch/ETL.
- DB jobs/triggers.
- Other services sharing the DB.

If DB-wide auditing must be guaranteed, you need a database/log/CDC mechanism or must force all writes through a protected service boundary.

## 28. `StatelessSession` Is Not Like a Stateful Session

Hibernate has `StatelessSession` for stateless/bulk-oriented reads and writes. It lacks a stateful Persistence Context like a regular Session and does not use the same automatic dirty checking/cascade semantics.

In modern Hibernate, `Interceptor` has separate callbacks for stateless operations:

```java
onInsert(...)
onUpdate(...)
onUpsert(...)
onDelete(...)
```

and these methods differ from the stateful ones:

```java
onPersist(...)
onFlushDirty(...)
onRemove(...)
```

Do not assume an interceptor overriding only `onFlushDirty()` will receive every UPDATE executed by `StatelessSession`.

Before choosing an extension:
- Determine whether the code uses `Session` or `StatelessSession`.
- Read the exact Javadoc for your version.
- Test callback semantics on insert/update/upsert/delete.
- Do not assume JPA lifecycle callbacks and the Hibernate event system work identically with stateless operations.

## 29. Collection Events: When Are They Needed?

An `Order` has a collection:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Operations:

```java
order.addLine(line);
order.removeLine(line);
```

can lead to collection actions at flush. Hibernate has groups:

```java
EventType.PRE_COLLECTION_RECREATE
EventType.PRE_COLLECTION_UPDATE
EventType.PRE_COLLECTION_REMOVE

EventType.POST_COLLECTION_RECREATE
EventType.POST_COLLECTION_UPDATE
EventType.POST_COLLECTION_REMOVE
```

The corresponding listener interfaces allow observing collection events and owner/role information via the SPI.

Use when:
- You must observe cache invalidation for collection membership.
- An engine extension depends on collection state.
- Hibernate-specific technical telemetry is needed.

However, if the business requirement is "when a line is added to an order, update the total," then **the `order.addLine()` domain method and constraints/invariants** are clearer. Do not rely on a collection listener to infer every FK change, especially when the owning side can be modified via another path or native SQL.

### 29.1. `orphanRemoval` and Callbacks on Children

When orphan removal results in an entity DELETE, Hibernate may emit entity delete events corresponding to the actual action. Yet a collection event is not a per-element event under a business contract.

Test collection update/recreate/remove, batching, cascading, and orphan deletion separately if an extension depends on those details.

## 30. `StatementInspector` When the Real Goal Is SQL

If you need to observe SQL text generated by Hibernate, `Interceptor` is not the ideal mechanism. Hibernate provides:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public final class SqlLoggingInspector
        implements StatementInspector {

    @Override
    public String inspect(String sql) {
        // Add correlation metadata to telemetry,
        // or observe SQL in debug environments.
        return sql;
    }
}
```

Configuration (per Hibernate settings):

```properties
hibernate.session_factory.statement_inspector=\
com.example.persistence.SqlLoggingInspector
```

Or during bootstrap:

```java
metadata.getSessionFactoryBuilder()
    .applyStatementInspector(new SqlLoggingInspector())
    .build();
```

`StatementInspector.inspect(sql)` runs when SQL is prepared by Hibernate to send to JDBC, which does not mean the statement has executed/committed. It generally does not contain **bound parameter values**; do not treat SQL text as a complete log for business auditing.

### 30.1. Do Not Rewrite SQL Arbitrarily

An inspector can alter the SQL string if the contract permits, but modifying SQL via string replacement without a parser can:

- Hit SQL literals/comments.
- Corrupt generated SQL aliases/parameter positions.
- Break dialect pagination/locking syntax.
- Corrupt cache/query semantics.

Use controlled SQL comments/telemetry or specialized provider features. If mapping/query filtering needs to change, fix it at the HQL/Criteria/filter/multi-tenancy layer rather than string-rewriting final SQL.

## 31. `AttributeConverter` and Custom Types: Not Lifecycle Events

If you want to store a business enum code as a string:

```java
public enum PaymentState {
    NEW("N"), SETTLED("S");

    private final String code;

    PaymentState(String code) {
        this.code = code;
    }

    public String code() { return code; }

    public static PaymentState fromCode(String code) {
        return switch (code) {
            case "N" -> NEW;
            case "S" -> SETTLED;
            default -> throw new IllegalArgumentException(code);
        };
    }
}
```

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class PaymentStateConverter
        implements AttributeConverter<PaymentState, String> {

    @Override
    public String convertToDatabaseColumn(PaymentState state) {
        return state == null ? null : state.code();
    }

    @Override
    public PaymentState convertToEntityAttribute(String code) {
        return code == null ? null : PaymentState.fromCode(code);
    }
}
```

```java
@Convert(converter = PaymentStateConverter.class)
private PaymentState paymentState;
```

This is **type conversion**, not an event hook. Use a converter to map value objects/enums, rather than using `onLoad` or `PreInsertEventListener` to convert individual fields manually unless there is a specific architectural reason.

Custom `UserType`, `JavaType`, `JdbcType`, or `@JdbcTypeCode` are more appropriate if deeper Hibernate type-system integration is required.

## 32. If Access Control or Multi-Tenancy Is Needed

An unsafe idea:

```java
@Override
public boolean onPreInsert(PreInsertEvent event) {
    if (!currentUserCanWrite(event.getEntity())) {
        return true; // Silently block INSERT.
    }
    return false;
}
```

Issues:
- Vetoing is not a clear authorization exception.
- Many write paths can bypass per-entity listeners.
- `currentUser` is hard to manage properly in a shared listener.
- Data from native SQL/DB jobs does not go through the listener.
- Queries reading sensitive data are not automatically protected.

Instead:
- Authenticate/authorize at the service boundary.
- Hibernate multi-tenancy if the model fits.
- Hibernate `@Filter`/query predicates for dynamic data scoping.
- DB row-level security (RLS) when multi-writer protection is required.
- Constraints/triggers for data integrity.

**Listeners are not the final security layer.** Tests must cover native/bulk SQL and multiple tenants.

## 33. Transaction Boundaries and Side Effects

Distinguish:

| Event | Has DB Transaction Committed? | Can It Roll Back Afterward? |
| --- | --- | --- |
| JPA `@PrePersist` | Not yet | Yes |
| JPA `@PostPersist` | Not guaranteed | Yes |
| Interceptor `onPersist` | Not yet | Yes |
| Interceptor `onFlushDirty` | Not yet | Yes |
| Hibernate `PRE_INSERT` | Not yet | Yes |
| Hibernate `POST_INSERT` | Not guaranteed | Yes |
| Appropriate Hibernate `POST_COMMIT_*` | Tied to transaction-completion handling | Depends on callback/commit outcome |
| Spring `@TransactionalEventListener(AFTER_COMMIT)` | After successful commit per Spring | DB commit already happened, but callback can still fail |
| Outbox relay | After outbox record committed | Has separate retry/idempotency |

`Post*` callbacks at the entity/ORM level usually represent **a position in the persistence lifecycle**, not a guarantee that data is durable outside the DB transaction.

### 33.1. Are Side Effects Inside Callbacks Rolled Back?

- SQL changes in the same DB transaction: rollback can undo them.
- Writing process logs: not rolled back.
- Sending emails: not rolled back.
- Calling another service's REST API: not automatically rolled back.
- Publishing Kafka messages: not atomically committed with the DB merely because it was called in a listener.
- Incrementing an in-memory counter: not rolled back.
- Recording metrics: not rolled back.

Therefore, metric/notification names should reflect **attempted, executed, or committed**, without conflating them.

## 34. Exceptions in Listeners Affect Transactions

If a callback throws an exception while Hibernate is flushing, the transaction may be marked rollback-only, flushing halts, and the persistence context may no longer be safe to use.

Example:

```java
@Override
public boolean onPreInsert(PreInsertEvent event) {
    if (violatesTechnicalInvariant(event)) {
        throw new IllegalStateException("Invalid mapping state");
    }
    return false;
}
```

For an invariant that genuinely needs checking, prefer validating early in the service/domain or Bean Validation and using DB constraints to protect data. If a listener throws an exception, the application should:

1. Log the cause.
2. Roll back the transaction.
3. Close/discard the affected `EntityManager`/`Session` if flush failed.
4. Do not `clear()` and continue the same transaction as if nothing happened.
5. Retry in a new transaction **only when the error is retryable**, e.g., deadlock/transient connectivity, with proper idempotency.

Do not swallow exceptions and assume a vetoed/skipped INSERT has no impact on the graph/consistency.

## 35. Performance: Callbacks Run on the Hot Path

A listener invoked for every entity INSERT can run tens of thousands of times in a batch.

```text
100,000 entities
      |
      v
100,000 PRE_INSERT callbacks
      |
      v
If each callback adds 3 ms:
  300,000 ms of extra processing time
```

This is an illustrative calculation, not a real benchmark. It shows why hook logic must be lightweight:

- Do not make HTTP, broker, filesystem, or unnecessary query calls inside callbacks.
- Do not serialize large object graphs.
- Do not call `toString()` that could touch lazy associations.
- Do not inspect metadata via reflection on every callback if it can be precomputed.
- Do not log at INFO for every entity in a multi-million-row import.
- Do not operate on shared mutable collections without synchronization.

`LongAdder`, histogram aggregates, and sampled traces can be used, while avoiding treating attempted callback counters as committed counts.

### 35.1. Instrument SQL and ORM Separately

If you want to know:
- Entity events: use listener/Interceptor metrics.
- Executed SQL statements: datasource proxy/JDBC metrics/DB logs.
- Query latency: tracing/DB metrics.
- Committed business operations: measure at transaction completion/outbox.
- Data-integrity violations: DB constraints/error metrics.

No single metric explains the entire persistence pipeline.

## 36. Designing Idempotent Listeners Tolerant of Duplicate Registration

If ServiceLoader resources get merged twice or the same `Integrator` is installed via two bootstrap mechanisms, the same listener can be registered twice.

Consequences:
- Metrics double-counted.
- Repeated side effects.
- Audit logic runs twice.
- Listener ordering changes.

Hibernate `EventListenerRegistry` supports duplication strategies for event listener groups. If needed, define a `DuplicationStrategy` per your version's SPI and decide what counts as a duplicate.

A better choice is:
- Have **one registration owner**.
- Use ServiceLoader **or** bootstrap customization per a clear process.
- Test that the listener is called the expected number of times in a simple operation, independent of other internal event counts.
- Do not keep non-idempotent side effects inside listeners.

## 37. Integration Testing: When Do Callbacks Run?

A test can use `EntityManagerFactory`/Testcontainers database and an attempt-counting listener.

Entity data:

```java
PurchaseOrder order = new PurchaseOrder(
    "PO-101",
    new BigDecimal("100.00")
);
```

Inside a transaction:

```java
tx.begin();

em.persist(order);
em.flush();

// At this point INSERT may have executed,
// but the transaction has not committed yet.

tx.rollback();
```

A `POST_INSERT` counter may increment, while the transaction rolls back and the DB no longer has the order.

Tests should verify **two separate things**:

1. Was the hook invoked for the designed event?
2. Does the row exist after commit or not exist after rollback?

They are not equivalent.

### 37.1. Testing JPA `@PreUpdate` Only When Dirty

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);

em.flush(); // No field modified.

order.markPaid();
em.flush(); // Entity dirty, Hibernate may issue UPDATE.
```

Test callback counts with an appropriate counter or assert timestamp/DB state. Note that events may fire multiple times in complex flush flows; do not hardcode an assumption of "exactly one callback per service call" unless the contract and test fixture guarantee it.

### 37.2. Testing That Bulk DML Does Not Emit Per-Row Events

```java
em.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

Assert that database rows changed, while per-entity JPA callbacks/`PreUpdate` listeners were not invoked per row under bulk DML semantics.

If the test uses the same `EntityManager` that already held managed orders, refresh/clear properly so stale L1 state does not skew assertions.

## 38. Testing Integrator/ServiceLoader Discovery

A common mistake: `OrderEventIntegrator` is written properly, but the service file is missing from the packaged JAR.

Steps:

1. Check the resource exists:
   `META-INF/services/org.hibernate.integrator.spi.Integrator`.
2. Check the fully qualified class name and actual package.
3. Check the class implements `Integrator` and has an accessible constructor.
4. Check the built artifact contains the resource file.
5. If using shading/fat JAR, check service descriptors were not overwritten.
6. Bootstrap `SessionFactory` in an integration test.
7. Persist an entity, flush, and assert the observer receives the event.
8. Test that other Hibernate add-ons still work (Envers, validation, cascades).

Merely unit-testing:

```java
new OrderPreInsertListener().onPreInsert(mockEvent);
```

does not prove Hibernate loaded and attached the listener to the real event registry.

## 39. Integration Testing with PostgreSQL/Testcontainers

When an extension depends on SQL ordering, constraints, or ID generation, use a DBMS close to production.

A conceptual test setup:

```java
@Testcontainers
@SpringBootTest
class OrderEventIntegrationTest {

    @Container
    static PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            db::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            db::getUsername
        );
        registry.add(
            "spring.datasource.password",
            db::getPassword
        );
    }

    // Integration tests with EMF and listener registration.
}
```

The snippet above illustrates the setup pattern and requires appropriate Testcontainers, JUnit 5, and Spring Boot imports/dependencies.

Test:
- Bootstrap registers listeners properly.
- `persist()`/`flush()`/`commit()`/`rollback()`.
- `IDENTITY` and `SEQUENCE` if ID timing matters.
- INSERT/UPDATE/DELETE + collection changes.
- Cascades and orphan removal.
- Bulk HQL/native SQL.
- Multi-session, concurrency.
- Multiple `EntityManagerFactory` instances if the application uses them.
- Caches/providers/other integrations such as Envers.
- SQL logs/DB rows instead of looking only at callback counters.

## 40. Comprehensive Rollback Test Example

Idea:

```java
@Test
void postInsertIsNotProofOfCommit() {
    // POST_INSERT listener already registered in EMF.

    Long id;

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        PurchaseOrder order = new PurchaseOrder(
            "PO-rollback",
            new BigDecimal("10.00")
        );

        em.persist(order);
        em.flush();

        id = order.getId();

        // POST_INSERT has already had a chance to run.
        tx.rollback();
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }

    EntityManager verify = emf.createEntityManager();

    try {
        assertNull(verify.find(PurchaseOrder.class, id));
    } finally {
        verify.close();
    }
}
```

If the ID generator assigns an ID on `persist`/`flush`, **ID gaps** may still remain after rollback because sequences/identities do not roll back the same way transaction rows do; that is DBMS behavior, not proof that the INSERT committed.

The test requires fixtures with `emf`, migrations, listener registration, and full imports. Do not use the condensed `PurchaseOrder` constructor missing `@PrePersist`/audit fields against a production schema; the test fixture must match the entity variant actually being run.

## 41. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `onSave()` override stops running after upgrade | Hibernate version uses new `onPersist()` | Check Interceptor Javadoc, update signature |
| Interceptor `onPersist()` returns true, yet INSERT blocked? | Misunderstanding return value | `true` means state was modified, not veto |
| `PreInsertEventListener` returns true and INSERT vanishes | Returning true is a veto | Only veto when building an extension whose consequences are understood |
| Listener does not run | `Integrator` not discovered by `ServiceLoader` | Check `META-INF/services`, classpath, and bootstrap |
| Listener runs twice | Duplicate registration | Choose one registration owner/duplication strategy |
| Callback invoked before commit | Hook runs in persist/flush/SQL lifecycle | Use outbox/appropriate after-commit hook |
| `PostPersist` sends email, then DB rolls back | Non-transactional external side effect | Do not publish inside callbacks; use outbox |
| Listener suffers N+1/timeouts | Queries/network calls inside hook | Keep hook lightweight, move work to service/worker |
| Reentrant flush/exception | Calling `Session` from a flushing callback | Avoid ORM calls/lazy initialization in callbacks |
| Custom `findDirty` drops UPDATEs | Returning wrong dirty indices array | Leave default `null` without a strong reason |
| Timestamps update erratically | Multiple mechanisms owning the same field | Choose one generation policy |
| `onLoad` reads unhydrated field | Entity not initialized yet during callback | Use state array or `@PostLoad` |
| Shared interceptor mixes request state | Non-thread-safe singleton mutable state | Stateless or session-scoped |
| Spring `@Autowired` null in listener | Listener instantiated directly via `new` by Hibernate | Proper DI integration or remove Spring dependency |
| Bulk HQL update does not audit per entity | Bypasses entity lifecycle | Envers does not cover bulk; use DB trigger/CDC/service boundary |
| Native SQL alters data without running listener | JDBC outside ORM | Database-level hooks or capture writer path |
| `POST_COMMIT_*` event still loses messages | Not durable on JVM crash | Transactional outbox and retries |
| Collection listener misses some FK changes | Owning side/native SQL changed elsewhere | Domain invariant + integration tests |
| `setListeners` breaks Hibernate behavior | Overwrites default listeners | Use append/prepend for observers |
| Test passes on H2, fails on PostgreSQL | SQL/ID/constraint behavior differs | Testcontainers with real DBMS |
| Listener counter differs from committed rows | Counts attempts or SQL ops; rollbacks happen | Name metric accurately and measure commits separately |
| Version upgrade breaks SPI | Hibernate internals are non-portable | Pin version, run compile/integration tests before upgrade |

## 42. Decision Workflow Before Writing a Listener

**Step 1 — State the requirement clearly:** do you need state validation, field mutation, audit history, SQL observation, security, event publishing, or collection checks?

**Step 2 — Determine the source of truth:** does the requirement apply only to ORM-managed writes or to every writer including native SQL/ETL/other services?

**Step 3 — Choose the mechanism with the smallest contract:** domain/service/Bean Validation/DB constraint → JPA callback → Hibernate Interceptor → event SPI.

**Step 4 — Do you need entity values or state arrays?** If only entity fields, standard callbacks may suffice; if `previousState/currentState` are needed, `Interceptor` fits better.

**Step 5 — Which specific event is needed?** Distinguish `PERSIST`, `PRE_INSERT`, `POST_INSERT`, `POST_COMMIT_INSERT`; read the exact Javadoc.

**Step 6 — Is state being modified?** Understand return values; for `Interceptor`, `true` = modified state, while for `PreInsertEventListener`, `true` = veto.

**Step 7 — Are there network/SQL side effects?** Move them out of the hook if possible. Do not re-enter a flushing Session.

**Step 8 — Is there a transaction consistency requirement?** If reliable external publishing is needed, use outbox/CDC instead of direct callbacks.

**Step 9 — One Session or multiple Sessions?** Check shared vs. session-scoped interceptor, thread safety, and DI.

**Step 10 — Does registration drop default behavior?** Prefer `appendListeners()`, avoid `setListeners()` unless necessary.

**Step 11 — Are there bulk/native/stateless writes?** Do not assume listeners receive all paths; test the write-path matrix.

**Step 12 — Version compatibility:** Hibernate event SPI can change in major versions; pin APIs and run integration tests before upgrading.

**Step 13 — Measure performance:** sample latency/SQL count/memory under large workloads.

**Step 14 — Verify correctness:** test commits, rollbacks, exceptions, cascades, collection changes, multi-threading, and a real DB.

## 43. Scenario Exercises

### Exercise 1 — Assigning Timestamps

You want to populate `createdAt` and `updatedAt` before INSERT. Do you need a `PreInsertEventListener`?

**Answer:** Usually no. Use JPA `@PrePersist`, `@PreUpdate`, or Hibernate timestamp annotations when appropriate.

### Exercise 2 — Comparing Old/New State

You need to know `status` before and after Hibernate flushes a dirty entity. Choose JPA callbacks or `Interceptor`?

**Answer:** `Interceptor.onFlushDirty` provides `previousState` and `currentState` arrays; JPA callbacks do not directly provide those two arrays.

### Exercise 3 — Return Value

`Interceptor.onPersist()` modifies `state[i]` and returns `true`. Does `true` mean the INSERT is blocked?

**Answer:** No. It informs Hibernate that the state array was modified.

### Exercise 4 — Veto

`PreInsertEventListener.onPreInsert()` returns `true`. What happens?

**Answer:** Under this listener's contract, `true` vetoes the INSERT operation. Use very cautiously; validation should normally reject via domain/Bean Validation/constraints.

### Exercise 5 — `@PostPersist` Sending Kafka

Order INSERT succeeds and `@PostPersist` sends to Kafka; the transaction then rolls back. What discrepancy can occur?

**Answer:** Kafka received an event for an uncommitted order. Use a transactional outbox if reliable cross-system messaging is required.

### Exercise 6 — `POST_INSERT` and `POST_COMMIT_INSERT`

Are these two event groups the same?

**Answer:** No. `POST_INSERT` is tied to the SQL entity insert; `POST_COMMIT_INSERT` is a callback mechanism related to transaction completion per the SPI. Neither automatically provides durable broker delivery.

### Exercise 7 — Registering an Event Listener

You want to add an observer to the `PRE_INSERT` group while keeping default listeners. What should you call?

**Answer:** `registry.appendListeners(EventType.PRE_INSERT, observer)` or prepend if priority is needed; do not arbitrarily call `setListeners()`.

### Exercise 8 — Missing DI

A listener has an `@Autowired` field that is null when Hibernate runs. Why?

**Answer:** `Integrator`/`ServiceLoader` instantiates the listener outside the Spring bean lifecycle; use an official DI bridge/integration or remove the dependency.

### Exercise 9 — Shared State

An interceptor configured via `hibernate.session_factory.interceptor` has a mutable `currentUserId` field. What is the risk?

**Answer:** Multiple Sessions sharing the same instance can overwrite each other's state. Use a stateless/session-scoped design.

### Exercise 10 — `onLoad` and Proxies

Should you call a lazy association getter inside `Interceptor.onLoad()`?

**Answer:** No. The entity may not yet be hydrated; the `Interceptor` Javadoc also warns against lazily initializing proxies/collections from callbacks.

### Exercise 11 — Bulk Update

A bulk HQL UPDATE modifies 10,000 rows. Will there be 10,000 `@PreUpdate` callbacks?

**Answer:** No. Bulk mutations do not go through the per-managed-entity lifecycle like updating individual objects.

### Exercise 12 — Deleting Outside Hibernate

A DBA runs `DELETE FROM purchase_orders`. Will the `POST_DELETE` event listener be invoked?

**Answer:** No, because Hibernate is not processing those rows. Database-level auditing/CDC is needed if all writers must be covered.

### Exercise 13 — Audit Revisions

You want entity history by revision, with no SQL operations outside Hibernate. What should you consider?

**Answer:** Hibernate Envers is usually better suited than writing custom Pre/Post listeners yourself.

### Exercise 14 — SQL Inspection

You want to inspect generated SQL text before JDBC preparation. Should you use `Interceptor.onFlushDirty()`?

**Answer:** No. Use `StatementInspector` or appropriate JDBC tracing.

### Exercise 15 — Custom Enum Field

You want to store `PaymentState.NEW` as `'N'` in a VARCHAR. Use an event listener?

**Answer:** Not necessary. Use an `AttributeConverter<PaymentState, String>` or appropriate type mapping.

### Exercise 16 — Writing an Outbox Row

You want to atomically write an order update and an outbox event. Should this be written in a flushing listener or a service transaction?

**Answer:** Prefer a service method writing both in the same DB transaction; an out-of-transaction relay publishes after commit and retries.

### Exercise 17 — `clear()` After Callback

A listener records metrics at flush; the application calls `clear()`. Are metrics automatically rolled back or cleared?

**Answer:** No. Metrics are side effects outside the DB transaction; `clear()` only detaches managed entities.

### Exercise 18 — Two-Pass Test

Why must rollback also be tested if a listener reports `POST_INSERT` ran?

**Answer:** To prove that an after-SQL event does not equal a commit. You must assert the row is absent after rollback.

### Exercise 19 — Multi-Tenant Security

Should `PreInsertEventListener` be used to guard all tenant writes, including native SQL?

**Answer:** No. Native SQL and writers outside ORM can bypass per-entity events; you need service authorization, Hibernate tenancy, and/or DB RLS.

### Exercise 20 — Version Upgrade

A project upgrades from Hibernate 5 to Hibernate 7 and the old `onSave` is deprecated. What needs to be done?

**Answer:** Check the new APIs (`onPersist`, `onRemove`), and verify registration and semantics via integration tests on the new version itself.

## 44. Official References

- [Hibernate ORM User Guide — Interceptors and Events](https://docs.hibernate.org/orm/7.1/userguide/html_single/#events): interceptors, event listener registration, and callbacks.
- [Hibernate ORM 7.1 Javadoc — `Interceptor`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/Interceptor.html): state arrays, `onPersist`, `onFlushDirty`, `onLoad`, `findDirty`, transaction callbacks, and session scoping.
- [Hibernate ORM 7.1 Javadoc — `EventType`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/event/spi/EventType.html): `PRE_INSERT`, `POST_INSERT`, collection, and post-commit groups.
- [Hibernate ORM 7.1 Javadoc — `EventListenerRegistry`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/event/service/spi/EventListenerRegistry.html): `appendListeners`, `prependListeners`, `setListeners`, and duplication strategy.
- [Hibernate ORM 7.1 Javadoc — `PreInsertEventListener`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/event/spi/PreInsertEventListener.html): callback semantics and vetoing.
- [Hibernate ORM 7.1 Javadoc — `PostInsertEventListener`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/event/spi/PostInsertEventListener.html): post-insert callback and post-commit handling contract.
- [Hibernate ORM 7.1 Javadoc — `Integrator`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/integrator/spi/Integrator.html): bootstrapping and ServiceLoader.
- [Hibernate ORM 7.1 Javadoc — `SessionEventSettings`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/cfg/SessionEventSettings.html): shared/session-scoped interceptor configuration.
- [Hibernate ORM Javadoc — `StatementInspector`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/resource/jdbc/spi/StatementInspector.html): SQL inspection in the proper place.
- [Hibernate ORM User Guide — Envers](https://docs.hibernate.org/orm/7.1/userguide/html_single/#envers): audit revision history.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): entity lifecycle callbacks, `@EntityListeners`, and portable restrictions.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and transaction phases.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): transaction boundaries, after commit, and exceptions.
- [Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html): reliably committing DB state and publishing events via an outbox.

**Version note:** Examples focus on Jakarta Persistence and Hibernate 6.6+/7.1. Event SPIs, interceptor callback names, bootstrap integrations, and `StatelessSession` callbacks can differ significantly across Hibernate 5, 6, 7, and 8. Use Javadocs and implementation tests for your application's exact Hibernate version. The APIs `Interceptor`, `EventType`, `Integrator`, `StatementInspector`, and Envers are Hibernate-specific and not portable to other JPA providers.

## Conclusion

JPA lifecycle callbacks suffice for most needs tied to **a single entity**: initializing timestamps, lightweight field processing, and observing the persistence lifecycle. Hibernate `Interceptor` is necessary when the application needs to inspect/change `state[]`, access `previousState/currentState`, or share a hook across multiple entity types. Hibernate event listeners go deeper, participating in specific `EventType`s like `PRE_INSERT`, `POST_UPDATE`, collection events, or flush processing; registration must preserve default handlers and account for event-group ordering.

Any callback running around `persist()`/`flush()`/SQL **does not by itself prove that the transaction committed**. Do not query/lazily initialize the entity graph or publish network messages from a flushing hook; do not use listeners to replace database constraints/authorization; and do not expect per-entity listeners for bulk/native SQL operations. If revision auditing is needed, consider Envers; if SQL inspection is needed, use `StatementInspector`; if reliable domain event publishing is needed, use a transactional outbox.

Choose the least intrusive extension point, control thread safety and transaction outcomes, test both commits and rollbacks, and verify behavior on the exact Hibernate version/DBMS before deploying any listener to production.
