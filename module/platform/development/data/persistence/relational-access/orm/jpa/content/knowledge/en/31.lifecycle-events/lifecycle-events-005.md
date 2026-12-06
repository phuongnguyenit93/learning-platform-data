# Callback Inheritance, Exclusion, and Ordering Rules

When a JPA entity triggers a lifecycle event—such as `persist`, `update`, `remove`, or `load`—the callback is not necessarily a single method inside that entity class. An application may declare callbacks on the **entity**, a **mapped superclass**, an **entity listener class**, or declare **default listeners** for the entire persistence unit. With inheritance, a simple save operation can trigger an entire chain of methods.

For example, `PurchaseOrder` extends `AuditedEntity`, both having `@PrePersist`; meanwhile, superclass and subclass each register their own listener:

```java
@MappedSuperclass
@EntityListeners(AuditListener.class)
abstract class AuditedEntity {
    @PrePersist
    protected void initializeAuditFields() { /* ... */ }
}

@Entity
@EntityListeners(OrderListener.class)
class PurchaseOrder extends AuditedEntity {
    @PrePersist
    protected void validateOrder() { /* ... */ }
}
```

When `entityManager.persist(order)` is called, callbacks are not invoked randomly. Under Jakarta Persistence rules, **external listeners are invoked before callbacks declared directly on the entity/mapped superclass**, and inherited elements are generally processed **from the most general superclass down to the most specific subclass**. If default listeners exist, they are invoked before entity listeners.

On the other hand, `@ExcludeDefaultListeners` and `@ExcludeSuperclassListeners` exclude **different groups of listeners**, yet neither is a mechanism to turn off all callbacks in superclasses. Overriding a callback method in Java creates yet another kind of change in ordering and outcome.

This lesson explains **callback inheritance, exclusion, and ordering rules** in the **Lifecycle Events** chapter of the **Data Persistence Relational Access ORM JPA** module. Content is based on Jakarta Persistence 3.2 semantics, while highlighting where ordering is not guaranteed portable and which differences matter when using Hibernate or XML metadata.

## 1. What is a lifecycle callback?

A **lifecycle callback** is a method invoked by the JPA provider when an entity passes through a specific event in its persistence lifecycle.

Common standard callback annotations:

| Annotation | General meaning | Key point to remember |
|---|---|---|
| `@PrePersist` | Before putting a new entity under management/persisting per lifecycle | May initialize non-relationship fields |
| `@PostPersist` | After the INSERT/persist operation is synchronized to the DB per provider semantics | Does not mean the entire transaction committed |
| `@PreUpdate` | Before database UPDATE of a modified managed entity | Not forced to run merely because a setter was called |
| `@PostUpdate` | After database UPDATE per lifecycle | May occur during flush, before commit |
| `@PreRemove` | Before the entity is removed | Does not mean DELETE/commit finished |
| `@PostRemove` | After DELETE/removal per lifecycle | Does not guarantee external side effects committed |
| `@PostLoad` | After entity is loaded into context or refreshed | Can trigger when loading from cache/provider, not just direct SQL |

These annotations live in package `jakarta.persistence`. Do not confuse them with Spring callbacks, the Hibernate event system, or custom domain events.

### 1.1. One event can have multiple callbacks

Suppose a `@PreUpdate` event occurs:

```text
DefaultChangeListener.onPreUpdate(...)
         |
         v
SuperclassChangeListener.onPreUpdate(...)
         |
         v
OrderChangeListener.onPreUpdate(...)
         |
         v
AuditedEntity.beforeUpdate()
         |
         v
PurchaseOrder.beforeUpdate()
```

This illustrates a chain with all tiers present; which groups actually appear depends on annotations, XML metadata, and exclusions.

### 1.2. A callback is not a business command

`order.ship()` is a business action called by code. `@PreUpdate` is an event invoked by the provider when the entity is updated. Do not use callbacks to replace all domain rules, because bulk JPQL/native SQL, transaction timing, and relationships can prevent callbacks from firing the way you imagine.

## 2. Three places to declare callbacks

Architecturally, JPA allows callbacks in three positions:

1. **Inside the entity class**.
2. **Inside a mapped superclass** or entity superclass.
3. **Inside an entity listener class** bound via `@EntityListeners` or XML metadata.

Additionally, **default entity listeners** can be configured for the persistence unit via an XML descriptor.

### 2.1. Callback directly inside an entity

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PrePersist;

@Entity
public class CatalogItem {

    @Id
    private Long id;

    private String displayName;

    @PrePersist
    protected void normalizeName() {
        if (displayName != null) {
            displayName = displayName.trim();
        }
    }
}
```

In this form, the callback takes no arguments because it runs **on the entity instance itself**.

### 2.2. Callback inside a mapped superclass

```java
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.PrePersist;
import java.time.Instant;

@MappedSuperclass
public abstract class AuditedEntity {

    private Instant createdAt;

    @PrePersist
    protected void assignCreatedAt() {
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }
}
```

Every applicable entity subclass inherits persistent fields/methods from `AuditedEntity`. The `assignCreatedAt` callback applies to child entities' lifecycles per inheritance rules.

`@MappedSuperclass` **is not an independent `@Entity`**, so you cannot call `em.find(AuditedEntity.class, id)` as you would for a normal entity class. Its role here is sharing mapping/callback logic across the inheritance tree.

### 2.3. Callback inside an entity listener class

```java
import jakarta.persistence.PrePersist;

public class AuditListener {

    public AuditListener() {}

    @PrePersist
    public void beforeInsert(Object entity) {
        System.out.println(
            "About to persist: "
            + entity.getClass().getSimpleName());
    }
}
```

Registration:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;

@Entity
@EntityListeners(AuditListener.class)
public class CatalogItem {
    // ...
}
```

A listener is a separate class whose method receives the entity instance as an argument. One listener class can be reused across multiple entity types when its signature and scope fit.

### 2.4. Method signature differences

| Location | Callback form |
|---|---|
| Entity or mapped superclass | `void method()` |
| Entity listener class | `void method(S entity)`, where `S` is a type compatible with the listened entity |

Examples:

```java
@PreUpdate
protected void onEntityUpdate() {
    // In entity: no parameters
}
```

```java
@PreUpdate
public void onListenerUpdate(PurchaseOrder order) {
    // In listener: receives entity
}
```

If a listener applies to multiple entity classes lacking a common base type, an `Object` parameter may be more suitable. If it listens only to `PurchaseOrder`, using `PurchaseOrder` keeps the code explicit.

## 3. General rule: ordering of callback groups

For **the same lifecycle event**, the order under Jakarta Persistence 3.2 can be remembered as follows:

<escape>1.</escape> **Default entity listeners** in the persistence unit, in XML declaration order.

<escape>2.</escape> **Entity listener classes** across the hierarchy, starting from the most general superclass down to the subclass; listeners at the same level run in their `@EntityListeners({...})` array order.

<escape>3.</escape> **Callback methods directly on the entity and its superclasses**, from the most general superclass down to the most specific entity class.

Diagram:

```mermaid
flowchart TD
    E["A lifecycle event of PurchaseOrder"]
    D["1. Default listeners (XML)\nD1 then D2"]
    A["2a. Base class listeners\nBaseL1 then BaseL2"]
    B["2b. Intermediate class listeners\nMiddleL"]
    C["2c. PurchaseOrder listeners\nOrderL1 then OrderL2"]
    I["3a. Base class callback"]
    J["3b. Intermediate class callback"]
    K["3c. PurchaseOrder callback"]

    E --> D --> A --> B --> C --> I --> J --> K
```

The crucial point is that **all listener groups are processed before the group of direct callbacks declared** in the entity hierarchy—not each superclass running both its listeners and its direct entity callback before moving down to the subclass.

### 3.1. Order does not depend on file or class names

Naming a method `beforePersistA` does not make it run before `beforePersistB`. Under annotation metadata, the order of listeners in the `@EntityListeners` array is what matters.

### 3.2. Do not compare ordering across different event types as one flat list

These rules describe **callbacks for the same event**: e.g., all `@PrePersist` callbacks. There is no simple rule like "every `@PostLoad` always runs before every `@PreUpdate` across all entities" in every transaction; event timing depends on operations, flushes, and association access.

### 3.3. Default listeners may not exist

If the persistence unit configures no default listeners, step 1 is skipped. If superclasses/entities register no listeners, step 2 may be empty. If the entity has no direct callbacks, step 3 may also have no methods.

## 4. Complete inheritance hierarchy example

Build three levels:

```text
AuditedRoot              @MappedSuperclass
    |
    v
BusinessDocument          @MappedSuperclass
    |
    v
PurchaseOrder             @Entity
```

At each level, separate listeners and callbacks can be registered.

### 4.1. Most general superclass

```java
import jakarta.persistence.*;
import java.time.Instant;

@MappedSuperclass
@EntityListeners({
    BaseSecurityListener.class,
    BaseMetricsListener.class
})
public abstract class AuditedRoot {

    private Instant createdAt;

    @PrePersist
    protected void rootBeforePersist() {
        createdAt = Instant.now();
        CallbackTrace.add("entity:AuditedRoot");
    }
}
```

### 4.2. Intermediate superclass

```java
import jakarta.persistence.*;

@MappedSuperclass
@EntityListeners(DocumentListener.class)
public abstract class BusinessDocument
        extends AuditedRoot {

    @PrePersist
    protected void documentBeforePersist() {
        CallbackTrace.add("entity:BusinessDocument");
    }
}
```

### 4.3. Concrete entity

```java
import jakarta.persistence.*;

@Entity
@EntityListeners({
    OrderValidationListener.class,
    OrderMetricsListener.class
})
public class PurchaseOrder extends BusinessDocument {

    @Id
    @GeneratedValue
    private Long id;

    private String orderCode;

    protected PurchaseOrder() {}

    @PrePersist
    protected void orderBeforePersist() {
        CallbackTrace.add("entity:PurchaseOrder");
    }
}
```

In this example, each class has **one `@PrePersist` method**. They have different names and do not override one another.

### 4.4. The listener classes

