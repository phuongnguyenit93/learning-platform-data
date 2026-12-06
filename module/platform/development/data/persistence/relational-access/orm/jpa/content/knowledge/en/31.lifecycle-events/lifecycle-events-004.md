# Registering Dedicated and Shared Listeners for JPA Lifecycle Events

In **Jakarta Persistence (JPA)**, an entity goes through several lifecycle events: being created and prepared for saving, loaded from the database, modified, or marked for deletion. JPA lets an application attach **callbacks** to these milestones to perform work directly related to the data's lifecycle.

For example, when saving `PurchaseOrder`, the system may need to:

- Set `createdAt` before the first insert.
- Set `updatedAt` each time the entity is updated.
- Check a few simple data invariants before writing.
- Recompute a `@Transient` value after the entity is loaded.

Putting that logic inside every entity creates duplicated code that is hard to maintain. Moving everything into a single global listener can cause unintended side effects on unrelated entities. JPA offers different registration mechanisms to balance **specificity** and **reusability**:

1. **Callbacks directly inside the entity**: methods annotated with `@PrePersist`, `@PostLoad`, etc. inside the entity class itself or a mapped superclass.
2. **Dedicated listener for an entity**: an external listener class registered with `@EntityListeners(...)` on that entity.
3. **Shared listener**: a listener class attached to multiple entities or on a `@MappedSuperclass` for inheritance.
4. **Persistence-unit-level default entity listener**: registered via `orm.xml` XML metadata to apply broadly to entities covered by default configuration.

> **Key principle:** `@EntityListeners` registers listener classes for the specified entities; simply writing a class named `AuditListener` **does not automatically run it for every entity**. To use it broadly, you must register it at each site, via a mapped superclass, or through persistence-unit default metadata.

This lesson belongs to the **Lifecycle Events** chapter of the **Data Persistence Relational Access ORM JPA** module, focusing on how to register, share, inherit, exclude, and test entity listeners, while clarifying when callbacks run and which limits to avoid.

---

## 1. What problem do entity listeners solve?

Suppose an application has three entities:

```text
Customer
   id
   name
   createdAt
   updatedAt

PurchaseOrder
   id
   reference
   status
   createdAt
   updatedAt

Product
   id
   sku
   price
   createdAt
   updatedAt
```

All three need audit timestamps. A direct approach is writing them in each entity:

```java
@PrePersist
void beforeInsert() {
    createdAt = Instant.now();
    updatedAt = createdAt;
}

@PreUpdate
void beforeUpdate() {
    updatedAt = Instant.now();
}
```

This may be reasonable for a single entity, yet when a project has dozens of entity types, it produces:

- Duplicated code.
- Different timestamp rules across places.
- Difficulty changing a shared policy.
- Difficulty testing the same rule across many entities.
- Risk of some entity forgetting `@PreUpdate`.

Extracting common logic into a reusable listener lets entities stay focused on their own data and domain rules.

Conversely, a rule like "order reference code must have an appropriate prefix" should not apply to every entity. It belongs in the domain model or a **dedicated listener for PurchaseOrder**, rather than a default listener across the entire persistence unit.

### 1.1. Three common roles

| Need | Suitable place to consider |
| --- | --- |
| Setting identical timestamps on many entities | Shared listener or mapped superclass callback |
| Checking PurchaseOrder-specific invariants | In-entity callback or dedicated listener |
| Technical trace logging for every entity | Default listener in `orm.xml` when genuinely needed |
| Computing a non-persistent display field after load | `@PostLoad` in entity or dedicated listener |
| Sending email after an order commits | **Do not** do directly in a lifecycle callback; use post-commit event/outbox |
| Recording complex change history spanning multiple tables | Domain service, audit infrastructure, or outbox is more suitable |
| Authorization based on current user | Service/application boundary, do not rely on callbacks by default |

**Not every behavior occurring near an entity save operation belongs in a lifecycle listener.**

## 2. Lifecycle events to know

JPA provides the following common callback annotations:

| Annotation | Lifecycle milestone | Illustrative need |
| --- | --- | --- |
| `@PrePersist` | Before inserting a new entity | Setting default data, `createdAt` |
| `@PostPersist` | After the corresponding persist/insert operation is processed | Recording generated ID, internal state handling |
| `@PreUpdate` | Before the corresponding SQL update | `updatedAt`, state verification |
| `@PostUpdate` | After the corresponding SQL update | Observing that an update executed |
| `@PreRemove` | Before removing an entity | Checking simple deletion preconditions |
| `@PostRemove` | After the corresponding delete operation | Observing the delete operation |
| `@PostLoad` | After JPA finishes loading/refreshing the entity per callback semantics | Computing `@Transient` fields |

Imports:

```java
import jakarta.persistence.PrePersist;
import jakarta.persistence.PostPersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.PostUpdate;
import jakarta.persistence.PreRemove;
import jakarta.persistence.PostRemove;
import jakarta.persistence.PostLoad;
```

### 2.1. Do not confuse PrePersist with the constructor

The Java constructor runs when the object is instantiated; `@PrePersist` runs when JPA executes the persist lifecycle for a new entity.

```java
PurchaseOrder order = new PurchaseOrder();
// Constructor: entity does not yet belong to a persistence context.

em.persist(order);
// Persist lifecycle may trigger @PrePersist.
```

An entity may be constructed without `persist()` ever being called. In that case, there is no reason for `@PrePersist` to run.

### 2.2. Do not confuse PostPersist with after commit

`@PostPersist` may be called after the SQL insert at a point before the entire transaction commits. If the transaction later rolls back, the database does not retain the change even though the callback ran.

Likewise, `@PostUpdate` and `@PostRemove` **are not guarantees that the transaction committed successfully**.

### 2.3. `@PreUpdate` timing may differ from expectations

A managed entity modified in Java does not necessarily trigger an immediate SQL UPDATE. Providers normally synchronize changes at flush/commit.

If the entity has no persistent changes to write, you must not rely on `@PreUpdate` as a callback guaranteed to run on every setter call or every `save()` call.

### 2.4. `@PostLoad` does not mean once per HTTP request

`@PostLoad` is tied to the entity load lifecycle, not the web request lifecycle. When an entity is already managed in the same persistence context, repeated `find()` calls may return the existing instance without a new load.

With L2 caches and provider entity hydration, `@PostLoad` invocation counts should not be used to measure SQL SELECT counts.

## 3. Callbacks placed directly in an entity

The simplest form is annotating a method inside the entity:

```java
package com.example.orders;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String reference;

    private Instant createdAt;

    private Instant updatedAt;

    @PrePersist
    private void beforeInsert() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    private void beforeUpdate() {
        updatedAt = Instant.now();
    }
}
```

For a callback inside an entity, the method typically has:

- A `void` return type.
- No parameters.
- Must not be declared as a static callback.
- Annotated with the corresponding lifecycle annotation.
- Short logic focused on that entity's state.

### 3.1. Advantages

- Easy to locate rules directly inside the entity.
- No extra listener class needed.
- Fits intrinsic behavior of a single entity.
- Can operate directly on private fields of the entity itself.

### 3.2. Disadvantages

- Easy to duplicate when multiple entities share the same policy.
- Entities bloat if filled with technical logic.
- A shared rule gets scattered across many classes.
- Hard to separate auditing policies from the domain model.

### 3.3. When to keep callbacks inside the entity?

For example, a `@PostLoad` that only computes a presentation field on PurchaseOrder:

```java
@Transient
private String displayLabel;

@PostLoad
private void buildDisplayLabel() {
    displayLabel = reference == null
        ? "(no code yet)"
        : "Order " + reference;
}
```

This behavior is tightly bound to the entity and does not need reuse. Keeping it in the entity can be easier to follow than creating a single-method listener class.

**Note:** `@Transient` marks the value non-persistent; it does not automatically make it trustworthy data for business validation elsewhere.

## 4. What is an external entity listener?

An **entity listener class** is a Java class that does not need to be mapped as a JPA entity. It holds methods marked with lifecycle annotations and receives the entity experiencing the event.

Example:

```java
package com.example.orders;

import jakarta.persistence.PrePersist;

public class OrderRulesListener {

    @PrePersist
    public void beforeInsert(Object entity) {
        if (entity instanceof PurchaseOrder order) {
            order.validateForPersistence();
        }
    }
}
```

For JPA to know this listener applies to PurchaseOrder, it must be registered:

```java
@Entity
@EntityListeners(OrderRulesListener.class)
public class PurchaseOrder {
    // ...
}
```

### 4.1. Difference in method signatures

**Callback inside an entity:**

```java
@PrePersist
void beforeInsert() {
    // Takes no parameters.
}
```

**Callback inside a listener class:**

```java
@PrePersist
public void beforeInsert(Object entity) {
    // Receives the entity undergoing the event.
}
```

Using an `Object` parameter is a clean choice for listeners reused across multiple entity types while avoiding coupling the callback to one specific entity type. Inside the listener, `instanceof` or an interface can be used to act safely on matching entities.

### 4.2. A listener can have multiple callbacks

```java
public class OrderRulesListener {

    @PrePersist
    public void beforeInsert(Object entity) {
        check(entity);
    }

    @PreUpdate
    public void beforeUpdate(Object entity) {
        check(entity);
    }

    private void check(Object entity) {
        if (entity instanceof PurchaseOrder order) {
            order.validateForPersistence();
        }
    }
}
```

The annotations determine the events; method names like `beforeInsert` or `check` are not magic names.

### 4.3. Do not write callbacks like an ordinary service

A JPA listener is typically instantiated and managed by the provider according to its own lifecycle. Do not assume it is a normal Spring bean with constructor injection just because the class sits in a Spring component-scan package.

If external services must be accessed, dependency injection integration depends on the environment (Jakarta EE/CDI, Spring, and provider). To keep examples portable, keep listeners **stateless**, with an appropriate no-arg constructor, operating on the passed-in entity itself.

## 5. Registering a dedicated listener with `@EntityListeners`

Suppose PurchaseOrder needs a dedicated rule: validating its reference code and status before insert/update.

```java
package com.example.orders;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
@EntityListeners(OrderRulesListener.class)
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 60)
    private String reference;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status = OrderStatus.DRAFT;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant updatedAt;

    @Version
    private Long version;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String reference) {
        this.reference = reference;
    }

    public void validateForPersistence() {
        if (reference == null || reference.isBlank()) {
            throw new IllegalStateException(
                "Order reference must not be blank"
            );
        }

        if (status == null) {
            throw new IllegalStateException(
                "Order status is required"
            );
        }
    }

    public Long getId() {
        return id;
    }

    public String getReference() {
        return reference;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public Long getVersion() {
        return version;
    }

    public void setAuditTimes(
            Instant createdAt,
            Instant updatedAt) {
        this.createdAt = createdAt;
        this.updatedAt = updatedAt;
    }

    public void setUpdatedAt(Instant updatedAt) {
        this.updatedAt = updatedAt;
    }
}
```

Enum:

```java
package com.example.orders;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
```

Dedicated listener:

```java
package com.example.orders;

import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;

public class OrderRulesListener {

    @PrePersist
    public void validateBeforeInsert(Object entity) {
        validate(entity);
    }

    @PreUpdate
    public void validateBeforeUpdate(Object entity) {
        validate(entity);
    }

    private static void validate(Object entity) {
        if (!(entity instanceof PurchaseOrder order)) {
            throw new IllegalArgumentException(
                "OrderRulesListener applied to wrong type"
            );
        }

        order.validateForPersistence();
    }
}
```

### 5.1. Why call it a dedicated listener?

It is attached only to `PurchaseOrder`, and its rules make sense only for orders. It should not be registered on `Product` or `Customer`.

### 5.2. When a callback throws an exception

If `validateForPersistence()` throws a runtime exception while JPA is executing the callback, the persistence operation may fail and the associated transaction be marked for rollback.

Do not catch the exception inside the listener and silently allow an invalid entity to be saved.

### 5.3. Listeners do not replace service-layer validation

Applications should validate inputs early in controllers, services, or domain commands to return clear messages to users. A listener is an extra validation layer near the persistence lifecycle, not the sole guardian of every business rule.

For database integrity, `NOT NULL`, foreign keys, unique constraints, and suitable concurrency policies are still required.

## 6. Registering multiple listeners on the same entity

The `@EntityListeners` annotation accepts an array of classes:

```java
@Entity
@EntityListeners({
    AuditStampListener.class,
    OrderRulesListener.class
})
public class PurchaseOrder {
    // ...
}
```

Responsibilities can be split:

- `AuditStampListener`: timestamps applied across multiple entities.
- `OrderRulesListener`: invariants specific to PurchaseOrder.

### 6.1. Order inside the annotation matters

When multiple listener classes are declared on the same entity for the same event, the order in `@EntityListeners({...})` matters under JPA's callback model.

For example:

```text
@PrePersist:
    AuditStampListener
    OrderRulesListener
    [entity callback if present]
```

If `OrderRulesListener` requires `createdAt` to already be set, you must ensure the audit listener runs first under the applicable registration rules.

### 6.2. Avoid complex hidden dependencies between listeners

If five listeners each require state produced by another listener, the system becomes hard to understand and maintain. Better practices:

- Each listener performs an independent task.
- Complex interdependent rules live in domain services.
- If an ordered processing chain is truly needed, define it explicitly in a single component rather than relying on many callbacks.

### 6.3. Listeners can combine with entity callbacks

`@EntityListeners` does not prevent an entity from having another direct callback:

```java
@Entity
@EntityListeners({
    AuditStampListener.class,
    OrderRulesListener.class
})
public class PurchaseOrder {

    @Transient
    private String displayLabel;

    @PostLoad
    private void updateDisplayLabel() {
        displayLabel = "Order " + reference;
    }
}
```

This snippet only illustrates combining them; the `reference` field and full mapping belong to the `PurchaseOrder` class shown earlier.

## 7. Reusing one listener across multiple entities

A single listener class can be declared on multiple entity types:

```java
@Entity
@EntityListeners(AuditStampListener.class)
public class Customer implements AuditStamped {
    // ...
}
```

```java
@Entity
@EntityListeners(AuditStampListener.class)
public class Product implements AuditStamped {
    // ...
}
```

```java
@Entity
@EntityListeners({
    AuditStampListener.class,
    OrderRulesListener.class
})
public class PurchaseOrder implements AuditStamped {
    // ...
}
```

However, you cannot assume Java automatically knows every entity has `createdAt` and `updatedAt` fields. You must design a **Java contract** that the shared listener can invoke.

### 7.1. Interface for entities with audit timestamps

```java
package com.example.audit;

import java.time.Instant;

public interface AuditStamped {

    void setCreatedAt(Instant value);

    void setUpdatedAt(Instant value);
}
```

Entities wanting to use the same listener implement this interface.

### 7.2. Shared `AuditStampListener`

```java
package com.example.audit;

import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import java.time.Instant;

public class AuditStampListener {

    @PrePersist
    public void beforeInsert(Object entity) {
        if (entity instanceof AuditStamped audit) {
            Instant now = Instant.now();

            audit.setCreatedAt(now);
            audit.setUpdatedAt(now);
        }
    }

    @PreUpdate
    public void beforeUpdate(Object entity) {
        if (entity instanceof AuditStamped audit) {
            audit.setUpdatedAt(Instant.now());
        }
    }
}
```

### 7.3. Why use `instanceof`?

`AuditStampListener` may be registered across many entity types. Only entities implementing `AuditStamped` can receive the corresponding operations.

If the project contract mandates that every entity carrying the listener must implement `AuditStamped`, you can replace the skip branch with an explicit error on misconfiguration:

```java
if (!(entity instanceof AuditStamped audit)) {
    throw new IllegalStateException(
        "Entity must implement AuditStamped"
    );
}
```

Decide explicitly whether the listener **ignores non-applicable types** or **fails on misconfiguration**. Do not mix the two policies unintentionally.

### 7.4. Interfaces do not create database columns

Simply writing `implements AuditStamped` does not automatically create persistent columns. Entities must still map `createdAt` and `updatedAt`, or inherit the mappings from a `@MappedSuperclass`.

### 7.5. Timestamps may require Clock injection

`Instant.now()` keeps examples concise, yet makes fixed-time testing harder. In applications needing deterministic testing, use a `Clock` or time provider via supported dependency injection. Do not assume JPA listeners always receive Spring constructor injection.

## 8. Reusing via `@MappedSuperclass`

Another approach puts shared fields and callbacks into a mapped superclass.