```java
import jakarta.persistence.PrePersist;

public class BaseSecurityListener {
    public BaseSecurityListener() {}

    @PrePersist
    public void verify(Object entity) {
        CallbackTrace.add("listener:BaseSecurity");
    }
}

public class BaseMetricsListener {
    public BaseMetricsListener() {}

    @PrePersist
    public void track(Object entity) {
        CallbackTrace.add("listener:BaseMetrics");
    }
}

public class DocumentListener {
    public DocumentListener() {}

    @PrePersist
    public void validate(Object entity) {
        CallbackTrace.add("listener:Document");
    }
}

public class OrderValidationListener {
    public OrderValidationListener() {}

    @PrePersist
    public void validate(PurchaseOrder entity) {
        CallbackTrace.add("listener:OrderValidation");
    }
}

public class OrderMetricsListener {
    public OrderMetricsListener() {}

    @PrePersist
    public void record(PurchaseOrder entity) {
        CallbackTrace.add("listener:OrderMetrics");
    }
}
```

The top-level classes above are placed in one code block purely for readability. In a real Java project, `public` classes typically reside in separate source files matching their class names. `CallbackTrace` is an illustrative test helper, not a JPA API.

### 4.5. Without configured default listeners

For the `@PrePersist` event, expect this order:

| Position | Method |
|---:|---|
| 1 | `BaseSecurityListener.verify` |
| 2 | `BaseMetricsListener.track` |
| 3 | `DocumentListener.validate` |
| 4 | `OrderValidationListener.validate` |
| 5 | `OrderMetricsListener.record` |
| 6 | `AuditedRoot.rootBeforePersist` |
| 7 | `BusinessDocument.documentBeforePersist` |
| 8 | `PurchaseOrder.orderBeforePersist` |

**Note:** listeners on `AuditedRoot` run before listeners on `BusinessDocument` and `PurchaseOrder`; however, the direct callback `AuditedRoot.rootBeforePersist` **does not jump in** right after `BaseMetricsListener`. It waits until after the entire listener group.

### 4.6. With default listeners present

If the persistence unit declares two default listeners `DefaultAuditListener` and `DefaultRoutingListener`, they run **before** positions 1 and 2 in the table above, in their XML declaration order.

## 5. Where are default entity listeners declared?

Per Jakarta Persistence 3.2, default entity listeners are declared in the **XML descriptor** inside persistence-unit defaults. These are listener classes applied to entities in the persistence unit unless excluded.

Illustrative `META-INF/orm.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

  <persistence-unit-metadata>
    <persistence-unit-defaults>
      <entity-listeners>
        <entity-listener
            class="example.audit.DefaultAuditListener">
          <pre-persist method-name="onCreate"/>
        </entity-listener>
        <entity-listener
            class="example.audit.DefaultMetricsListener">
          <pre-persist method-name="countCreate"/>
        </entity-listener>
      </entity-listeners>
    </persistence-unit-defaults>
  </persistence-unit-metadata>
</entity-mappings>
```

The example shows only the relevant XML elements; an application must configure schema/version, bootstrap, and mapping file paths for its environment.

### 5.1. Default listener order

Per the XML order:

```text
DefaultAuditListener.onCreate
DefaultMetricsListener.countCreate
```

will run before the entity listeners declared on `AuditedRoot`/`BusinessDocument`/`PurchaseOrder`.

### 5.2. Default listeners and entity listeners have different scopes

`DefaultAuditListener` is selected at the persistence-unit level; `OrderMetricsListener` is selected for a specific entity hierarchy. Therefore, excluding default listeners uses a different annotation from excluding superclass listeners.

### 5.3. XML can alter annotation ordering

`orm.xml` is not only for default listeners. XML mappings can specify entity listener bindings, callback methods, or **override the order** that annotation metadata would normally produce. If runtime order differs from expectations, inspect XML descriptors rather than looking only at `@EntityListeners` in source code.

## 6. Multiple listeners in one annotation: order matters

Declaration:

```java
@EntityListeners({
    NormalizationListener.class,
    ValidationListener.class,
    AuditListener.class
})
```

For the same event, absent XML overrides or other exclusions, the order is:

```text
NormalizationListener
    -> ValidationListener
    -> AuditListener
```

### 6.1. Reordering elements can change behavior

If validation must inspect an already normalized value, placing `NormalizationListener` before `ValidationListener` can matter. Still, **creating strong business dependencies across separate callbacks usually makes designs hard to test**. For critical business operations, an explicit service/domain method may be more appropriate.

### 6.2. Do not declare multiple callbacks for the same event in one class

Per Jakarta Persistence 3.2 rules, **a class must not declare more than one lifecycle callback method for the same event**. To run multiple actions on the same event, combine them inside a single callback method or split them into multiple intentionally ordered listener classes.

Example to avoid:

```java
@PrePersist
void initializeCode() {}

@PrePersist
void initializeTime() {}
```

inside **the same entity class or listener class**.

Solution:

```java
@PrePersist
void prepareForInsert() {
    initializeCode();
    initializeTime();
}
```

or use two separate listener classes in `@EntityListeners({CodeListener.class, TimeListener.class})` if separation is genuinely needed.

### 6.3. One method can participate in multiple events

```java
@PrePersist
@PreUpdate
void normalizeForWrite() {
    // ...
}
```

Designating one method for multiple callback events is valid. However, it runs per **actual event raised by the provider**, not "guaranteed once per transaction".

## 7. Inheriting callbacks from an entity or mapped superclass

Suppose:

```java
@MappedSuperclass
public abstract class TimestampedEntity {

    protected Instant createdAt;

    @PrePersist
    protected void fillTimestamp() {
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }
}

@Entity
public class Invoice extends TimestampedEntity {
    @Id
    private Long id;

    private String invoiceNumber;
}
```

When persisting an `Invoice`, `TimestampedEntity.fillTimestamp` is a callback declared in the hierarchy.

### 7.1. A superclass can be an entity class

Not only `@MappedSuperclass`:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Document {
    @Id
    private Long id;

    @PrePersist
    protected void documentCreated() { /* ... */ }
}

@Entity
public class Invoice extends Document {
    @PrePersist
    protected void invoiceCreated() { /* ... */ }
}
```

In this case, the entity superclass `Document`'s callback runs before `Invoice`'s own callback for the same event, provided it is not overridden.

### 7.2. Most general superclass first

With:

```text
AuditedRoot -> Document -> Invoice
```

corresponding callback methods for an event across the three classes run as:

```text
AuditedRoot callback
    -> Document callback
    -> Invoice callback
```

**After** the relevant entity listener callbacks.

### 7.3. Do not confuse `@MappedSuperclass` with plain Java inheritance

JPA interprets metadata from the mapped superclass/entity hierarchy. An arbitrary Java helper class does not become a mapped superclass merely because an entity `extends` it; callback metadata recognized by the provider must follow mapped-class and annotation/XML rules in the persistence model.

## 8. `@ExcludeDefaultListeners`: excluding default listeners

Annotation:

```java
import jakarta.persistence.ExcludeDefaultListeners;
```

Used on an entity or mapped superclass:

```java
@Entity
@ExcludeDefaultListeners
@EntityListeners(OrderListener.class)
public class PurchaseOrder extends AuditedRoot {
    // ...
}
```

Effect: **do not invoke the persistence unit's default listeners** for that entity and subclasses within its inheritance scope.

It does **not** mean:

- Skipping `OrderListener`.
- Skipping listeners registered on superclasses.
- Skipping direct callback methods inside the entity/superclasses.
- Skipping callbacks for all other events.

### 8.1. Order illustration

Before exclusion:

```text
DefaultAuditListener
BaseSecurityListener
OrderListener
AuditedRoot.@PrePersist
PurchaseOrder.@PrePersist
```

After placing `@ExcludeDefaultListeners` on `PurchaseOrder`:

```text
BaseSecurityListener
OrderListener
AuditedRoot.@PrePersist
PurchaseOrder.@PrePersist
```

Only the default listener group disappears.

### 8.2. Effect on descendants

If `SpecialOrder extends PurchaseOrder`, `PurchaseOrder`'s default-listener exclusion rule also applies to its subclasses. Hence an annotation on a mapped superclass or base entity can affect **more than just one specific entity**.

### 8.3. Use case

A system has `DefaultAuditListener` recording metadata for most entities, yet a special entity has a different audit policy and wants to opt out of the default chain. When applying the annotation, document why so a shared compliance rule is not bypassed accidentally.

## 9. `@ExcludeSuperclassListeners`: excluding listeners from parent classes

Annotation:

```java
import jakarta.persistence.ExcludeSuperclassListeners;
```

Example:

```java
@MappedSuperclass
@EntityListeners({
    BaseSecurityListener.class,
    BaseMetricsListener.class
})
public abstract class AuditedRoot {
    @PrePersist
    protected void rootBeforePersist() { /* ... */ }
}

@Entity
@ExcludeSuperclassListeners
@EntityListeners(OrderListener.class)
public class PurchaseOrder extends AuditedRoot {
    @Id
    private Long id;

    @PrePersist
    protected void orderBeforePersist() { /* ... */ }
}
```

With `@ExcludeSuperclassListeners` on `PurchaseOrder`:

- **Entity listener classes attached to superclass `AuditedRoot`** are excluded from PurchaseOrder's callback chain.
- `OrderListener` attached directly to PurchaseOrder **still runs**.
- Default listeners, unless separately excluded, **still run**.
- Callback method `AuditedRoot.rootBeforePersist` declared directly in the mapped superclass **still runs**.
- Callback method `PurchaseOrder.orderBeforePersist` **still runs**.

This is the easiest distinction to misunderstand in this topic.

### 9.1. Before and after exclusion

**Without the annotation:**

```text
DefaultListener
BaseSecurityListener
BaseMetricsListener
OrderListener
AuditedRoot.rootBeforePersist
PurchaseOrder.orderBeforePersist
```

**With `@ExcludeSuperclassListeners`:**

```text
DefaultListener
OrderListener
AuditedRoot.rootBeforePersist
PurchaseOrder.orderBeforePersist
```

### 9.2. Why is the superclass callback not excluded?

Because `@ExcludeSuperclassListeners` refers to **entity listener classes registered on superclasses**, not **lifecycle callback methods declared directly in the entity/mapped superclass**.

If you want a subclass not to run a callback method from a superclass, that is a problem of **method overriding** or redesigning the callback hierarchy, not the effect of `@ExcludeSuperclassListeners`.

### 9.3. Scope in lower subclasses

If:

```text
AuditedRoot
  -> PurchaseOrder (@ExcludeSuperclassListeners)
      -> SpecialOrder (@EntityListeners(SpecialListener))
```

`SpecialOrder` likewise does not use the listeners excluded from `AuditedRoot` per inherited metadata; `OrderListener` and `SpecialListener` may still apply per attachment rules in the subtree. Excluded listeners do not "automatically come back" just by adding a subclass.

### 9.4. A listener on a superclass can be explicitly re-added via XML

The specification allows XML metadata to bind listener classes explicitly; in certain cases, a listener excluded at the default/superclass level will still apply if **explicitly listed** for the entity/mapped superclass. Thus inspect effective metadata when XML is present rather than guessing solely from source annotations.

## 10. Combining both exclusion annotations

An entity may need **neither default listeners** nor **listeners declared on superclasses**:

```java
@Entity
@ExcludeDefaultListeners
@ExcludeSuperclassListeners
@EntityListeners(SpecialOrderListener.class)
public class SpecialOrder extends AuditedRoot {

    @Id
    private Long id;

    @PrePersist
    protected void beforeCreate() {
        // Direct callback of the entity
    }
}
```

For a `@PrePersist` event, if the superclass has `rootBeforePersist()`, the remaining callback order is typically:

```text
SpecialOrderListener.@PrePersist
AuditedRoot.rootBeforePersist
SpecialOrder.beforeCreate
```

**The two excluded groups** are:

1. Default listeners from the persistence unit.
2. Entity listener classes declared on superclasses.

**Not excluded**:

1. `SpecialOrder`'s own entity listener class.
2. Callback methods declared on `AuditedRoot` unless overridden.
3. Callback methods declared on `SpecialOrder`.

### 10.1. Short comparison table

Assuming the base chain:

```text
D = Default listener
S = Superclass listener
E = Entity's own listener
B = Base direct callback
C = Child direct callback

No exclusion:                D -> S -> E -> B -> C
@ExcludeDefaultListeners:    S -> E -> B -> C
@ExcludeSuperclassListeners: D -> E -> B -> C
Both annotations:                 E -> B -> C
```

This table applies to the **one superclass, one entity** example; deeper inheritance trees can have additional listeners at multiple levels plus XML metadata, yet the grouping logic remains the same.

### 10.2. Why is there no `@ExcludeSuperclassCallbacks`?

The standard annotations above only provide mechanisms to exclude listener groups. For callback methods declared directly in entities/mapped superclasses, use Java/JPA **inheritance/override rules** or change the design; do not invent annotation names that do not exist in the standard.

### 10.3. Be careful with shared base entities

Putting `@ExcludeDefaultListeners` on a mapped superclass with dozens of child entities can cause **every descendant in that branch** to skip default auditing. When reviewing changes, check impact across the whole hierarchy, not just the modified entity.

## 11. Overriding a callback method in a subclass

JPA allows a subclass to **override an inherited callback method for the same event type**. When that callback is overridden, **the overridden superclass method is not automatically invoked additionally** under callback inheritance rules.

Example:

```java
@MappedSuperclass
public abstract class AuditedRoot {

    @PrePersist
    protected void prepareCreate() {
        System.out.println("base prepare");
    }
}

@Entity
public class SpecialOrder extends AuditedRoot {
    @Id
    private Long id;

    @Override
    @PrePersist
    protected void prepareCreate() {
        System.out.println("special prepare");
    }
}
```

For a `@PrePersist` event on `SpecialOrder`, **there are not two independent callback methods** `AuditedRoot.prepareCreate` and `SpecialOrder.prepareCreate` called sequentially by JPA. The subclass overrode the inherited method.

### 11.1. What if you want to keep the superclass's work?

Inside the overriding method, you can intentionally call `super`:

```java
@Override
@PrePersist
protected void prepareCreate() {
    super.prepareCreate(); // Called via Java, not a separate JPA callback
    System.out.println("special prepare");
}
```

Then the base code runs due to an **explicit Java call**, not because the provider dispatches an extra independent callback for the overridden method.

### 11.2. When you want both base and child to be two separate callbacks

Instead of overriding:

```java
@MappedSuperclass
public abstract class AuditedRoot {
    @PrePersist
    protected void initializeCommonFields() { /* ... */ }
}

@Entity
public class SpecialOrder extends AuditedRoot {
    @Id
    private Long id;

    @PrePersist
    protected void validateSpecialFields() { /* ... */ }
}
```

The two methods have different names and do not override; the order is **base callback then child callback**, after all applicable listener classes have run.

### 11.3. Why use `@Override` and explicit callback annotations?

Method-level annotations in Java do not behave like `@Inherited` on type annotations. When a subclass intentionally replaces a callback, writing both `@Override` and `@PrePersist` makes behavior clear to readers; do not rely on an unannotated method with the same name and guess how a JPA provider will treat it.

### 11.4. Overloading is not overriding

```java
protected void prepareCreate() {}
protected void prepareCreate(String source) {}
```

Two different signatures constitute overloading, not overriding. A direct callback on an entity must take **no parameters**, so `prepareCreate(String source)` is not a valid entity callback if annotated with `@PrePersist`.

### 11.5. Private methods on a superclass

In Java, `private` methods are not overridden in the normal Java sense. If a superclass and subclass have `private` methods with the same name, do not assume they form an override relationship based purely on the name string. To build a clear callback hierarchy, prefer `protected` with distinct names or explicit overrides per contract; avoid designs requiring guesswork about reflection behavior.

## 12. Overriding entity listener methods is a separate concern

Besides callbacks inside entities, an **entity listener class** can have its own Java inheritance tree:

```java
public class BaseListener {
    @PreUpdate
    public void beforeUpdate(Object entity) {
        System.out.println("base listener");
    }
}

public class SpecializedListener extends BaseListener {
    @Override
    @PreUpdate
    public void beforeUpdate(Object entity) {
        System.out.println("specialized listener");
    }
}
```

When `SpecializedListener` is registered, you must consider callback method inheritance/override rules for that **individual** listener class, rather than confusing it with two listener classes `@EntityListeners({BaseListener.class, SpecializedListener.class})`.

### 12.1. Two cases to distinguish

**Case A — One registered listener inherits a callback method:**

```java
@EntityListeners(SpecializedListener.class)
```

The provider receives that listener class and its applicable callback methods per inheritance/override semantics.

**Case B — Two separate registered listeners:**

```java
@EntityListeners({
    BaseListener.class,
    SpecializedListener.class
})
```

This is a list of **two registered listener classes**, each processed according to its own metadata. Do not treat them as "one listener inheritance chain" and automatically assume only one callback runs; if only one listener is desired, register only the appropriate type.

### 12.2. Avoid duplicate behavior from redundant registration

If `BaseListener` and `SpecializedListener` perform the same audit side effect, registering both can cause duplicate effects. Design each listener's responsibility independently and test the invocation sequence on your target provider.

## 13. Inheriting listeners across multiple levels and intermediate exclusion

Consider the tree:

```text
AuditedRoot
  @EntityListeners(RootListener)
     |
     v
BusinessDocument
  @EntityListeners(DocumentListener)
     |
     v
PurchaseOrder
  @ExcludeSuperclassListeners
  @EntityListeners(OrderListener)
     |
     v
SpecialOrder
  @EntityListeners(SpecialListener)
```

For `PurchaseOrder`:

```text
RootListener       -- excluded
DocumentListener   -- excluded
OrderListener      -- included
```

For `SpecialOrder`:

```text
RootListener       -- excluded by inherited rule
DocumentListener   -- excluded by inherited rule
OrderListener      -- included
SpecialListener    -- included
```

Default listeners still apply unless excluded separately. Direct callback methods on `AuditedRoot` and `BusinessDocument` can still run.

### 13.1. Do not read `@ExcludeSuperclassListeners` as "erase everything above"

It stops **inherited entity listener classes** from the hierarchy above the annotation point; it does not erase Java inheritance or JPA-mapped fields, methods, or direct callbacks.

### 13.2. When XML explicitly rebinds a listener

The specification allows binding listeners via XML. If a previously excluded listener is explicitly listed for an entity or mapped superclass, effective configuration can bring that listener back per XML rules. Thus the final truth is **effective listener metadata**, not just the annotations in a single file.

### 13.3. Extending an inheritance tree requires regression tests

Inserting a mapped superclass between two classes or moving `@EntityListeners` from one class to another can alter ordering and excluded groups. That is a behavior change potentially critical to auditing/validation, even if the public entity API remains identical.

## 14. Class inheritance does not mean cascade order across entities

This is a crucial boundary:

- **Callback ordering along the inheritance hierarchy** of *one entity instance* is specified.
- **Callback ordering between a parent entity and related child entities during cascade** is not strictly specified in the same way.

Example:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderItem> items;

    @PrePersist
    protected void prePersistOrder() {
        System.out.println("order pre");
    }
}

@Entity
public class OrderItem {

    @Id
    private Long id;

    @ManyToOne
    private PurchaseOrder order;

    @PrePersist
    protected void prePersistItem() {
        System.out.println("item pre");
    }
}
```

When persisting an order and cascading persist to items, **do not rely on an absolute portable order** such as:

```text
Order @PrePersist
Item 1 @PrePersist
Item 2 @PrePersist
```

or the reverse. Jakarta Persistence lets the provider determine callback ordering relative to cascaded lifecycle events on related entities.

### 14.1. Why does this matter?

If `OrderItem.@PrePersist` expects a temporary variable initialized earlier by `PurchaseOrder.@PrePersist`, the logic can depend on an unguaranteed order.

Better approach:

```java
Order order = factory.create(...);
order.assignItems(...);
repository.persist(order);
```