```java
package com.example.audit;

import jakarta.persistence.*;
import java.time.Instant;

@MappedSuperclass
public abstract class AuditedEntity {

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @PrePersist
    protected void setInitialAuditTimes() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    protected void touchUpdatedAt() {
        updatedAt = Instant.now();
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }
}
```

Subclass entity:

```java
@Entity
@Table(name = "customers")
public class Customer extends AuditedEntity {

    @Id
    private Long id;

    private String name;
}
```

### 8.1. When is this suitable?

- Entities genuinely share **persistent data structure**.
- The project accepts a common base type.
- Every inheriting entity needs the same audit callbacks.
- You want to reduce duplication of both fields and callback logic.

### 8.2. Limitations

Java supports only **single class inheritance**, so if an entity already needs another superclass, this model can be awkward.

Additionally, putting logic in a superclass can bind all descendants to the same policy even if one entity later requires an exception.

### 8.3. Sharing a listener via mapped superclass without sharing callback methods

A middle ground:

```java
@MappedSuperclass
@EntityListeners(AuditStampListener.class)
public abstract class AuditTrackedEntity
        implements AuditStamped {

    @Column(nullable = false)
    protected Instant createdAt;

    @Column(nullable = false)
    protected Instant updatedAt;

    @Override
    public void setCreatedAt(Instant value) {
        createdAt = value;
    }

    @Override
    public void setUpdatedAt(Instant value) {
        updatedAt = value;
    }
}
```

Here subclasses inherit the field mappings and **listener registration** from the mapped superclass, while listener logic stays in a separate class.

### 8.4. Three models to distinguish

| Model | Shares mapping? | Shares callback logic? | Needs per-entity registration? |
| --- | --- | --- | --- |
| Repeating `@EntityListeners` on each entity | No | Yes | Yes |
| Entity extending `@MappedSuperclass` with callbacks | Yes | Yes, via method inheritance | No, not on each subclass |
| Entity extending `@MappedSuperclass` with `@EntityListeners` | Yes | Yes, via listener class | No, not on each subclass |

Choose based on whether the entities truly share a data model or only share technical processing.

## 9. Shared listener is not the same as default listener

Two approaches that are easily confused:

**Shared listener via Java annotation:**

```java
@EntityListeners(AuditStampListener.class)
public class Customer { /* ... */ }
```

and:

```java
@EntityListeners(AuditStampListener.class)
public class Product { /* ... */ }
```

The same listener class, yet still **explicitly registered** on specific entities or superclasses.

**Persistence-unit-level default entity listener:**

Configured via `orm.xml` under default metadata; it can apply to entities within the persistence unit per JPA rules without repeating annotations on every entity.

### 9.1. When to choose shared annotations?

- You want exact control over which entities receive auditing.
- Some entities must not automatically write timestamps.
- Different entity groups have different policies.
- You want anyone reading an entity's source code to see immediately which listeners apply.
- The project prefers not to use XML metadata for this.

### 9.2. When to choose a default listener?

- The rule is genuinely universal across almost all entities.
- You want centralized persistence-unit-level registration.
- You want to separate technical metadata from entity classes.
- You need a policy capable of excluding exceptional entities.

**Do not assume "used in many places" means it must be configured as a default listener.** Default listeners have broader reach and greater potential for unexpected side effects.

## 10. Registering a default listener via `orm.xml`

JPA supports XML object–relational mapping metadata, typically placed at:

```text
src/main/resources/META-INF/orm.xml
```

A default listener can be registered inside `persistence-unit-defaults`.

### 10.1. Example `GlobalLifecycleListener`

```java
package com.example.audit;

import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import java.util.logging.Logger;

public class GlobalLifecycleListener {

    private static final Logger LOG =
        Logger.getLogger(
            GlobalLifecycleListener.class.getName()
        );

    @PrePersist
    public void beforeInsert(Object entity) {
        LOG.fine(
            "Preparing entity insert: " +
            entity.getClass().getName()
        );
    }

    @PreUpdate
    public void beforeUpdate(Object entity) {
        LOG.fine(
            "Preparing entity update: " +
            entity.getClass().getName()
        );
    }
}
```

This is a minimal technical illustration. In production, lifecycle-level logging for every entity can generate **very high log volume** and expose sensitive data if extra fields are logged; use it carefully.

### 10.2. `orm.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

    <persistence-unit-metadata>
        <persistence-unit-defaults>
            <entity-listeners>
                <entity-listener
                    class="com.example.audit.GlobalLifecycleListener">

                    <pre-persist
                        method-name="beforeInsert"/>

                    <pre-update
                        method-name="beforeUpdate"/>

                </entity-listener>
            </entity-listeners>
        </persistence-unit-defaults>
    </persistence-unit-metadata>

</entity-mappings>
```

Here:

- `entity-mappings` is the root XML metadata element.
- `persistence-unit-defaults` holds defaults applied across the persistence unit.
- `entity-listeners` registers default entity listener classes.
- `entity-listener class="..."` uses the fully qualified class name.
- `pre-persist` / `pre-update` bind events to the corresponding methods.

**The XML follows the Jakarta Persistence 3.x branch.** When a project uses another specification version, the namespace, schema, and version must match the actual Jakarta Persistence version.

### 10.3. Connecting the mapping file to the persistence unit

In `persistence.xml`, the mapping file can be declared explicitly:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit name="catalogPU">
        <mapping-file>META-INF/orm.xml</mapping-file>

        <!-- Other classes, datasource, and properties
             are configured per application environment. -->
    </persistence-unit>

</persistence>
```

This is a simplified illustrative configuration file. In a real project, add environment-appropriate elements such as connection settings, provider, managed classes, or datasource/JTA settings.

Some setups automatically detect `META-INF/orm.xml` by default; declaring `mapping-file` explicitly makes intent clear and should be verified against your bootstrap mechanism.

### 10.4. Why not use `@EntityListeners` for a default listener?

`@EntityListeners` is an annotation attached to an entity or mapped superclass. It does not create a rule that "every entity in the persistence unit registers this listener class".

Persistence-unit default listeners are declared via standard XML metadata or provider-specific mechanisms. Do not confuse the two forms.

### 10.5. Do not mix annotations and XML haphazardly

When a single entity has:

- A default listener from XML.
- An inherited listener from a mapped superclass.
- A dedicated listener via `@EntityListeners`.
- A direct in-entity callback.

all can participate in the lifecycle event according to application ordering rules. Avoid registering the same auditing behavior redundantly across multiple layers, which causes repeated invocations or unintended side effects.

A clearer policy is establishing **one primary registration point per category of behavior**.

## 11. Excluding default listeners with `@ExcludeDefaultListeners`

An entity may wish to opt out of default listeners.

For instance, `AuditEvent` is a table storing audit records; if the persistence unit's default listener also logs an audit record every time an `AuditEvent` is saved, the system could cause logical recursion or unnecessary writes.

JPA supports:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.ExcludeDefaultListeners;

@Entity
@ExcludeDefaultListeners
public class AuditEvent {

    @Id
    private Long id;