Initialize invariants in the domain/factory/service **before calling persist**, rather than building fragile dependencies between lifecycle callbacks of multiple entity instances.

### 14.2. Element order in a `List` is not portable callback order

`items` being a Java `List` does not guarantee JPA cascades `@PrePersist` across items at indices 0, 1, 2 across every provider and mapping. Those are two separate layers of rules.

## 15. The spec defines order within one event, not across a whole transaction

A transaction might do:

```text
persist A
persist B
find C
update D
remove E
flush
commit
```

Different callbacks may occur:

- Immediately on `persist`/`remove` per event semantics.
- When the provider flushes SQL INSERT/UPDATE/DELETE.
- After an entity is loaded/refreshed.
- At points depending on ID generation, flush mode, and provider.

Hence, from "default listeners before superclass listeners", you cannot deduce a global order across all entities and events in a transaction.

### 15.1. Order of `@PrePersist` and `@PostPersist`

`@PrePersist` is called during the persist lifecycle; `@PostPersist` is called after the corresponding database insert. Never assume `@PostPersist` means "the transaction committed successfully". If a callback sends email or hits an external system right then, the transaction can still roll back later.

### 15.2. `@PreUpdate`/`@PostUpdate` depend on actual SQL UPDATE

```java
Product product = em.find(Product.class, 101L);
product.setName(product.getName());
```

If the provider detects no persistent state change and generates no UPDATE, do not assume `@PreUpdate`/`@PostUpdate` still run. Even modifying a to-many relation or collection membership may cause the provider to issue other DML without a database UPDATE on the parent row.

### 15.3. `@PostLoad` does not mean every `find` re-runs it

The initial load into the persistence context can raise `@PostLoad`. However:

```java
Product a = em.find(Product.class, 101L);
Product b = em.find(Product.class, 101L);
```

the second `find` may return the same managed instance in L1, with no new load event. Do not design a counter like "increment by one per `find` call" inside `@PostLoad`.

### 15.4. Providers can flush before a query

With `FlushModeType.AUTO`, a JPQL query may cause pending changes to flush so the query sees the required state, depending on the provider/query. That can cause `@PreUpdate` to occur **before the method executing the query returns**, contrary to expecting "only at commit".

## 16. Overriding is not excluding an entire parent callback group

Distinguish three operations:

| What do you want? | Mechanism | Consequence |
|---|---|---|
| Do not run persistence-unit default listeners | `@ExcludeDefaultListeners` | Excludes default group; superclass/entity groups still follow rules |
| Do not run listeners registered on superclasses | `@ExcludeSuperclassListeners` | Does not exclude direct callback methods on superclasses |
| Do not run an inherited callback implementation with the same method/signature | Override the callback method | Overridden super implementation is not auto-invoked by provider |
| Run both base and child callbacks independently | Declare two differently named callback methods | Base before child, after listener classes |
| Add a dedicated listener on a subclass | `@EntityListeners(SubListener.class)` | Added to the listener chain per hierarchy |
| Adjust defaults/callback order via metadata | XML descriptor | Effective metadata can override annotation order |

### 16.1. An anti-pattern

```java
@MappedSuperclass
public class AuditedRoot {
    @PrePersist
    protected void fillAudit() {
        // CreatedAt
    }
}

@Entity
@ExcludeSuperclassListeners
public class Payment extends AuditedRoot {
    // Developer thought fillAudit would not run.
}
```

Wrong because `fillAudit` is a **direct callback method on the mapped superclass**, not an entity listener class attached to the superclass.

### 16.2. An appropriate fix

If only a few entities need to skip audit initialization, instead of hard-to-maintain empty overrides, you can:

- Extract an auditing listener so the proper group can be excluded.
- Separate base classes along domain semantics.
- Create a strategy/service factory initializing audit metadata per use case.
- Use explicit overrides when genuinely changing callback behavior, backed by integration tests.

Choose a design that clarifies **business intent** rather than just hacking around "how to turn off a callback".

## 17. Valid callback method signatures

Jakarta Persistence 3.2 specifies:

### 17.1. Inside an entity/mapped superclass

```java
@PrePersist
protected void beforeInsert() {
    // no args
}
```

Returns `void`, no parameters.

### 17.2. Inside a listener class

```java
@PrePersist
public void beforeInsert(PurchaseOrder order) {
    // one entity parameter
}
```

Returns `void`, one parameter of a type compatible with the callback target entity.

### 17.3. Visibility and modifiers

Callback methods can be `public`, `protected`, package-private, or `private`, yet **must not be `static` or `final`** per the specification.

Invalid examples:

```java
@PrePersist
public static void beforeInsert() {}
```

```java
@PrePersist
public final void beforeInsert() {}
```

```java
@PrePersist
public boolean beforeInsert() {
    return true;
}
```

In the last example, the return type is not `void`.

### 17.4. Entity listener constructor

Jakarta Persistence 3.2 requires entity listener classes to have a **public no-argument constructor**. In a Jakarta EE environment with CDI enabled, listener classes may also use CDI dependency injection per environment conditions/capabilities, yet do not assume an arbitrary listener will be constructed by the Spring container simply because it carries `@Component`.

### 17.5. Signatures tied to class hierarchies

A listener method taking `PurchaseOrder` cannot automatically be used for unrelated entities lacking a compatible type relationship. A generic listener can take `Object`; when operating on shared fields, use an interface or mapped superclass as the parameter type per spec.

## 18. Callbacks are not the place for arbitrary `EntityManager` calls

Some tempting tasks to put in a callback:

```java
@PrePersist
void beforeCreate() {
    entityManager.persist(other);
    repository.findBySomething(...);
}
```

In portable JPA applications, **do not** invoke `EntityManager` or query operations, access other entity instances, or modify relationships inside a callback. Doing so can cause:

- Reentrancy and flush recursion.
- Inconsistent persistence context state.
- Provider-specific behavior.
- N+1 or unexpected SQL emission.
- Additional unpredictable lifecycle callback invocations.
- Cascade loops and hard-to-control ordering.

The specification permits callbacks to modify **non-relationship state of the entity itself**. Use callbacks for small, deterministic, independent work.

### 18.1. Relatively suitable tasks

Examples:

- Setting `createdAt` when null in `@PrePersist`.
- Setting `updatedAt` in `@PreUpdate`.
- Simple string normalization.
- Checking simple local invariants and throwing unchecked exceptions on failure.
- Initializing transient derived fields after `@PostLoad`.

### 18.2. Tasks to consider avoiding

- Sending emails, webhooks, or JMS messages requiring "send only after commit".
- Calling external HTTP APIs assuming rollback can undo side effects.
- Querying multiple repositories to decide cross-entity invariants.
- Adding/removing other entities in the same persistence context.
- Modifying bidirectional relationships and complex cascade graphs.
- Relying on callback ordering across other child entities.

### 18.3. What if you really need audit/outbox?

For strong business auditing, use service/transaction boundaries, database constraints, an outbox, or a well-tested persistence event integration. Do not assume `@PostPersist` is called after the transaction commits.

## 19. Callback throws an exception: the chain stops

Jakarta Persistence allows lifecycle callbacks to throw unchecked/runtime exceptions.

Example:

```java
public class ValidationListener {

    @PrePersist
    public void validate(PurchaseOrder order) {
        if (order.getOrderCode() == null) {
            throw new IllegalArgumentException(
                "Order code is required");
        }
    }
}
```

When a callback throws a runtime exception:

- Subsequent callbacks in the same chain **are not invoked**.
- If the callback runs inside an active transaction joined by the persistence context, the transaction is marked for rollback per standard semantics.
- The application must handle errors at the transaction boundary; do not treat earlier callbacks having run as "saved successfully".

### 19.1. Example of a truncated chain

```text
DefaultListener                  OK
BaseSecurityListener            throws RuntimeException
OrderListener                   NOT CALLED
AuditedRoot.@PrePersist         NOT CALLED
PurchaseOrder.@PrePersist       NOT CALLED
```

### 19.2. Do not use exceptions for "skip callback yet still commit" logic

Throwing an exception is not equivalent to "skip this listener and run the rest". It carries strong failure/rollback semantics. To selectively skip work inside a callback, use an explicit condition or an appropriate exclusion configuration.

### 19.3. Rollback does not undo side effects outside the database

If DefaultListener already sent an email and then BaseSecurityListener throws an error, the database transaction may roll back yet the email cannot be recalled. That is another reason to avoid non-DB side effects in lifecycle callbacks.

## 20. XML mapping and annotation metadata: where does actual order come from?

In addition to `@EntityListeners`, JPA allows `orm.xml` to:

- Declare default listeners.
- Bind entity listener classes to entities or mapped superclasses.
- Select callback methods using XML elements `pre-persist`, `post-load`, etc.
- Supplement or override ordering/bindings per metadata rules.
- Exclude default/superclass listeners via the corresponding XML elements.

Example showing listeners for an entity:

```xml
<entity class="example.order.PurchaseOrder">
  <entity-listeners>
    <entity-listener class="example.audit.XmlValidationListener">
      <pre-persist method-name="onCreate"/>
    </entity-listener>
    <entity-listener class="example.audit.XmlMetricsListener">
      <pre-persist method-name="recordCreate"/>
    </entity-listener>
  </entity-listeners>
</entity>
```

This snippet is an excerpt inside a complete `entity-mappings` document, not a standalone runnable XML file.

### 20.1. XML exclusion

```xml
<entity class="example.order.SpecialOrder">
  <exclude-default-listeners/>
  <exclude-superclass-listeners/>
</entity>
```

These elements express the intents matching `@ExcludeDefaultListeners` and `@ExcludeSuperclassListeners` per metadata rules.

### 20.2. Why inspect XML when debugging?

A class:

```java
@EntityListeners({A.class, B.class})
class PurchaseOrder { ... }
```

looks as if it will call A before B. Yet if effective XML metadata overrides/binds listeners differently, runtime ordering may differ. In legacy systems using `orm.xml` or multiple modules, code reviews inspecting only annotations can miss this.

### 20.3. Do not treat package names as ordering