    // ...
}
```

### 11.1. Impact

`@ExcludeDefaultListeners` specifies skipping **default entity listeners** under applicable inheritance/metadata rules.

It does not mean:

- Skipping all callbacks inside the entity altogether.
- Skipping dedicated listeners registered on the entity.
- Disabling JPA dirty checking.
- Bypassing database triggers or database constraints.
- Disabling Bean Validation globally.

### 11.2. When to use?

- Technical entities with their own policies.
- Entities representing audit/outbox records that should not receive default hooks.
- Entities with immutable data unsuitable for default policies.
- Requirements to reduce overhead on a specific group of entities.

### 11.3. What if you still want a dedicated listener afterward?

They can be combined:

```java
@Entity
@ExcludeDefaultListeners
@EntityListeners(AuditEventRulesListener.class)
public class AuditEvent {
    // ...
}
```

The intent is excluding default listeners while still applying the **dedicated** listener registered for the entity.

## 12. Excluding inherited listeners with `@ExcludeSuperclassListeners`

Listeners declared on an entity superclass or mapped superclass can be inherited in descendants' callback configurations.

Example:

```java
@MappedSuperclass
@EntityListeners(AuditStampListener.class)
public abstract class AuditTrackedEntity {
    // ...
}
```

A subclass:

```java
@Entity
public class Product extends AuditTrackedEntity {
    // ...
}
```

can receive `AuditStampListener` by inheriting metadata from the superclass.

If a descendant needs **not to inherit that listener**, JPA supports:

```java
@Entity
@ExcludeSuperclassListeners
public class SpecialProduct extends AuditTrackedEntity {
    // ...
}
```

### 12.1. Scope of `@ExcludeSuperclassListeners`

This annotation excludes **superclass entity listeners** per JPA semantics.

It must not be treated as "disable all callbacks from all superclasses" arbitrarily; **entity callback methods defined directly inside a superclass** and listener classes are two distinct mechanisms that must be differentiated.

### 12.2. The two exclude annotations are not interchangeable

| Annotation | Affected group |
| --- | --- |
| `@ExcludeDefaultListeners` | Persistence-unit-level default listeners |
| `@ExcludeSuperclassListeners` | Listeners inherited from superclasses per JPA |
| Both | Both corresponding listener groups |
| Neither | Listeners applied per standard metadata/inheritance |

If a subclass wants to drop both groups, both annotations can be applied as needed.

### 12.3. Do not use exclusions to obscure policy

If a model has too many subclasses with overlapping exclusion rules, figuring out exactly which listeners run becomes hard. At that point, consider splitting the hierarchy or using explicit per-entity registration instead of an overly broad default.

## 13. Callback execution order across groups

When multiple callbacks apply to the same event, understand that the order is **not completely arbitrary**.

Generally in JPA:

1. **Default entity listeners** of the persistence unit, if not excluded.
2. **Inherited entity listeners** from superclasses/mapped superclasses, moving from the most general to the most specific level per JPA rules.
3. **Entity listeners declared on the entity**; order in the `@EntityListeners` list is significant.
4. **Callback methods inside the entity hierarchy**, subject to corresponding inheritance and override rules.

XML metadata can participate in declaring and ordering; do not rely on a guessed order if a project mixes complex annotations and XML.

### 13.1. Diagram example

```text
Persistence unit default:
    GlobalLifecycleListener

@MappedSuperclass AuditTrackedEntity:
    AuditStampListener

@Entity PurchaseOrder:
    OrderRulesListener
    @PrePersist localCallback()

Possible @PrePersist processing:

GlobalLifecycleListener.beforeInsert
       |
       v
AuditStampListener.beforeInsert
       |
       v
OrderRulesListener.beforeInsert
       |
       v
PurchaseOrder.localCallback
```

The diagram illustrates **the concept of ordering by registration tier** in a simple setup.

### 13.2. Why does order affect correctness?

If OrderRulesListener checks:

```java
if (order.getCreatedAt() == null) {
    throw new IllegalStateException();
}
```

while AuditStampListener is what populates `createdAt`, the order of the two listeners can determine the outcome.

The best solutions are usually:

- Reduce dependencies between callbacks.
- Define clear contracts.
- Use service/domain methods to orchestrate logic with complex causal dependencies.
- Test ordering in the real JPA configuration.

### 13.3. Multiple listener classes

```java
@EntityListeners({
    FirstListener.class,
    SecondListener.class
})
```

differs from:

```java
@EntityListeners({
    SecondListener.class,
    FirstListener.class
})
```

if both callbacks participate in the same lifecycle event and behavior depends on order.

### 13.4. Each listener should have a clear responsibility

Do not split one validation rule into five listeners and rely solely on annotation order to build a business workflow. Lifecycle callbacks suit short, lifecycle-close behavior; workflows requiring orchestration belong in services.

## 14. Dedicated listener, shared listener, and default listener: comparison table

| Criterion | Dedicated listener via `@EntityListeners` | Shared listener across multiple entities | Default listener via XML |
| --- | --- | --- | --- |
| Scope | One entity / explicitly declared group | Multiple registering or inheriting entities | Broad across the persistence unit |
| Reusability | Possible, though usually specialized | High | High and wide-ranging |
| Registration site | Entity annotation | Multiple entity annotations or mapped superclass | `orm.xml` |
| Discoverability from entity source | Explicit | Clear if annotated directly; indirect if inherited | Must inspect XML configuration |
| Risk of affecting unrelated entities | Low | Depends on registration point | Higher if logic does not filter |
| Opt-out mechanism | Remove/change registration | Split hierarchy/registration | `@ExcludeDefaultListeners` |
| Best suited for | PurchaseOrder-specific rules | Common audit timestamps | Truly universal logging/policies |
| Complexity | Low | Medium | Medium to high |

There is no single best option for every application. Choose based on **rule scope**, **independence**, **side-effect risk**, and **configuration visibility**.

## 15. Lifecycle callbacks vs. EntityManager lifecycle operations

A conceptual mistake is thinking callbacks can replace services calling `persist()`, `merge()`, `remove()`, or `refresh()`.

In practice:

```java
em.persist(order);
```

requests transitioning a new entity into the persistence context. A callback is logic **triggered during** the processing of that lifecycle operation.

Similarly:

```java
em.remove(order);
```

is a lifecycle deletion operation; `@PreRemove` and `@PostRemove` may participate at the appropriate milestones.

### 15.1. Listeners are not called automatically on object instantiation

```java
PurchaseOrder order = new PurchaseOrder("PO-100");
```

Without a JPA lifecycle operation, `@PrePersist` does not run just because the constructor finished.

### 15.2. Listeners do not run automatically on every SQL UPDATE

```java
em.createQuery(
    "UPDATE PurchaseOrder o " +
    "SET o.status = :status " +
    "WHERE o.id = :id"
)
.setParameter("status", OrderStatus.CONFIRMED)
.setParameter("id", 101L)
.executeUpdate();
```

A JPQL **bulk UPDATE** does not pass through the per-managed-entity update lifecycle like ordinary dirty checking. **Do not rely on `@PreUpdate`/`@PostUpdate` to process every row affected by bulk DML.**

Likewise, bulk DELETEs, native SQL, JDBC jobs, stored procedures, and database triggers do not automatically fire per-entity JPA callbacks.

### 15.3. Why does this matter for auditing?

If `updatedAt` is set only in `@PreUpdate`, a bulk JPQL UPDATE or external writer can bypass the callback and fail to update the timestamp.

When a project has multiple write paths, design audit consistency at the system level:

- Managed-entity writes use the JPA listener.
- Bulk DML must update audit columns explicitly as appropriate.
- External writers follow matching rules or a database-side mechanism.
- Database triggers, if chosen, must follow a policy avoiding duplicate writes or conflicts with JPA mappings.

## 16. Callbacks run inside the transaction, not after commit

This is the most critical limitation when using listeners in business logic with side effects.

Bad example:

```java
public class OrderNotificationListener {

    @PostPersist
    public void notifyCustomer(Object entity) {
        if (entity instanceof PurchaseOrder order) {
            emailClient.sendConfirmation(
                order.getReference()
            );
        }
    }
}
```

Suppose `@PostPersist` runs and the email is sent, and then the transaction rolls back due to a constraint violation or optimistic conflict. The customer receives "order succeeded" even though the order was never committed.

### 16.1. PostPersist does not mean commit succeeded

Distinguish:

```text
EntityManager.persist
       |
       v
@PrePersist
       |
       v
SQL INSERT / generated ID
       |
       v
@PostPersist
       |
       v
Other SQL / validations
       |
       +-- COMMIT succeeds
       |
       +-- OR transaction ROLLBACKS
```

Exact timing of inserts and callbacks may depend on the ID strategy and provider. The diagram emphasizes: **`@PostPersist` can occur before the final commit outcome**.

### 16.2. Solution: post-commit domain events

If an event must be emitted after a transaction succeeds:

- A domain service can record changes and coordinate post-commit events via the transaction manager.
- Spring provides `@TransactionalEventListener(phase = AFTER_COMMIT)` for suitable scenarios.
- For high reliability requirements, use a **transactional outbox**: write the event to an outbox table in the same transaction, and let a separate worker publish after commit.

### 16.3. Outbox fits business flows needing guarantees better

```text
Transaction:
    INSERT PurchaseOrder
    INSERT OutboxEvent(OrderCreated)
            |
          COMMIT
            |
        Dispatcher
            |
     Email/message broker