A class in `example.audit` does not inherently run before a class in `example.sales`. Order comes from metadata tiers and listener registration positions, not classpath or package order.

### 20.4. Identify the Jakarta Persistence version

This lesson uses Jakarta Persistence **3.2** rules. Future releases or proposals may extend how default listeners or callback types are registered. When upgrading spec/provider versions, inspect the effective version and migration notes rather than applying draft behavior to an application running 3.2.

## 21. Practical audit example with callback inheritance

A common use case is automatically setting `createdAt` and `updatedAt` across many entities.

### 21.1. Shared mapped superclass

```java
package example.audit;

import jakarta.persistence.*;
import java.time.Instant;

@MappedSuperclass
@EntityListeners(ChangeAuditListener.class)
public abstract class TimestampedEntity {

    @Column(name = "created_at", nullable = false,
            updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @PrePersist
    protected void beforeInsert() {
        Instant now = Instant.now();
        if (createdAt == null) {
            createdAt = now;
        }
        updatedAt = now;
    }

    @PreUpdate
    protected void beforeUpdate() {
        updatedAt = Instant.now();
    }

    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
}
```

These are two callbacks for **different event types** in the same class, which is valid. The methods modify only non-relationship fields of the entity.

### 21.2. Dedicated listener for audit information

```java
package example.audit;

import jakarta.persistence.*;

public class ChangeAuditListener {

    public ChangeAuditListener() {}

    @PrePersist
    public void beforeCreate(Object entity) {
        // Example: write lightweight diagnostics to a suitable sink.
        // Avoid EntityManager/query operations here.
    }

    @PreUpdate
    public void beforeChange(Object entity) {
        // Example: in-memory unit-of-work statistics.
    }
}
```

### 21.3. Subclass entity adding dedicated checks

```java
package example.order;

import example.audit.TimestampedEntity;
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@EntityListeners(OrderValidationListener.class)
public class PurchaseOrder extends TimestampedEntity {

    @Id
    @GeneratedValue
    private Long id;

    private String orderCode;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {}

    @PrePersist
    protected void prepareOrder() {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalStateException(
                "Order code is required");
        }
    }

    public String getOrderCode() { return orderCode; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
```

`OrderValidationListener` may contain:

```java
package example.order;

import jakarta.persistence.PrePersist;

public class OrderValidationListener {
    public OrderValidationListener() {}

    @PrePersist
    public void validate(PurchaseOrder order) {
        if (order.getTotalAmount() == null
                || order.getTotalAmount().signum() < 0) {
            throw new IllegalArgumentException(
                "Total amount must not be negative");
        }
    }
}
```

### 21.4. `@PrePersist` order

Without default listeners:

```text
1. ChangeAuditListener.beforeCreate
2. OrderValidationListener.validate
3. TimestampedEntity.beforeInsert
4. PurchaseOrder.prepareOrder
```

If a `DefaultListener` is configured, it precedes **step 1**.

### 21.5. `@PreUpdate` order

Because `OrderValidationListener` only has `@PrePersist`, for `@PreUpdate`:

```text
1. ChangeAuditListener.beforeChange
2. TimestampedEntity.beforeUpdate
```

`PurchaseOrder.prepareOrder` **does not run** on update because it is annotated only with `@PrePersist`. To validate on updates as well, add `@PreUpdate` to the appropriate callback or place validation in the domain/service layer and Bean Validation.

### 21.6. Limitations of this example

- `Instant.now()` inside callbacks ties timestamps to the application clock. If a consistent shared clock is needed, design a suitable clock abstraction or database timestamp policy.
- `@PreUpdate` applies only to actual database UPDATEs of the entity; changing children without updating the parent row may not bump `updatedAt`.
- Do not rely on callbacks to update entity state if updates occur via bulk JPQL or native SQL.
- Audit callbacks should not emit emails/events externally before commit.
- The sample code focuses on explaining callback chains, not a full compliance-grade auditing solution.

## 22. When a subclass wants different auditing without losing base timestamps

Suppose `ExternalOrder` does not use `TimestampedEntity`'s `ChangeAuditListener`, yet still needs `createdAt`/`updatedAt` set by the base callback.

Design:

```java
@Entity
@ExcludeSuperclassListeners
@EntityListeners(ExternalOrderListener.class)
public class ExternalOrder extends TimestampedEntity {

    @Id
    private Long id;

    private String partnerReference;

    @PrePersist
    protected void validatePartnerReference() {
        if (partnerReference == null
                || partnerReference.isBlank()) {
            throw new IllegalArgumentException(
                "Missing partner reference");
        }
    }
}
```

For `@PrePersist`:

```text
ExternalOrderListener.callback
TimestampedEntity.beforeInsert
ExternalOrder.validatePartnerReference
```

`ChangeAuditListener` is excluded because it is a listener declared on the superclass. Yet `TimestampedEntity.beforeInsert` still runs because it is a **direct callback**.

### 22.1. What if you want to keep the base audit listener but exclude defaults?

Use:

```java
@ExcludeDefaultListeners
@EntityListeners(ExternalOrderListener.class)
```

Then `ChangeAuditListener` from `TimestampedEntity` still applies.

### 22.2. What if you want NOT to run the base timestamp callback?

`@ExcludeSuperclassListeners` is not enough. You must reshape the hierarchy or intentionally override the callback:

```java
@Override
@PrePersist
protected void beforeInsert() {
    // Intentionally omit super.beforeInsert().
    // Must ensure createdAt/updatedAt are managed
    // by another schema-compatible mechanism.
}
```

This can violate NOT NULL columns unless the subclass initializes timestamps another way. Therefore **empty overrides** just to suppress behavior are usually hard to maintain; designing base classes with clear responsibilities is better.

## 23. When does a callback run multiple times?

Some developers write:

```java
@PostLoad
protected void afterLoad() {
    loadCounter++;
}
```

and expect the callback to run exactly once over an entity's entire lifetime across the application. That is incorrect:

- An entity can be loaded in many different persistence contexts.
- `EntityManager.refresh` can trigger `@PostLoad` again.
- An L2 cache hit can still produce a materialization/load event into a fresh context.
- A managed entity already in L1 returned by `find` normally does not produce a new load event.

Hence `@PostLoad` must be designed to be **idempotent or at least independent of single-invocation guarantees across the system**.

### 23.1. Do not accumulate values on every PostLoad

Wrong:

```java
@PostLoad
void init() {
    derivedAmount = derivedAmount.add(baseAmount);
}
```

If called multiple times, the derived value accumulates erroneously. Better:

```java
@PostLoad
void init() {
    derivedAmount = calculateFromCurrentState();
}
```

where `calculateFromCurrentState()` recomputes from current state rather than accumulating onto stale state from a previous callback.

### 23.2. Listeners using counters must distinguish transaction state

Recording metrics to an in-memory counter can persist even when the DB transaction rolls back. That may suit **attempt counts**, but does not necessarily reflect **successfully committed records**. To count commits, tie instrumentation to transaction outcomes.

## 24. Cases where callbacks do not run automatically

Inheriting callback metadata only matters **when a relevant lifecycle event actually occurs**.

### 24.1. Bulk JPQL UPDATE

```java
int affected = em.createQuery(
        "update PurchaseOrder o " +
        "set o.status = :newStatus " +
        "where o.status = :oldStatus")
    .setParameter("newStatus", OrderStatus.ARCHIVED)
    .setParameter("oldStatus", OrderStatus.CANCELLED)
    .executeUpdate();
```

Bulk JPQL UPDATE does not traverse each managed entity through the ordinary lifecycle. So do not expect:

```text
DefaultUpdateListener
SuperclassUpdateListener
PurchaseOrder.@PreUpdate
PurchaseOrder.@PostUpdate
```

to run for each bulk-updated row. Handle auditing, version increments, and cache/persistence-context consistency explicitly for bulk operations if required by the business.

### 24.2. Bulk JPQL DELETE

```java
em.createQuery(
        "delete from PurchaseOrder o " +
        "where o.status = :status")
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

Do not expect `@PreRemove`/`@PostRemove`/`CascadeType.REMOVE` to run per managed entity as with `em.remove(order)`.

### 24.3. Native SQL/JDBC UPDATE

```sql
UPDATE purchase_orders
SET status = 'ARCHIVED'
WHERE status = 'CANCELLED';
```

Database queries outside the entity lifecycle do not automatically fire Java entity callbacks.

### 24.4. Relationship change without parent row change

Adding an `OrderItem` may only INSERT the child row in the database. Do not assume `PurchaseOrder.@PreUpdate` will run if the parent row is not updated. To recalculate totals or audit the parent on child changes, use domain services/aggregate commands or another appropriate mechanism.

### 24.5. A setter does not guarantee an UPDATE

```java
order.setStatus(order.getStatus());
```

If the provider sees persistent state is unchanged, it may emit no SQL UPDATE and no `@PreUpdate`. Do not use lifecycle callbacks to count setter invocations.

### 24.6. Constraints/validation outside lifecycle callbacks

Database CHECK, UNIQUE, FK, JPA Bean Validation, and application service validations are distinct mechanisms. A row written via bulk/native SQL can bypass Java callbacks while remaining subject to database constraints. Conversely, a callback succeeding does not guarantee database commit will succeed.

## 25. Bean Validation and lifecycle callbacks

Jakarta Persistence integrates with Bean Validation on appropriate events such as persist/update/remove when configured on the provider. Example:

```java
@Entity
public class Product {
    @Id
    private Long id;

    @NotBlank
    private String name;