```

If the transaction rolls back, both Order and OutboxEvent roll back. The dispatching worker may require idempotency because message delivery usually does not guarantee exactly-once.

### 16.4. Do not call `EntityManager`/Query arbitrarily in callbacks

To improve portability, lifecycle callbacks should prefer:

- Reading/adjusting scalar state of the entity being processed.
- Simple value checks.
- Computing non-persistent fields.

Avoid:

- Calling `EntityManager.persist()`/`remove()` on other entities inside a callback.
- Running queries requiring nested flushes.
- Mutating complex relationships.
- Accessing many other entities in the same persistence context.
- Creating new transactions.
- Calling irreversible external services.

These actions make callbacks unpredictable, prone to recursion, or subject to provider limits.

## 17. Callbacks and accessing entity relationships

Suppose Order has a collection:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

A listener:

```java
@PostLoad
public void calculateTotal(Object entity) {
    PurchaseOrder order = (PurchaseOrder) entity;

    BigDecimal total = order.getLines()
        .stream()
        .map(OrderLine::getAmount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
}
```

This pattern has problems:

- `lines` may be LAZY.
- Accessing `lines` in `@PostLoad` can trigger unexpected SQL.
- Can cause N+1 queries when loading a list of Orders.
- The callback may run while the provider is still assembling the entity graph.
- Summing a collection may be domain logic better performed in a service or query.

### 17.1. What should you do?

If totals are needed on a list view:

- Use JPQL aggregation/DTO projection.
- Use a total column maintained by domain rules.
- Intentionally fetch the association in the service when needed.
- Use `@PostLoad` only for values computed from **already-available fields** on the same entity when appropriate.

### 17.2. `@PostLoad` and refresh

`EntityManager.refresh(entity)` can cause JPA to reload entity state and trigger the `@PostLoad` callback per lifecycle. Do not use `refresh` solely to re-run a callback, because it also refreshes data from the database and can overwrite managed changes.

## 18. Listeners and database-generated IDs

Another trap is using the ID too early in `@PrePersist`.

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

With the `IDENTITY` strategy, the ID may only be assigned after inserting into the database. Inside `@PrePersist`, **never assume the ID already has a value**.

### 18.1. Do not rely on a DB-generated ID in `@PrePersist`

Wrong:

```java
@PrePersist
void beforeInsert() {
    auditMessage = "Inserted entity " + id.toString();
}
```

If `id == null`, the code throws an error.

### 18.2. `@PostPersist` can observe the ID

`@PostPersist` is a more appropriate milestone for referencing a generated ID per JPA's lifecycle contract. Still, **that is still not after commit**, so do not emit external events just because the ID exists.

### 18.3. Application-generated UUIDs

If the application proactively generates a UUID before persist, `@PrePersist` can see that ID. However, ID generation policy should be defined consistently; do not build listeners that implicitly depend on one provider strategy if you want portability.

## 19. Which fields can a listener modify?

A practical question:

> "Is it allowed to modify entity data inside `@PrePersist` or `@PreUpdate`?"

Callbacks may be used to set **non-relationship persistent state** of the entity being processed, such as timestamps or normalizing strings.

```java
@PrePersist
public void beforePersist(Object entity) {
    if (entity instanceof Product product) {
        product.normalizeSku();
    }
}
```

### 19.1. Appropriate operations

- Setting `createdAt`.
- Setting `updatedAt`.
- Normalizing a scalar field.
- Filling a valid default value.
- Computing a `@Transient` derived value after load.
- Checking a simple invariant on the entity.

### 19.2. Operations to avoid

- Modifying foreign keys/complex relationship graphs.
- Triggering cascading persist/remove on other entities from a callback.
- Querying the database to find another entity.
- Traversing LAZY collections causing N+1 queries.
- Spawning threads or transactions from a listener.
- Calling external systems.
- Failing because an external service is unavailable.

In a portable design, lifecycle callbacks should be **short, synchronous, and predictable**.

### 19.3. Do not use listeners to enforce every business rule

For example, "order has sufficient stock and customer has credit limit remaining" requires reading multiple aggregates and enforcing concurrency control. That belongs in domain service/transaction logic, not a simple `@PreUpdate`.

## 20. Shared listeners should be stateless

A listener instance may be reused by the provider according to its own lifecycle/implementation. Do not store mutable request state in listener fields:

```java
public class UnsafeAuditListener {

    private Long lastProcessedEntityId;

    @PreUpdate
    public void beforeUpdate(Object entity) {
        lastProcessedEntityId = extractId(entity);
    }
}
```

Concurrent invocations can mix state and produce unpredictable behavior.

### 20.1. Stateless design

```java
public class AuditStampListener {

    @PreUpdate
    public void beforeUpdate(Object entity) {
        if (entity instanceof AuditStamped audit) {
            audit.setUpdatedAt(Instant.now());
        }
    }
}
```

All data to process comes from the entity parameter or appropriate immutable configuration. The listener does not retain the entity in an instance field for subsequent callbacks.

### 20.2. Do not hold managed entities in static collections

For example:

```java
static List<Object> pendingAudit = new ArrayList<>();
```

appending on each callback is dangerous:

- Risk of memory leaks.
- Entities can detach or change state.
- Does not reflect commit/rollback.
- Not thread-safe under concurrency.
- Leaks JPA-managed objects outside the persistence context.

If durable audit events are needed, use proper domain events/outbox instead of keeping entities in listener memory.

### 20.3. Dependency injection is an environment detail

Under Jakarta EE/CDI integration, entity listeners may receive injection depending on the environment. In Java SE or other Spring/Hibernate setups, behavior may differ.

Do not write a listener requiring an `@Autowired` field to be populated and assume every JPA provider satisfies it. For portability, keep pure Java logic separate or use DI integration documented and tested for your specific stack.

## 21. Listeners and Bean Validation

JPA can integrate with Bean Validation; an entity may use:

```java
@NotBlank
@Column(nullable = false)
private String reference;
```

A dedicated callback:

```java
@PrePersist
public void beforePersist(Object entity) {
    // ...
}
```

can supplement rules, yet the roles must be distinguished:

| Mechanism | Purpose |
| --- | --- |
| Jakarta Bean Validation `@NotNull`, `@NotBlank`, custom validators | Data constraints per validation groups |
| Database `NOT NULL`, `CHECK`, `UNIQUE` | Protecting data at the DB |
| JPA lifecycle callbacks | Processing logic at entity lifecycle milestones |
| Domain service | Coordinating use cases across entities/transactions |
| Transactions/versioning/locking | Controlling concurrency |

### 21.1. Do not rely on `@PrePersist` alone

If the application updates entities via bulk queries, callbacks do not run per entity, whereas database constraints can still prevent invalid data.

### 21.2. Callback and validation order can matter

If a callback trims a string before persist while Bean Validation checks the string, you must understand your stack's lifecycle/validation integration timing. Do not rely on complex ordering assumptions without integration tests.

### 21.3. Callbacks throwing `RuntimeException`

If a callback detects invalid state and throws an unchecked exception, the persistence operation in the transaction fails and the transaction may be marked for rollback. Do not swallow the error and proceed to commit as though the entity were saved validly.

## 22. Cascades and callback ordering across entities

A `PurchaseOrder` has many `OrderLine`s:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

`em.persist(order)` can cascade persist down to child entities. If both parent and child have listeners, the corresponding callbacks may fire for each entity.

However, distinguish:

- **Listener order for one entity on the same event** follows JPA rules.
- **Callback order across multiple entity instances in a cascade/flush** must not be relied on as an absolute business workflow order.

### 22.1. What not to assume

Do not write:

```text
Parent @PostPersist -> always feeds data to child listener
Child @PrePersist -> always runs after parent has committed
```

The parent may not have committed yet, SQL ordering depends on the provider, ID generation, and cascade strategy. If a child needs parent ID/state, use proper mapping and relationship management in the domain model, not callback ordering as an inter-entity messaging bus.

### 22.2. Do not use callbacks to implement custom cascades

If children must persist alongside a parent, use `CascadeType.PERSIST` intentionally or have the service call `persist()`. Do not write `em.persist(child)` inside the parent's `@PrePersist` expecting portable, recursion-free behavior.

## 23. Listeners and inheritance hierarchies

Suppose:

```text
@MappedSuperclass AbstractDocument
   @EntityListeners(DocumentAuditListener)
       |
       +-- @Entity Invoice
       |       @EntityListeners(InvoiceRulesListener)
       |
       +-- @Entity CreditNote
               @ExcludeSuperclassListeners
               @EntityListeners(CreditNoteRulesListener)
```

Here:

- `Invoice` can receive the listener inherited from AbstractDocument plus Invoice's own listener.
- `CreditNote` excludes the listener inherited from the superclass per `@ExcludeSuperclassListeners` semantics.
- Persistence-unit default listeners form a separate group, handled via `@ExcludeDefaultListeners` when needed.

### 23.1. Do not confuse inherited callback methods with inherited listener classes

**Callback method inside a mapped superclass:**

```java
@MappedSuperclass
public abstract class AbstractDocument {

    @PrePersist
    protected void beforeInsert() {
        // ...
    }
}
```

**Listener class declared on a mapped superclass:**

```java
@MappedSuperclass
@EntityListeners(DocumentAuditListener.class)
public abstract class AbstractDocument {
    // ...
}
```

They are not the same mechanism. `@ExcludeSuperclassListeners` is designed to adjust **inherited listener classes**, not act as a blanket switch erasing all callback methods of the base type.

### 23.2. Overriding callbacks

When a subclass overrides superclass methods, how JPA treats the related callback methods follows specification inheritance and override rules. Do not override a callback just to "stop it from running" without understanding metadata inheritance. When policies diverge, design explicitly with listeners/exclusions or base-class APIs rather than using overrides as an unverified trick.

## 24. Do not confuse entity listeners with Hibernate `EventListener`

In the Hibernate ecosystem, there is also an extended event system with listener types for persist/update/flush/load or collection events. They offer capabilities beyond JPA lifecycle callbacks.

### 24.1. JPA standard

```java
@EntityListeners(MyListener.class)
@PrePersist
@PostLoad
```

These components belong to Jakarta Persistence.

### 24.2. Provider-specific

Hibernate/Event system interfaces, APIs, event types, or service registries **are not part of JPA's standard lifecycle annotations**.

They can be appropriate when deeper hooks into the persistence engine are required, though switching JPA providers may require rewriting them.

### 24.3. When are provider extensions acceptable?

- Need to intercept SQL/bulk/collection events at a level absent from standard JPA.
- Need specialized auditing infrastructure.
- The provider is fixed for the product.
- Integration tests and version dependency documentation are maintained.

Do not call a Hibernate-specific callback a "JPA default listener" if it was registered via provider APIs.

## 25. A complete design: shared auditing and dedicated rules

Suppose a sales module has three entities: `Customer`, `Product`, `PurchaseOrder`.

**Goals:**

- Customer, Product, and PurchaseOrder all have `createdAt` and `updatedAt`.
- PurchaseOrder has its own rule on `reference`.
- AuditEvent does not apply the shared audit policy.
- Email notifications are never sent directly inside callbacks.
- Some batch update operations handle audit columns explicitly because they bypass callbacks.

### 25.1. Suggested Java structure

```text
com.example.audit
    AuditStamped.java
    AuditStampListener.java
    AuditTrackedEntity.java

com.example.orders
    PurchaseOrder.java
    OrderRulesListener.java
    OrderStatus.java

com.example.catalog
    Product.java

com.example.customer
    Customer.java
```

### 25.2. Registration decision

**Option A — per-entity annotations:**

```java
@EntityListeners(AuditStampListener.class)
public class Product implements AuditStamped {
    // ...
}

@EntityListeners(AuditStampListener.class)
public class Customer implements AuditStamped {
    // ...
}

@EntityListeners({
    AuditStampListener.class,
    OrderRulesListener.class
})
public class PurchaseOrder implements AuditStamped {
    // ...
}
```

**Option B — mapped superclass:**

```java
@MappedSuperclass
@EntityListeners(AuditStampListener.class)
public abstract class AuditTrackedEntity
        implements AuditStamped {
    // mapped audit fields
}

@Entity
public class Product extends AuditTrackedEntity {
    // ...
}

@Entity
@EntityListeners(OrderRulesListener.class)
public class PurchaseOrder
        extends AuditTrackedEntity {
    // ...
}
```

**Option C — default listener via XML:**

If the audit policy truly applies to nearly every entity, a default listener can be registered, paired with `@ExcludeDefaultListeners` on exceptions. The listener must then safely ignore entities lacking audit fields.

**Do not activate the same `AuditStampListener` simultaneously across all three avenues on the same entity** without verifying how metadata/lifecycle handles duplicate registration.

### 25.3. Why separate `OrderRulesListener`?

Audit timestamps are a shared technical policy. Checking `PurchaseOrder` reference/status belongs to a specific domain. Because the two responsibilities change for different reasons, keep them in separate listeners or a dedicated domain method.

### 25.4. Complex business rules live in the service

```java
@Transactional
public void confirmOrder(long orderId) {
    PurchaseOrder order =
        orderRepository.findById(orderId).orElseThrow();

    // Load/check inventory, customer status,
    // payment authorization... per use case.

    order.confirm();

    // Write outbox within transaction if needed.
}
```

Do not put inventory checks, payment checks, or calls to other repositories inside PurchaseOrder's `@PreUpdate`.

## 26. Testing dedicated and shared listeners

A unit test invoking a Java method directly verifies the listener's logic, yet does not prove JPA **registered** and **triggered** the listener properly.

Example:

```java
AuditStampListener listener =
    new AuditStampListener();

listener.beforeInsert(new Product(...));
```

only tests that the method executes when called manually; it does not confirm:

- `@EntityListeners` annotation is recognized.
- `orm.xml` was loaded.
- Listener inheritance from a superclass works.
- Exclusion annotations took effect.
- `@PreUpdate` actually fires at flush.
- `@PostLoad` runs when the provider hydrates the entity.

Therefore, integration tests against a real JPA provider are required.

### 26.1. Suggested test matrix

| Scenario | What to verify |
| --- | --- |
| Persist new PurchaseOrder | Both audit listener and OrderRulesListener are called |
| Persist Customer | AuditStampListener runs, OrderRulesListener does not |
| Update Product with persistent changes | `updatedAt` updates per policy |
| Load entity from fresh persistence context | `@PostLoad` callback runs as expected |
| Remove entity | `@PreRemove`/`@PostRemove` if registered |
| Entity without modifications | Do not rely on `@PreUpdate` for side effects |
| Default listener via `orm.xml` | Runs on entities within default scope |
| Entity with `@ExcludeDefaultListeners` | Default listener does not run |
| Subclass with `@ExcludeSuperclassListeners` | Inherited listener is excluded as expected |
| Combining default/superclass/entity listeners | Callback order is right with no unintended effects |
| JPQL bulk UPDATE | Not mistaken for per-entity `@PreUpdate` |
| Transaction rollback after `@PostPersist` | No erroneous external notifications sent |
| Multiple entities in cascade | Do not depend on inter-entity callback order |

### 26.2. Separate persistence contexts when testing load

If a test runs:

```java
Product p1 = em.find(Product.class, 101L);
Product p2 = em.find(Product.class, 101L);
```

in the same EntityManager, `p2` may be the already-managed instance. Do not treat two `find` calls as two independent loads.

To test `@PostLoad` in the proper context:

1. Commit and close the EntityManager that persisted the fixture.
2. Create a separate EntityManager.
3. Call `find()` or a query to load the entity.
4. Verify derived state or test counters appropriately.

Do not infer SQL SELECT counts from callback counts because L1/L2 caching also affects queries.

### 26.3. Testing `@PreUpdate` requires modifying a persistent field

An integration test must change a field mapped by JPA:

```java
tx.begin();

Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("120.00"));

em.flush();

tx.commit();
```

Do not simply load an entity, commit without changing anything, and assert `@PreUpdate` must always run.

### 26.4. Testing XML default listeners

Bootstrap the actual persistence unit containing the mapping file. A test that merely instantiates the listener class manually does not verify that `orm.xml` was included in the metadata.

### 26.5. Testing callback order with a simple trace

You can use a test-scoped trace collector recording markers:

```text
default.prePersist
superclassListener.prePersist
entityListener.prePersist
entityCallback.prePersist
```

Then compare against the expected order for the configuration under test. Avoid global mutable static recorders shared across parallel tests without proper isolation.

## 27. Common pitfalls

### Pitfall 1 — Creating a class with `@PrePersist` and forgetting to register it

A listener class on the classpath **does not automatically apply to every entity**. `@EntityListeners`, mapped superclass registration, or suitable XML metadata is required.

### Pitfall 2 — Confusing in-entity callbacks with listener callbacks

Entity callbacks take no parameters; external listener callbacks take the entity parameter. Do not swap signatures casually.

### Pitfall 3 — Attaching a dedicated listener to every entity

A listener checking `PurchaseOrder.reference` does not fit Product or Customer. Scope listeners properly.

### Pitfall 4 — Confusing a shared listener with a default listener

Registering the same class on multiple entities does not make it a persistence-unit-level default listener.

### Pitfall 5 — Not verifying `orm.xml` is bootstrapped

Having an XML file in the repository without the persistence unit loading that metadata means the listener will not run as expected.

### Pitfall 6 — Registering auditing twice in annotations and XML

A rule can be applied twice or yield hard-to-reason-about configuration. Maintain one clear registration strategy.

### Pitfall 7 — Thinking `@ExcludeDefaultListeners` disables all callbacks

It targets default listeners, not the entire JPA lifecycle.

### Pitfall 8 — Thinking `@ExcludeSuperclassListeners` removes all superclass callbacks

It applies to inherited listener classes; direct callback methods in the hierarchy follow different rules.

### Pitfall 9 — Relying on method names before writing

`beforePersist` is not a magic name. Callbacks are bound via annotations or XML metadata.

### Pitfall 10 — Putting mutable request state in a listener

Providers may manage listener instances in ways that make shared state unsafe under concurrency. Keep listeners stateless.

### Pitfall 11 — Sending email in `@PostPersist`

`@PostPersist` does not guarantee transaction commit succeeds. Emails do not roll back automatically.

### Pitfall 12 — Calling `EntityManager.persist()` from `@PrePersist`

Can cause recursion, provider-specific behavior, and hard-to-control flushes. Orchestration logic belongs in services.

### Pitfall 13 — Iterating LAZY collections in `@PostLoad`

Can trigger extra queries/N+1 or access partially hydrated state.

### Pitfall 14 — Assuming `@PreUpdate` runs on every `save()`

If the entity is not dirty, SQL UPDATE may not occur. Do not rely on callbacks as service invocation counters.

### Pitfall 15 — Assuming `@PrePersist` always has the generated ID

With the IDENTITY strategy, the ID may not be available before insert.

### Pitfall 16 — Assuming callbacks run after commit

Post callbacks are not transaction after-commit events.

### Pitfall 17 — Assuming JPQL bulk update triggers per-entity `@PreUpdate`

Bulk DML does not go through the per-row managed entity lifecycle in that manner.

### Pitfall 18 — Testing listener methods only via manual unit calls

Does not confirm registration, metadata, timing, or provider integration.

### Pitfall 19 — Using listeners as transaction managers

Callbacks do not replace `@Transactional`, `EntityTransaction`, or database constraints.

### Pitfall 20 — Putting all business rules in listeners

Rules requiring multiple repositories, locking/versioning, or external calls belong in application/domain services.

### Pitfall 21 — Mutating foreign keys/relationships from a listener

Can break persistence context consistency and harm portability.

### Pitfall 22 — Editing one subclass and assuming all descendants share the policy

Inheritance, XML metadata, and exclusion annotations must all be evaluated across their proper scope.

### Pitfall 23 — Using listeners to clear or refresh the entire cache

A lifecycle callback is not the place to call `Cache.evictAll()` or `EntityManager.clear()` arbitrarily; it can discard state and cause surprising side effects.

### Pitfall 24 — Failing to distinguish `EntityListener` from Hibernate event SPI

Provider-specific events offer different capabilities, yet are not portable JPA lifecycle callbacks.

## 28. Practice exercises

### Exercise 1 — Dedicated listener

Create `OrderRulesListener` checking that `PurchaseOrder.reference` is non-null and non-blank in `@PrePersist` and `@PreUpdate`.

**Hint:** Use a class with two callback methods, registered via `@EntityListeners(OrderRulesListener.class)` on PurchaseOrder; do not attach it to Product.

### Exercise 2 — Shared auditing

Three entities have `createdAt` and `updatedAt`. Avoid duplicated code.

**Hint:** Create an `AuditStamped` interface and `AuditStampListener`, attaching the listener to those entities or a shared mapped superclass.

### Exercise 3 — Distinguishing default and shared

A listener class with `@PrePersist` is declared on Customer and Product via `@EntityListeners`.

**Question:** Does it automatically run for Invoice?

**Answer:** No, unless Invoice receives the listener via explicit registration, inheritance, or other applicable default metadata.

### Exercise 4 — Default listener via XML

Register `GlobalLifecycleListener` for the entire persistence unit.

**Hint:** Use `orm.xml` under `persistence-unit-defaults/entity-listeners` and verify the persistence unit loads the mapping file.

### Exercise 5 — Exclude default

`AuditEvent` should not run `GlobalLifecycleListener` yet still needs `AuditEventRulesListener`.

**Hint:** `@ExcludeDefaultListeners` together with `@EntityListeners(AuditEventRulesListener.class)`.

### Exercise 6 — Exclude superclass

`SpecialProduct` extends `AuditTrackedEntity` carrying `@EntityListeners(AuditStampListener.class)` but does not want the inherited listener.

**Answer:** Use `@ExcludeSuperclassListeners`; remember it does not automatically exclude direct callback methods in the superclass.

### Exercise 7 — Listener ordering

`@EntityListeners({AuditStampListener.class, OrderRulesListener.class})`.

**Question:** Why shouldn't you reorder them arbitrarily?

**Answer:** If validation relies on timestamps set by the preceding listener, changing order can alter outcomes. Prefer reducing coupling or testing explicitly.

### Exercise 8 — IDENTITY ID

`Order.id` uses `GenerationType.IDENTITY`. A `@PrePersist` listener wants to print the ID.

**Answer:** Do not assume the ID is assigned before insert. `@PostPersist` is a better milestone for reading generated IDs, though still not after commit.

### Exercise 9 — Sending email

Order's `@PostPersist` sends a confirmation email; the transaction later rolls back.

**Answer:** Flawed design. Use an outbox or appropriate after-commit handling.

### Exercise 10 — Bulk update

Execute:

```jpql
UPDATE Product p
SET p.active = false
WHERE p.price < 10
```

**Question:** Does each Product's `@PreUpdate` run?

**Answer:** Do not treat bulk JPQL DML as individual entity lifecycle updates. Maintain audit data explicitly and manage persistence context/cache per strategy.

### Exercise 11 — PostLoad and LAZY collections

`@PostLoad` calls `order.getLines().size()` across 500 orders.

**Answer:** Can trigger N+1 queries and depend on fetch state. Use an intentional projection/fetch plan or avoid reading collections in callbacks.

### Exercise 12 — Stateless listener

A shared listener stores `lastEntityId` in an instance field for the next callback.

**Answer:** Unsafe and unreliable regarding lifecycle and concurrent access. Use only data from the current invocation.

### Exercise 13 — Inheritance

A mapped superclass declares an entity listener and a direct `@PrePersist` method. A subclass applies `@ExcludeSuperclassListeners`.

**Question:** Does it automatically disable both?

**Answer:** Do not assume so; the annotation targets inherited listener classes, whereas callback methods in the hierarchy follow separate rules.

### Exercise 14 — Testing registration

A unit test instantiates `new AuditStampListener()` and calls `beforeInsert(entity)` successfully.

**Question:** Is that sufficient proof that JPA registration is wired correctly?

**Answer:** Not yet. An integration test executing `em.persist()` inside a persistence unit with real metadata is required.

### Exercise 15 — Policy design

An application has 80 entities: 60 need audit timestamps, and 20 system entities do not.

**Hint:** Consider an explicit shared listener or mapped superclass for the 60 entities. An XML default listener fits only when the policy is truly global and exceptions are managed cleanly, avoiding unnecessary overhead on the 20 unrelated entities.

## 29. Self-check questions

**1. How does an entity listener differ from an in-entity callback?**

An in-entity callback is a method on the entity itself; a listener is an external class receiving the entity undergoing the event.

**2. Which annotation registers listener classes on an entity?**

`@EntityListeners`.

**3. Does a listener class with `@PrePersist` automatically apply to every entity?**

No. It must be registered via appropriate metadata.

**4. Can a listener be reused across multiple entities?**

Yes, via multiple `@EntityListeners` registrations or mapped superclass/default metadata.

**5. What is one way to place shared audit fields?**

Use a `@MappedSuperclass` with persistent fields and inherited callbacks or listener registration.

**6. What is the standard way to register a persistence-unit-level default listener?**

`orm.xml` metadata with `persistence-unit-defaults` / `entity-listeners`.

**7. What is `@ExcludeDefaultListeners` used for?**

Excluding default listeners applied to an entity per JPA semantics.

**8. What is `@ExcludeSuperclassListeners` used for?**

Excluding inherited entity listener classes per JPA rules.

**9. Are the two exclude annotations completely identical?**

No. They target two distinct listener groups.

**10. Does an in-entity callback method accept an `Object` parameter?**

No; callback methods placed directly in an entity use a no-argument signature.

**11. What does a callback method in a listener typically receive?**

The entity object undergoing the lifecycle event.

**12. Is naming a method `beforePersist` enough for it to run automatically?**

No. A lifecycle annotation or valid XML metadata is required.

**13. Does `@PostPersist` mean the data is durably committed?**

No.

**14. Should you send emails in `@PostPersist`?**

No when it must be tied to transaction commit; use after-commit/outbox instead.

**15. Does `@PreUpdate` always run on every `service.save()` call?**

No. It depends on the actual update lifecycle, flush, and dirty state.

**16. Does `@PostLoad` run on every `find` call for the same ID within one EntityManager?**

Do not assume so; the persistence context may return an already-managed instance.

**17. Is `@PrePersist` guaranteed to see a generated IDENTITY ID?**

No.

**18. Does a bulk JPQL UPDATE trigger `@PreUpdate` for every row?**

Not under the ordinary managed-entity lifecycle.

**19. Should a callback invoke another repository and open a new transaction?**

No, not for a portable, predictable design; orchestrate in services.

**20. Why should shared listeners be stateless?**

Because instance lifecycle/reuse and concurrent callbacks must not depend on mutable request state.

**21. Does an `AuditStamped` interface map columns automatically?**

No. Entities still need corresponding persistent fields/mappings.

**22. What is `@MappedSuperclass` used for?**

Sharing metadata and state mappings with subclasses, optionally sharing callbacks or listener registrations.

**23. If both a default listener and an entity listener exist, can both run?**

Yes, unless adjusted by exclusions or other metadata.

**24. Why shouldn't multiple listeners have complex interdependencies?**

Because callback ordering turns into a hidden business workflow that is hard to maintain and test.

**25. Can `@EntityListeners` declare multiple classes?**

Yes, via a list of classes in the annotation.

**26. Is the Hibernate event listener SPI the standard JPA `@EntityListeners`?**

No; that is a provider extension.

**27. Does a unit test calling a listener directly prove JPA metadata is loaded?**

No; an integration test through `EntityManager` is needed.

**28. When should you choose a dedicated listener?**

When rules belong to a single entity or a very specific entity group.

**29. When should you choose a shared listener?**

When logic carries the same meaning for multiple entities with a clear shared contract.

**30. When is a default listener worth considering?**

When a policy is genuinely universal across the persistence unit and exceptions are cleanly handled.

## 30. Comprehensive scenario: order and audit system

An application has:

```text
Customer
Product
PurchaseOrder
OrderLine
AuditEvent
OutboxEvent
```

Requirements:

1. Customer, Product, PurchaseOrder, and OrderLine need timestamps.
2. PurchaseOrder must have a valid `reference` before insert/update.
3. AuditEvent and OutboxEvent must not trigger recursion or unwanted timestamp policies from a global audit listener.
4. When an Order is created successfully, the system sends a notification.
5. Bulk status updates on Products must keep audit data accurate.
6. Callbacks must be easy to test and clearly scoped.

### 30.1. Architectural choice

```text
@MappedSuperclass AuditTrackedEntity
   |
   +-- @EntityListeners(AuditStampListener)
   |
   +-- Customer
   +-- Product
   +-- OrderLine
   +-- PurchaseOrder
            |
            +-- @EntityListeners(OrderRulesListener)