    @PrePersist
    void normalize() {
        if (name != null) {
            name = name.trim();
        }
    }
}
```

Annotations like `@NotBlank` belong to Jakarta Validation. However, do not conflate:

- `@PrePersist` is a lifecycle callback.
- Bean Validation is a validation framework integrated at persistence lifecycle points.
- Database NOT NULL/CHECK are RDBMS constraints.

If an application depends on exact ordering between the validation framework, custom callbacks, and flush behavior, verify the contract of your Jakarta Persistence version and actual provider/integration. This callback ordering lesson covers **ordering among lifecycle callbacks**, not an ordering promise across all validators and database triggers.

### 25.1. Callbacks can normalize state before persistence

Normalizing non-relationship fields in `@PrePersist` can be valid, yet if the logic represents an important business invariant, checking it in domain/service code and Bean Validation catches errors earlier before persistence is invoked.

### 25.2. Do not call repositories from a validator/listener to avoid reentrancy loops

A callback issuing a query to verify uniqueness can be non-portable and trigger recursive flushes/queries. For uniqueness, rely on database UNIQUE constraints for enforcement; optionally add an application pre-check for UX while handling commit-time races.

## 26. Listeners with CDI or dependency injection

Entity listeners often want dependencies such as a clock, tenant context, or audit metadata provider.

### 26.1. Jakarta EE and CDI

In a Jakarta EE environment with CDI enabled, JPA listener classes can be managed/injected by CDI per environment rules. That is a container integration capability; **do not assume every plain Java SE JPA bootstrap performs CDI injection automatically**.

### 26.2. Spring/Hibernate

In Spring Boot + Hibernate, certain integrations can inject into listeners via bean container/provider-specific mechanisms. Yet an arbitrary class written as:

```java
@Component
public class AuditListener {
    @Autowired
    private AuditService service;
}
```

must not be blindly assumed Spring-managed across all JPA providers/versions. Verify the actual integration and avoid service/query side effects in callbacks.

### 26.3. Default listeners from XML can create broad coupling

A default listener applied to every entity may clash with entity types lacking fields the listener expects. Use explicit interfaces/metadata or design safe generic listeners. When a default listener throws an exception, many entity operations can be disrupted.

### 26.4. Thread safety

Listener instances can be reused across operations by the provider per implementation. Do not place per-entity mutable state in instance fields without synchronization/context management; do not assume a fresh listener instance is created per entity event.

## 27. Using a test trace to observe ordering clearly

A simple learning technique is recording event names into a list **only during integration tests**. Avoid `System.out` as a production auditing mechanism.

### 27.1. Trace helper for tests

```java
package example.test;

import java.util.ArrayList;
import java.util.List;

public final class CallbackTrace {

    private static final ThreadLocal<List<String>> EVENTS =
        ThreadLocal.withInitial(ArrayList::new);

    private CallbackTrace() {}

    public static void add(String event) {
        EVENTS.get().add(event);
    }

    public static List<String> snapshot() {
        return List.copyOf(EVENTS.get());
    }

    public static void reset() {
        EVENTS.get().clear();
    }

    public static void remove() {
        EVENTS.remove();
    }
}
```

`ThreadLocal` avoids mixing traces across threads in simple synchronous tests. It is **not** a safe audit infrastructure for production or for callbacks running on other threads. Always clean up in `finally`, especially when the test runner uses a thread pool.

### 27.2. Sample listeners

```java
public class BaseListener {
    public BaseListener() {}

    @PrePersist
    public void beforePersist(Object e) {
        CallbackTrace.add("BaseListener");
    }
}

public class ChildListener {
    public ChildListener() {}

    @PrePersist
    public void beforePersist(Object e) {
        CallbackTrace.add("ChildListener");
    }
}
```

### 27.3. Test mapped superclass and entity

```java
@MappedSuperclass
@EntityListeners(BaseListener.class)
public abstract class BaseRecord {

    @PrePersist
    protected void baseCallback() {
        CallbackTrace.add("BaseRecord");
    }
}

@Entity
@EntityListeners(ChildListener.class)
public class TestRecord extends BaseRecord {

    @Id
    @GeneratedValue
    private Long id;

    @PrePersist
    protected void childCallback() {
        CallbackTrace.add("TestRecord");
    }
}
```

### 27.4. JUnit test skeleton

```java
@Test
void invokesListenersBeforeEntityCallbacks() {
    CallbackTrace.reset();

    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();
        em.persist(new TestRecord());
        em.flush();

        assertEquals(
            List.of(
                "BaseListener",
                "ChildListener",
                "BaseRecord",
                "TestRecord"
            ),
            CallbackTrace.snapshot()
        );

        em.getTransaction().rollback();
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
        CallbackTrace.remove();
    }
}
```

The code assumes **no default listener** applies to `TestRecord`, XML does not override order, and a persistence unit can persist the sample entity. If default listeners exist, include their events in the expected trace or exclude them in the fixture per policy. This is a **test skeleton**; imports, EMF bootstrap, schema, and JUnit setup are needed.

### 27.5. Testing exclusion of superclass listeners

Create entity:

```java
@Entity
@ExcludeSuperclassListeners
@EntityListeners(ChildListener.class)
public class ExcludedRecord extends BaseRecord {

    @Id
    private Long id;

    @PrePersist
    protected void childCallback() {
        CallbackTrace.add("ExcludedRecord");
    }
}
```

Expected `@PrePersist` sequence (absent default listeners):

```text
ChildListener
BaseRecord
ExcludedRecord
```

This practically verifies that **`BaseListener` is excluded while `BaseRecord.baseCallback` still runs**.

### 27.6. Testing exclusion of default listeners

In a persistence unit with a default XML listener:

```java
@Entity
@ExcludeDefaultListeners
@EntityListeners(ChildListener.class)
public class NoDefaultRecord extends BaseRecord {
    // @Id + callback per fixture.
}
```

The test expects the default listener not to appear, while `BaseListener` and `ChildListener` still run unless superclass listeners are also excluded. Can be tested on the same EMF with distinct fixture classes.

### 27.7. Testing overrides

An entity subclass overrides a `@PrePersist` method from a mapped superclass. The test trace should show **only the overriding callback** in that slot, with no extra independent invocation of the overridden method. If the override calls `super.method()`, the base trace appears due to the explicit Java call, which is distinct from JPA invocation ordering.

## 28. Observing events other than `@PrePersist`

Earlier examples focused on `@PrePersist` because it is easy to trigger cleanly. However, **the ordering rules between listeners and direct callbacks apply to the same lifecycle event in general**. What changes is when the provider raises the event.

### 28.1. `@PostLoad`

```java
@MappedSuperclass
@EntityListeners(BaseLoadListener.class)
public abstract class ReadModelBase {

    @PostLoad
    protected void baseLoaded() {
        CallbackTrace.add("BaseCallback:@PostLoad");
    }
}

@Entity
@EntityListeners(ProductLoadListener.class)
public class Product extends ReadModelBase {

    @Id
    private Long id;

    @PostLoad
    protected void productLoaded() {
        CallbackTrace.add("ProductCallback:@PostLoad");
    }
}
```

If the listeners have matching `@PostLoad` methods, when the entity **is loaded into a fresh persistence context**, the order is:

```text
BaseLoadListener
ProductLoadListener
ReadModelBase.baseLoaded
Product.productLoaded
```

If a default `@PostLoad` listener exists, it comes first. `em.refresh(product)` can trigger PostLoad again; `em.find` returning an already-managed object does not necessarily re-trigger it.

### 28.2. `@PreUpdate` and `@PostUpdate`

```java
@PreUpdate
protected void beforeUpdate() {
    updatedAt = Instant.now();
}

@PostUpdate
protected void afterUpdate() {
    // Do not assume commit has completed.
}
```

To test:

1. Open a transaction.
2. Load a managed entity.
3. Modify a mapped scalar field to a genuinely different value.
4. Call `em.flush()`.
5. Observe callback order for PreUpdate and PostUpdate.

Do not just call a setter and immediately check `PostUpdate`, because the event may wait for flush/SQL UPDATE.

### 28.3. `@PreRemove` and `@PostRemove`

```java
em.getTransaction().begin();
Product product = em.find(Product.class, id);
em.remove(product);
em.flush();
em.getTransaction().rollback();
```

Observe the trace in the test; do not conclude because `@PostRemove` ran that the DELETE transaction is guaranteed to commit. On rollback, the database row can still remain even though callbacks/side effects executed.

### 28.4. `@PostPersist` and generated IDs

With `GenerationType.IDENTITY`, the ID is typically assigned only after INSERT, so `@PrePersist` is not a portable place to depend on generated IDs. `@PostPersist` runs after the entity INSERT per lifecycle and can observe the generated ID, yet does not mean commit succeeded. With SEQUENCE/TABLE/UUID generation, IDs become available earlier depending on the generation type; do not use callback order to assume every provider assigns IDs identically.

### 28.5. Bulk operations remain different

Do not test callback order using:

```java
em.createQuery("update Product p set p.name = 'X'")
  .executeUpdate();
```

because this is a bulk operation that does not pass through the per-entity managed lifecycle like modifying Product and flushing.

## 29. Practical scenario: audit listener called twice

Suppose the project team observes logs:

```text
Audit event: Order created
Audit event: Order created
```

Possible causes to check:

- The listener is attached both as a default listener and as a specific entity listener.
- Two different listener classes both call the same audit service.
- The subclass inherits the superclass listener and a developer added a new listener performing the same action.
- A direct callback explicitly calls `super`, and audit logic is duplicated in another method.
- Multiple events or multiple lifecycle operations actually occurred, not just one.
- Effective XML metadata differs from source annotations.
- A retry after rollback re-ran persist, repeating an external non-DB side effect.

### 29.1. Do not fix by arbitrarily reordering

If two listener classes perform the same task, changing `@EntityListeners({A,B})` to `{B,A}` does not eliminate duplication. Determine **who owns the audit responsibility**.

### 29.2. A resolution strategy

1. Check default listeners in `orm.xml`.
2. Check all superclass/mapped-superclass listener declarations.
3. Check entity listener declarations on the subclass.
4. Check whether direct callbacks call the same service.
5. Check whether callback methods override/call `super`.
6. Use a trace integration test for a single event.
7. Separate "attempted" auditing from "committed change" auditing.

An audit event needing exactly-once processing normally should not depend on callbacks that can fire before rollback; use a transaction/outbox/idempotency strategy.

## 30. Practical scenario: superclass callback still runs despite exclusion

Code:

```java
@MappedSuperclass
class BaseEntity {
    @PrePersist
    void setCreatedAt() { /* ... */ }
}