AuditEvent
   |
   +-- Do not extend AuditTrackedEntity if inappropriate

OutboxEvent
   |
   +-- Created by the domain service inside the transaction
```

This is **one approach**, not a mandatory structure. If a project dislikes class inheritance, interfaces plus explicit listener registrations can be used instead.

### 30.2. Flow for creating a PurchaseOrder

```text
HTTP POST /orders
        |
        v
Controller validates request
        |
        v
@Transactional OrderService
        |
        +-- Check business rules, inventory, customer
        |
        +-- Create PurchaseOrder
        |
        +-- em.persist(order)
        |       |
        |       +-- @PrePersist AuditStampListener
        |       |
        |       +-- @PrePersist OrderRulesListener
        |
        +-- Persist OutboxEvent
        |
        v
Flush / Commit
        |
        +-- Success:
        |     Outbox dispatcher publishes OrderCreated
        |
        +-- Failure:
              Database transaction rolls back
              No durable outbox event
```

### 30.3. Why does `OrderRulesListener` only check simple rules?

The order has already had complex relationships (customer, inventory, permissions, and transactions) verified by the service. The listener only guards intrinsic invariants such as non-empty `reference`. Do not let the listener call the database to redo the entire service workflow.

### 30.4. Why not send email inside PostPersist?

Because the callback can execute before commit. Writing to the outbox in the same transaction makes notifications depend on the commit outcome far more reliably.

### 30.5. Bulk updating Products

A job:

```jpql
UPDATE Product p
SET p.active = false
WHERE p.discontinued = true
```

must not assume `AuditStampListener.@PreUpdate` will run automatically per Product. The job must update audit columns per policy and handle persistence context/cache synchronization if needed.

### 30.6. Required integration tests at the architectural level

- Persisting Order invokes both audit and rules correctly.
- Persisting Product does not invoke OrderRulesListener.
- Outbox is committed only when the transaction succeeds.
- Excluded entities do not receive unintended default policies.
- Bulk jobs maintain audit fields per policy.
- Providers can be swapped while standard lifecycle metadata retains expected semantics.

## 31. Key takeaways

JPA offers a flexible lifecycle event callback mechanism, yet the most critical factor is **registering at the right scope**:

```java
// Dedicated listener or one of several listeners:
@EntityListeners(OrderRulesListener.class)