@Entity
@ExcludeSuperclassListeners
class ChildEntity extends BaseEntity {
    @Id
    private Long id;
}
```

A developer reports "`@ExcludeSuperclassListeners` is broken because `setCreatedAt` still runs".

**Explanation:** the annotation works correctly. `BaseEntity.setCreatedAt` is a callback method **inside the mapped superclass**, not an entity listener class registered on the superclass.

### 30.1. When would it be excluded?

If the base declared:

```java
@MappedSuperclass
@EntityListeners(BaseAuditListener.class)
class BaseEntity { ... }
```

then `@ExcludeSuperclassListeners` on Child excludes callbacks on `BaseAuditListener` inherited from the base.

### 30.2. How to avoid confusion

In reviews, do not call every `@PrePersist` in a superclass a "superclass listener". Use exact terminology:

- **Superclass entity listener class**: a class linked via `@EntityListeners` on a superclass.
- **Superclass callback method**: a method annotated with `@PrePersist`/etc. directly on a superclass.

They are governed by different exclusion rules.

## 31. Practical scenario: adding `@ExcludeDefaultListeners` disables auditing system-wide

A persistence unit has a default listener `ComplianceListener` generating audit metadata. A developer adds:

```java
@MappedSuperclass
@ExcludeDefaultListeners
abstract class PartnerEntity { ... }
```

Subsequently, all entity subclasses:

```text
PartnerCompany
PartnerInvoice
PartnerPayment
```

can be dropped from the default listener chain. The issue affects not just one entity, but the entire subtree.

### 31.1. Lessons

- Annotate exclusions at the **narrowest** level matching the goal.
- Document the reason for exclusion.
- Check existing subclasses and future subclasses.
- For compliance-critical auditing, write tests safeguarding which entity types must be audited.
- Do not treat default listeners as the sole mechanism enforcing legal/transactional audit invariants.

### 31.2. Do not use a shared superclass just to attach an exclusion

If the hierarchy does not reflect true domain semantics, separating type hierarchies or listener bindings is often better than applying a broad exclusion annotation and adding exceptions down the descendants.

## 32. Design guidance when multiple listener classes exist

When using multiple callbacks, separate responsibilities clearly:

| Need | Possible placement | Notes |
|---|---|---|
| Set timestamps for all entities in a hierarchy | Mapped superclass callback | Simple, unaffected by listener exclusions |
| Cross-cutting audit metadata for persistence unit | XML default listener | Wide scope; manage exclusions carefully |
| Document-group-specific auditing | Listener on document mapped superclass | Inherited by subtree; can be excluded |
| Order-specific validation | Callback or listener on Order | Pick one owner; avoid duplication |
| Normalize scalar field | Direct callback | Do not call queries or mutate relations |
| Enforce multi-row business invariant | Domain/service + DB constraint | Single callback is not a transaction coordinator |
| Publish post-commit event | Transactional outbox/after-commit workflow | Do not depend on `@PostPersist` |
| Count successful writes | Transaction outcome instrumentation | Callbacks can run and then roll back |
| Recompute derived field on load | `@PostLoad` | Idempotent, independent of invocation count |

### 32.1. Single responsibility principle

If both `DefaultAuditListener` and `BaseAuditListener` assign `createdAt`, ordering can make the final value depend on whichever writes last. Better to have **one component own** assigning the field while others only observe or validate.

### 32.2. Avoid unnecessary ordering dependencies

Suppose:

```text
Listener A must create token
Listener B must read token
Listener C must call service
Entity callback must modify token again
```

That is an overly complex choreography for a JPA lifecycle event. Consider consolidating logic inside a domain factory or service before persistence. Callback ordering is a deterministic tool, not a reason to force an entire workflow into a callback chain.

## 33. Quick diagnostic table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Base callback runs before child | Inheritance ordering working properly | Keep distinct method names if both are wanted |
| Child listener runs before base direct callback | Listeners always run before direct callbacks | Do not assume each class runs as one block |
| Default listener still runs despite excluding superclass | `@ExcludeSuperclassListeners` does not exclude defaults | Use `@ExcludeDefaultListeners` when intended |
| Superclass listener still runs despite excluding defaults | `@ExcludeDefaultListeners` does not exclude superclass | Use `@ExcludeSuperclassListeners` |
| Superclass direct callback still runs after excluding superclass | Annotation only excludes registered listener classes | Override/restructure callback |
| Both listener groups excluded | Both exclusions applied | Own listeners/direct callbacks still run |
| Base callback does not run | Subclass overrode the same callback type | Use distinct names for two callbacks, or call `super` |
| Callback runs twice | Multiple registrations or duplicate responsibilities | Inspect hierarchy, default/XML, and trace |
| Order differs from annotation list | XML metadata may override | Inspect effective metadata |
| `@PreUpdate` didn't run after setter | Possibly no SQL UPDATE | Create an actual persistent change and flush in test |
| `@PostLoad` didn't run on second `find` | Entity already managed in L1 | Use fresh context/refresh when testing load |
| `@PostPersist` ran yet transaction rolled back | Callbacks are not after-commit | Use outbox/transaction success logic |
| Child callback ran before parent | Cascade inter-entity ordering is non-portable | Do not depend on cross-entity callback order |
| Callback didn't run on bulk JPQL update/delete | Bulk bypasses per-entity lifecycle | Separate bulk strategy/auditing |
| Listener lacks dependency injection | Different bootstrap/container integration | Verify provider/CDI/Spring configuration |
| Callback querying DB causes errors/unexpected SQL | Non-portable reentrancy | Move logic to service |
| Listener throws exception, later callbacks don't run | Runtime exception halts chain | Handle rollback/conflict |
| Entity without own `@PrePersist` still fires listener | Inherited/default listener bindings | Inspect full hierarchy |
| Class with two `@PrePersist` methods fails | Duplicate callback event in one class | Merge methods or split listeners |
| REST API misses callback from DB trigger | DB trigger is not a JPA listener | Distinguish application vs. DB lifecycle |

## 34. Practice exercises

### Exercise 1 — Compute callback order in a hierarchy

Suppose:

```text
Default listeners: D1, D2

MappedSuperclass A:
    @EntityListeners({A1, A2})
    @PrePersist void a()

MappedSuperclass B extends A:
    @EntityListeners(B1)
    @PrePersist void b()

Entity C extends B:
    @EntityListeners({C1, C2})
    @PrePersist void c()