// Multiple listeners:
@EntityListeners({
    AuditStampListener.class,
    OrderRulesListener.class
})

// Do not use default listeners:
@ExcludeDefaultListeners

// Do not inherit superclass listeners:
@ExcludeSuperclassListeners
```

For shared needs:

- Attach the same listener class across multiple entities.
- Or use `@MappedSuperclass` to share metadata/registration.
- Or use `orm.xml` to declare a persistence-unit default listener when the policy truly has broad scope.

Principles to uphold:

1. **A listener class does not fire automatically unless registered** via metadata.
2. **Dedicated listeners** fit single-entity rules; **shared listeners** fit multi-entity policies; **default listeners** are broad persistence-unit configurations.
3. **Listener ordering and inheritance** affect behavior; apply `@ExcludeDefaultListeners` and `@ExcludeSuperclassListeners` to the right groups.
4. **In-entity callbacks** have a different signature from listener class callbacks.
5. **Callbacks should be short, stateless, and focused on the entity's own state**, avoiding coordinating multiple entities or transactions internally.
6. **`@PostPersist`/`@PostUpdate`/`@PostRemove` do not mean after commit**; use an outbox or after-commit mechanism for external side effects.
7. **Bulk JPQL/native SQL/external writers do not automatically fire per-entity lifecycle callbacks**; ensure audit consistency on those write paths.
8. **Do not confuse `@PreUpdate` with calling `save()`**; callbacks depend on update lifecycle and flush.
9. **Test registration with a real `EntityManager`**, not just calling listener methods manually in unit tests.
10. **Separate business workflows from persistence callbacks** to avoid hidden ordering dependencies and concurrency bugs.

When used properly, dedicated and shared listeners make JPA code cleaner, less repetitive, more reusable, and easier to manage. When registered too broadly or abused as a transaction/event bus, they produce unpredictable side effects. Design listeners as **small lifecycle hooks with clear contracts**, never as replacements for domain services or transaction managers.