```

**Task:** write the exact order of all callbacks for C's `@PrePersist`. Explain why `a()` does not jump in right after `A2`.

### Exercise 2 — Exclude default listeners

From Exercise 1, add `@ExcludeDefaultListeners` on C. List the remaining callbacks. Why do `A1` and `A2` still run?

### Exercise 3 — Exclude superclass listeners

From Exercise 1, replace with `@ExcludeSuperclassListeners` on C. List the remaining callbacks. Why do `a()` and `b()` still run?

### Exercise 4 — Combine both exclusions

Put both `@ExcludeDefaultListeners` and `@ExcludeSuperclassListeners` on C. Write the new chain. If D extends C, which exclusion policies continue affecting D?

### Exercise 5 — Override callback

Mapped superclass:

```java
@PrePersist
protected void beforeInsert() {
    System.out.println("base");
}
```

Subclass overrides with `@Override @PrePersist` and prints "child". Predict the output without calling `super.beforeInsert()` and with calling `super` explicitly. Why are these not two independent callbacks?

### Exercise 6 — No override

Rename the subclass callback to `beforeInsertChild()`. Compare the output with Exercise 5; state the base/child order for the same event.

### Exercise 7 — Two callbacks for the same event in one class

A listener class has two methods both marked `@PrePersist`. Rewrite it into one method coordinating both tasks or two distinct listener classes in `@EntityListeners({...})`.

### Exercise 8 — Default listener via XML

Write an `orm.xml` snippet declaring default listeners `AuditListener` and `MetricsListener` in order. Add `@ExcludeDefaultListeners` to an entity and explain the difference from `@ExcludeSuperclassListeners`.

### Exercise 9 — Parent/child cascade

Order has 3 Items and `cascade = PERSIST`. A developer wants Order's `@PrePersist` to always run before all three Item callbacks.

**Task:** explain why you should not rely on inter-entity callback ordering and move invariant initialization into a domain factory/service.

### Exercise 10 — `@PreUpdate` does not run

Code only calls `order.setStatus(order.getStatus())` and commits. Why might the callback not run? Design an integration test modifying actual persistent state and calling `flush`.

### Exercise 11 — `@PostLoad` and L1 cache

Load Product via `find` twice in the same EM. Why is PostLoad not necessarily invoked twice? Compare with `refresh` and a fresh EntityManager.

### Exercise 12 — Runtime exception halts chain

Chain `D1 → BaseListener → ChildListener → BaseCallback → ChildCallback`. `BaseListener` throws `IllegalStateException`.

**Task:** identify which callbacks ran and which did not, and the expected transaction outcome. Why not continue committing?

### Exercise 13 — Bulk update skips callbacks

An application uses `@PreUpdate` to set `updatedAt`. Later it adds a bulk JPQL UPDATE changing status on 10,000 orders.

**Task:** explain why callback timestamps/auditing may not update and propose a dedicated strategy for bulk DML.

### Exercise 14 — Duplicate audit listener

`GlobalAuditListener` is registered as default, `OrderAuditListener` is registered on a mapped superclass, and `PurchaseOrder` has a direct `@PrePersist` calling the audit service.

**Task:** trace the callback sequence, identify duplicated responsibility, and redesign for a single audit source.

### Exercise 15 — Inheriting exclusion via intermediate class

`A -> B -> C -> D`, B carries `@ExcludeSuperclassListeners`, and C and D register their own listeners. List which inherited listeners are excluded, which listeners still appear, and why default listeners are not excluded by that annotation.

### Exercise 16 — Listener injection

A listener is annotated with Spring `@Component`, yet its dependency is always null when the provider instantiates it. Explain the difference between listener construction by a JPA provider vs. Spring bean lifecycle and propose a verified integration approach.

### Exercise 17 — After-commit event

`@PostPersist` sends a webhook, and then the transaction rolls back. Explain why the webhook cannot be rolled back, and migrate to an outbox or post-commit workflow with retries and idempotency.

### Exercise 18 — Integration test for callback ordering

Create `CallbackTrace`, two listener classes on base/child, two direct callbacks, and one default listener in XML. Write JUnit assertions for the order. Apply each exclude annotation one by one and update the expected trace.

### Exercise 19 — XML override

An entity declares `@EntityListeners({A.class,B.class})`, yet XML mapping selects a different order. Explain why runtime ordering must be determined from effective metadata; build an integration test verifying the active provider.

### Exercise 20 — Callback inheritance and domain design

A system has 6 levels of mapped superclasses purely to share audit/validation callbacks, creating a chain of 15 listeners.

**Task:** propose refactoring domain/service boundaries, where to keep direct callbacks, where to use listener classes, and how to reduce coupling to callback ordering.

## 35. Self-check questions

**1. Where can JPA callbacks reside?**

Inside an entity, mapped superclass, or entity listener class; default listeners can be declared at the persistence-unit level.

**2. How many parameters does an entity callback method take?**

Zero parameters, returning `void`.

**3. What does an entity listener callback receive?**

One entity parameter of a compatible type, returning `void`.

**4. Which group runs first in an event?**

Default listeners, if present and not excluded.

**5. Which group comes after default listeners?**

Entity listener classes attached to the hierarchy, from the most general superclass down to the subclass.

**6. When do direct callbacks in the entity hierarchy run?**

After all applicable listener classes, from the most general superclass down to the entity subclass.

**7. In `@EntityListeners({A.class,B.class})`, which runs first?**

A before B for the same event, unless effective XML metadata overrides it.

**8. Which group does `@ExcludeDefaultListeners` exclude?**

Persistence-unit default listeners; it does not exclude superclass listener classes or direct callbacks.

**9. Which group does `@ExcludeSuperclassListeners` exclude?**

Entity listener classes attached to ancestor superclasses; it does not exclude default listeners.

**10. Does it exclude a direct `@PrePersist` on a mapped superclass?**

No.

**11. Does applying both exclusions disable callbacks on the current entity?**

No; the entity's own listeners and direct callbacks still follow rules.

**12. Does an exclusion on a superclass apply to subclasses beneath it?**

Yes, per the annotation's inheritance scope.

**13. Can you use `@ExcludeSuperclassCallbacks`?**

No; that is not a standard callback exclusion annotation.

**14. When a subclass overrides an inherited callback method for the same event, does the super method still run automatically?**

No; an overridden superclass method is not invoked as a separate callback.

**15. How do you run base logic when overriding?**

Call `super.method()` explicitly if appropriate, or declare two non-overriding callbacks.

**16. Does overloading a method replace overriding?**

No. Entity callback methods must have a no-argument signature.

**17. Can callback methods be `static` or `final`?**

No, per Jakarta Persistence callback rules.

**18. Can one class have two `@PrePersist` methods?**

No; each class may have at most one callback method for the same event.

**19. Can one method carry both `@PrePersist` and `@PreUpdate`?**

Yes, because those are different events.

**20. Where are default listeners declared in Jakarta Persistence 3.2?**

Via persistence-unit defaults in the XML descriptor.

**21. Can XML affect callback ordering?**

Yes, it can establish or override ordering/bindings per metadata rules.

**22. Is callback order between parent and child guaranteed during cascade?**

No; inter-entity cascade callback ordering is non-portable.

**23. Must `@PreUpdate` run after every setter?**

No; it is tied to the actual update lifecycle/SQL UPDATE.

**24. Does `@PostLoad` run every time `find` is called?**

No; `find` may return a managed instance already in the persistence context.

**25. Does `@PostPersist` mean commit succeeded?**

No.

**26. Do bulk JPQL UPDATE/DELETE invoke callbacks on each entity?**

Not under the per-entity lifecycle.

**27. What is a callback allowed to do with entity state?**

Modify non-relationship state; portable applications should avoid query/EntityManager operations and relationships/other entities.

**28. How does a runtime exception in a callback affect the chain?**

It halts subsequent callbacks and can mark the transaction for rollback per standard rules.

**29. Is a listener necessarily a Spring bean?**

No; listener construction/injection depends on the JPA provider and container integration.

**30. Why not put all business logic in callbacks?**

Timing/ordering around flushes, cascades, bulk operations, and transactions have limits; explicit domain/service code is easier to test.

**31. Should `@PostLoad` accumulate onto a transient field each time?**

No; the callback can re-run on refresh or in a new context.

**32. Does `@ExcludeSuperclassListeners` on a mapped superclass affect descendants?**

Yes; the entire subtree must be considered.

**33. Is a listener class registered on a subclass excluded when that subclass has `@ExcludeSuperclassListeners`?**

No; the annotation excludes listeners inherited from ancestor superclasses.

**34. What if an excluded listener is explicitly listed again in XML?**

Effective metadata may re-apply the listener per explicit listing rules; inspect XML configuration.

**35. What is the best way to verify ordering on a real project?**

An integration test using the real JPA provider/metadata and tracing the callback list for an event.

## 36. Checklist for designing and reading callback order

Before adding or modifying a lifecycle callback:

1. **Right event?** `@PrePersist`, `@PreUpdate`, `@PostLoad`, etc. do not share the same timing.
2. **Where is the callback declared?** Default listener, entity listener, or direct callback?
3. **How many hierarchy levels?** Which entity superclasses and mapped superclasses exist?
4. **Do XML default listeners exist?** What is their declaration order?
5. **What order is in each `@EntityListeners` array?**
6. **Are superclass listeners inherited?** Are there exclusions at intermediate levels?
7. **Is `@ExcludeDefaultListeners` dropping an important audit rule?**
8. **Is `@ExcludeSuperclassListeners` mistaken for disabling direct superclass callbacks?**
9. **Is any callback overridden?** Are `@Override` and the callback annotation explicit?
10. **Are there two methods for the same event in one class?** Merge or split per rule.
11. **Does XML override annotations or rebind listeners?**
12. **Does the callback depend on cascade order between two entities?** Avoid, as it is non-portable.
13. **Does the callback invoke `EntityManager`/queries or mutate relations?** Consider moving to a service.
14. **Are there external side effects outside the transaction?** Do not send events/emails assuming `@PostPersist` is after-commit.
15. **Do runtime exceptions trigger appropriate rollback?** Subsequent callbacks will not run.
16. **Does bulk DML/native SQL bypass callbacks?** Put separate handling in place.
17. **Can the callback run multiple times?** Especially `@PostLoad`/refresh and transaction retries.
18. **Do integration tests use the real provider and effective metadata?** Do not just mock entity methods.
19. **Did refactoring the hierarchy alter the listener chain?** Test key descendants thoroughly.
20. **Can the feature live in domain/service code instead of a callback?** Prefer explicit control as complexity rises.

## 37. References

The main rules in this lesson are based on the public Jakarta Persistence specification and API:

- [Jakarta Persistence 3.2 Specification – Entity Listeners and Callback Methods](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html) — see section **3.6**, especially **3.6.2** (callback method signatures), **3.6.4** (ordering and exclusion), **3.6.5** (exceptions), and **3.6.6** (XML metadata).
- [Jakarta Persistence 3.2 Specification – XML descriptor](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html) — see declaring default listeners, entity listener bindings, and exclusion elements.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/6.2/userguide/html_single/) — provider-specific documentation on lifecycle callbacks; check exact behavior/configuration against the Hibernate version your project uses.

Provider-specific documentation illustrates provider SQL and timing, yet when **portable ordering** is required, prioritize the contract of the Jakarta Persistence version your application targets.

## 38. Summary

**Callback inheritance, exclusion, and ordering rules** allow multiple entity listeners and callback methods to cooperate without relying on random execution order. For a single lifecycle event in Jakarta Persistence 3.2, the general order is:

```text
Default listeners (XML order)
    |
    v
Superclass entity listeners
    (most general superclass -> subclass)
    |
    v
Current entity's listeners
    (in @EntityListeners declaration order)
    |
    v
Superclasses' direct callback methods
    (most general superclass -> subclass)
    |
    v
Current entity's direct callback method
```

Key takeaways:

1. **Default listeners run first**, unless excluded via `@ExcludeDefaultListeners` or corresponding XML metadata.
2. **Entity listeners declared on superclasses are inherited**, invoked before subclass listeners; same-level order follows `@EntityListeners({...})`.
3. **Direct callback methods on entities/mapped superclasses run after listener classes**, from the most general superclass to the current entity.
4. **`@ExcludeDefaultListeners` excludes only default listeners**; it does not exclude superclass listeners by default.
5. **`@ExcludeSuperclassListeners` excludes only entity listener classes attached to superclasses**; it does not automatically exclude default listeners or direct callback methods on superclasses.
6. **Overriding an inherited callback method for the same event prevents the overridden superclass method from being invoked by the provider as a separate callback**. To run both, use distinct method names or invoke `super` explicitly when appropriate.
7. **Exclusions propagate through the inheritance subtree**. Placing an annotation on a mapped superclass can affect many entities.
8. **XML descriptors can define or alter effective listener bindings and order**, so always check metadata beyond Java annotations.
9. **Cascade callback order across different entity instances is not portable**. Do not use lifecycle callback chains to orchestrate cross-entity business invariants.
10. **Callbacks are not after-commit hooks** and do not run automatically for bulk JPQL/native DML. Avoid external side effects or query operations inside callbacks.
11. **Runtime exceptions halt the callback chain**, and within an active transaction can cause transaction rollback.
12. **Integration tests against the real provider** are the reliable way to verify hierarchy metadata and catch exclusion, override, or duplicate-invocation bugs.

The easiest rule to remember:

> **External listeners first, in-entity callbacks after; within each inherited group, process from parent down to child. The two exclusion annotations target two distinct listener groups and do not disable all callbacks on superclasses.**

Once you master this rule, you can read a complex entity hierarchy, predict callback sequences per lifecycle event, choose the right exclusion annotation, and avoid subtle bugs when refactoring persistence models.
